#!/usr/bin/env python3
"""Build the 4 era & region hub pages on dreamingages.com (22 Dec 2026, growth plan #6):
  /ancient-history-for-sleep/  /medieval-history-for-sleep/  /victorian-history-for-sleep/  /world-history-for-sleep/
Deterministic: same episodes in -> same bytes out (no clock).
Episodes = the live, indexable /episodes/<slug>/ pages only (build_llms.load -> episode_lists.collect_episodes),
i.e. exactly the public videos the site lists; removed/unlisted videos have no page, and REMOVED_IDS is a second guard.
Era comes from episode_eras.json / the year (episode_lists.era_for); region from llms_catalog.json.
Hub rules live in llms_catalog.json -> "hubs" (era ids / regions per hub, plus per-episode add/remove overrides).
Look & head assets are copied from the live /history-for-sleep/ page so the hubs always match it.
Also keeps the "Browse by era & region" link block (between HUBS markers) on the home page, /episodes/,
/history-for-sleep/ and /bedtime-history-stories/.
Run from anywhere: python3 .github/scripts/build_hubs.py [--check]   (prints CHANGED/UNCHANGED). Standard library only."""
import html, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
import build_llms as B

SITE = B.SITE
REMOVED_IDS = {"aDknujtkpDk", "xsIrmCFqg64", "GVuW1L1JBYw", "kTbvnrO-r1I", "r09bahHYVJw", "SSYKfzUvcLw",
               "XgBRHvoxty0", "jAIuxlQ0pj0", "XAQAb2puQ8Y", "8GVZ6SVsAnE", "R5GMinpeddA"}
TEMPLATE = ROOT / "history-for-sleep" / "index.html"
ENTITY_START, ENTITY_END = "<!--DA-ENTITY:START-->", "<!--DA-ENTITY:END-->"
SUB = "https://www.youtube.com/@DreamingAgesHistory?sub_confirmation=1"
SPOTIFY = B.SPOTIFY
APPLE = B.APPLE
AMAZON = B.AMAZON   # 24 Dec 2026: Amazon Music on the hub "Also on" lines
E = html.escape

def plural(n, word="episode"):
    return f"{n} {word}" + ("" if n == 1 else "s")

def year_text(y):
    if y is None: return ""
    if y < 0: return f"c. {-y:,} BC" if y <= -10000 else f"c. {-y} BC"
    return f"AD {y}" if y < 1000 else str(y)

def cap(s):
    return s[:1].upper() + s[1:] if s else s

def sentences(t, n=2):
    t = re.sub(r"\s+", " ", t).strip()
    parts = re.split(r"(?<=[.!?])\s+", t)
    return " ".join(parts[:n]).strip()

def lead_of(slug):
    h = (ROOT / "episodes" / slug / "index.html").read_text(encoding="utf-8")
    m = re.search(r'<p class="lead">(.*?)</p>', h, re.S)
    if m:
        return html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
    m = re.search(r'<meta name="description" content="([^"]*)"', h)
    return html.unescape(m.group(1)).strip() if m else ""

def dur_words(x):
    return x.get("duration_hub") or B.dur(x.get("seconds"))

def load_eps():
    cat, eras, eps = B.load()
    eps = [x for x in eps if x["vid"] not in REMOVED_IDS]
    for x in eps:
        x["lead"] = lead_of(x["slug"])
        x["era_id"] = x["era"]["id"]
    return cat, eps

def hub_members(hub, eps, cfg):
    out = []
    ov_all = cfg.get("overrides", {})
    for x in eps:
        ov = ov_all.get(x["slug"], {})
        member = x["era_id"] in hub.get("eras", []) or x["region"] in hub.get("regions", [])
        if hub["slug"] in ov.get("add", []): member = True
        if hub["slug"] in ov.get("remove", []): member = False
        if member: out.append(x)
    out.sort(key=lambda x: (x["year"] if x["year"] is not None else 9999, x["slug"]))
    return out

