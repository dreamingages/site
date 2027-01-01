#!/usr/bin/env python3
"""Build the /articles/ hub and the illustrated history articles on dreamingages.com (24 Dec 2026, Google organic SEO, phase 3).
Deterministic and idempotent: same inputs -> same bytes.
28 Dec 2026 (Ian, after the Russian Village article review: "Make it the standard"): every article shows its publish date under the
title; "More to explore" is a curated list of up to 7 related articles plus one "Browse all articles" link (no 40-link wall);
related-story thumbnails use hqdefault.jpg (480x360) instead of the 320px mqdefault.jpg; optional "hero_caption" and "sources"
(Sources & further reading) are rendered when an article supplies them. After writing, article_qa.py checks the article pages and
the build fails if a standard is broken (--no-qa skips that check). Look, head assets, top nav and footer are copied from the live
/history-for-sleep/ page through build_hubs.template_parts(), so the articles always match the rest of the site.
/guides/ (the redirect to /sleep/) is never touched.
Run from the site root: python3 .github/scripts/build_articles.py"""
import html, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
import build_hubs as H
from articles_text import ARTICLES

SITE = "https://dreamingages.com"
E = html.escape
PUBLISHED = "2026-12-24"

SUPPORT = """<aside class="da-support compact" aria-labelledby="h-support">
<h2 id="h-support">Keep the lamp lit</h2>
<p>Every episode and printable companion guide is free to listen to and download. If these quiet nights have helped you rest, you're welcome to offer a little support toward the next story — never expected, always appreciated.</p>
<p class="da-support-cta"><a class="da-support-btn" href="https://buymeacoffee.com/dreamingages" target="_blank" rel="noopener">Support on Buy Me a Coffee →</a></p>
</aside>"""

