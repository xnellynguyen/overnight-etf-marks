from datetime import datetime
import unittest

from study import Bar, M, events


class OvernightMarkTests(unittest.TestCase):
    def setUp(self):
        self.t=datetime(2026,12,6,21)
        self.at=lambda i: self.t+i*M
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

if __name__=="__main__":
    unittest.main()