# 1 Jan 2027 (Gemini visibility): every page carries the site-wide Organization + PodcastSeries block
# (<!--DA-ENTITY:START--> ... <!--DA-ENTITY:END-->, just before </head>). Generated pages copy it from the
# /history-for-sleep/ template so a rebuild never drops it.
def entity_block():
    h = TEMPLATE.read_text(encoding="utf-8")
    a, b = h.find(ENTITY_START), h.find(ENTITY_END)
    if a < 0 or b < a:
        sys.exit("entity block missing from /history-for-sleep/; restore it before rebuilding")
    return h[a:b + len(ENTITY_END)] + "\n"

def with_entity(page):
    if ENTITY_START in page:
        return page
    i = page.find("</head>")
    if i < 0:
        sys.exit("generated page has no </head>")
    return page[:i] + entity_block() + page[i:]

def template_parts():
    h = TEMPLATE.read_text(encoding="utf-8")
    a = h.find('<link rel="stylesheet" href="../our-approach/style.css">')
    b = h.find('<script type="application/ld+json">')
    i = h.find("<body>")
    j = h.find('<div class="wrap" id="da-main">')
    k = h.find("<footer>")
    if min(a, b, i, j, k) < 0 or not (a < b < i < j < k):
        sys.exit("template /history-for-sleep/ layout changed; update build_hubs.py")
    head_top = h[:a]
    assets = re.sub(r'<style id="da-hub-css">.*?</style>\n?', "", h[a:b], flags=re.S)
    body_top = h[i:j]
    footer = h[k:]
    return head_top, assets, body_top, footer

def meta_desc(text_tpl, n):
    return text_tpl.replace("{n}", str(n))

def ld(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(", ", ": ")).replace("</", "<\\/")

HUB_CSS = """<style id="da-hub-css">
.hub-crumb{margin:0 0 10px;text-align:center;font-size:.85rem;color:var(--soft)}.hub-crumb a{color:var(--soft)}
.hub-list{list-style:none;padding:0;margin:0;display:grid;gap:14px}
.hub-ep{background:var(--card);border:1px solid rgba(198,203,226,.14);border-radius:16px;padding:14px 16px 12px}
.hub-ep h3{margin:0 0 4px;font-size:1.08rem;line-height:1.35}.hub-ep h3 a{color:var(--ink);text-decoration:none}.hub-ep h3 a:hover,.hub-ep h3 a:focus{text-decoration:underline}
.hub-meta{margin:0 0 6px;font-size:.86rem;color:var(--gold)}
.hub-ep .hub-sum{margin:0 0 8px;color:var(--soft);font-size:.95rem;line-height:1.55}
.hub-links{margin:0;font-size:.92rem}.hub-links a{margin-right:4px}
.hub-cta{margin:22px 0 0;text-align:center}.hub-cta .jump{justify-content:center}
.da-hubs{margin:18px auto 6px;max-width:680px;text-align:center;font-size:.95rem;line-height:1.9}
.da-hubs .lbl{display:block;font-size:.8rem;letter-spacing:.12em;text-transform:uppercase;opacity:.8}
.da-hubs a{margin:0 6px;white-space:nowrap}
/* 25 Dec 2026 (Ian): hub hero = approved Option A single gold pill + quiet text links (same as Illustrated History Articles .art-cta) */
.jump.art-cta{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:11px}
.art-cta-links{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:6px 12px;max-width:100%;white-space:normal;line-height:1.4}
:root:root body .art-cta .art-cta-links a{font-family:Georgia,"Times New Roman",serif;font-size:1rem;font-weight:400;color:#c6cbe2;background:none;border:0;box-shadow:none;padding:6px 0;min-height:0;border-radius:0;text-decoration-line:underline;text-decoration-color:rgba(227,199,125,.6);text-decoration-thickness:1px;text-underline-offset:4px;white-space:nowrap}
:root:root body .art-cta .art-cta-links a:hover,:root:root body .art-cta .art-cta-links a:focus-visible{color:#f0e3b4;text-decoration-color:#e3c77d}
:root:root body .art-cta .art-cta-links .art-cta-sep{color:#e3c77d;font-size:1.25rem;line-height:1;padding:0 1px}
:root:root[data-theme="day"] body .art-cta .art-cta-links a{color:#39426a;text-decoration-color:rgba(122,82,0,.55)}
:root:root[data-theme="day"] body .art-cta .art-cta-links a:hover,:root:root[data-theme="day"] body .art-cta .art-cta-links a:focus-visible{color:#1b2342;text-decoration-color:#7a5200}
:root:root[data-theme="day"] body .art-cta .art-cta-links .art-cta-sep{color:#7a5200}
.hero .jump.art-cta+.also-on{margin-top:12px}
</style>"""

