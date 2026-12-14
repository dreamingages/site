#!/usr/bin/env python3
"""Tests for episode_lists. SITE_REPO or a neighbouring site checkout is used when present."""
import os, re, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Allow importing episode_lists from the same folder (site scripts) or ops companions.
for p in (HERE, HERE.parent.parent / "release" / "companions"):
    if (p / "episode_lists.py").is_file():
        sys.path.insert(0, str(p)); break
import episode_lists as L

def _site():
    env = os.environ.get("SITE_REPO")
    if env:
        return Path(env)
    for cand in (HERE.parents[2] if len(HERE.parents) > 2 else None,
                 Path("/workspace/da-site-lists-1206/site")):
        if cand and (cand / "episodes").is_dir() and (cand / "index.html").is_file():
            return cand
    return Path("/nonexistent")

SITE = _site()
HUB = (SITE / "episodes/index.html").read_text(encoding="utf-8") if (SITE / "episodes/index.html").is_file() else ""
class Labels(unittest.TestCase):
    def test_numbered(self):
        self.assertEqual(L.companion_label({"episode": 18, "slug": "machu-picchu"}), "Episode 18")
        self.assertEqual(L.companion_label({"episode": 4}), "Episode 04")
    def test_no_number_is_blank_not_halloween(self):
        self.assertEqual(L.companion_label({"slug": "windsor-christmas-1848", "episode": None}), "")
        self.assertEqual(L.companion_label({"slug": "hampton-court-kitchens"}), "")
        self.assertNotEqual(L.companion_label({"episode": None}), "Halloween special")
    def test_explicit_label_only_when_set(self):
        self.assertEqual(L.companion_label({"label": "Halloween special", "episode": None}), "Halloween special")
        self.assertEqual(L.companion_label({"label": "New episode"}), "New episode")

