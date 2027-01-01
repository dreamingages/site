#!/usr/bin/env python3
"""Ensure every /episodes/<slug>/ page has the shared Organization + PodcastSeries block,
PodcastEpisode markup, collection/topic links and the current episode count. Idempotent.
Run after build_hubs.py and build_intent_hubs.py. Standard library only.
Usage: python3 .github/scripts/build_episode_entities.py [SITE_ROOT]"""
import html, json, re, glob, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE.parent.parent
SITE = "https://dreamingages.com"
E = html.escape

SAMEAS = [
 "https://www.youtube.com/@DreamingAgesHistory",
 "https://www.youtube.com/channel/UCRoBQ_AuqMw7tudZanhbpEQ",
 "https://music.youtube.com/playlist?list=PLDM7cZSRUIeE",
 "https://open.spotify.com/show/1yXCmMATNP3JGeYehVtYCt",
 "https://podcasts.apple.com/us/podcast/dreaming-ages-history-sleep-stories-from-the-past/id6819722484",
 "https://podcasts.apple.com/podcast/id6819722484",
 "https://music.amazon.com/podcasts/86d2f63c-44af-456c-adee-a1d5977c7610/dreaming-ages-history",
 "https://www.podchaser.com/podcasts/dreaming-ages-history-for-slee-6641836",
 "https://www.podchaser.com/podcasts/dreaming-ages-history-sleep-st-6641836",
 "https://www.deezer.com/show/1003927291",
 "https://tunein.com/podcasts/History-Podcasts/Dreaming-Ages-History-for-Sleep---Bedtime-Stories-from-the-Past-p4887330/",
 "https://www.listennotes.com/podcasts/dreaming-ages-history-sleep-stories-from--VHDN8n3dYS/",
 "https://www.iheart.com/podcast/1333-dreaming-ages-history-sle-347582711/",
 "https://pocketcasts.com/podcast/dreaming-ages-history-sleep-stories-from-the-past/477afa40-a5f4-013f-a6b9-0afff49f3561",
 "https://castbox.fm/channel/Dreaming-Ages-History%3A-Sleep-Stories-from-the-Past-id7447970",
 "https://www.audible.com/podcast/Dreaming-Ages-History-Sleep-Stories-from-the-Past/B0HM4DZ6YM",
 "https://podcastaddict.com/podcast/dreaming-ages-history-sleep-stories-from-the-past/7453213",
 "https://www.pinterest.com/dreamingageshistory/",
 "https://buymeacoffee.com/dreamingages",
]
RSS = "https://anchor.fm/s/1182cd9b8/podcast/rss"
ORG = {"@type": "Organization", "@id": SITE + "/#org", "name": "Dreaming Ages", "alternateName": "Dreaming Ages History",
       "url": SITE + "/", "email": "hello@dreamingages.com",
       "logo": {"@type": "ImageObject", "url": SITE + "/img/logo_dusk_circle_256.webp", "width": 256, "height": 256},
       "sameAs": SAMEAS}
PODCAST = {"@type": "PodcastSeries", "@id": SITE + "/#podcast", "name": "Dreaming Ages History",
           "alternateName": "Dreaming Ages: History for Sleep",
           "description": "Calm, researched history stories made for sleep: one to three hours long, single gentle narrator, no mid-video ads, and free printable companion guides.",
           "url": SITE + "/", "webFeed": RSS, "inLanguage": "en",
           "author": {"@id": SITE + "/#org"}, "publisher": {"@id": SITE + "/#org"},
           "sameAs": SAMEAS + [RSS]}

def ld(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(", ", ": ")).replace("</", "<\\/")

ENTITY_START, ENTITY_END = "<!--DA-ENTITY:START-->", "<!--DA-ENTITY:END-->"
ENTITY_BLOCK = ENTITY_START + '<script type="application/ld+json">' + ld({"@context": "https://schema.org", "@graph": [ORG, PODCAST]}) + "</script>" + ENTITY_END + "\n"
ENTITY_RX = re.compile(re.escape(ENTITY_START) + r".*?" + re.escape(ENTITY_END) + r"\n?", re.S)
LD_RX = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)

