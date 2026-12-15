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

    REPL = {"NEWWINDSOR1": {"replaces": "OLDWINDSOR1", "original_publish": "2026-11-23T17:00:00-05:00"}}
    TWO_SLEEP = ("JYFrg-kbYhc", "Two-Sleep", "2026-12-14T22:00:00+00:00")

    def test_reupload_never_counts_as_new(self):
        """15 Dec 2026: Windsor re-upload (new id, published 15 Dec) must not beat Two-Sleep (14 Dec)."""
        feed = [self.TWO_SLEEP, ("NEWWINDSOR1", "Windsor", "2026-12-15T13:24:41+00:00")]
        got = U.newest(U.apply_replacements(feed, self.REPL))
        self.assertEqual(got[0], "JYFrg-kbYhc")
        self.assertEqual(U.newest(feed)[0], "NEWWINDSOR1")   # without the map it would flip (the bug)

    def test_genuinely_new_episode_still_wins(self):
        feed = [self.TWO_SLEEP, ("NEWWINDSOR1", "Windsor", "2026-12-15T13:24:41+00:00"),
                ("brandnew001", "Brand new", "2026-12-16T22:00:00+00:00")]
        self.assertEqual(U.newest(U.apply_replacements(feed, self.REPL))[0], "brandnew001")

    def test_superseded_old_id_dropped_and_chain_resolves(self):
        repl = dict(self.REPL, NEWWINDSOR2={"replaces": "NEWWINDSOR1", "original_publish": "2026-11-23T17:00:00-05:00"})
        feed = [self.TWO_SLEEP, ("OLDWINDSOR1", "old", "2026-11-23T22:00:00+00:00"), ("NEWWINDSOR2", "v3", "2026-12-20T10:00:00+00:00")]
        out = U.apply_replacements(feed, repl)
        self.assertNotIn("OLDWINDSOR1", [e[0] for e in out])
        self.assertEqual(U.newest(out)[0], "JYFrg-kbYhc")

    def test_live_map_has_windsor(self):
        repl = U.episode_lists.load_replacements(U.ROOT)
        self.assertEqual(repl["QIPgX8XG99k"]["replaces"], "ZxinLj1qlsQ")

    def test_empty(self):
        self.assertEqual(U.newest([]), (None, None))

if __name__ == "__main__":
    unittest.main()
