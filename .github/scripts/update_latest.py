#!/usr/bin/env python3
"""Keep the home page's "Tonight's newest episode" block pointing at the newest public long episode.

Source: the public RSS feed of the Full Episodes playlist (long episodes only, curated newest first; the feed
lists PUBLIC videos only, so private/scheduled uploads never appear). The newest episode is the one with the latest ORIGINAL release date, not the first playlist entry. A re-upload (listed in replacements.json) keeps the release date of the video it replaced, so it never counts as new; a genuinely new episode has no entry and wins on its own publish date.
Safety checks before anything changes: oEmbed must answer 200 (public + embeddable) and must not be portrait
(a Short). Duration words are stripped from the shown title. Any failure -> exit 0 with no change, so the
static block already in index.html (the last good episode) stays live.
Rewrites only the text between <!--LATEST:START--> and <!--LATEST:END--> in index.html, writes latest.json,
and saves the thumbnail as img/yt/<ID>.webp (960x540) if missing. Prints CHANGED/UNCHANGED.
Also rebuilds the "Latest episodes" list (6 newest indexable episode pages, plus an All episodes button) and the
/episodes/ hub (every indexable episode page, grouped by era). Source is the pages in this repo, newest first by
uploadDate, so a newly added episode page cannot be left off the hub. The YouTube playlist feed still drives only
the "Tonight's newest episode" hero block. Thumbnails
img/yt/<ID>-320.webp are made if missing. 24 Oct 2026: replaces the hand-kept CANDIDATES list in build_staging2.py.
Standard library + Pillow only."""
import datetime, html, io, json, os, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import episode_lists

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PLAYLIST = "PLOHsZ3iVZVdw"  # Full Episodes
FEED = f"https://www.youtube.com/feeds/videos.xml?playlist_id={PLAYLIST}"
INDEX = os.path.join(ROOT, "index.html")
LATEST_JSON = os.path.join(ROOT, "latest.json")
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
UA = {"User-Agent": "Mozilla/5.0 (dreamingages.com latest-episode updater)"}
DUR = re.compile(r"\s*[\(\[|·\-–—,:]*\s*\b\d+(?:\.\d+)?\s*(?:\+\s*)?[-\s]?(?:hours?|hrs?|minutes?|mins?)\b(?:\s*long)?\s*[\)\]]?", re.I)

def get(url, timeout=20, tries=3):
    last = None
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()
        except Exception as ex:
            last = ex
            if i + 1 < tries:
                time.sleep(1 + i)
    raise last

def clean_title(t):
    t = DUR.sub(" ", t)
    t = re.sub(r"\s{2,}", " ", t).strip(" -–—|·:,")
    return t.strip()

def _ts(iso):
    """Aware UTC datetime from an ISO string with any offset (feed: +00:00, pages: -05:00).
    Comparing the raw strings sorted mixed offsets wrongly; always compare real instants."""
    try:
        d = datetime.datetime.fromisoformat(str(iso).strip().replace("Z", "+00:00"))
    except Exception:
        return datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)
    if d.tzinfo is None:
        d = d.replace(tzinfo=datetime.timezone.utc)
    return d.astimezone(datetime.timezone.utc)

def apply_replacements(entries, repl):
    """Re-uploads never count as new episodes (15 Dec 2026, Windsor re-voice flipped the hero off Two-Sleep).
    A video listed in replacements.json takes the ORIGINAL release time of the episode it replaced, and the old
    superseded ids are dropped. Videos not in the map keep their own date, so a genuinely new episode still wins."""
    old = episode_lists.superseded_ids(repl)
    return [(v, t, episode_lists.original_publish(v, p, repl)) for v, t, p in entries if v not in old]

def newest(entries):
    """Newest public long episode by YouTube publish date, not playlist/feed order.
    Playlist RSS can leave an older episode first (Baghdad stayed above Sultan on 9 Nov 2026)."""
    if not entries:
        return None, None
    vid, title, _pub = max(entries, key=lambda x: _ts(x[2]))
    return vid, title

def merge_candidates(feed_entries, page_entries):
    """Union by video id. The playlist feed is NOT the source of truth for "is this episode live": a new
    episode only shows up there after playlist_sync adds it (Victorian Signal Box was public and had its
    page live for hours but was missing from the Full Episodes playlist, so the hero stayed on Orient
    Express, 13 Dec 2026). Pages already on the site (released only after the video is public, and
    oEmbed-checked) count too. The feed's own publish time wins when both know a video."""
    out = {v: (v, t, p) for v, t, p in page_entries}
    for v, t, p in feed_entries:
        out[v] = (v, t, p)
    return list(out.values())

def pick():
    feed = all_public()
    entries = merge_candidates(feed, from_episode_pages(skip_ids={e[0] for e in feed}, limit=6))
    return newest(apply_replacements(entries, episode_lists.load_replacements(ROOT)))