ORG_NAMES = {"Dreaming Ages", "Dreaming Ages History"}

def is_da_org(x):
    return isinstance(x, dict) and x.get("@type") == "Organization" and (x.get("name") in ORG_NAMES or x.get("@id") == SITE + "/#org")

def fix_node(x, stats):
    """Normalise DA Organization nodes and existing PodcastSeries nodes in place."""
    if isinstance(x, dict):
        if is_da_org(x):
            x.clear(); x.update(json.loads(json.dumps(ORG))); stats["org"] += 1
            return
        if x.get("@type") == "PodcastSeries" and x.get("@id") == SITE + "/#podcast":
            x.clear(); x.update(json.loads(json.dumps(PODCAST))); stats["ps"] += 1
            return
        for v in list(x.values()):
            fix_node(v, stats)
    elif isinstance(x, list):
        for v in x:
            fix_node(v, stats)

def process_ld(s, stats, episode_url=None):
    blocks = list(LD_RX.finditer(s))
    out = []
    last = 0
    inserted_episode = False
    for m in blocks:
        out.append(s[last:m.start()])
        d = json.loads(m.group(2))
        fix_node(d, stats)
        if episode_url and not inserted_episode and d.get("@type") == "VideoObject":
            d["@id"] = episode_url + "#video"
            d["publisher"] = {"@id": SITE + "/#org"}
            d["creator"] = {"@id": SITE + "/#org"}
            pe = {"@context": "https://schema.org", "@type": "PodcastEpisode", "@id": episode_url + "#podcastepisode",
                  "url": episode_url, "name": d.get("name"), "description": d.get("description"),
                  "datePublished": d.get("uploadDate"), "timeRequired": d.get("duration"), "inLanguage": "en",
                  "partOfSeries": {"@id": SITE + "/#podcast"},
                  "associatedMedia": {"@type": "VideoObject", "@id": episode_url + "#video"},
                  "publisher": {"@id": SITE + "/#org"}}
            pe = {k: v for k, v in pe.items() if v is not None}
            out.append(m.group(1) + ld(d) + m.group(3))
            out.append('\n<script type="application/ld+json">' + ld(pe) + "</script>")
            inserted_episode = True
            stats["pe"] += 1
        else:
            out.append(m.group(1) + ld(d) + m.group(3))
        last = m.end()
    out.append(s[last:])
    return "".join(out)

def add_entity(s):
    s = ENTITY_RX.sub(lambda _: "", s)
    i = s.find("</head>")
    assert i > 0
    return s[:i] + ENTITY_BLOCK + s[i:]

# ---------- episode hub links ----------
HUBS = ["ancient-history-for-sleep", "medieval-history-for-sleep", "victorian-history-for-sleep", "world-history-for-sleep", "cozy-winter-history-stories"]
HUB_LABEL = {"ancient-history-for-sleep": "Ancient history for sleep", "medieval-history-for-sleep": "Medieval history for sleep",
             "victorian-history-for-sleep": "Victorian history for sleep", "world-history-for-sleep": "World history for sleep",
             "cozy-winter-history-stories": "Cozy winter history stories"}
members = {h: set(re.findall(r'href="/episodes/([^/"]+)/"', (ROOT / h / "index.html").read_text())) for h in HUBS}
TOTAL = len(glob.glob(str(ROOT / "episodes/*/index.html")))
LINK_START, LINK_END = "<!--DA-HUBLINKS:START-->", "<!--DA-HUBLINKS:END-->"
LINK_RX = re.compile(r"\n?" + re.escape(LINK_START) + r".*?" + re.escape(LINK_END), re.S)

