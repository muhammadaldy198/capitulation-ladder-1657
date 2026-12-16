"""Capitulation ladder bot for solana hourly bars (pure stdlib).

Mechanism, built for a cold-start 72-hour forward window: a symbol
that has flushed far below its recent high is bought at near the
25% weight cap, because deep hourly washouts in this universe mean
revert over the next half day while shallow dips keep sliding.
The core entry needs a close at least 5.5% under the 24-bar high
with RSI14 at most 40 and the latest bar no longer crashing;
shallower or earlier entries were tested and lose, because a dip
measured against a short high is mostly noise. A three-rung ladder
tops a held washout back toward the cap when the flush deepens
past 6%, 7.5%, and 9%, lowering the average cost into the
capitulation instead of averaging shallow noise. Exits harvest the
bounce and cut what does not bounce: 3.5% take-profit, a 0.8%
trail once up 1.5%, a 3.5% stop, and a 36-bar maximum hold, so
capital recycles into the next washout instead of riding a slide.
If the book sits empty for 12 bars (a calm or rising window with
no washouts), a 40%-size
momentum sleeve buys the strongest 6-bar risers so the entry still
trades and can beat buy-and-hold instead of holding cash through a
rising window, which is exactly where a washout-only bot takes no
reward. Orders
decided on a batch fill at the next bar open; slippage caps are
wide so ordinary hourly moves do not reject fills. Deterministic:
no clock, no randomness, no network, standard library only.
"""
import json
import sys

CORE_DIP = 0.055
COLD_DIP = 0.055
COLD_MIN_BARS = 24
ADD_DIPS = (0.06, 0.075, 0.09)
RSI_MAX = 40.0
CONFIRM = -0.005
WEIGHT = 0.25
SEATS = 7
TP = 0.035
TRAIL_ARM = 0.015
TRAIL = 0.008
STOP = 0.035
HOLD = 36
COOL = 1
IDLE_BARS = 12
MOM_MIN = 0.005
MOM_FRAC = 0.4
SLIP_BPS = 300
MIN_NOTIONAL = 1_000_000
MIN_TRADE = 100_000_000