CSS = """<style id="da-articles-css">
.art-hero{margin:18px 0 22px;border-radius:16px;overflow:hidden;line-height:0;border:1px solid rgba(198,203,226,.14)}
.art-hero img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;background:#0b1022}
.art-hero figcaption{line-height:1.55;padding:10px 14px 12px;font-size:.92rem;color:var(--soft);background:var(--card)}
:root:root[data-theme="day"] body .art-hero figcaption{color:#39426a;background:rgba(235,222,190,.52)}
.art-date{margin:10px 0 0;text-align:center;font-size:.88rem;color:var(--soft)}
.art-sources{margin:18px 0 4px}.art-sources ul{padding-left:1.2em}.art-sources li{margin:6px 0;line-height:1.6}
.art-more{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 18px}
.art-more li{background:var(--card);border:1px solid rgba(198,203,226,.14);border-radius:10px;padding:9px 13px;line-height:1.45}
.art-more li a{text-decoration:none}.art-more li a:hover,.art-more li a:focus{text-decoration:underline}
.art-more-all{margin:14px 0 0;text-align:center}
@media (max-width:640px){.art-more{grid-template-columns:1fr}}
.art-kicker{margin:0 0 6px;text-align:center;font-size:.8rem;letter-spacing:.12em;text-transform:uppercase;color:var(--gold)}
.art-lead{font-size:1.12rem;line-height:1.7}
.art-body h2{margin-top:1.4em}
.art-body p{line-height:1.75}
.art-toc{margin:14px 0 6px;padding:12px 16px;border-radius:12px;background:var(--card);border:1px solid rgba(198,203,226,.14);font-size:.95rem}
.art-toc ol{margin:6px 0 0;padding-left:1.3em}.art-toc li{margin:2px 0}
.art-listen{margin:18px 0}
.art-list{list-style:none;padding:0;margin:0;display:grid;gap:16px}
.art-card{display:grid;grid-template-columns:240px 1fr;gap:18px;align-items:start;background:var(--card);border:1px solid rgba(198,203,226,.14);border-radius:16px;padding:14px 16px}
.art-card img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;border-radius:10px;background:#0b1022}
.art-card h3{margin:0 0 6px;font-size:1.12rem;line-height:1.35}.art-card h3 a{color:var(--ink);text-decoration:none}
.art-card p{margin:0 0 8px;color:var(--soft);font-size:.95rem;line-height:1.55}
.art-rel{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.art-rel li{background:var(--card);border:1px solid rgba(198,203,226,.14);border-radius:12px;overflow:hidden}
.art-rel img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover}
.art-rel a.t{display:block;padding:8px 10px 10px;font-size:.92rem;line-height:1.4}
.art-fig{margin:24px 0 10px;border-radius:14px;overflow:hidden;border:1px solid rgba(198,203,226,.14);background:var(--card);line-height:0}
.art-fig img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;background:#0b1022}
.art-fig figcaption{line-height:1.55;padding:10px 14px 12px;font-size:.92rem;color:var(--soft)}
:root:root[data-theme="day"] body .art-fig{background:rgba(235,222,190,.52);border-color:rgba(122,82,0,.26)}
:root:root[data-theme="day"] body .art-fig figcaption{color:#39426a}
.art-cta{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:11px}
.art-cta-links{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:6px 12px;max-width:100%;white-space:normal;line-height:1.4}
:root:root body .art-cta .art-cta-links a{font-family:Georgia,"Times New Roman",serif;font-size:1rem;font-weight:400;color:#c6cbe2;background:none;border:0;box-shadow:none;padding:6px 0;min-height:0;border-radius:0;text-decoration-line:underline;text-decoration-color:rgba(227,199,125,.6);text-decoration-thickness:1px;text-underline-offset:4px;white-space:nowrap}
:root:root body .art-cta .art-cta-links a:hover,:root:root body .art-cta .art-cta-links a:focus-visible{color:#f0e3b4;text-decoration-color:#e3c77d}
:root:root body .art-cta .art-cta-links .art-cta-sep{color:#e3c77d;font-size:1.25rem;line-height:1;padding:0 1px}
:root:root[data-theme="day"] body .art-cta .art-cta-links a{color:#39426a;text-decoration-color:rgba(122,82,0,.55)}
:root:root[data-theme="day"] body .art-cta .art-cta-links a:hover,:root:root[data-theme="day"] body .art-cta .art-cta-links a:focus-visible{color:#1b2342;text-decoration-color:#7a5200}
:root:root[data-theme="day"] body .art-cta .art-cta-links .art-cta-sep{color:#7a5200}
@media (max-width:640px){.art-card{grid-template-columns:1fr}.art-rel{grid-template-columns:1fr}}

/* 25 Dec 2026 (Ian): above-the-fold on 14" laptops (1366x768 / 1280x720).
   Article pages: the desktop title steps down from 3.1rem (55.8px) to about 2.35-2.55rem and the title column
   widens from 720px to up to 1060px, so long titles sit on 2-3 lines instead of 4-6; hero top padding 64px -> 30px
   and bottom padding 24px -> 10px, so the hero photograph is clearly visible without scrolling. Mobile unchanged. */
@media (min-width: 900px) {
  .wrap:has(> figure.art-hero) > header.hero { padding-top: 30px; padding-bottom: 10px; }
  .wrap:has(> figure.art-hero) > header.hero h1 {
    font-size: clamp(2.2rem, 3.1vw, 2.55rem);
    width: min(1060px, calc(100vw - 64px));
    max-width: none;
    margin-left: 50%;
    transform: translateX(-50%);
    text-wrap: balance;
  }
  .wrap:has(> figure.art-hero) > figure.art-hero { margin-top: 10px; }
  /* Hub pages (/articles/ index and the topic hubs): same hero padding trim and a slightly smaller desktop title,
     so the first section below the hero starts above the fold on a 1280x720 laptop. */
  .wrap > header.hero:has(> .hub-crumb):not(:has(+ figure.art-hero)) { padding-top: 34px; padding-bottom: 14px; }
  .wrap > header.hero:has(> .hub-crumb):not(:has(+ figure.art-hero)) h1 { font-size: clamp(2.2rem, 3.4vw, 2.7rem); text-wrap: balance; }
}

/* 25 Dec 2026 (Ian): desktop article body. The article column (prose, "In this article" TOC box, headings and
   in-body figures) widens from 31em (558px) to 720px so it lines up with the 720px hero photograph; the prose
   reads at about 75-80 characters per line and the TOC entries sit on single lines. Mobile unchanged. */
@media (min-width: 900px) {
  :root:root body article.art-body { max-width: 720px; }
}
</style>"""