def hub_links_block(slug):
    parts = [f'<a href="/{h}/">{HUB_LABEL[h]}</a>' for h in HUBS if slug in members[h]]
    parts += ['<a href="/history-for-sleep/">History for sleep</a>',
              '<a href="/history-podcasts-for-sleep/">History podcasts for sleep</a>',
              '<a href="/bedtime-history-stories/">Bedtime history stories for adults</a>']
    return ("\n" + LINK_START + '<p class="small da-hub-links">More collections: ' + " · ".join(parts)
            + ' · <a href="/sleep/">Free printable companion guides</a></p>' + LINK_END)

def add_episode_links(s, slug, stats):
    s = LINK_RX.sub(lambda _: "", s)
    block = hub_links_block(slug)
    if 'id="related-heading"' in s:
        i = s.find('id="related-heading"')
        j = s.find("</section>", i)
        s = s[:j] + block.lstrip("\n") + "\n" + s[j:]
    elif "More calm history for sleep" in s:
        i = s.find("More calm history for sleep")
        j = s.find("</ul>", i) + len("</ul>")
        s = s[:j] + block + s[j:]
    else:
        stats["nolink"].append(slug); return s
    stats["links"] += 1
    return s

def is_shared_graph(d):
    if not isinstance(d, dict) or not isinstance(d.get("@graph"), list):
        return False
    ids = {x.get("@id") for x in d["@graph"] if isinstance(x, dict)}
    return SITE + "/#org" in ids and SITE + "/#podcast" in ids

def ensure_episode(original, slug):
    url = f"{SITE}/episodes/{slug}/"
    s = ENTITY_RX.sub(lambda _: "", original)
    stats = {"org": 0, "ps": 0, "pe": 0, "links": 0, "nolink": []}

    # Drop previous episode and shared-entity blocks, including graph data carried over by the template.
    def strip(m):
        try:
            d = json.loads(m.group(2))
        except ValueError as ex:
            raise ValueError(f"episodes/{slug}/index.html: invalid JSON-LD: {ex}") from ex
        if not isinstance(d, dict):
            raise ValueError(f"episodes/{slug}/index.html: JSON-LD is not an object")
        if is_shared_graph(d) or (d.get("@type") == "PodcastEpisode" and d.get("@id") == url + "#podcastepisode"):
            return "\x00"
        return m.group(0)


    out, last = [], 0
    for m in LD_RX.finditer(s):
        out.append(s[last:m.start()])
        last = m.end()
        result = strip(m)
        if result != "\x00":
            out.append(result)
            continue
        d = json.loads(m.group(2))
        if is_shared_graph(d):
            if s[last:last + 1] == "\n":
                last += 1
        else:
            if out[-1].endswith("\n"):
                out[-1] = out[-1][:-1]
            elif s[last:last + 1] == "\n":
                last += 1
    out.append(s[last:])
    s = "".join(out)

    s = process_ld(s, stats, episode_url=url)
    s = add_entity(s)
    s = add_episode_links(s, slug, stats)
    if stats["nolink"]:
        j = s.rfind("</article>")
        if j < 0: j = s.rfind("</main>")
        if j < 0: j = s.rfind("</body>")
        if j < 0:
            raise ValueError(f"episodes/{slug}/index.html: no place for collection links")
        s = s[:j] + hub_links_block(slug).lstrip("\n") + "\n" + s[j:]
    s = re.sub(r"Browse all \d+ sleep stories", f"Browse all {TOTAL} sleep stories", s)
    return s

def main():
    changed = 0
    files = sorted(glob.glob(str(ROOT / "episodes" / "*" / "index.html")))
    pending = []
    for f in files:
        p = Path(f)
        original = p.read_text(encoding="utf-8")
        new = ensure_episode(original, p.parent.name)
        from build_nav import apply as apply_site_nav
        new = apply_site_nav(p.relative_to(ROOT).as_posix(), new)
        if new != original:
            pending.append((p, new))
    for p, new in pending:
        p.write_text(new, encoding="utf-8")
        changed += 1
        print("CHANGED", p.relative_to(ROOT).as_posix())
    print(f"episode entities: {len(files)} pages checked, {changed} changed")

if __name__ == "__main__":
    main()
