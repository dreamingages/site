#!/usr/bin/env python3
"""Build the Dreaming Ages /episodes/ hub and the homepage "Latest episodes" list
from the episode pages already in the site checkout.

Lists on /episodes/ and /companions/ are grouped by YouTube publish month
(JSON-LD uploadDate, newest first), with instant search and a Show more
button (12 at a time). New indexable episode pages are picked up automatically
(the old hub was only rewritten when refresh_episode_page.py ran
seo_page_fix.fix_hub, so a page released on its own — as Hampton Court
Kitchens was on 5-6 Dec 2026 — never appeared on /episodes/). Standard library only.
"""
from __future__ import annotations
import calendar, html as _html, json, os, re, sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATALOG_NAMES = ("episode_eras.json",)
HOME_LIMIT = 6
EPS_SECTION_RX = re.compile(
    r'(<section aria-labelledby="h-latest">\s*<h2 id="h-latest">[^<]*</h2>\s*)'
    r'(<ul class="eps">.*?</ul>)'
    r'(\s*<p class="(?:small|all-eps)">.*?</p>)?',
    re.S,
)
HUB_MARK_RX = re.compile(r"<!--EPISODES:START-->.*?<!--EPISODES:END-->", re.S)
HUB_GRID_RX = re.compile(r'<div class="grid">.*?</div>', re.S)
CATALOG_CSS_ID = "da-catalog-css"
PLAYLIST = "PLOHsZ3iVZVdw"
MORE_ERA = {"id": "more", "label": "More episodes", "order": 99}


def _read(p):
    return Path(p).read_text(encoding="utf-8")


def catalog_path(explicit=None):
    if explicit:
        p = Path(explicit)
        if p.is_file():
            return p
    env = os.environ.get("DA_EPISODE_ERAS")
    if env and Path(env).is_file():
        return Path(env)
    for base in (HERE, HERE.parent, Path(__file__).resolve().parents[2] / "release" / "companions"):
        for name in CATALOG_NAMES:
            p = base / name
            if p.is_file():
                return p
    raise FileNotFoundError("episode_eras.json not found")


def load_catalog(path=None):
    data = json.loads(catalog_path(path).read_text(encoding="utf-8"))
    eras = list(data.get("eras") or [])
    by_slug = {e["slug"]: e for e in data.get("episodes") or [] if e.get("slug")}
    return eras, by_slug


def infer_era_id(year, title=""):
    """Best-effort era from a historical year (negative = BCE). Used only when the slug is not in the catalog."""
    if year is None:
        t = (title or "").lower()
        if re.search(r"\b(ancient|ice age|pompeii|mesopotamia|egypt|greece|rome|troy|silk road)\b", t):
            return "ancient"
        if re.search(r"\b(medieval|viking|samhain|byzant|baghdad|camino|alchem)\b", t):
            return "medieval"
        return None
    if year <= 500:
        return "ancient"
    if year <= 1450:
        return "medieval"
    if year <= 1600:
        return "renaissance"
    if year <= 1800:
        return "early-modern"
    if year <= 1901:
        return "victorian"
    if year <= 2000:
        return "twentieth"
    return None


def year_from_title(title):
    if not title:
        return None
    # Avoid treating Bronze-Age years written without BCE as 1280 CE, etc.
    m = re.search(r"\b((?:1[0-9]{3}|20[0-2][0-9]))\b", title)
    return int(m.group(1)) if m else None


def era_for(slug, title="", year=None, by_slug=None, eras=None):
    eras = eras or load_catalog()[0]
    by_slug = by_slug if by_slug is not None else load_catalog()[1]
    rec = by_slug.get(slug) or {}
    eid = rec.get("era") or infer_era_id(year if year is not None else rec.get("year") or year_from_title(title), title)
    for e in eras:
        if e["id"] == eid:
            return e
    return dict(MORE_ERA)


def is_indexable(html):
    return not re.search(r'<meta\s+name=["\']robots["\'][^>]*noindex', html, re.I)


def _strip(s):
    return _html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


def _duration_words(html):
    dm = re.search(r'"duration":\s*"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?"', html)
    if not dm:
        return None, None
    sec = int(dm.group(1) or 0) * 3600 + int(dm.group(2) or 0) * 60 + int(dm.group(3) or 0)
    m = (sec + 30) // 60
    words = f"{m // 60} hr {m % 60} min" if m >= 60 else f"{m} min"
    about = f"{m // 60} hours {m % 60} min" if m >= 60 else f"{m} min"   # no "About " prefix (Ian 13 Dec 2026): it is the actual length
    if m >= 60 and m % 60 == 1:
        about = f"{m // 60} hours 1 min"
    if m >= 60:
        # match existing hub wording: "2 hours 45 min"
        h, mm = m // 60, m % 60
        hour = "hour" if h == 1 else "hours"
        about = f"{h} {hour} {mm} min" if mm else f"{h} {hour}"
    return sec, about


