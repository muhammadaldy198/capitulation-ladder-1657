import unittest

from main import Bot

HELLO = {
    "symbols": [{"symbol": s, "mint": "x" * 32, "price_scale": 6,
                 "qty_scale": 6}
                for s in ("SOL", "WIF", "RAY")],
    "capital": {"quote": "USDC", "quote_scale": 6,
                "quote_units": "10000000000"},
}


def batch(seq, prices, cash=10_000_000_000, positions=()):
    return {
        "seq": seq,
        "bars": [{"symbol": s, "t": seq, "o": str(p), "h": str(p),
                  "l": str(p), "c": str(p), "v": None,
                  "o_depth": ["1"], "c_depth": ["1"]}
                 for s, p in prices.items()],
        "account": {"cash_quote_units": str(cash),
                    "equity_quote_units": str(cash),
                    "positions": list(positions)},
    }


class TestBot(unittest.TestCase):
    def test_deep_washout_buys(self):
        bot = Bot(HELLO)
        orders = []
        # SOL flushes 8% over 28 bars then steadies; others flat.
        path = [100_000_000 - 300_000 * i for i in range(27)]
        path += [92_000_000, 92_000_000]
        for i, p in enumerate(path):
            orders = bot.on_batch(batch(i, {"SOL": p,
                                            "WIF": 50_000_000,
                                            "RAY": 50_000_000}))
        buys = [o for o in orders if o["side"] == "buy"]
        self.assertTrue(any(o["symbol"] == "SOL" for o in buys))

    def test_flat_market_no_core_buys_early(self):
        bot = Bot(HELLO)
        orders = []
        for i in range(8):
            orders = bot.on_batch(batch(i, {"SOL": 100_000_000,
                                            "WIF": 50_000_000,
                                            "RAY": 50_000_000}))
        self.assertEqual([o for o in orders if o["side"] == "buy"], [])

    def test_deterministic(self):
        runs = []
        for _ in range(2):
            bot = Bot(HELLO)
            seen = []
            for i in range(30):
                p = int(100_000_000 * (1 - 0.003 * i))
                seen.append(bot.on_batch(batch(
                    i, {"SOL": p, "WIF": 50_000_000, "RAY": 50_000_000})))
            runs.append(seen)
        self.assertEqual(runs[0], runs[1])


if __name__ == "__main__":
    unittest.main()
