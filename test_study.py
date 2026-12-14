from datetime import datetime
import unittest

from study import Bar, M, estimate, events


class OvernightMarkTests(unittest.TestCase):
    def setUp(self):
        self.t=datetime(2026,12,6,21)
        self.at=lambda i: self.t+i*M
    def test_proxy_uses_only_spy_observed_at_each_cutoff(self):
        held={self.at(2):Bar(99,100)}
        peer={self.at(1):Bar(199,200),self.at(5):Bar(201,202),self.at(6):Bar(999,999)}
        r=estimate(self.at(2),self.at(5),held,peer,sorted(peer))
        self.assertEqual((r.carry,r.linked,r.spy_now),(100,101,self.at(5)))
    def test_target_at_timer_disarms_it(self):
        held={self.at(i):Bar(100,100) for i in (1,4,5)}
        peer={self.at(i):Bar(100,100) for i in (1,4,8)}
        rows,_=events(held,peer,self.t,self.at(7))
        self.assertEqual(rows,[])
    def test_next_bar_open_is_used_and_one_event_per_gap(self):
        held={self.at(1):Bar(100,100),self.at(7):Bar(102,110)}
        peer={self.at(1):Bar(100,100),self.at(4):Bar(102,102)}
        rows,c=events(held,peer,self.t,self.at(10))
        row,=rows
        self.assertEqual(row["follow"],3)
        self.assertEqual(row["proxy_bp"],0)
        self.assertEqual(c["timers"],1)
    def test_followup_is_censored(self):
        held={self.at(1):Bar(100,100),self.at(18):Bar(100,100)}
        peer={self.at(i):Bar(101,101) for i in (1,4)}
        rows,c=events(held,peer,self.t,self.at(20))
        self.assertEqual(rows,[])
        self.assertEqual(c["no_nearby_target"],1)
    def test_missing_peer_anchor_or_fresh_mark_rejected(self):
        held={self.at(3):Bar(100,100)}
        peer={self.at(1):Bar(200,200),self.at(6):Bar(201,201)}
        self.assertIsNone(estimate(self.at(3),self.at(6),held,peer,sorted(peer)))
        self.assertIsNone(estimate(self.at(3),self.at(9),held,peer,[self.at(3),self.at(6)]))

if __name__=="__main__":
    unittest.main()