# 24 Dec 2026 (Ian): hub cards link the matching Illustrated History Article. The episode -> article map comes from
# articles_text.ARTICLES (the same list build_articles.py builds from), and a link is only added once the article page exists.
def article_link(slug):
    try:
        from articles_text import ARTICLES as _arts
    except Exception:
        return ""
    for a in _arts:
        if a.get("ep") == slug and (ROOT / "articles" / a["slug"] / "index.html").is_file():
            return f' · <a href="/articles/{a["slug"]}/">Illustrated article</a>'
    return ""

def card(x):
    setting = " · ".join(b for b in (cap(x["place"]), year_text(x["year"]), dur_words(x)) if b)
    summ = sentences(x["lead"], 2)
    return (f'<li class="hub-ep"><h3><a href="/episodes/{x["slug"]}/">{E(x["title"])}</a></h3>'
            f'<p class="hub-meta">{E(setting)}</p>'
            + (f'<p class="hub-sum">{E(summ)}</p>' if summ else "")
            + f'<p class="hub-links"><a href="/episodes/{x["slug"]}/">Episode page</a> · '
              f'<a href="https://www.youtube.com/watch?v={x["vid"]}" target="_blank" rel="noopener">Watch on YouTube</a>'
            + (f' · <a href="{x["reading"].replace(SITE, "")}">Reading list</a>' if x["reading"] else "")
            + article_link(x["slug"])
            + "</p></li>")

def cross_links(hub, hubs):
    others = [(h["slug"], h["nav"]) for h in hubs if h["slug"] != hub["slug"]]
    links = others + [("episodes", "All episodes"), ("history-for-sleep", "History for sleep"),
                      ("bedtime-history-stories", "Bedtime history stories"), ("our-approach", "Our approach")]
    return " · ".join(f'<a href="/{s}/">{E(n)}</a>' for s, n in links)