EPS_RX = re.compile(r'(<section aria-labelledby="h-latest">\s*<h2 id="h-latest">[^<]*</h2>\s*<ul class="eps">)(.*?)(</ul>)', re.S)

def all_public():
    """Every usable feed entry: [(vid, title, published_iso)], in feed order."""
    root = ET.fromstring(get(FEED))
    out = []
    for e in root.findall("a:entry", NS):
        vid = e.findtext("yt:videoId", namespaces=NS)
        title = e.findtext("a:title", namespaces=NS) or ""
        pub = e.findtext("a:published", namespaces=NS) or ""
        if not vid or not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) or not pub:
            continue
        try:
            o = json.loads(get(f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={vid}&format=json"))
        except Exception as ex:
            print(f"skip {vid}: oEmbed failed ({ex})"); continue
        if int(o.get("height") or 0) > int(o.get("width") or 1):
            print(f"skip {vid}: portrait (Short)"); continue
        out.append((vid, clean_title(o.get("title") or title), pub))
    return out

def episode_pages():
    """{video id: (slug, seconds or None)} from the episode pages already in the repo."""
    res = {}
    d = os.path.join(ROOT, "episodes")
    for slug in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        f = os.path.join(d, slug, "index.html")
        if not os.path.isfile(f):
            continue
        t = open(f, encoding="utf-8").read()
        m = re.search(r"youtube-nocookie\.com/embed/([A-Za-z0-9_-]{11})", t)
        if not m:
            continue
        sec = None
        dm = re.search(r'"duration":\s*"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?"', t)
        if dm:
            sec = int(dm.group(1) or 0) * 3600 + int(dm.group(2) or 0) * 60 + int(dm.group(3) or 0)
        res[m.group(1)] = (slug, sec)
    return res

def from_episode_pages(skip_ids=(), limit=None):
    """Public long episodes already on the site, dated from each page's VideoObject uploadDate and
    confirmed public by oEmbed. skip_ids = videos already known from the feed; limit = only check the
    newest N pages (keeps the hourly run to a few oEmbed calls)."""
    cand = []
    d = os.path.join(ROOT, "episodes")
    for slug in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        f = os.path.join(d, slug, "index.html")
        if not os.path.isfile(f):
            continue
        html_t = open(f, encoding="utf-8").read()
        if re.search(r'<meta\s+name=["\']robots["\'][^>]*noindex', html_t, re.I):
            continue
        m = re.search(r"youtube-nocookie\.com/embed/([A-Za-z0-9_-]{11})", html_t)
        um = re.search(r'"uploadDate":\s*"([^"]+)"', html_t)
        if not m or not um or m.group(1) in skip_ids:
            continue
        cand.append((m.group(1), um.group(1)))
    repl = episode_lists.load_replacements(ROOT)
    cand.sort(key=lambda x: _ts(episode_lists.original_publish(x[0], x[1], repl)), reverse=True)
    out = []
    for vid, up in (cand[:limit] if limit else cand):
        try:
            o = json.loads(get(f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={vid}&format=json"))
        except Exception as ex:
            print(f"skip {vid}: oEmbed failed ({ex})"); continue
        if int(o.get("height") or 0) > int(o.get("width") or 1):
            print(f"skip {vid}: portrait (Short)"); continue
        out.append((vid, clean_title(o.get("title") or vid), up))
    return out

def human(sec):
    m = (sec + 30) // 60  # nearest minute, as the list has always shown
    return f"{m // 60} hr {m % 60} min" if m >= 60 else f"{m} min"

def thumb320(vid):
    out = os.path.join(ROOT, "img", "yt", f"{vid}-320.webp")
    if os.path.exists(out):
        return True
    try:
        from PIL import Image
        src = os.path.join(ROOT, "img", "yt", f"{vid}.webp")
        im = Image.open(src).convert("RGB") if os.path.exists(src) else None
        if im is None:
            for name in ("maxresdefault", "sddefault", "hqdefault"):
                try:
                    im = Image.open(io.BytesIO(get(f"https://i.ytimg.com/vi/{vid}/{name}.jpg"))).convert("RGB")
                except Exception:
                    continue
                if im.width >= 400:
                    break
                im = None
        if im is None:
            return False
        w, h = im.size
        th = int(w * 9 / 16)
        im = im.crop((0, (h - th) // 2, w, (h - th) // 2 + th)).resize((320, 180), Image.LANCZOS)
        im.save(out, "WEBP", quality=80, method=6)
        return True
    except Exception as ex:
        print(f"thumb320 {vid} failed: {ex}"); return False

def eps_list(entries):
    pages = episode_pages()
    items = []
    for vid, title, pub in sorted(entries, key=lambda x: x[2], reverse=True):
        if not thumb320(vid):
            print(f"list skip {vid}: no thumbnail"); continue
        slug, sec = pages.get(vid, (None, None))
        href = f"/episodes/{slug}/" if slug else f"https://www.youtube.com/watch?v={vid}&amp;list={PLAYLIST}"
        t = html.escape(title.replace(" | History for Sleep", "").strip(), quote=False)
        small = f"<small>{human(sec)}</small>" if sec else ""
        items.append(f'<li><a href="{href}"><img src="/img/yt/{vid}-320.webp" alt="" loading="lazy" width="96" height="54"><span class="t">{t}{small}</span></a></li>')
    return "".join(items)

def thumb(vid):
    out = os.path.join(ROOT, "img", "yt", f"{vid}.webp")
    if os.path.exists(out):
        return
    from PIL import Image
    for name in ("maxresdefault", "sddefault", "hqdefault"):
        try:
            im = Image.open(io.BytesIO(get(f"https://i.ytimg.com/vi/{vid}/{name}.jpg"))).convert("RGB")
        except Exception:
            continue
        if im.width < 400:
            continue
        w, h = im.size  # crop to 16:9 (sd/hq have letterbox bars), then 960x540
        th = int(w * 9 / 16)
        im = im.crop((0, (h - th) // 2, w, (h - th) // 2 + th)).resize((960, 540), Image.LANCZOS)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        im.save(out, "WEBP", quality=82, method=6)
        return
    raise RuntimeError("no thumbnail")

def block(vid, title):
    t = html.escape(title, quote=True)
    watch = f"https://www.youtube.com/watch?v={vid}&amp;list={PLAYLIST}"
    return (
        '<!--LATEST:START-->\n'
        f'<div class="vid hero-vid"><button type="button" class="yt" aria-label="Play: {t}" onclick="var t=this.nextElementSibling;this.parentNode.replaceChild(t.content.cloneNode(true),this);t.remove()"><img src="/img/yt/{vid}.webp" alt="" width="960" height="540" decoding="async" fetchpriority="high"><span class="yt-play" aria-hidden="true"></span></button><template><iframe src="https://www.youtube-nocookie.com/embed/{vid}?rel=0&amp;autoplay=1" title="{t}" allow="autoplay; accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe></template></div>\n'
        f'<p class="vid-title"><a href="{watch}">{t}</a></p>\n'
        f'<p class="play"><a class="btn big" href="{watch}"><span class="tri" aria-hidden="true"></span>Watch on YouTube</a></p>\n'
        '<!--LATEST:END-->'
    )

def main():
    feed = []
    try:
        feed = all_public()
    except Exception as ex:
        print(f"playlist feed failed ({ex}); using episode pages only")
    try:
        pages = from_episode_pages(skip_ids={e[0] for e in feed}, limit=6)
    except Exception as ex2:
        print(f"episode-page check failed ({ex2})"); pages = []
    entries = apply_replacements(merge_candidates(feed, pages), episode_lists.load_replacements(ROOT))
    if not entries:
        print("UNCHANGED (feed and episode pages both gave nothing)"); return
    vid, title = newest(entries)
    if not vid:
        print("UNCHANGED (no usable entry)"); return
    s = open(INDEX, encoding="utf-8").read()
    m = re.search(r"<!--LATEST:START-->.*?<!--LATEST:END-->", s, re.S)
    if not m:
        print("UNCHANGED (markers missing)"); sys.exit(1)
    new = block(vid, title)
    s2 = s
    if m.group(0) != new:
        try:
            thumb(vid)
        except Exception as ex:
            print(f"UNCHANGED (thumbnail failed: {ex})"); return
        s2 = s[:m.start()] + new + s[m.end():]
    # Homepage "Latest episodes" (6 + All episodes) and /episodes/ hub, rebuilt from every
    # indexable episode page in the repo so a newly released page cannot be missed the way
    # Hampton Court Kitchens was (page went live, hub was never rewritten).
    try:
        eps = episode_lists.collect_episodes(ROOT)
        items = episode_lists.home_items_html(eps, 6)
        if items.count("<li>") >= 3:
            s2 = episode_lists.patch_homepage(s2, items)
        else:
            print("list not updated (fewer than 3 episode pages)")
        hub_p = os.path.join(ROOT, "episodes", "index.html")
        if os.path.isfile(hub_p):
            hub = open(hub_p, encoding="utf-8").read()
            new_hub = episode_lists.rebuild_episodes_hub(hub, ROOT, eps)
            if new_hub != hub:
                open(hub_p, "w", encoding="utf-8").write(new_hub)
                print("hub updated", len(eps), "episodes")
    except Exception as ex:
        print(f"list not updated ({ex})")
    if s2 == s:
        print(f"UNCHANGED {vid}"); return
    open(INDEX, "w", encoding="utf-8").write(s2)
    json.dump({"id": vid, "title": title, "url": f"https://www.youtube.com/watch?v={vid}&list={PLAYLIST}"},
              open(LATEST_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"CHANGED {vid} {title}")

if __name__ == "__main__":
    main()