def list_title(title):
    """Visible label on /episodes/ and /companions/ lists: drop a trailing
    '| History for Sleep 🌙' (or '| Inca History for Sleep') suffix only.
    Leave titles that use 'History for Sleep' in the middle of the name."""
    t = re.sub(r"\s*\|\s*(?:[^\s|]+\s+)?History for Sleep(?:\s*🌙)?\s*$", "", title or "", flags=re.I)
    return re.sub(r"\s{2,}", " ", t).strip(" -–—|·:,")


def _home_title(title):
    return list_title(title)



SHOW_MORE_STEP = 12
JUMP_NAV_RX = re.compile(r'<nav aria-label="Jump to (?:era|month)">.*?</nav>', re.S)


def parse_upload(s):
    """Parse a YouTube/JSON-LD uploadDate or an ISO air_utc. Returns an aware or naive datetime, or None."""
    if not s:
        return None
    s = str(s).strip()
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
        return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def month_meta(dt):
    if dt is None:
        return {"id": "undated", "label": "Date to be announced", "year": 0, "month": 0, "order": 0}
    return {
        "id": f"{dt.year}-{dt.month:02d}",
        "label": f"{calendar.month_name[dt.month]} {dt.year}",
        "year": dt.year,
        "month": dt.month,
        "order": dt.year * 100 + dt.month,
    }


def group_by_month(items):
    """Group already-newest-first items by publish month. Newest month first. Undated last."""
    groups = {}
    for it in items:
        meta = month_meta(parse_upload(it.get("upload") or it.get("air_utc") or ""))
        mid = meta["id"]
        if mid not in groups:
            groups[mid] = (meta, [])
        groups[mid][1].append(it)
    keys = sorted(groups, key=lambda i: groups[i][0].get("order", 0), reverse=True)
    return [(groups[k][0], groups[k][1]) for k in keys]


def show_more_html():
    return (
        f'<p class="da-more" hidden><button type="button" class="btn ghost" id="da-show-more" data-step="{SHOW_MORE_STEP}">'
        "Show more</button></p>"
    )


def load_replacements(site_root):
    """Re-upload map from <site_root>/.github/scripts/replacements.json: {new_video_id: {replaces, slug, original_publish}}.
    Missing or unreadable file -> {} (nothing is overridden)."""
    try:
        d = json.loads(Path(site_root, ".github", "scripts", "replacements.json").read_text(encoding="utf-8"))
    except Exception:
        return {}
    return {k: v for k, v in d.items() if not k.startswith("_") and isinstance(v, dict) and v.get("original_publish")}

def original_publish(vid, published, repl):
    """A re-upload (video id in repl) keeps the ORIGINAL release time of the episode it replaced; chains of
    re-uploads resolve to the first one. Any other video keeps its own date."""
    seen = set()
    while vid in repl and vid not in seen:
        seen.add(vid)
        published = repl[vid]["original_publish"]
        vid = repl[vid].get("replaces") or vid
    return published

def superseded_ids(repl):
    """Old video ids that a re-upload replaced (never candidates for 'newest')."""
    return {v["replaces"] for v in repl.values() if v.get("replaces")}

