from datetime import datetime, timedelta, timezone
import unittest

from mark_resolver import MarkResolver, PriceHistory, Source

M = timedelta(minutes=1)


class MarkResolverTests(unittest.TestCase):
    def setUp(self):
        self.open = datetime(2026,12,6,21)
        self.at = lambda n: self.open+n*M

    def resolver(self, own, peer, configure=True):
        tape=lambda rows: PriceHistory({self.at(n):p for n,p in rows.items()})
        return MarkResolver({"VOO":tape(own),"SPY":tape(peer)}, {"VOO":"SPY"} if configure else {})

    def test_fresh_etf_wins_and_does_not_assert_fillability(self):
        r=self.resolver({1:100,4:999},{1:500,3:530}).resolve("VOO",self.at(3),self.open)
        self.assertEqual((r.method,r.price,r.source_symbol,r.source_age),
                         (Source.DIRECT,100,"VOO",2*M))
        self.assertEqual(r.execution_status,"not_evaluated")

    def test_proxy_has_audit_timestamps_and_ignores_future_bars(self):
        r=self.resolver({2:100,6:999},{1:200,5:202,6:900}).resolve("VOO",self.at(5),self.open)
        self.assertEqual((r.method,r.price,r.source_symbol,r.source_age),
                         (Source.SIBLING,101,"SPY",timedelta(0)))
        self.assertEqual((r.target_anchor_at,r.sibling_anchor_at,r.source_at),
                         (self.at(2),self.at(1),self.at(5)))

    def test_no_cross_session_mark_even_if_spy_is_current(self):
        r=self.resolver({0:100},{3:500}).resolve("VOO",self.at(3),self.open)
        self.assertEqual((r.method,r.price,r.reason),
                         (Source.UNAVAILABLE,None,"NO_CURRENT_SESSION_ETF_ANCHOR"))

    def test_disallowed_or_stale_peers_explain_absence(self):
        self.assertEqual(self.resolver({1:100},{1:500,4:501},False).resolve("VOO",self.at(4),self.open).reason,
                         "NO_CONFIGURED_SIBLING_TAPE")
        self.assertEqual(self.resolver({3:100},{1:500,6:501}).resolve("VOO",self.at(6),self.open).reason,
                         "NO_FRESH_SIBLING_ANCHOR")
        self.assertEqual(self.resolver({1:100},{1:500,2:501}).resolve("VOO",self.at(4),self.open).reason,
                         "NO_FRESH_SIBLING_UPDATE")

    def test_timezone_aware_input_normalizes_same_instant(self):
        et=timezone(timedelta(hours=-5))
        t=self.at(1).replace(tzinfo=et)
        r=MarkResolver({"VOO":PriceHistory({t:100})},{}).resolve(
            "VOO",t.astimezone(timezone.utc),self.open.replace(tzinfo=et))
        self.assertEqual(r.price,100)
        self.assertEqual(r.source_at,t.astimezone(timezone.utc))

    def test_rejects_invalid_tape_or_request(self):
        with self.assertRaises(ValueError):
            self.resolver({1:float("nan")},{})
        with self.assertRaises(ValueError):
            self.resolver({1:100},{}).resolve("VOO",self.at(0),self.at(1))
        with self.assertRaises(ValueError):
            self.resolver({1:100},{}).resolve("VOO",self.at(1).replace(tzinfo=timezone.utc),
                                              self.open.replace(tzinfo=timezone.utc))

if __name__ == "__main__":
    unittest.main()