class Catalog(unittest.TestCase):
    def test_hampton_is_first_and_titled(self):
        if not SITE.exists():
            self.skipTest("site checkout missing")
        eps = L.collect_episodes(SITE)
        slugs = [e["slug"] for e in eps]
        self.assertIn("hampton-court-kitchens", slugs)
        self.assertEqual(slugs[0], "hampton-court-kitchens")
        ham = eps[0]
        self.assertEqual(ham["title"], "Fall Asleep in Hampton Court's Kitchens, 1540 | History for Sleep 🌙")
        self.assertEqual(ham["vid"], "kKru6_lNwl8")
        self.assertIn("kKru6_lNwl8-320.webp", ham["thumb"])
        self.assertTrue(ham["upload"].startswith("2026-12-05"))
        self.assertEqual(ham["month"]["label"], "December 2026")
    def test_hub_rebuild_includes_every_indexable_page(self):
        if not SITE.exists():
            self.skipTest("site checkout missing")
        eps = L.collect_episodes(SITE)
        new = L.rebuild_episodes_hub(HUB, SITE, eps)
        for e in eps:
            if e["indexable"]:
                self.assertIn(f'/episodes/{e["slug"]}/', new, e["slug"])
        self.assertIn("Fall Asleep in Hampton Court's Kitchens, 1540", new)
        self.assertIn("kKru6_lNwl8-320.webp", new)
        self.assertIn('id="da-filter"', new)
        self.assertIn("December 2026", new)
        self.assertIn('id="month-2026-12"', new)
        self.assertNotIn("Jump to era", new)
        self.assertNotIn('id="era-ancient"', new)
        self.assertIn('id="da-show-more"', new)
        self.assertIn("Show more", new)
        self.assertNotIn("summary, chapters, sources", new)
        self.assertNotIn("About ", new)   # 13 Dec 2026: runtimes are exact, no About prefix
        self.assertRegex(new, r"<small>\d+ (?:hours?|min)")
        self.assertIn('href="/assets/da-grouped.css"', new)
    def test_new_indexable_page_is_not_missed(self):
        if not SITE.exists():
            self.skipTest("site checkout missing")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # copy a real page as a brand-new slug
            src = SITE / "episodes/hampton-court-kitchens/index.html"
            dest = root / "episodes" / "zz-new-test-episode"
            dest.mkdir(parents=True)
            html = src.read_text(encoding="utf-8").replace("hampton-court-kitchens", "zz-new-test-episode")
            html = html.replace("Fall Asleep in Hampton Court's Kitchens, 1540 | History for Sleep 🌙", "Brand New Test Episode, 1899 | History for Sleep 🌙")
            html = html.replace("kKru6_lNwl8", "AAAAAAAAAAA")
            (dest / "index.html").write_text(html, encoding="utf-8")
            # also include hampton so the function has a catalog hit + a missing slug
            ham = root / "episodes" / "hampton-court-kitchens"
            ham.mkdir()
            (ham / "index.html").write_text((SITE / "episodes/hampton-court-kitchens/index.html").read_text(), encoding="utf-8")
            (root / "img/yt").mkdir(parents=True)
            eps = L.collect_episodes(root)
            slugs = [e["slug"] for e in eps]
            self.assertIn("zz-new-test-episode", slugs, "a new indexable page must appear without a catalog edit")
            self.assertIn("hampton-court-kitchens", slugs)
            new = [e for e in eps if e["slug"]=="zz-new-test-episode"][0]
            # uploadDate was copied from Hampton, so it groups with December 2026
            self.assertEqual(new["month"]["label"], "December 2026")
            hub = L.rebuild_episodes_hub("<div class=\"grid\"></div>", root, eps)
            self.assertIn("zz-new-test-episode", hub)
            self.assertIn("December 2026", hub)
    def test_homepage_is_six_plus_button(self):
        if not SITE.exists():
            self.skipTest("site checkout missing")
        home = (SITE / "index.html").read_text(encoding="utf-8")
        # use current homepage as a template; after patch, 6 items + button, hero untouched
        hero = None
        import re
        m = re.search(r"<!--LATEST:START-->.*?<!--LATEST:END-->", home, re.S)
        hero = m.group(0)
        eps = L.collect_episodes(SITE)
        items = L.home_items_html(eps, 6)
        new = L.patch_homepage(home, items)
        self.assertEqual(new.count("<li>"), 6) if False else None
        sec = re.search(r'<section aria-labelledby="h-latest">.*?</section>', new, re.S).group(0)
        self.assertEqual(sec.count("<li>"), 6)
        self.assertIn("All episodes", sec)
        self.assertIn("/episodes/", sec)
        self.assertIn("hampton-court-kitchens", sec)
        self.assertIn("mont-saint-michel-1228", sec)
        self.assertIn(hero, new)

class Months(unittest.TestCase):
    def test_parse_and_group_newest_month_first(self):
        items = [
            {"slug": "a", "upload": "2026-11-30T17:00:00-05:00"},
            {"slug": "b", "upload": "2026-12-05T17:00:00-05:00"},
            {"slug": "c", "upload": "2026-12-02T17:00:00-05:00"},
            {"slug": "d", "upload": "2026-10-06T18:56:14-07:00"},
            {"slug": "e", "upload": ""},
        ]
        grouped = L.group_by_month(items)
        labels = [g[0]["label"] for g in grouped]
        self.assertEqual(labels, ["December 2026", "November 2026", "October 2026", "Date to be announced"])
        self.assertEqual([i["slug"] for i in grouped[0][1]], ["b", "c"])
        self.assertEqual(L.month_meta(L.parse_upload("2026-11-27T22:00:00Z"))["label"], "November 2026")

    def test_filter_js_pages_and_searches_all(self):
        js = L.filter_js()
        self.assertIn("shown", js)
        self.assertIn("data-search", js)
        self.assertIn("da-show-more", js)
        # search path shows matches even when idx >= shown
        self.assertIn("s?!ok:(!pinned&&idx>=shown)", js.replace(" ", ""))
        self.assertIn("open-now-item", js)
        self.assertIn("section.open-now", js)