def ld(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(", ", ": ")).replace("</", "<\\/")

def vid_of(slug):
    h = (ROOT / "episodes" / slug / "index.html").read_text(encoding="utf-8")
    return re.search(r'og:image" content="https://i\.ytimg\.com/vi/([^/"]+)/', h).group(1)

def h1_of(slug):
    h = (ROOT / "episodes" / slug / "index.html").read_text(encoding="utf-8")
    return html.unescape(re.sub("<[^>]+>", "", re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S).group(1))).replace(" 🌙", "").strip()

def head(title, desc, url, image, ogtype, graph):
    hp, assets, bt, ft = H.template_parts()
    assets = assets.replace('href="../our-approach/style.css"', 'href="/our-approach/style.css"')
    if "/assets/da-readable.css" not in assets:
        assets = assets.replace('<link rel="stylesheet" href="/our-approach/style.css">', '<link rel="stylesheet" href="/our-approach/style.css"><link rel="stylesheet" href="/assets/da-readable.css">', 1)
    hub_css = re.search(r'<style id="da-hub-css">.*?</style>', (ROOT / "cozy-winter-history-stories" / "index.html").read_text(encoding="utf-8"), re.S).group(0)
    metas = "\n".join([
        f"<title>{E(title)}</title>",
        f'<meta name="description" content="{E(desc)}">',
        f'<link rel="canonical" href="{url}">',
        f'<meta property="og:title" content="{E(title)}">',
        f'<meta property="og:description" content="{E(desc)}">',
        f'<meta property="og:type" content="{ogtype}">',
        f'<meta property="og:url" content="{url}">',
        '<meta property="og:site_name" content="Dreaming Ages">',
        f'<meta property="og:image" content="{image}"><meta property="og:image:width" content="1280"><meta property="og:image:height" content="720">',
        f'<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{image}">',
    ])
    return "\n".join(['<!doctype html>', '<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="/favicon.ico" sizes="any"><link rel="icon" type="image/png" sizes="32x32" href="/img/icon_dusk_32.png"><link rel="apple-touch-icon" href="/apple-touch-icon.png">',
        metas, "", assets.rstrip("\n"), hub_css, CSS, f'<script type="application/ld+json">{ld({"@context": "https://schema.org", "@graph": graph})}</script>', H.entity_block().rstrip("\n"), "</head>", bt.rstrip("\n")])

def foot():
    return H.template_parts()[3]

def crumb_ld(items):
    return {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)]}

def anchor(i): return f"s{i+1}"

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

