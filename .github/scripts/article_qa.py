#!/usr/bin/env python3
"""Article QA gate for dreamingages.com (28 Dec 2026, after Ian's review of the Russian Village 1880 article:
"rewrite and fix, addressing all the issues you found. Make it the standard").

Checks every built /articles/<slug>/ page, plus the site-wide footer typo on every HTML page.
Articles marked "standard": True in their source data (currently russian-village-1880) must also meet the full
Illustrated History Article standard: hero caption, Sources & further reading with the reading-list books,
few parentheticals and em dashes, and no severely underexposed images. Older articles are not rewritten yet, so for
them those content checks are reported as warnings only.

Usage: python3 .github/scripts/article_qa.py [SITE_ROOT]
Exit code 0 = no errors, 1 = at least one error. build_articles.py runs this after every build.
"""
import html
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else HERE.parent.parent
sys.path.insert(0, str(HERE))

# Strict thresholds for standard articles (body text: lead + sections, tags stripped).
MAX_PARENTHESES = 2      # "(" characters; glossary-style parenthetical terms are not allowed
MAX_EM_DASHES = 3        # "—" characters
MAX_MORE_LINKS = 10      # links inside "More to explore"
MIN_MEAN_LUMA = 48.0     # 0-255 mean luminance; below this an image is severely underexposed
MIN_SOURCE_BOOKS = 3     # book entries expected in Sources & further reading

errors, warnings = [], []


def err(page, msg):
    errors.append(f"{page}: {msg}")


def warn(page, msg):
    warnings.append(f"{page}: {msg}")


def visible_text(fragment):
    return html.unescape(re.sub(r"<[^>]+>", " ", fragment))


def section_between(page, start_marker, end_marker):
    i = page.find(start_marker)
    if i < 0:
        return None
    j = page.find(end_marker, i)
    return page[i:j if j >= 0 else len(page)]


def mean_luma(path):
    from PIL import Image, ImageStat
    with Image.open(path) as im:
        return ImageStat.Stat(im.convert("L")).mean[0]


def check_footer_typo():
    pat = re.compile(r"\bour\s+our\b", re.I)
    for p in sorted(ROOT.rglob("*.html")):
        if ".git" in p.parts:
            continue
        text = re.sub(r"\s+", " ", visible_text(p.read_text(encoding="utf-8", errors="ignore")))
        if pat.search(text):
            err(str(p.relative_to(ROOT)), 'footer typo "our Our" (e.g. "on our Our approach page")')


def standard_slugs():
    try:
        from articles_text import ARTICLES
    except Exception as e:  # pragma: no cover
        warn("article_qa", f"could not import articles_text ({e}); treating no article as standard")
        return set(), {}
    return {a["slug"] for a in ARTICLES if a.get("standard")}, {a["slug"]: a for a in ARTICLES}


def check_article(slug, page_path, standard, data):
    page = page_path.read_text(encoding="utf-8")
    rel = str(page_path.relative_to(ROOT))
    content_issue = err if standard else warn

    # Visible publish date near the top (inside the header, before the hero image).
    head_part = page.split('<figure class="art-hero"', 1)[0]
    if not re.search(r'<p class="art-date"><time datetime="\d{4}-\d{2}-\d{2}">Published \d{1,2} [A-Z][a-z]+ \d{4}</time>', head_part):
        err(rel, "visible publish date missing near the top of the article")

    # Hero caption directly under the hero image.
    hero = section_between(page, '<figure class="art-hero"', "</figure>")
    if hero is None or not re.search(r"<figcaption>\s*\S.*?</figcaption>", hero, re.S):
        content_issue(rel, "hero image caption missing")

    # Sources & further reading with books.
    src = section_between(page, '<section class="art-sources"', "</section>")
    if src is None or "Sources &amp; further reading" not in src:
        content_issue(rel, "Sources & further reading section missing")
    else:
        items = re.findall(r"<li>(.*?)</li>", src, re.S)
        if len(items) < MIN_SOURCE_BOOKS:
            content_issue(rel, f"Sources & further reading lists only {len(items)} item(s); expected the reading-list books")

    # More to explore: compact, no 40-link wall.
    more = section_between(page, '<section aria-labelledby="more-h">', "</section>")
    if more is None:
        err(rel, '"More to explore" section missing')
    else:
        n = len(re.findall(r"<a\s", more))
        if n > MAX_MORE_LINKS:
            err(rel, f'"More to explore" has {n} links (max {MAX_MORE_LINKS})')
        if n < 3:
            warn(rel, f'"More to explore" has only {n} links')

    # Thumbnails.
    if "mqdefault.jpg" in page:
        err(rel, "uses low-resolution mqdefault.jpg thumbnails")

    # Body prose: parentheticals and em dashes.
    if data:
        body = data.get("lead", "") + " " + " ".join(p for _, ps in data.get("sections", []) for p in ps)
        body = visible_text(body)
        npar, nem = body.count("("), body.count("—")
        if npar > MAX_PARENTHESES:
            content_issue(rel, f"{npar} parenthetical '(' in the body (max {MAX_PARENTHESES})")
        if nem > MAX_EM_DASHES:
            content_issue(rel, f"{nem} em dashes in the body (max {MAX_EM_DASHES})")

    # Local images referenced by the page exist and are not severely underexposed.
    refs = set(re.findall(r'(?:src|href|content)="(?:https://dreamingages\.com)?(/[^"#?]+\.(?:jpg|jpeg|png|webp))"', page))
    for ref in sorted(refs):
        f = ROOT / ref.lstrip("/")
        if not f.is_file():
            err(rel, f"referenced local image missing: {ref}")
            continue
        if ref.startswith(f"/articles/{slug}/"):
            try:
                m = mean_luma(f)
            except ImportError:
                warn(rel, "Pillow not installed; image exposure not checked")
                break
            except Exception as e:
                err(rel, f"could not read image {ref}: {e}")
                continue
            if m < MIN_MEAN_LUMA:
                content_issue(rel, f"image severely underexposed (mean luminance {m:.1f} < {MIN_MEAN_LUMA}): {ref}")


def main():
    check_footer_typo()
    std, by_slug = standard_slugs()
    pages = sorted(p for p in (ROOT / "articles").glob("*/index.html"))
    for p in pages:
        slug = p.parent.name
        check_article(slug, p, slug in std, by_slug.get(slug))
    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    print(f"article_qa: {len(pages)} article pages checked, {len(std)} under the full standard ({', '.join(sorted(std)) or 'none'}); "
          f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