def build_page(hub, members, hubs, tpl, total):
    head_top, assets, body_top, footer = tpl
    slug, url = hub["slug"], f"{SITE}/{hub['slug']}/"
    n = len(members)
    title = hub["title"]
    desc = meta_desc(hub["description"], n)
    faqs = [(q.replace("{n}", str(n)), a.replace("{n}", str(n))) for q, a in hub["faq"]]
    graph = [
        {"@type": "CollectionPage", "@id": url + "#collection", "url": url, "name": hub["h1"], "description": desc,
         "inLanguage": "en", "isPartOf": {"@type": "WebSite", "@id": SITE + "/#website", "name": "Dreaming Ages", "url": SITE + "/"},
         "publisher": {"@id": SITE + "/#org"},
         "breadcrumb": {"@id": url + "#breadcrumb"},
         "mainEntity": {"@type": "ItemList", "name": hub["list_name"], "numberOfItems": n,
                        "itemListOrder": "https://schema.org/ItemListOrderAscending",
                        "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": x["title"], "url": x["url"]}
                                            for i, x in enumerate(members)]}},
        {"@type": "BreadcrumbList", "@id": url + "#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Episodes", "item": SITE + "/episodes/"},
            {"@type": "ListItem", "position": 3, "name": hub["nav"], "item": url}]},
        {"@type": "FAQPage", "@id": url + "#faq", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]},
    ]
    # head: reuse the template's icon/GA4/theme lines, with this page's own title/meta
    top = head_top
    top = re.sub(r"<title>.*?</title>", f"<title>{E(title)}</title>", top, count=1, flags=re.S)
    top = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{E(desc)}">', top, count=1)
    top = re.sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">', top, count=1)
    top = re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{E(hub["og_title"])}">', top, count=1)
    top = re.sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{E(desc)}">', top, count=1)
    top = re.sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">', top, count=1)
    if 'twitter:title' not in top:
        top = top.replace('<meta name="twitter:card"', f'<meta name="twitter:title" content="{E(hub["og_title"])}"><meta name="twitter:description" content="{E(desc)}"><meta name="twitter:card"', 1)
    head = top + assets + HUB_CSS + "\n" + '<script type="application/ld+json">' + ld({"@context": "https://schema.org", "@graph": graph}) + "</script>\n</head>\n"
    head = with_entity(head)

    lens = [x["seconds"] for x in members if x.get("seconds")]
    body = [body_top + '<div class="wrap" id="da-main">',
            '<header class="hero">',
            '<div class="moon" aria-hidden="true"></div>',
            '<div class="brand">Dreaming Ages History</div>',
            f'<p class="hub-crumb"><a href="/">Home</a> › <a href="/episodes/">Episodes</a> › {E(hub["nav"])}</p>',
            f'<h1>{E(hub["h1"])}</h1>',
            f'<p>{E(hub["tagline"].replace("{n}", str(n)))}</p>',
            '<div class="jump art-cta">',
            f'<a class="btn" href="{SUB}" target="_blank" rel="noopener">Subscribe on YouTube</a>',
            '<div class="art-cta-links"><a href="#episodes-h">Browse this collection</a><span class="art-cta-sep" aria-hidden="true">&middot;</span><a href="/episodes/">All episodes</a></div>',
            '</div>',
            '<p class="also-on">Also on <a href="' + SPOTIFY + '" target="_blank" rel="noopener noreferrer">Spotify</a> · <a href="' + APPLE + '" target="_blank" rel="noopener noreferrer">Apple Podcasts</a> · <a href="' + AMAZON + '" target="_blank" rel="noopener noreferrer">Amazon Music</a></p>',
            '</header>', '',
            '<section aria-labelledby="about-h">',
            f'<div class="sec-title"><h2 id="about-h">{E(hub["about_h"])}</h2></div>',
            '<div class="prose">' + "".join(f"<p>{p.replace('{n}', str(n))}</p>" for p in hub["intro"]) + '</div>',
            '</section>', '',
            '<section aria-labelledby="episodes-h">',
            f'<div class="sec-title"><h2 id="episodes-h">{E(hub["list_h"])}</h2><p>{E(hub["list_sub"].replace("{n}", str(n)))}</p></div>',
            '<ol class="hub-list">' + "\n".join(card(x) for x in members) + '</ol>',
            f'<div class="note">{plural(n)} in this collection, listed oldest first. <a href="/episodes/">See all {total} live episodes</a> or <a href="/sleep/">download the free printable Companion Guides</a>.</div>',
            '<div class="hub-cta"><div class="jump">',
            f'<a class="btn" href="{SUB}" target="_blank" rel="noopener">Subscribe on YouTube</a>',
            '<a class="btn ghost" href="/sleep/">Free Companion Guides</a>',
            '</div>',
            '<p class="also-on">Also on <a href="' + SPOTIFY + '" target="_blank" rel="noopener noreferrer">Spotify</a> · <a href="' + APPLE + '" target="_blank" rel="noopener noreferrer">Apple Podcasts</a> · <a href="' + AMAZON + '" target="_blank" rel="noopener noreferrer">Amazon Music</a></p></div>',
            '</section>', '',
            '<section aria-labelledby="faq-h">',
            f'<div class="sec-title"><h2 id="faq-h">{E(hub["faq_h"])}</h2></div>',
            '<div class="help-grid">' + "".join(f'<div class="hcard"><h3>{E(q)}</h3><p>{E(a)}</p></div>' for q, a in faqs) + '</div>',
            '</section>', '',
            '<section aria-labelledby="more-h">',
            '<div class="sec-title"><h2 id="more-h">Browse by era &amp; region</h2></div>',
            f'<div class="note">{cross_links(hub, hubs)}</div>',
            '</section>', '']
    foot = footer.replace('<a href="/bedtime-history-stories/">Bedtime history stories for adults</a>',
                          '<a href="/bedtime-history-stories/">Bedtime history stories for adults</a>')
    return head + "\n".join(body) + "\n" + foot