class Bot:
    def __init__(self, hello):
        self.symbols = {s["symbol"]: s for s in hello["symbols"]}
        self.quote_scale = hello["capital"]["quote_scale"]
        self.cash = int(hello["capital"]["quote_units"])
        self.equity = self.cash
        self.positions = {}
        self.closes = {s: [] for s in self.symbols}
        self.highs = {s: [] for s in self.symbols}
        self.peak = {}
        self.age = {}
        self.adds = {}
        self.cool_until = {}
        self.last_entry_seq = -10
        self.seq = -1
        self.counter = 0

    def value(self, symbol, qty):
        closes = self.closes[symbol]
        if not closes:
            return 0
        meta = self.symbols[symbol]
        return qty * closes[-1] * 10 ** self.quote_scale // 10 ** (
            meta["qty_scale"] + meta["price_scale"])

    def rsi(self, symbol):
        closes = self.closes[symbol]
        if len(closes) < 8:
            return None
        window = closes[-15:]
        diffs = [window[j] / window[j - 1] - 1 for j in range(1, len(window))]
        up = sum(d for d in diffs if d > 0) / len(diffs)
        down = -sum(d for d in diffs if d < 0) / len(diffs)
        if down == 0:
            return 100.0
        return 100 - 100 / (1 + up / down)

    def dip(self, symbol):
        closes = self.closes[symbol]
        highs = self.highs[symbol]
        if len(closes) < COLD_MIN_BARS:
            return None
        return closes[-1] / max(highs[-24:]) - 1

    def order(self, side, symbol, amount_key, amount):
        self.counter += 1
        return {"side": side, "client_id": "o%d" % self.counter,
                "symbol": symbol, amount_key: str(int(amount)),
                "max_slippage_bps": SLIP_BPS}

    def on_batch(self, batch):
        self.seq = batch["seq"]
        for bar in batch["bars"]:
            symbol = bar["symbol"]
            if symbol in self.closes:
                self.closes[symbol].append(int(bar["c"]))
                self.highs[symbol].append(int(bar["h"]))
        account = batch["account"]
        self.cash = int(account["cash_quote_units"])
        self.equity = int(account["equity_quote_units"])
        self.positions = {p["symbol"]: (int(p["qty"]),
                                         int(p["cost_quote_units"]))
                          for p in account["positions"]}
        orders = []
        exiting = set()
        for symbol, (qty, cost) in list(self.positions.items()):
            closes = self.closes[symbol]
            if not closes:
                continue
            self.peak[symbol] = max(self.peak.get(symbol, closes[-1]),
                                    closes[-1])
            self.age[symbol] = self.age.get(symbol, 0) + 1
            gain = self.value(symbol, qty) / cost - 1 if cost else 0.0
            drop = closes[-1] / self.peak[symbol] - 1
            dip_now = self.dip(symbol)
            if (gain >= TP or gain <= -STOP or self.age[symbol] >= HOLD
                    or (gain > TRAIL_ARM and drop <= -TRAIL)):
                orders.append(self.order("sell", symbol, "qty", qty))
                exiting.add(symbol)
                self.cool_until[symbol] = self.seq + COOL
                self.peak.pop(symbol, None)
                self.age.pop(symbol, None)
                self.adds.pop(symbol, None)
        buys = []
        for symbol, (qty, cost) in self.positions.items():
            if symbol in exiting:
                continue
            done = self.adds.get(symbol, 0)
            if done >= len(ADD_DIPS):
                continue
            dip_now = self.dip(symbol)
            held = self.value(symbol, qty)
            if (dip_now is not None and dip_now <= -ADD_DIPS[done]
                    and held < self.equity * WEIGHT * 0.95):
                amount = min(self.equity * WEIGHT - held, self.cash * 0.9,
                             self.equity * 0.16)
                if amount >= MIN_TRADE:
                    buys.append((symbol, int(amount)))
                    self.adds[symbol] = done + 1
        seats_free = SEATS - (len(self.positions) - len(exiting))
        if seats_free > 0 and self.cash > 300_000_000:
            candidates = []
            for symbol in self.symbols:
                if symbol in self.positions:
                    continue
                if self.seq <= self.cool_until.get(symbol, -99):
                    continue
                dip_now = self.dip(symbol)
                if dip_now is None:
                    continue
                bars_seen = len(self.closes[symbol])
                need = CORE_DIP if bars_seen >= 24 else COLD_DIP
                if dip_now > -need:
                    continue
                rsi = self.rsi(symbol)
                if rsi is not None and rsi > RSI_MAX:
                    continue
                closes = self.closes[symbol]
                if closes[-1] / closes[-2] - 1 < CONFIRM:
                    continue
                candidates.append((-dip_now, symbol, 1.0))
            candidates.sort(reverse=True)
            if (not candidates and not self.positions
                    and self.seq - self.last_entry_seq >= IDLE_BARS):
                momentum = []
                for symbol in self.symbols:
                    closes = self.closes[symbol]
                    if len(closes) >= 7 and self.seq > self.cool_until.get(
                            symbol, -99):
                        rise = closes[-1] / closes[-7] - 1
                        if rise > MOM_MIN:
                            momentum.append((rise, symbol, MOM_FRAC))
                momentum.sort(reverse=True)
                candidates = momentum[:2]
            for _, symbol, frac in candidates[:seats_free]:
                amount = min(self.equity * WEIGHT * frac, self.cash * 0.98)
                if amount >= MIN_TRADE:
                    buys.append((symbol, int(amount)))
                    self.last_entry_seq = self.seq
        total = sum(amount for _, amount in buys)
        if total > self.cash and total > 0:
            buys = [(symbol, int(amount * self.cash / total))
                    for symbol, amount in buys]
        for symbol, amount in buys:
            if amount >= MIN_NOTIONAL:
                orders.append(self.order("buy", symbol,
                                         "notional_quote_units", amount))
        return orders[:16]


def main():
    bot = None
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        message = json.loads(line)
        kind = message.get("type")
        if kind == "hello":
            bot = Bot(message)
        elif kind == "batch" and bot is not None:
            orders = bot.on_batch(message)
            reply = {"type": "reply", "seq": message["seq"],
                     "orders": orders}
            sys.stdout.write(json.dumps(reply, separators=(",", ":")) + "\n")
            sys.stdout.flush()
        elif kind == "done":
            break


if __name__ == "__main__":
    main()