def nice_date(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    return f"{d} {MONTHS[m-1]} {y}"

def curated_more(a, n=7):
    """Up to n related articles for "More to explore": the article's own "more" list when given, otherwise articles that share
    its topic hubs first, then the rest in hub order. Never the article itself."""
    by_slug = {x["slug"]: x for x in ARTICLES}
    if a.get("more"):
        return [by_slug[s] for s in a["more"] if s in by_slug and s != a["slug"]][:n]
    hubs = {u for u, _ in a.get("hubs", [])}
    others = [x for x in ARTICLES if x["slug"] != a["slug"]]
    shared = [x for x in others if hubs & {u for u, _ in x.get("hubs", [])}]
    rest = [x for x in others if x not in shared]
    return (shared + rest)[:n]

def more_links(a, n=7):
    """Support optional episode slugs in "More to explore" without changing existing articles."""
    if not a.get("more_episodes"):
        return [f'<li><a href="/articles/{x["slug"]}/">{E(x["h1"])}</a></li>' for x in curated_more(a, n)]
    by_slug = {x["slug"]: x for x in ARTICLES}
    links = [f'<li><a href="/articles/{x}/">{E(by_slug[x]["h1"])}</a></li>'
             for x in a.get("more", []) if x in by_slug and x != a["slug"]]
    for x in a["more_episodes"]:
        if (ROOT / "episodes" / x / "index.html").is_file():
            title = h1_of(x).removesuffix(" | History for Sleep")
            links.append(f'<li><a href="/episodes/{x}/">{E(title)}</a></li>')
    return links[:n]

def article_page(a):
    url = f"{SITE}/articles/{a['slug']}/"
    # Hero: clean text-free 1600x900 episode still when set (a["hero"]); otherwise the YouTube thumbnail.
    hero = a.get("hero")
    img = SITE + hero if hero else f"https://i.ytimg.com/vi/{a['vid']}/maxresdefault.jpg"
    hero_alt = a.get("hero_alt", a["img_alt"])
    ep_url = f"{SITE}/episodes/{a['ep']}/"
    graph = [
        {"@type": "Article", "@id": url + "#article", "headline": a["h1"], "description": a["desc"], "image": [img] + [SITE + fg["src"] for fg in a.get("figures", [])] if a.get("figures") else img,
         "datePublished": a.get("published", PUBLISHED), "dateModified": a.get("modified", a.get("published", PUBLISHED)), "inLanguage": "en",
         "author": {"@id": SITE + "/#org"},
         "publisher": {"@id": SITE + "/#org"},
         "mainEntityOfPage": {"@type": "WebPage", "@id": url}, "about": a["ep_name"]},
        {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": ans}} for q, ans in a["faq"]]},
        crumb_ld([("Home", SITE + "/"), ("Articles", SITE + "/articles/"), (a["crumb"], url)]),
    ]
    out = [head(a["title"], a["desc"], url, img, "article", graph)]
    if a.get("uncropped_images"):
        out.append('<style id="da-article-full-images">.art-hero img,.art-fig img{display:block;width:auto;max-width:100%;height:auto;max-height:70vh;aspect-ratio:auto;object-fit:contain;margin:0 auto;background:var(--card)}@media(max-width:640px){.art-hero img,.art-fig img{max-height:min(45vh,340px)}}.art-fold{margin:1.4em 0}.art-fold>summary{cursor:pointer;list-style-position:inside;padding:12px 14px;border:1px solid rgba(198,203,226,.22);border-radius:10px;background:var(--card)}.art-fold>summary h2{display:inline;margin:0}.art-fold[open]>summary{margin-bottom:20px}.art-fold-panel>summary{cursor:pointer;color:var(--gold);padding:10px 0}@media(max-width:640px){.art-timeline table,.art-timeline tbody,.art-timeline tr,.art-timeline td{display:block;width:100%!important;box-sizing:border-box}.art-timeline thead{display:none}.art-timeline tr{padding:10px 0;border-bottom:1px solid rgba(128,128,128,.4)}.art-timeline td{padding:2px 0!important;border:0!important}.art-timeline td:first-child{font-weight:700;color:var(--gold)}}</style>')
    b = ['<div class="wrap" id="da-main">', '<header class="hero">', '<div class="moon" aria-hidden="true"></div>',
         '<div class="brand">Dreaming Ages History</div>',
         f'<p class="hub-crumb"><a href="/">Home</a> › <a href="/articles/">Articles</a> › {E(a["crumb"])}</p>',
         f'<p class="art-kicker">{E(a["kicker"])}</p>', f'<h1>{E(a["h1"])}</h1>',
         f'<p class="art-date"><time datetime="{a.get("published", PUBLISHED)}">Published {nice_date(a.get("published", PUBLISHED))}</time>' +
         (f' · Updated <time datetime="{a["modified"]}">{nice_date(a["modified"])}</time>' if a.get("modified") and a["modified"] != a.get("published", PUBLISHED) else "") + '</p>',
         '<div class="jump art-cta">', f'<a class="btn" href="/episodes/{a["ep"]}/">{E(a.get("listen_label", "Listen to the episode"))}</a>',
         '<div class="art-cta-links">' + f'<a href="https://www.youtube.com/watch?v={a["vid"]}" target="_blank" rel="noopener">Watch on YouTube</a>'
         + '<span class="art-cta-sep" aria-hidden="true">&middot;</span>'
         + f'<a href="/sleep/?ref={a["ref"]}#signup">Free Companion Guide</a>' + '</div>', '</div>', '</header>', '',
         f'<figure class="art-hero"><a href="/episodes/{a["ep"]}/"><img src="{hero or img}" alt="{E(hero_alt)}" width="{1600 if hero else 1280}" height="{900 if hero else 720}"></a>'
         + (f'<figcaption>{E(a["hero_caption"])}</figcaption>' if a.get("hero_caption") else "") + '</figure>', '',
         '<article class="prose art-body">', f'<p class="art-lead">{a["lead"]}</p>' + "".join(f'<p class="art-lead">{p}</p>' for p in a.get("lead_more", [])),
         '<nav class="art-toc" aria-label="In this article"><strong>In this article</strong><ol>' + "".join(f'<li><a href="#{anchor(i)}">{E(h)}</a></li>' for i, (h, _) in enumerate(a["sections"])) + '<li><a href="#faq-h">Common questions</a></li>' + ('<li><a href="#sources-h">Sources &amp; further reading</a></li>' if a.get("sources") else "") + '</ol></nav>']
    for i, (h, ps) in enumerate(a["sections"]):
        fold = bool(a.get("collapsed_sections"))
        if fold:
            opened = " open" if i == 0 else ""
            b.append(f'<details class="art-fold"{opened}><summary><h2 id="{anchor(i)}">{E(h)}</h2></summary>')
        else:
            b.append(f'<h2 id="{anchor(i)}">{E(h)}</h2>')
        b += [f"<p>{p}</p>" for p in ps if p]
        for fg in a.get("figures", []):
            if fg["after"] == i:
                b.append(f'<figure class="art-fig"><img src="{fg["src"]}" alt="{E(fg["alt"])}" width="1600" height="900" loading="lazy" decoding="async"><figcaption>{E(fg["caption"])}</figcaption></figure>')
        if fold:
            b.append('</details>')
        if i == 2:
            b.append(f'<p class="art-listen">Hear the whole story slowly told: <a href="/episodes/{a["ep"]}/">{E(a["ep_name"])}</a>, a calm Dreaming Ages sleep story with no mid-video ads.</p>')
    b.append('</article>')
    b += ['', '<section aria-labelledby="listen-h">', '<div class="cta">', '<h3 id="listen-h">Listen to the episode</h3>',
          f'<p>This article draws on the research behind <a href="/episodes/{a["ep"]}/">{E(a["ep_name"])}</a>. Settle in and let the story carry you to sleep.</p>',
          '<div class="jump">', f'<a class="btn" href="/episodes/{a["ep"]}/">Episode page</a>',
          f'<a class="btn ghost" href="https://www.youtube.com/watch?v={a["vid"]}" target="_blank" rel="noopener">Watch on YouTube</a>',
          f'<a class="btn ghost" href="/reading/{a["ep"]}/">Reading list</a>', '</div>', '</div>', '</section>', '',
          '<section aria-labelledby="guides-h">', '<div class="cta">', '<h3 id="guides-h">Free printable Companion Guide</h3>',
          '<p>Every episode has a free printable Companion Guide PDF with maps, timelines, key people and further reading, to keep by the lamp or read in the morning.</p>',
          f'<div class="jump"><a class="btn" href="/sleep/?ref={a["ref"]}#signup">Get the free Companion Guides by email</a></div>',
          '</div>', '</section>', '',
          '<section aria-labelledby="faq-h">', '<div class="sec-title"><h2 id="faq-h">Common questions</h2></div>',
          '<div class="help-grid">' + "".join(f'<div class="hcard"><h3>{E(q)}</h3><p>{E(ans)}</p></div>' for q, ans in a["faq"]) + '</div>', '</section>', '']
    if a.get("sources"):
        b.append('<section class="art-sources" aria-labelledby="sources-h">')
        b.append('<div class="sec-title"><h2 id="sources-h">Sources &amp; further reading</h2></div>')
        b.append('<ul>' + "".join(
            f'<li><a href="{E(src["url"])}"' + (' target="_blank" rel="noopener"' if src["url"].startswith("http") else "") + f'>{E(src["title"])}</a>'
            + (f'. {E(src["detail"])}' if src.get("detail") else "") + '</li>' for src in a["sources"]) + '</ul>')
        b += ['</section>', '']
    rel = []
    for slug, _ in a["related"]:
        if not (ROOT / "episodes" / slug / "index.html").is_file(): continue
        rel.append(f'<li><a href="/episodes/{slug}/"><img src="https://i.ytimg.com/vi/{vid_of(slug)}/hqdefault.jpg" alt="" loading="lazy" width="480" height="360"></a><a class="t" href="/episodes/{slug}/">{E(h1_of(slug))}</a></li>')
    b += [*([''] if not rel and a.get('more_episodes') else ['<section aria-labelledby="rel-h">', '<div class="sec-title"><h2 id="rel-h">Related sleep stories</h2></div>', '<ul class="art-rel">' + "".join(rel) + '</ul>', '</section>', '']),
          '<section aria-labelledby="more-h">', '<div class="sec-title"><h2 id="more-h">More to explore</h2></div>',
          '<ul class="art-more">' + "".join(more_links(a)) + '</ul>',
          '<p class="art-more-all"><a href="/articles/">Browse all articles →</a></p>',
          '</section>', '', SUPPORT, '']
    if a.get("collapsed_sections"):
        # Keep every word and source in the HTML while shortening the initial page.
        joined = "\n".join(b)
        panels = [
            ("faq-h", "Show common questions"),
            ("sources-h", "Show sources and further reading"),
        ]
        for ident, label in panels:
            m = re.search(r'(<section\b[^>]*>\s*<div class="sec-title"><h2 id="' + ident + r'">.*?</h2></div>)(.*?)(</section>)', joined, re.S)
            if m:
                joined = joined[:m.start()] + m[1] + f'<details class="art-fold-panel"><summary>{label}</summary>' + m[2] + '</details>' + m[3] + joined[m.end():]
        joined += """<script>
document.addEventListener('DOMContentLoaded',function(){
 function openTarget(){var id=location.hash.slice(1),el=document.getElementById(id);if(!el)return;
 var d=el.closest('details');if(d){d.open=true;}else{var sec=el.closest('section');if(sec){sec.querySelectorAll('details.art-fold-panel').forEach(function(x){x.open=true;});}}
 if(d||el.closest('section'))el.scrollIntoView();}
 window.addEventListener('hashchange',openTarget);
 document.querySelectorAll('.art-toc a,.art-hero').forEach(function(link){
  link.addEventListener('click',function(){var href=link.getAttribute('href');if(href&&href[0]==='#'){var el=document.getElementById(href.slice(1));if(el){var d=el.closest('details');if(d)d.open=true;}}});
 });
 openTarget();
});
</script>"""
        b = [joined]
    return "\n".join(out) + "\n" + "\n".join(b) + "\n" + foot()

HUB_TITLE = "Illustrated History Articles: Everyday Life Explained"
HUB_DESC = "Illustrated history articles from Dreaming Ages: two sleeps, the Tudor kitchens, ancient Rome at night, Mesopotamia, the Vindolanda tablets, the Great Smog, the Silk Road and Scott's hut at Cape Evans."

def hub_page():
    url = SITE + "/articles/"
    img = "https://dreamingages.com/sleep-guide/og-image.png"
    graph = [
        {"@type": "CollectionPage", "@id": url, "name": "Illustrated history articles", "description": HUB_DESC, "url": url,
         "hasPart": [{"@type": "Article", "headline": a["h1"], "url": f"{SITE}/articles/{a['slug']}/"} for a in ARTICLES]},
        crumb_ld([("Home", SITE + "/"), ("Articles", url)]),
    ]
    out = [head(HUB_TITLE, HUB_DESC, url, img, "website", graph)]
    cards = []
    for a in ARTICLES:
        cards.append(f'<li class="art-card"><a href="/articles/{a["slug"]}/"><img src="{a.get("hero") or f"https://i.ytimg.com/vi/{a['vid']}/mqdefault.jpg"}" alt="{E(a.get("hero_alt", a["img_alt"]))}" loading="lazy" width="320" height="180"></a><div><p class="hub-meta">{E(a["kicker"])}</p><h3><a href="/articles/{a["slug"]}/">{E(a["h1"])}</a></h3><p>{E(a["desc"])}</p><p class="hub-links"><a href="/articles/{a["slug"]}/">Read the article</a> · <a href="/episodes/{a["ep"]}/">Episode page</a></p></div></li>')
    b = ['<div class="wrap" id="da-main">', '<header class="hero">', '<div class="moon" aria-hidden="true"></div>',
         '<div class="brand">Dreaming Ages History</div>', '<p class="hub-crumb"><a href="/">Home</a> › Articles</p>',
         '<h1>Illustrated History Articles</h1>',
         '<p>Short, calm, illustrated answers to curious questions about everyday life in the past, each one paired with a Dreaming Ages sleep story.</p>',
         '<div class="jump"><a class="btn ghost" href="#articles-h">Browse the articles</a><a class="btn ghost" href="/episodes/">All episodes</a></div>', '</header>', '',
         '<section aria-labelledby="articles-h">', '<div class="sec-title"><h2 id="articles-h">History questions, answered</h2></div>',
         '<ul class="art-list">' + "\n".join(cards) + '</ul>', '</section>', '',
         '<section aria-labelledby="guides-h">', '<div class="cta">', '<h3 id="guides-h">Free printable Companion Guides</h3>',
         '<p>Every episode has a free printable Companion Guide PDF with maps, timelines, key people and further reading.</p>',
         '<div class="jump"><a class="btn" href="/sleep/?ref=articles#signup">Get the free Companion Guides by email</a></div>', '</div>', '</section>', '',
         '<section aria-labelledby="more-h">', '<div class="sec-title"><h2 id="more-h">More ways to browse</h2></div>',
         '<div class="note"><a href="/history-for-sleep/">History for sleep</a> · <a href="/bedtime-history-stories/">Bedtime history stories</a> · <a href="/ancient-history-for-sleep/">Ancient &amp; classical</a> · <a href="/medieval-history-for-sleep/">Medieval &amp; early modern</a> · <a href="/cozy-winter-history-stories/">Cozy winter history stories</a> · <a href="/relaxing-history-documentaries/">Relaxing history documentaries</a> · <a href="/history-podcasts-for-sleep/">History podcasts for sleep</a> · <a href="/episodes/">All episodes</a> · <a href="/reading/">Reading lists</a></div>',
         '</section>', '', SUPPORT, '']
    return "\n".join(out) + "\n" + "\n".join(b) + "\n" + foot()

def write(rel, text):
    from build_nav import apply as apply_site_nav
    text = apply_site_nav(rel, text)
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    old = p.read_text(encoding="utf-8") if p.is_file() else None
    if old != text:
        p.write_text(text, encoding="utf-8"); return True
    return False

def main():
    changed = []
    if write("articles/index.html", hub_page()): changed.append("articles/index.html")
    for a in ARTICLES:
        if write(f"articles/{a['slug']}/index.html", article_page(a)): changed.append(f"articles/{a['slug']}/index.html")
    print("articles:", "changed " + ", ".join(changed) if changed else "unchanged")
    # 28 Dec 2026: article QA gate. Fails the build when a published article breaks the article standard.
    import subprocess
    qa = HERE / "article_qa.py"
    if qa.is_file() and "--no-qa" not in sys.argv:
        rc = subprocess.run([sys.executable, str(qa), str(ROOT)]).returncode
        if rc:
            sys.exit("article QA failed; fix the problems above before publishing")

if __name__ == "__main__":
    main()
