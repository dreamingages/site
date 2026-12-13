#!/usr/bin/env python3
"""No-network tests for the home-page hero picker: python3 .github/scripts/test_update_latest.py
Regression for 13 Dec 2026: Victorian Signal Box was public with its page live but missing from the
Full Episodes playlist feed, so the hero stayed on Orient Express."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import update_latest as U

class Hero(unittest.TestCase):
    def test_mixed_offsets_compare_as_instants(self):
        a = ("a", "A", "2026-12-12T17:00:00-05:00")   # = 22:00Z on 12 Dec
        b = ("b", "B", "2026-12-12T22:30:00+00:00")   # later the same night
        c = ("c", "C", "2026-12-13T03:00:00+00:00")   # 13 Dec, later than a and b
        self.assertEqual(U.newest([a, b])[0], "b")
        self.assertEqual(U.newest([b, a])[0], "b")
        self.assertEqual(U.newest([a, b, c])[0], "c")

    def test_page_only_episode_beats_older_feed_entry(self):
        feed = [("OBbKFfixE70", "Orient", "2026-12-09T22:00:17+00:00")]
        pages = [("vDRBc7R6U4A", "Signal Box", "2026-12-12T17:00:00-05:00")]
        self.assertEqual(U.newest(U.merge_candidates(feed, pages))[0], "vDRBc7R6U4A")

    def test_feed_date_wins_when_both_know_a_video(self):
        feed = [("x", "T", "2026-12-12T22:00:10+00:00")]
        pages = [("x", "T", "2026-12-12T17:00:00-05:00")]
        self.assertEqual(U.merge_candidates(feed, pages), feed)

    def test_empty(self):
        self.assertEqual(U.newest([]), (None, None))

if __name__ == "__main__":
    unittest.main()