# ---------- "Browse by era & region" blocks on existing pages ----------
THEMES_RX = re.compile(r"[ \t]*<!--THEMES:START-->.*?<!--THEMES:END-->\n?", re.S)
MARK_RX = re.compile(r"[ \t]*<!--HUBS:START-->.*?<!--HUBS:END-->\n?", re.S)
# landing pages wrap the marked nav in its own section; remove the whole wrapper so re-runs stay identical
WRAP_RX = re.compile(r'<section aria-labelledby="eras-h">\s*<div class="sec-title"><h2 id="eras-h">[^<]*</h2></div>\s*'
                     r'(?:<!--HUBS:START-->.*?<!--HUBS:END-->\s*)?</section>\n*', re.S)

def hubs_nav(hubs, counts, label=True):
    links = " · ".join(f'<a href="/{h["slug"]}/">{E(h["nav"])}</a>' for h in hubs)
    return ('<!--HUBS:START-->\n<nav class="da-hubs" aria-label="Browse by era and region">'
            + ('<span class="lbl">Browse by era &amp; region</span>' if label else "") + links + '</nav>\n<!--HUBS:END-->\n')

# 24 Dec 2026 (Ian): /episodes/ cards are single links (image + title), so the "Illustrated article" link goes right after
# each such card, wrapped with it in <div class="ep-with-art"> that carries the card's data-search, so the search and
# "Show more" script on /episodes/ still hides and shows the whole card. Rebuilt from articles_text on every run, never duplicated.
EP_CARD_RX = re.compile(
    r'<div class="ep-with-art" data-search="([^"]*)">(<a class="ep era-item" href="/episodes/([^/"]+)/")(.*?</a>)'
    r'(?:<a class="ep-art" href="/articles/[^"]+/">Illustrated article</a>)?</div>'
    r'|<a class="ep era-item" href="/episodes/([^/"]+)/" data-search="([^"]*)">(.*?)</a>', re.S)
EP_ART_CSS = ('<style id="da-ep-art-css">.ep-with-art{display:flex;flex-direction:column}'
              '.ep-with-art .ep{flex:1 1 auto}'
              '.ep-art{display:block;margin:6px 2px 0;font-size:.86rem;color:var(--gold,#E3C77A)}</style>')

def episodes_index_article_links(text):
    def sub(m):
        if m.group(2):
            search, ep, inner = m.group(1), m.group(3), m.group(2) + f' data-search="{m.group(1)}"' + m.group(4)
        else:
            ep, search, inner = m.group(5), m.group(6), m.group(0)
        link = article_link(ep)
        if not link:
            return inner
        a = link.split(' · ', 1)[1].replace('<a ', '<a class="ep-art" ', 1)
        card = inner.replace(f' data-search="{search}"', "", 1)
        return f'<div class="ep-with-art" data-search="{search}">{card}{a}</div>'
    new = EP_CARD_RX.sub(sub, text)
    if 'class="ep-with-art"' in new and 'id="da-ep-art-css"' not in new:
        new = new.replace("</head>", EP_ART_CSS + chr(10) + "</head>", 1)
    if 'class="ep-with-art"' not in new:
        new = new.replace(EP_ART_CSS + chr(10), "", 1)
    return new