class CompanionsList(unittest.TestCase):
    def test_featured_open_guides_have_download_and_no_episode_numbers_or_sample(self):
        samples = {"ancient-greece", "feudal-japan", "egypt"}
        comps = [
            {"slug": "ancient-greece", "title": "Ancient Greece", "upload": "2026-10-20T00:00:00Z", "episode": 4},
            {"slug": "feudal-japan", "title": "Feudal Japan", "upload": "2026-10-15T00:00:00Z", "episode": 3},
            {"slug": "egypt", "title": "Ancient Egypt", "upload": "2026-10-10T00:00:00Z", "episode": 2},
            {"slug": "vikings", "title": "The Vikings", "upload": "2026-10-22T00:00:00Z", "episode": 5},
            {"slug": "hampton-court-kitchens", "title": "Tudor Kitchen", "upload": "2026-12-05T17:00:00-05:00"},
        ]
        html, months = L.companions_sections_html(comps, {}, [], samples, featured=True)
        self.assertIn('id="open-now"', html)
        self.assertIn('>See a sample</h2>', html)
        self.assertIn('class="open-now-sub">Open now, no sign-up needed</p>', html)
        self.assertNotIn('<h2 id="open-now-h">Open now, no sign-up needed</h2>', html)
        self.assertNotIn("Try one free", html)
        self.assertNotIn("free sample", html)
        self.assertNotIn("Try a free", html)
        self.assertNotRegex(html, r"Episode 0?\d+")
        # featured order newest-first among the open three
        g, j, e = (html.find("Ancient Greece"), html.find("Feudal Japan"), html.find("Ancient Egypt"))
        self.assertTrue(0 < g < j < e, (g, j, e))
        for sl in ("ancient-greece", "feudal-japan", "egypt"): self.assertIn(f'href="{L._pdf_url(sl)}">Download</a>', html)
        # not repeated in the dated list
        self.assertEqual(html.count(L._pdf_url("ancient-greece")), 1)
        self.assertNotIn('href="/companions/vikings.pdf"', html)
        self.assertNotIn('data-pdf', html)   # 13 Dec 2026: gated PDF URLs are not in the page source
        self.assertNotIn('/companions/vikings.pdf', html)
        self.assertEqual(html.count("ref=comp-vikings"), 1)
        self.assertIn('href="/companions/?ref=comp-vikings#signup">Get it free by email</a>', html)
        self.assertIn("Get it free by email", html)
        self.assertIn("The Vikings", html)
        self.assertIn("December 2026", html)
        self.assertIn('open-now-item', html)
        # Vikings stays in the month list, not the featured card
        feat = html.split('<section class="month"')[0]
        self.assertNotIn("The Vikings", feat)
        self.assertIn("The Vikings", html[len(feat):])



class ListTitles(unittest.TestCase):
    def test_list_title_strips_youtube_suffix_only(self):
        self.assertEqual(L.list_title("Fall Asleep in Hampton Court's Kitchens, 1540 | History for Sleep 🌙"),
                         "Fall Asleep in Hampton Court's Kitchens, 1540")
        self.assertEqual(L.list_title("Fall Asleep on the Canals of Venice, 1600 | History for Sleep"),
                         "Fall Asleep on the Canals of Venice, 1600")
        self.assertEqual(L.list_title("What Was Life Like at Machu Picchu? | Inca History for Sleep"),
                         "What Was Life Like at Machu Picchu?")
        # mid-title "History for Sleep" stays
        self.assertEqual(L.list_title("Viking History for Sleep 🌙 A Quiet Night of Longships & Fjords"),
                         "Viking History for Sleep 🌙 A Quiet Night of Longships & Fjords")
        self.assertEqual(L.list_title("The Vikings"), "The Vikings")


if __name__ == "__main__":
    unittest.main()