def collect_episodes(site_root, catalog=None, include_noindex_with_video=False):
    """Every episode page under site_root/episodes/<slug>/index.html.

    Public (indexable) pages are always included. A noindex page is included only
    when include_noindex_with_video is true and a YouTube id is known (used for a
    public video whose site page is still a premiere stub).
    """
    site_root = Path(site_root)
    eras, by_slug = catalog or load_catalog()
    repl = load_replacements(site_root)
    out = []
    d = site_root / "episodes"
    if not d.is_dir():
        return out
    for slug_dir in sorted(d.iterdir()):
        if not slug_dir.is_dir():
            continue
        f = slug_dir / "index.html"
        if not f.is_file():
            continue
        html = f.read_text(encoding="utf-8")
        indexable = is_indexable(html)
        vid_m = re.search(r"youtube-nocookie\.com/embed/([A-Za-z0-9_-]{11})", html)
        if not vid_m:
            vid_m = re.search(r"youtube\.com/embed/([A-Za-z0-9_-]{11})", html)
        vid = vid_m.group(1) if vid_m else (by_slug.get(slug_dir.name) or {}).get("youtube_id")
        if not indexable and not (include_noindex_with_video and vid):
            continue
        h1 = re.search(r"<h1>(.*?)</h1>", html, re.S)
        title = _strip(h1.group(1) if h1 else slug_dir.name)
        um = re.search(r'"uploadDate":\s*"([^"]+)"', html)
        rec = by_slug.get(slug_dir.name) or {}
        era = era_for(slug_dir.name, title, rec.get("year") or year_from_title(title), by_slug, eras)
        sec, about = _duration_words(html)
        href = f"/episodes/{slug_dir.name}/"
        if not indexable and not vid_m:
            # premiere stub with no player: prefer the public YouTube watch URL when we have an id
            ytid = rec.get("youtube_id") or vid
            if ytid:
                href = f"https://www.youtube.com/watch?v={ytid}&amp;list={PLAYLIST}"
        thumb = f"/img/yt/{vid}-320.webp" if vid else ""
        if vid and not (site_root / "img" / "yt" / f"{vid}-320.webp").is_file():
            thumb = f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"
        upload = um.group(1) if um else ""
        if vid and upload:
            upload = original_publish(vid, upload, repl)   # re-upload keeps the original release date (replacements.json)
        month = month_meta(parse_upload(upload))
        search = " ".join(
            x for x in (
                title,
                slug_dir.name.replace("-", " "),
                rec.get("place") or "",
                month["label"],
            ) if x
        ).lower()
        out.append({
            "slug": slug_dir.name,
            "title": title,
            "home_title": _home_title(title),
            "vid": vid,
            "href": href,
            "indexable": indexable,
            "upload": upload,
            "seconds": sec,
            "duration_home": (lambda s: None if s is None else (f"{((s+30)//60)//60} hr {((s+30)//60)%60} min" if (s+30)//60 >= 60 else f"{(s+30)//60} min"))(sec),
            "duration_hub": about,
            "era": era,
            "month": month,
            "place": rec.get("place") or "",
            "year": rec.get("year"),
            "search": search,
            "thumb": thumb,
        })
    out.sort(key=lambda e: (e["upload"] or "", e["slug"]), reverse=True)
    return out


def home_items_html(episodes, limit=HOME_LIMIT):
    items = []
    for ep in episodes[:limit]:
        if not ep.get("vid") or not ep.get("thumb"):
            continue
        t = _html.escape(ep["home_title"], quote=False)
        about = ep.get("duration_hub") or ep.get("duration_home") or ""
        small = f"<small>{_html.escape(about)}</small>" if about else ""
        items.append(
            f'<li><a href="{ep["href"]}"><img src="{ep["thumb"]}" alt="" loading="lazy" width="96" height="54">'
            f'<span class="t">{t}{small}</span></a></li>'
        )
        if len(items) >= limit:
            break
    return "".join(items)


def patch_homepage(index_html, items_html):
    """Replace the Latest episodes <ul> and the following 'all episodes' line. Leaves the hero/LATEST block alone."""
    btn = '<p class="all-eps"><a class="btn ghost" href="/episodes/">All episodes</a></p>'
    m = EPS_SECTION_RX.search(index_html)
    if not m:
        raise ValueError("homepage Latest episodes section not found")
    return index_html[:m.start()] + m.group(1) + f'<ul class="eps">{items_html}</ul>\n' + btn + index_html[m.end():]


def catalog_css():
    return (
        f'<style id="{CATALOG_CSS_ID}">'
        ".da-catalog{margin:1.2em 0 0}"
        ".da-filter{width:100%;box-sizing:border-box;margin:0 0 12px;padding:12px 14px;border-radius:8px;"
        "border:1px solid #3a4470;background:#0b1022;color:#e8e4d8;font:inherit}"
        ".da-filter:focus{outline:2px solid #E3C77A;outline-offset:2px}"
        ".da-status{min-height:1.2em;text-align:center;font-size:.88rem;color:#9aa1c2;margin:0 0 8px}"
        "label.da-fl{display:block;text-align:left;font-size:.85rem;color:#a9b3d6;margin:0 0 6px}"
        'section.month,section.era{margin:0 0 1.6em}section.month[hidden],section.era[hidden],section.open-now[hidden],.era-item[hidden],.ep[hidden]{display:none}section.open-now{margin:0 0 1.8em;padding:16px 16px 8px;border-radius:14px;background:rgba(217,201,143,.08);border:1px solid rgba(217,201,143,.28)}section.open-now h2{margin:0 0 .15em;text-align:center;font-size:1.15rem;font-weight:normal;letter-spacing:.02em;color:#e8e4d8}section.open-now .open-now-sub{margin:0 0 .8em;text-align:center;font-size:.92rem;color:#c9cbe0}:root:root[data-theme="day"] section.open-now .open-now-sub{color:#3a4258}section.open-now .eps.catalog li:first-child{border-top:0}:root:root[data-theme="day"] section.open-now{background:rgba(122,82,0,.07);border-color:rgba(122,82,0,.28)}:root:root[data-theme="day"] section.open-now h2{color:#1b2342}:root:root[data-theme="day"] .eps.catalog a.getit{color:#7a5200;border-color:rgba(122,82,0,.5)}:root:root[data-theme="day"] .eps.catalog a.getit:hover{background:rgba(122,82,0,.08);color:#5a3c00}'
        "section.month h2,section.era h2{margin:1.2em 0 .6em;text-align:left}"
        ".da-more{text-align:center;margin:1.2em 0 0}"
        ".da-more .btn{background:transparent;color:#f0e3b4;border:1px solid rgba(217,201,143,.55);box-shadow:none;"
        "cursor:pointer;font:inherit;padding:11px 20px;border-radius:999px}"
        ".da-more .btn:hover,.da-more .btn:focus-visible{background:rgba(217,201,143,.12)}"
        ':root:root[data-theme="day"] .da-filter{background:#fff;color:#1b2342;border-color:rgba(27,35,66,.2)}'
        ':root:root[data-theme="day"] .da-more .btn{color:#7a5200;border-color:rgba(122,82,0,.5)}'
        ':root:root[data-theme="day"] .da-more .btn:hover,:root:root[data-theme="day"] .da-more .btn:focus-visible{background:rgba(122,82,0,.08)}'
        ".eps.catalog{list-style:none;padding:0;margin:0;text-align:left}"
        ".eps.catalog li,.eps.catalog .era-item{display:grid;grid-template-columns:1fr auto;gap:6px 12px;"
        "align-items:baseline;padding:8px 0;border-top:1px solid rgba(169,179,214,.10)}"
        ".eps.catalog .comp-main{min-width:0}"
        ".eps.catalog a.getit{display:inline-block;margin:0;padding:1px 12px;border:1px solid rgba(217,201,143,.55);"
        "border-radius:999px;font-size:.85rem;color:#d9c98f;line-height:1.7;white-space:nowrap;justify-self:end;text-decoration:none}"
        ".eps.catalog a.getit:hover{background:rgba(217,201,143,.12);color:#f0e3b4}"
        "@media (max-width:520px){.eps.catalog li,.eps.catalog .era-item{grid-template-columns:1fr}.eps.catalog a.getit{justify-self:start}}"
        "</style>"
    )


def filter_js():
    step = SHOW_MORE_STEP
    return f"""<script id="da-catalog-filter">
(function(){{
  var q=document.getElementById("da-filter");
  var items=[].slice.call(document.querySelectorAll("[data-search]"));
  var dated=items.filter(function(el){{return !el.classList.contains("open-now-item")}});
  var sections=document.querySelectorAll("section.month, section.era, section.open-now");
  var status=document.getElementById("da-filter-status");
  var more=document.getElementById("da-show-more");
  var wrap=more && (more.closest(".da-more") || more);
  var STEP=(more && parseInt(more.getAttribute("data-step"),10)) || {step};
  var shown=STEP;
  function run(){{
    var s=q ? (q.value||"").trim().toLowerCase() : "";
    var matches=0;
    items.forEach(function(el){{
      var ok=!s || (el.getAttribute("data-search")||"").indexOf(s)!==-1;
      if(ok) matches++;
      var pinned=el.classList.contains("open-now-item");
      var idx=dated.indexOf(el);
      el.hidden = s ? !ok : (!pinned && idx>=shown);
    }});
    sections.forEach(function(sec){{
      sec.hidden=!sec.querySelector("[data-search]:not([hidden])");
    }});
    if(status) status.textContent=s ? (matches===1 ? "1 match" : matches+" matches") : "";
    if(wrap) wrap.hidden = !!s || shown>=dated.length;
  }}
  if(more) more.addEventListener("click", function(){{ shown+=STEP; run(); }});
  if(q) q.addEventListener("input", run);
  run();
}})();
</script>"""


def kit_ref_js():
    return """<script id="da-kit-ref">
(function(){
  var ref=new URLSearchParams(location.search).get("ref"); if(!ref) return;
  document.querySelectorAll("form.kit-placeholder").forEach(function(f){
    if(f.querySelector("[name='fields[ref]']")) return;
    var i=document.createElement("input"); i.type="hidden"; i.name="fields[ref]"; i.value=ref; f.appendChild(i);
  });
})();
</script>"""


def jumps_html(used_eras):
    links = "".join(f'<li><a href="#era-{_html.escape(e["id"])}">{_html.escape(e["label"])}</a></li>' for e in used_eras)
    return f'<nav aria-label="Jump to era"><ul class="da-jumps">{links}</ul></nav>'


def filter_chrome(placeholder="Search titles and places", label="Search"):
    return (
        '<form role="search" action="#" method="get" onsubmit="return false">'
        f'<label class="da-fl" for="da-filter">{_html.escape(label)}</label>'
        f'<input id="da-filter" class="da-filter" type="search" placeholder="{_html.escape(placeholder)}" autocomplete="off">'
        "</form>"
        '<p class="da-status" id="da-filter-status" aria-live="polite"></p>'
    )


def group_by_era(items):
    groups = {}
    order = []
    for it in items:
        era = it["era"] if isinstance(it.get("era"), dict) else era_for(it.get("slug",""), it.get("title",""))
        eid = era["id"]
        if eid not in groups:
            groups[eid] = (era, [])
            order.append(eid)
        groups[eid][1].append(it)
    order.sort(key=lambda i: (groups[i][0].get("order", 99), groups[i][0].get("label","")))
    return [(groups[i][0], groups[i][1]) for i in order]


def hub_card(ep):
    title = _html.escape(list_title(ep["title"]), quote=False)
    small = ep.get("duration_hub") or ""
    small_html = f"<small>{_html.escape(small)}</small>" if small else ""
    img = f'<img src="{ep["thumb"]}" alt="" loading="lazy" width="320" height="180">' if ep.get("thumb") else ""
    search = _html.escape(ep["search"], quote=True)
    return (
        f'<a class="ep era-item" href="{ep["href"]}" data-search="{search}">'
        f"{img}<span>{title}{small_html}</span></a>"
    )


def episodes_sections_html(episodes):
    grouped = group_by_month(episodes)
    parts = ["<!--EPISODES:START-->"]
    for month, items in grouped:
        cards = "".join(hub_card(ep) for ep in items)
        parts.append(
            f'<section class="month" id="month-{_html.escape(month["id"])}">'
            f'<h2>{_html.escape(month["label"])}</h2>'
            f'<div class="grid">{cards}</div></section>'
        )
    parts.append("<!--EPISODES:END-->")
    return "".join(parts), [g[0] for g in grouped]


GROUPED_CSS_HREF = "/assets/da-grouped.css"
GROUPED_JS_SRC = "/assets/da-grouped.js"
GROUPED_CSS_LINK = f'<link rel="stylesheet" href="{GROUPED_CSS_HREF}" id="da-grouped-css">'
GROUPED_JS_TAG = f'<script src="{GROUPED_JS_SRC}" defer id="da-grouped-js"></script>'


def ensure_head_css(html, css=None):
    """Use the shared /assets/da-grouped.css (also used by /reading/). Drop any old inline catalog CSS."""
    html = re.sub(rf'<style id="{CATALOG_CSS_ID}">.*?</style>', "", html, count=1, flags=re.S)
    if 'href="/assets/da-grouped.css"' not in html:
        if "</head>" in html:
            html = html.replace("</head>", GROUPED_CSS_LINK + "</head>", 1)
        else:
            html = GROUPED_CSS_LINK + html
    return html


def ensure_filter_js(html):
    """Use the shared /assets/da-grouped.js (also used by /reading/). Drop any old inline catalog JS."""
    html = re.sub(r'<script id="da-catalog-filter">.*?</script>', "", html, count=1, flags=re.S)
    if 'src="/assets/da-grouped.js"' not in html:
        if "</body>" in html:
            html = html.replace("</body>", GROUPED_JS_TAG + "</body>", 1)
        else:
            html = html + GROUPED_JS_TAG
    if 'id="da-kit-ref"' not in html and "kit-placeholder" in html:
        html = html.replace("</body>", kit_ref_js() + "</body>", 1) if "</body>" in html else html + kit_ref_js()
    return html


def rebuild_episodes_hub(hub_html, site_root, episodes=None):
    """Rewrite the /episodes/ list as publish-month groups with search and Show more, from every public episode page."""
    episodes = episodes if episodes is not None else collect_episodes(site_root)
    sections, _months = episodes_sections_html(episodes)
    chrome = '<div class="da-catalog">' + filter_chrome("Search titles and places", "Search episodes")
    body = chrome + sections + show_more_html() + "</div>"
    if HUB_MARK_RX.search(hub_html):
        new = HUB_MARK_RX.sub(sections, hub_html, count=1)
        new = JUMP_NAV_RX.sub("", new)
        new = new.replace('placeholder="Search titles, places and eras"', 'placeholder="Search titles and places"')
        if 'id="da-show-more"' in new:
            new = re.sub(r'<p class="da-more"[^>]*>.*?</p>', show_more_html(), new, count=1, flags=re.S)
        else:
            new = new.replace("<!--EPISODES:END-->", "<!--EPISODES:END-->" + show_more_html(), 1)
        if 'class="da-catalog"' not in new:
            new = new.replace("<!--EPISODES:START-->", chrome + "<!--EPISODES:START-->", 1)
            new = new.replace("<!--EPISODES:END-->", "<!--EPISODES:END--></div>", 1)
    elif HUB_GRID_RX.search(hub_html):
        new = HUB_GRID_RX.sub(body, hub_html, count=1)
    else:
        raise ValueError("episodes hub has no grid or EPISODES markers")
    new = ensure_head_css(new, catalog_css())
    new = ensure_filter_js(new)
    new = ensure_compilations_shelf(new)   # 25 Dec 2026: All-Night Compilations shelf
    return new


def companion_label(c):
    """Label for a companion list entry. Never invent 'Halloween special' for unnumbered episodes."""
    if c.get("label"):
        return str(c["label"])
    if isinstance(c.get("episode"), int):
        return f"Episode {c['episode']:02d}"
    return ""


def companion_search(c, month, place=""):
    bits = [c.get("title") or "", c.get("slug", "").replace("-", " "), (month or {}).get("label") or "", place]
    return " ".join(bits).lower()


def _pdf_url(slug):
    """Address of a companion PDF. Private builds (ops repo) use companion_paths (unguessable, library-only). The public site repo's copy of
    this file has no companion_paths and never builds companion lists, so it falls back to the retired public path."""
    try:
        import companion_paths
        return companion_paths.url(slug)
    except ImportError:
        return "/companions/" + slug + ".pdf"


def companion_li(c, month, samples, place="", *, open_download=False, pinned=False):
    """List row. Episode numbers are never shown. open_download: title + Download button to the PDF.
    pinned: featured 'open now' row (not paged by Show more). Library rows use a title PDF link."""
    title = _html.escape(list_title(c["title"]))
    search = _html.escape(companion_search(c, month, place), quote=True)
    pin = " open-now-item" if pinned else ""
    slug = _html.escape(c["slug"])
    if open_download or pinned:
        return (
            f'<li class="era-item{pin}" data-search="{search}"><span class="comp-main">{title}</span>'
            f'<a class="getit" href="{_pdf_url(c["slug"])}">Download</a></li>'
        )
    if c.get("slug") in samples:
        return (
            f'<li class="era-item{pin}" data-search="{search}"><span class="comp-main">'
            f'<a href="{_pdf_url(c["slug"])}">{title}</a></span></li>'
        )
    return (
        f'<li class="era-item{pin}" data-search="{search}"><span class="comp-main">{title}</span>'
        f'<a class="getit" href="/sleep/?ref=comp-{slug}#signup">Get it free by email</a></li>'
    )


def featured_open_html(items, samples):
    """Open-now card: 'See a sample' heading, smaller 'Open now, no sign-up needed' line, Download buttons, no episode numbers."""
    if not items:
        return ""
    lis = "\n".join(
        companion_li(c, c.get("month"), samples, c.get("place") or "", pinned=True) for c in items
    )
    return (
        '<section class="open-now" id="open-now" aria-labelledby="open-now-h">'
        '<h2 id="open-now-h">See a sample</h2>'
        '<p class="open-now-sub">Open now, no sign-up needed</p>'
        f'<ul class="eps catalog">\n{lis}\n</ul></section>'
    )


def companions_sections_html(companions, by_slug, eras, samples, featured=False):
    """Group public companions by YouTube/page upload month (not historical era).
    featured=True: open guides (samples) go in a card at the top and are omitted from the dated list."""
    def key(c):
        return c.get("upload") or c.get("air_utc") or "", c.get("slug", "")
    items = []
    for c in companions:
        rec = by_slug.get(c["slug"]) or {}
        upload = c.get("upload") or c.get("air_utc") or ""
        month = month_meta(parse_upload(upload))
        items.append({**c, "month": month, "place": rec.get("place") or "", "upload": upload})
    items.sort(key=key, reverse=True)
    parts = ["<!-- LIBRARY:START -->"]
    rest = items
    if featured and samples:
        open_set = set(samples)
        featured_items = [c for c in items if c.get("slug") in open_set]
        rest = [c for c in items if c.get("slug") not in open_set]
        parts.append(featured_open_html(featured_items, samples))
    grouped = group_by_month(rest)
    for month, ents in grouped:
        lis = "\n".join(companion_li(c, month, samples, c.get("place") or "") for c in ents)
        parts.append(
            f'<section class="month" id="month-{_html.escape(month["id"])}">'
            f'<h2>{_html.escape(month["label"])}</h2>'
            f'<ul class="eps catalog">\n{lis}\n</ul></section>'
        )
    parts.append("<!-- LIBRARY:END -->")
    return "\n".join(parts), [g[0] for g in grouped]


def apply_nav(html, is_home=False):
    """Merge footer 'Free companions' + 'Companion samples' into one Companion Guides link.
    On the homepage top nav, drop 'Free companion' and point Companion Guides at /sleep/ (25 Dec 2026: canonical library page)."""
    html = re.sub(
        r'<a href="/sleep/"[^>]*>Free companions</a>\s*<a href="/companions/"[^>]*>Companion samples</a>',
        '<a href="/sleep/">Companion Guides</a>',
        html,
    )
    html = re.sub(r'(<a href="/companions/"[^>]*>)Companion samples(</a>)', r'\1Companion Guides\2', html)
    html = re.sub(r'(<a href="/companions/"[^>]*>)Companions(</a>)', r'\1Companion Guides\2', html)
    html = re.sub(r'(<a href="/companions/"[^>]*>)Episode Guides(</a>)', r'\1Companion Guides\2', html)
    for _lbl in ("Companion samples", "Companions", "Episode Guides"):
        html = re.sub(r'(<a href="/sleep/"[^>]*>)' + _lbl + r'(</a>)', r'\1Companion Guides\2', html)
    html = re.sub(r'<a href="/sleep/"[^>]*>Free companions</a>', '', html)
    # 25 Dec 2026: /sleep/ is the canonical Companion Guide library page; old exact-page /companions/ links (never PDFs or dl-* paths) move there
    html = re.sub(r'href="/companions/(\?[^"]*)?"', lambda m: 'href="/sleep/' + (m.group(1) or "") + '"', html)
    if is_home:
        html = re.sub(
            r'<a href="/sleep/\?ref=home-nav">Free companion</a>\s*'
            r'(<a href="/sleep-quiz/\?ref=home-nav">Sleep quiz</a>)\s*'
            r'<a href="/sleep/">Companion Guides</a>',
            r'\1<a href="/sleep/?ref=home-nav">Companion Guides</a>',
            html,
        )
        html = html.replace('href="/sleep/?ref=home"', 'href="/sleep/?ref=home#signup"')
    return html


def signup_href(ref):
    return f"/sleep/?ref={ref}#signup"


if __name__ == "__main__":
    site = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("SITE_REPO") or "."
    eps = collect_episodes(site)
    print("episodes", len(eps), "first", [e["slug"] for e in eps[:8]])


# ---------------- All-Night Compilations shelf on /episodes/ (Ian, 25 Dec 2026) ----------------
# Compilations never get their own episode page, Companion PDF or article; they live only in this
# shelf, which links to YouTube and to each included standalone episode page. The list is
# compilations.json beside this file. The shelf sits OUTSIDE the <!--EPISODES--> markers and is
# re-rendered on every hub rebuild, so new episode launches and the hourly hub rebuild keep it.
COMPILATIONS_START = "<!--COMPILATIONS:START-->"
COMPILATIONS_END = "<!--COMPILATIONS:END-->"
COMPILATIONS_RX = re.compile(r"\s*" + re.escape(COMPILATIONS_START) + r".*?" + re.escape(COMPILATIONS_END) + r"\n*", re.S)
COMPILATIONS_CSS_ID = "da-allnight-css"
COMPILATIONS_CSS = (
    '<style id="da-allnight-css">'
    ".da-allnight{margin:26px auto 6px;max-width:760px}"
    ".da-allnight h2{margin:0 0 .2em;text-align:center;font-size:1.45rem}"
    ".da-allnight .da-an-intro{margin:0 auto 14px;max-width:600px;text-align:center;font-size:.95rem;line-height:1.6;color:#b9bdd6}"
    ".da-an-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}"
    ".da-an-card{display:flex;flex-direction:column;border-radius:14px;overflow:hidden;background:rgba(15,20,40,.62);border:1px solid rgba(169,179,214,.18)}"
    ".da-an-pic{display:block;line-height:0}"
    ".da-an-pic img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;background:#0b1022}"
    ".da-an-body{display:flex;flex-direction:column;flex:1 1 auto;padding:14px 16px 16px}"
    ".da-an-meta{margin:0 0 4px;font-size:.82rem;letter-spacing:.04em;color:#d9c98f}"
    ".da-an-card h3{margin:0 0 10px;font-weight:normal;font-size:1.15rem;line-height:1.35}"
    ".da-an-card h3 a{color:#f4eedc;text-decoration:none}.da-an-card h3 a:hover,.da-an-card h3 a:focus{text-decoration:underline}"
    ".da-an-watch{margin:0 0 12px}.da-an-watch .btn{margin:0;padding:9px 16px;font-size:.95rem}"
    ".da-an-inc{margin:auto 0 4px;font-size:.78rem;letter-spacing:.12em;text-transform:uppercase;color:#a9b3d6}"
    ".da-an-list{list-style:none;margin:0;padding:0}"
    ".da-an-list li{padding:5px 0;border-top:1px solid rgba(169,179,214,.14);font-size:.94rem;line-height:1.45}"
    ".da-an-list a{color:#f0e3b4}"
    ':root:root[data-theme="day"] body .da-an-card{background:var(--dd-card,rgba(235,222,190,.52));border-color:rgba(122,82,0,.26)}'
    ':root:root[data-theme="day"] body .da-allnight .da-an-intro,:root:root[data-theme="day"] body .da-an-inc{color:var(--dd-ink2,#39426a)}'
    ':root:root[data-theme="day"] body .da-an-meta{color:var(--dd-gold,#7a5200)}'
    ':root:root[data-theme="day"] body .da-an-card h3 a{color:var(--dd-ink,#1b2342)}'
    ':root:root[data-theme="day"] body .da-an-list li{border-top-color:rgba(27,35,66,.16)}'
    ':root:root[data-theme="day"] body .da-an-list a{color:var(--dd-gold,#7a5200)}'
    "@media (max-width:620px){.da-an-grid{grid-template-columns:1fr;gap:14px}.da-allnight{margin-top:22px}.da-an-body{padding:12px 14px 14px}}"
    "</style>"
)


def load_compilations(path=None):
    p = Path(path) if path else HERE / "compilations.json"
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def compilations_shelf_html(data):
    e = lambda s: _html.escape(str(s), quote=True)
    cards = []
    for c in data.get("compilations", []):
        yt = f"https://www.youtube.com/watch?v={e(c['youtube_id'])}"
        title = e(c["title"])
        img = ""
        if c.get("image"):
            img = (f'<a class="da-an-pic" href="{yt}" tabindex="-1" aria-hidden="true">'
                   f'<img src="{e(c["image"])}" alt="" loading="lazy" width="800" height="450"></a>')
        meta = " · ".join(e(x) for x in (c.get("duration"), c.get("published")) if x)
        lis = "".join(
            f'<li><a href="/episodes/{e(ep["slug"])}/">{e(ep["label"])}</a></li>' for ep in c.get("episodes", [])
        )
        cards.append(
            f'<article class="da-an-card" data-compilation="{e(c.get("id") or c["youtube_id"])}">{img}'
            f'<div class="da-an-body"><p class="da-an-meta">{meta}</p>'
            f'<h3><a href="{yt}">{title}</a></h3>'
            f'<p class="da-an-watch"><a class="btn" href="{yt}" aria-label="Watch {title} on YouTube">Watch on YouTube</a></p>'
            f'<p class="da-an-inc">Stories in this compilation</p><ul class="da-an-list">{lis}</ul>'
            f"</div></article>"
        )
    if not cards:
        return ""
    return (
        f"{COMPILATIONS_START}"
        f'<section class="da-allnight" id="all-night-compilations" aria-labelledby="da-allnight-h">'
        f'<h2 id="da-allnight-h">{e(data.get("heading") or "All-Night Compilations")}</h2>'
        + (f'<p class="da-an-intro">{e(data["intro"])}</p>' if data.get("intro") else "")
        + f'<div class="da-an-grid">{"".join(cards)}</div></section>'
        f"{COMPILATIONS_END}"
    )


def ensure_compilations_shelf(hub_html, data=None):
    """Insert or refresh the All-Night Compilations shelf on the /episodes/ hub (idempotent)."""
    data = data if data is not None else load_compilations()
    if data is None:
        return hub_html
    shelf = compilations_shelf_html(data)
    html = hub_html
    if COMPILATIONS_RX.search(html):
        html = COMPILATIONS_RX.sub("", html, count=1)
    if shelf:
        if f'id="{COMPILATIONS_CSS_ID}"' in html:
            html = re.sub(rf'<style id="{COMPILATIONS_CSS_ID}">.*?</style>', lambda _: COMPILATIONS_CSS, html, count=1, flags=re.S)
        elif "</head>" in html:
            html = html.replace("</head>", COMPILATIONS_CSS + "</head>", 1)
        block = "\n" + shelf + "\n"
        # 25 Dec 2026: the sitemap workflow (build_hubs.py + build_intent_hubs.py) lifts the HUBS and THEMES navs out and
        # re-inserts them just above the catalog, which left the shelf above those navs on the live hub. Anchor the shelf
        # before the era/region nav so hub rebuilds and the sitemap workflow agree and the shelf never jumps.
        if "<!--HUBS:START-->" in html:
            html = html.replace("<!--HUBS:START-->", block.lstrip("\n") + "<!--HUBS:START-->", 1)
        elif "<!--THEMES:END-->" in html:
            html = html.replace("<!--THEMES:END-->", "<!--THEMES:END-->" + block, 1)
        elif '<div class="da-catalog">' in html:
            html = html.replace('<div class="da-catalog">', block + '<div class="da-catalog">', 1)
        elif "<!--EPISODES:START-->" in html:
            html = html.replace("<!--EPISODES:START-->", block + "<!--EPISODES:START-->", 1)
        else:
            raise ValueError("episodes hub: no place to insert the compilations shelf")
    return html