def place_block(page, text, block):
    """Insert/replace the block at a page-specific anchor. Returns new text."""
    # 24 Dec 2026: drop the "Browse by mood & format" block (THEMES, build_intent_hubs.py, which runs right after this
    # script and puts it back after HUBS:END) so it never splits the wrapper/anchor this script looks for
    text = THEMES_RX.sub("", text)
    text = WRAP_RX.sub("", text)
    text = MARK_RX.sub("", text)
    if page == "index.html":
        anchor = '<p class="all-eps"><a class="btn ghost" href="/episodes/">All episodes</a></p>\n'
        if anchor not in text: raise ValueError("home anchor not found")
        return text.replace(anchor, anchor + block, 1)
    if page == "episodes/index.html":
        anchor = '<div class="da-catalog">'
        if anchor not in text: raise ValueError("episodes anchor not found")
        return text.replace(anchor, block + anchor, 1)
    # landing pages: just before the closing "Listen wherever you wind down" section
    anchor = '<section aria-labelledby="listen-h">'
    if anchor not in text: raise ValueError(f"{page} anchor not found")
    sec = ('<section aria-labelledby="eras-h">\n<div class="sec-title"><h2 id="eras-h">Browse by era &amp; region</h2></div>\n'
           + block + '</section>\n\n')
    return text.replace(anchor, sec + anchor, 1)

LINK_PAGES = ["index.html", "episodes/index.html", "history-for-sleep/index.html", "bedtime-history-stories/index.html"]

def ensure_css_link(text):
    if 'id="da-hub-css"' in text: return text
    return text.replace("</head>", HUB_CSS + "\n</head>", 1)

def main():
    check = "--check" in sys.argv
    cat, eps = load_eps()
    cfg = cat.get("hubs")
    if not cfg: sys.exit("llms_catalog.json has no 'hubs' config")
    hubs = cfg["pages"]
    tpl = template_parts()
    writes = {}
    counts = {}
    known = {x["slug"] for x in eps}
    for s in cfg.get("overrides", {}):
        if s not in known: print(f"note: hub override for {s} ignored (no live episode page)", file=sys.stderr)
    covered = set()
    for hub in hubs:
        members = hub_members(hub, eps, cfg)
        if not members: sys.exit(f"{hub['slug']}: no live episodes; refusing to write an empty hub")
        counts[hub["slug"]] = len(members)
        if hub.get("eras"): covered |= {x["slug"] for x in members}
        writes[f"{hub['slug']}/index.html"] = build_page(hub, members, hubs, tpl, len(eps))
        print(f"{hub['slug']}: {len(members)} episodes: " + ", ".join(x["slug"] for x in members))
    missing = sorted(known - covered)
    if missing: print("WARNING: live episodes on no era hub: " + ", ".join(missing), file=sys.stderr)
    unknown = sorted(x["slug"] for x in eps if x["era_id"] not in {e for h in hubs for e in h.get("eras", [])})
    if unknown: print("WARNING: episodes with unmapped era: " + ", ".join(unknown), file=sys.stderr)
    for page in LINK_PAGES:
        t = (ROOT / page).read_text(encoding="utf-8")
        writes[page] = ensure_css_link(place_block(page, t, hubs_nav(hubs, counts, label=page in ("index.html", "episodes/index.html"))))
        if page == "episodes/index.html":
            writes[page] = episodes_index_article_links(writes[page])
    from build_nav import apply as apply_site_nav
    writes = {rel: apply_site_nav(rel, text) for rel, text in writes.items()}
    changed = []
    for rel, text in writes.items():
        p = ROOT / rel
        old = p.read_text(encoding="utf-8") if p.is_file() else None
        if old != text:
            changed.append(rel)
            if not check:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text, encoding="utf-8")
    print(("would change: " if check else "") + (", ".join(changed) if changed else "nothing"))
    print("CHANGED" if changed else "UNCHANGED")

if __name__ == "__main__":
    main()
