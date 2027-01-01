#!/usr/bin/env python3
"""Build the 3 search-intent hub pages on dreamingages.com (24 Dec 2026, Google organic SEO sprint, phase 2):
  /history-podcasts-for-sleep/  /relaxing-history-documentaries/  /cozy-winter-history-stories/
Deterministic: same episodes in -> same bytes out (no clock).
Episodes = the live, indexable /episodes/<slug>/ pages only (build_hubs.load_eps -> build_llms.load -> episode_lists.collect_episodes),
i.e. exactly the public videos the site lists; removed/unlisted videos have no page, scheduled episodes have no page yet, and
build_hubs.REMOVED_IDS is a second guard. Membership rules are below (podcasts: curated starters + newest; documentaries: every live
episode of about 1-2 hours; winter: curated snow/hearth/Christmas list, topped up from the Winter Hearth mood pillar).
Look & head assets are copied from the live /history-for-sleep/ page (same template as the 4 era hubs, build_hubs.py).
Also keeps the "Browse by mood & format" link block (between THEMES markers) on the home page, /episodes/, /history-for-sleep/,
/bedtime-history-stories/ and the 4 era hub pages, so the pages stay linked after every rebuild.
Run from anywhere: python3 .github/scripts/build_intent_hubs.py [--check]   (prints CHANGED/UNCHANGED). Standard library only."""
import html, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
import build_hubs as H
import build_llms as B

SITE = H.SITE
SUB = H.SUB
SPOTIFY = B.SPOTIFY
APPLE = B.APPLE
AMAZON = B.AMAZON
YT = B.YT
RSS = "https://anchor.fm/s/1182cd9b8/podcast/rss"
# 25 Dec 2026 (Ian approved checking sameAs): the full profile list, same as the homepage Organization sameAs,
# plus Pinterest, TuneIn (canonical live listing) and Buy Me a Coffee. Reddit is not included (not confirmed).
SAMEAS_FULL = ["https://www.youtube.com/@DreamingAgesHistory", "https://www.youtube.com/channel/UCRoBQ_AuqMw7tudZanhbpEQ", "https://music.youtube.com/playlist?list=PLDM7cZSRUIeE", "https://open.spotify.com/show/1yXCmMATNP3JGeYehVtYCt", "https://podcasts.apple.com/us/podcast/dreaming-ages-history-sleep-stories-from-the-past/id6819722484", "https://music.amazon.com/podcasts/86d2f63c-44af-456c-adee-a1d5977c7610/dreaming-ages-history", "https://www.listennotes.com/podcasts/dreaming-ages-history-sleep-stories-from--VHDN8n3dYS/", "https://www.iheart.com/podcast/1333-dreaming-ages-history-sle-347582711/", "https://pocketcasts.com/podcast/dreaming-ages-history-sleep-stories-from-the-past/477afa40-a5f4-013f-a6b9-0afff49f3561", "https://castbox.fm/channel/Dreaming-Ages-History%3A-Sleep-Stories-from-the-Past-id7447970", "https://www.podchaser.com/podcasts/dreaming-ages-history-sleep-st-6641836", "https://www.audible.com/podcast/Dreaming-Ages-History-Sleep-Stories-from-the-Past/B0HM4DZ6YM", "https://podcastaddict.com/podcast/dreaming-ages-history-sleep-stories-from-the-past/7453213", "https://www.pinterest.com/dreamingageshistory/", "https://tunein.com/podcasts/History-Podcasts/Dreaming-Ages-History-for-Sleep---Bedtime-Stories-from-the-Past-p4887330/", "https://buymeacoffee.com/dreamingages"]
E = html.escape

# catalog gaps (24 Dec 2026): place/year for the two newest episodes, not yet in llms_catalog.json
PLACE_FIX = {"versailles-1709": ("Versailles", 1709), "german-christmas-1886": ("Seiffen, Saxony", 1886)}

PODCAST_STARTERS = ["mesopotamia", "vindolanda", "byzantium", "mont-saint-michel-1228", "the-onsen-inn-with-no-electricity",
                    "highland-sleeper-1890", "snowbound-coaching-inn-1795", "big-freeze-1963", "versailles-1709", "german-christmas-1886"]
WINTER = ["yule-890-anglo-saxon", "mont-saint-michel-1228", "castle-winter", "hampton-court-kitchens", "two-sleep", "versailles-1709",
          "new-england-farmhouse-1717", "highland-croft-winter-night", "snowbound-coaching-inn-1795", "great-st-bernard-hospice-1810",
          "tower-of-london", "lighthouse-1843", "victorian-london-christmas-1843", "windsor-christmas-1848", "the-great-blizzard-of-1888",
          "highland-sleeper-1890", "victorian-signal-box-1895", "biltmore-christmas-eve-1895", "the-onsen-inn-with-no-electricity",
          "edwardian-bookshop-1906", "german-christmas-1886", "orient-express-winter", "big-freeze-1963"]

def plural(n, word="episode"):
    return H.plural(n, word)

def year_of(x):
    if x["slug"] in PLACE_FIX: return PLACE_FIX[x["slug"]][1]
    return x["year"]

def place_of(x):
    if x["slug"] in PLACE_FIX: return PLACE_FIX[x["slug"]][0]
    return x["place"]

def thumb_of(x):
    return f"https://i.ytimg.com/vi/{x['vid']}/mqdefault.jpg"

def oldest_first(xs):
    return sorted(xs, key=lambda x: (year_of(x) if year_of(x) is not None else 9999, x["slug"]))

def members_for(kind, eps):
    by = {x["slug"]: x for x in eps}
    if kind == "podcasts":
        picked = [by[s] for s in PODCAST_STARTERS if s in by]
        rest = sorted([x for x in eps if x not in picked], key=lambda x: (x["upload"], x["slug"]), reverse=True)
        return picked + rest[:max(0, 10 - len(picked))]
    if kind == "documentaries":
        return oldest_first([x for x in eps if x.get("seconds") and x["seconds"] <= 2 * 3600 + 60])
    if kind == "winter":
        picked = [by[s] for s in WINTER if s in by]
        extra = [x for x in eps if x["pillar"] == "Winter Hearth" and x not in picked and x["slug"] != "vindolanda"]
        return oldest_first(picked + extra)
    raise ValueError(kind)

def card(x):
    setting = " · ".join(b for b in (H.cap(place_of(x)), H.year_text(year_of(x)), H.dur_words(x)) if b)
    summ = H.sentences(x["lead"], 2)
    return (f'<li class="hub-ep ih-ep"><a class="ih-thumb" href="/episodes/{x["slug"]}/" tabindex="-1" aria-hidden="true">'
            f'<img src="{thumb_of(x)}" alt="" loading="lazy" width="320" height="180"></a><div class="ih-body">'
            f'<h3><a href="/episodes/{x["slug"]}/">{E(x["title"])}</a></h3>'
            f'<p class="hub-meta">{E(setting)}</p>'
            + (f'<p class="hub-sum">{E(summ)}</p>' if summ else "")
            + f'<p class="hub-links"><a href="/episodes/{x["slug"]}/">Episode page</a> · '
              f'<a href="https://www.youtube.com/watch?v={x["vid"]}" target="_blank" rel="noopener">Watch on YouTube</a>'
            + (f' · <a href="{x["reading"].replace(SITE, "")}">Reading list</a>' if x["reading"] else "")
            + H.article_link(x["slug"])   # 24 Dec 2026: illustrated article link (build_hubs.article_link)
            + "</p></div></li>")

INTENT_CSS = """<style id="da-intent-css">
.ih-list{list-style:none;padding:0;margin:0;display:grid;gap:14px}
.ih-ep{display:grid;grid-template-columns:200px 1fr;gap:16px;align-items:start}
.ih-thumb{display:block;border-radius:10px;overflow:hidden;line-height:0}
.ih-thumb img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;background:#0b1022}
.ih-body{min-width:0}
@media (max-width:600px){.ih-ep{grid-template-columns:1fr;gap:10px}}
.ih-listen{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.ih-listen li{background:var(--card);border:1px solid rgba(198,203,226,.14);border-radius:16px;padding:14px 16px}
.ih-listen b{display:block;margin:0 0 4px}
.ih-listen span{display:block;color:var(--soft);font-size:.93rem;line-height:1.55}
@media (max-width:600px){.ih-listen{grid-template-columns:1fr}}
.da-themes{margin-top:6px}
</style>"""

PAGES = [
 {
  "slug": "history-podcasts-for-sleep", "kind": "podcasts", "nav": "History podcasts for sleep",
  "title": "Best History Podcasts to Fall Asleep To · Calm History Podcast for Sleep · Dreaming Ages",
  "og_title": "Best History Podcasts to Fall Asleep To · Dreaming Ages",
  "h1": "History Podcasts for Sleep",
  "crumb": "History podcasts for sleep",
  "description": "The best history podcasts to fall asleep to are long, calm and free of sudden ads. Dreaming Ages is a history podcast for sleep with one steady narrator and episodes of one to three hours, free on Spotify, Apple Podcasts and YouTube.",
  "tagline": "A good history podcast to fall asleep to is long, steady and quiet. Dreaming Ages is a calm history podcast for sleep: {n} starter episodes below, {total} live episodes in all, one steady narrator and no mid-video ads.",
  "about_h": "What is a good history podcast for sleep?",
  "intro": [
   "A good history podcast for sleep is long, steady and calm: one quiet voice, no sudden music, no ad breaks in the middle of the night, and a story that is interesting enough to follow but never tense. Dreaming Ages History is a sleep history podcast built exactly that way. Each episode spends one slow evening in a real historical place, from clay-lamp streets in ancient Mesopotamia to a snowbound coaching inn in 1795, told at an unhurried pace.",
   "Every Dreaming Ages episode is published as a podcast episode as well as a video, so you can listen with the screen off in Spotify, Apple Podcasts, Amazon Music or any app that accepts an RSS feed. Episodes run between one and three hours, and newer releases are around three hours, so the story does not end just as you are drifting off. There are {total} live episodes today, all free."],
  "listen": True,
  "list_h": "Starter episodes from the sleep history podcast",
  "list_sub": "{n} good places to begin, from ancient cities to snowy winter nights.",
  "list_name": "Starter episodes of the Dreaming Ages history podcast for sleep",
  "order_note": "starters first, then the newest episodes",
  "faq_h": "Questions about history podcasts for sleep",
  "faq": [
   ("What makes a history podcast good to fall asleep to?", "Look for episodes that run for hours, keep one quiet narrator, and never break the night with ads or sudden music. Dreaming Ages is made that way, with researched episodes of one to three hours on Spotify, Apple Podcasts, Amazon Music and YouTube."),
   ("Where can I listen to the Dreaming Ages history podcast?", "Dreaming Ages History is free on Spotify, Apple Podcasts, Amazon Music and YouTube, and in any podcast app that accepts an RSS feed (anchor.fm/s/1182cd9b8/podcast/rss). It is also listed in directories such as Pocket Casts, Castbox, Podchaser and iHeartRadio."),
   ("Is there a calm history podcast to fall asleep to with no ads?", "Yes. Dreaming Ages episodes are built without mid-video ad breaks, loud music stings or sudden sound effects, and each one is read by a single steady narrator."),
   ("How long are the sleep history podcast episodes?", "Episodes run between one and three hours, and newer releases are around three hours, so you can fall asleep without the audio ending early."),
   ("Can I listen with the screen off?", "Yes. On Spotify, Apple Podcasts and other podcast apps the episodes play as audio, so you can put the phone face down or set a sleep timer in your app."),
   ("Is the narration human or AI?", "Narration is AI-generated text-to-speech, chosen for an even, unhurried pace. We disclose this openly on every episode and page."),
   ("Are there free guides to go with the podcast?", "Yes. Every episode has a free printable Companion Guide PDF with maps, timelines, key people and further reading, available from dreamingages.com/sleep/.")],
 },
 {
  "slug": "relaxing-history-documentaries", "kind": "documentaries", "nav": "Relaxing history documentaries",
  "title": "Relaxing History Documentaries for Sleep · Calm & Slow · Dreaming Ages",
  "og_title": "Relaxing History Documentaries for Sleep · Dreaming Ages",
  "h1": "Relaxing History Documentaries for Sleep",
  "crumb": "Relaxing history documentaries",
  "description": "Relaxing history documentaries for sleep: {n} calm, slow narrated history films of about one to two hours, with gentle pacing, no mid-video ads and free printable companion guides.",
  "tagline": "{n} calm, slow-paced narrated history documentaries of about one to two hours, with a single quiet narrator and no mid-video ads.",
  "about_h": "What makes a history documentary relaxing?",
  "intro": [
   "A relaxing history documentary is less about battles and dates and more about how people lived: lamplit streets, workshops, canals, kitchens and harbours, shown slowly and explained in a calm voice. Dreaming Ages makes slow history documentaries for sleep in this spirit. Each one follows a single place and night, or a long, gentle journey through an era, with soft, slow-moving images and no cliff-hangers.",
   "This page gathers the {n} live Dreaming Ages documentaries that run about one to two hours, from the Ice Age and ancient Greece to medieval Paris and the canals of Venice. They suit evenings when you want a shorter watch, or a calm history documentary to play while you wind down. Newer Dreaming Ages episodes run closer to three hours; you can find all {total} live episodes on the episodes page."],
  "listen": False,
  "list_h": "Calm history documentaries of about one to two hours",
  "list_sub": "{n} documentaries, oldest setting first.",
  "list_name": "Relaxing history documentaries for sleep, about one to two hours long",
  "order_note": "listed oldest setting first",
  "faq_h": "Questions about relaxing history documentaries",
  "faq": [
   ("Are there boring history documentaries to sleep to?", "If by boring you mean calm, slow and free of suspense, yes. Dreaming Ages documentaries are deliberately gentle: one steady narrator, quiet music, slow images and no dramatic twists, so they are easy to drift off to."),
   ("How long are these relaxing history documentaries?", "The documentaries on this page run from about 54 minutes to just under two hours. Newer Dreaming Ages episodes are around three hours, and all {total} live episodes are listed on the episodes page."),
   ("Are these real documentary films with actors or archive footage?", "No. They are narrated history films with slow, photographic-style images that are AI-generated artistic impressions, not archive footage. The history itself is researched from published sources, listed on each episode page."),
   ("Can I listen to them like a podcast?", "Yes. Every episode is also on Spotify, Apple Podcasts and Amazon Music, so you can listen with the screen off."),
   ("Are there ads in the middle?", "No. Dreaming Ages episodes are built without mid-video ad breaks, loud music stings or sudden sound effects."),
   ("Is there a printable guide for each documentary?", "Yes. Every episode has a free printable Companion Guide PDF with maps, timelines, key people and further reading, at dreamingages.com/sleep/.")],
 },
 {
  "slug": "cozy-winter-history-stories", "kind": "winter", "nav": "Cozy winter history stories",
  "title": "Cozy Winter History Stories for Sleep · Snowy Bedtime Tales · Dreaming Ages",
  "og_title": "Cozy Winter History Stories for Sleep · Dreaming Ages",
  "h1": "Cozy Winter History Stories for Sleep",
  "crumb": "Cozy winter history stories",
  "description": "Cozy winter history stories for sleep: {n} calm, snowy bedtime stories set in firelit halls, snowbound inns, winter castles and Christmas Eve kitchens, with no mid-video ads and free printable guides.",
  "tagline": "{n} calm, snowy historical bedtime stories, from an Anglo-Saxon Yule hall to Britain's Big Freeze of 1963, with a single quiet narrator and no mid-video ads.",
  "about_h": "Why winter history stories are so cozy",
  "intro": [
   "Cozy winter history stories put you somewhere warm while the snow falls outside: a hearth fire in a timber hall, a coaching inn with the coaches stuck in the yard, a croft house with the cattle under the same roof, or a Christmas Eve kitchen. Dreaming Ages tells these winter nights slowly, following the ordinary work of keeping warm, cooking, and settling down to sleep.",
   "This collection gathers {n} live Dreaming Ages winter episodes, from the Twelve Nights of Yule in Anglo-Saxon England (around 890) to a snowed-in family in Britain's Big Freeze of 1963, including snowbound farmhouses, Alpine hospices, Victorian Christmas Eves and a Japanese hot-spring inn in the snow. Every episode is free on YouTube, Spotify and podcast apps, and comes with a free printable Companion Guide PDF."],
  "listen": False,
  "signup": True,
  "list_h": "Snowy, firelit & Christmas winter episodes",
  "list_sub": "{n} winter episodes, oldest first.",
  "list_name": "Cozy winter history stories for sleep",
  "order_note": "listed oldest first",
  "faq_h": "Questions about cozy winter history stories",
  "faq": [
   ("Which winter history story should I start with?", "For a snowbound inn, start with Snowbound at an Old English Coaching Inn (Winter 1795). For a firelit hall, try Twelve Nights of Yule in an Anglo-Saxon Hall (Winter 890), and for a winter journey, the overnight sleeper train to the snowy Highlands (1890)."),
   ("Are there snowy historical bedtime stories set outside Britain?", "Yes. The collection includes a New England farmhouse in the Great Snow of 1717, the Great Blizzard of 1888 in New York, Christmas Eve at Biltmore in 1895, a German toy-makers' village in 1886, the Great St Bernard hospice in the Alps in 1810 and a snowy Japanese hot-spring inn in 1900."),
   ("Are there Christmas history stories for sleep?", "Yes. There are Christmas Eve episodes set in Hampton Court's kitchens (1540), Victorian London (1843), Windsor Castle (1848), Biltmore (1895), an Edwardian bookshop (1906) and a German toy-makers' village (1886), plus the Twelve Nights of Yule in 890."),
   ("How long are the winter episodes?", "Most of the winter episodes run between about two hours 45 minutes and three hours 15 minutes, so you can fall asleep without the audio ending early."),
   ("Are there ads, and is the narration AI?", "No. Dreaming Ages episodes are built without mid-video ad breaks, loud music stings or sudden sound effects. Narration is AI-generated text-to-speech, chosen for an even, unhurried pace, and the images are AI-generated artistic impressions. This is disclosed openly on every video and page."),
   ("Can I get printable guides for the winter episodes?", "Yes. Every episode has a free printable Companion Guide PDF with maps, timelines, key people and further reading. Enter your email at dreamingages.com/sleep/ and the library link is sent to you.")],
 },
]
INTENT_SLUGS = [p["slug"] for p in PAGES]

ERA_HUBS = [("ancient-history-for-sleep", "Ancient & classical"), ("medieval-history-for-sleep", "Medieval & early modern"),
            ("victorian-history-for-sleep", "Victorian & 19th century"), ("world-history-for-sleep", "World history (beyond Europe)")]

def listen_section():
    rows = [
        (f'<a href="{SPOTIFY}" target="_blank" rel="noopener noreferrer">Spotify</a>', "Follow the show and listen with the screen off, on your phone, speaker or computer."),
        (f'<a href="{SUB}" target="_blank" rel="noopener">YouTube</a>', "Watch with dim, slow-moving visuals, or play it as audio in the background."),
        (f'<a href="{APPLE}" target="_blank" rel="noopener noreferrer">Apple Podcasts</a>', "Listen in Apple Podcasts on iPhone, iPad or Mac."),
        (f'<a href="{AMAZON}" target="_blank" rel="noopener noreferrer">Amazon Music</a>', "Listen in the Amazon Music app."),
        (f'<a href="{RSS}" target="_blank" rel="noopener noreferrer">RSS feed</a>', "Add the feed to any other podcast app, such as Pocket Casts, Overcast or Podcast Addict."),
    ]
    return ('<section aria-labelledby="listen-where-h">\n<div class="sec-title"><h2 id="listen-where-h">Where to listen to the history podcast</h2>'
            '<p>Every episode is free, wherever you listen.</p></div>\n<ul class="ih-listen">'
            + "".join(f'<li><b>{a}</b><span>{t}</span></li>' for a, t in rows)
            + '</ul>\n</section>\n\n')

def signup_section():
    return ('<section aria-labelledby="guides-h">\n<div class="cta">\n<h3 id="guides-h">Free printable Companion Guides</h3>'
            '<p>Each winter episode has a free printable Companion Guide PDF with maps, timelines, key people and further reading, '
            'to keep by the lamp or read in the morning.</p>\n<div class="jump">'
            '<a class="btn" href="/sleep/?ref=cozy-winter-history-stories#signup">Get the free Companion Guides by email</a>'
            '</div>\n</div>\n</section>\n\n')

SUPPORT = ('<aside class="da-support compact" aria-labelledby="h-support">\n<h2 id="h-support">Keep the lamp lit</h2>\n'
           "<p>Every episode and printable companion guide is free to listen to and download. If these quiet nights have helped you rest, "
           "you're welcome to offer a little support toward the next story — never expected, always appreciated.</p>\n"
           '<p class="da-support-cta"><a class="da-support-btn" href="https://buymeacoffee.com/dreamingages" target="_blank" rel="noopener">Support on Buy Me a Coffee →</a></p>\n'
           '</aside>\n')

def more_links(page):
    links = [(p["slug"], p["nav"]) for p in PAGES if p["slug"] != page["slug"]]
    links += [("history-for-sleep", "History for sleep"), ("bedtime-history-stories", "Bedtime history stories")]
    links += ERA_HUBS + [("episodes", "All episodes"), ("our-approach", "Our approach")]
    return " · ".join(f'<a href="/{s}/">{E(n)}</a>' for s, n in links)

def build_page(page, members, tpl, total):
    head_top, assets, body_top, footer = tpl
    slug, url = page["slug"], f"{SITE}/{page['slug']}/"
    n = len(members)
    fmt = lambda s: s.replace("{n}", str(n)).replace("{total}", str(total))
    title, desc = page["title"], fmt(page["description"])
    faqs = [(fmt(q), fmt(a)) for q, a in page["faq"]]
    graph = [
        {"@type": "CollectionPage", "@id": url + "#collection", "url": url, "name": page["h1"], "description": desc,
         "inLanguage": "en", "isPartOf": {"@type": "WebSite", "@id": SITE + "/#website", "name": "Dreaming Ages", "url": SITE + "/"},
         "publisher": {"@id": SITE + "/#org"},
         "breadcrumb": {"@id": url + "#breadcrumb"},
         "mainEntity": {"@type": "ItemList", "name": page["list_name"], "numberOfItems": n,
                        "itemListOrder": "https://schema.org/ItemListOrderAscending",
                        "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": x["title"], "url": x["url"]}
                                            for i, x in enumerate(members)]}},
        {"@type": "BreadcrumbList", "@id": url + "#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Episodes", "item": SITE + "/episodes/"},
            {"@type": "ListItem", "position": 3, "name": page["crumb"], "item": url}]},
        {"@type": "FAQPage", "@id": url + "#faq", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]},
    ]
    if page["kind"] == "podcasts":
        graph.insert(1, {"@type": "PodcastSeries", "@id": SITE + "/#podcast", "name": "Dreaming Ages History", "url": SITE + "/",
                         "webFeed": RSS, "sameAs": list(SAMEAS_FULL)})
        graph[0]["about"] = {"@id": SITE + "/#podcast"}
    top = head_top
    top = re.sub(r"<title>.*?</title>", f"<title>{E(title)}</title>", top, count=1, flags=re.S)
    top = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{E(desc)}">', top, count=1)
    top = re.sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">', top, count=1)
    top = re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{E(page["og_title"])}">', top, count=1)
    top = re.sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{E(desc)}">', top, count=1)
    top = re.sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">', top, count=1)
    if 'twitter:title' not in top:
        top = top.replace('<meta name="twitter:card"', f'<meta name="twitter:title" content="{E(page["og_title"])}"><meta name="twitter:description" content="{E(desc)}"><meta name="twitter:card"', 1)
    assets = re.sub(r'<style id="da-(hub|intent)-css">.*?</style>\n?', "", assets, flags=re.S)
    head = top + assets + H.HUB_CSS + "\n" + INTENT_CSS + "\n" + '<script type="application/ld+json">' + H.ld({"@context": "https://schema.org", "@graph": graph}) + "</script>\n</head>\n"
    head = H.with_entity(head)

    # 25 Dec 2026 (Ian): approved Option A hero = single gold pill + quiet single-line text links (as on Illustrated History Articles)
    SEP = '<span class="art-cta-sep" aria-hidden="true">&middot;</span>'
    hero_btns = ([f'<a class="btn" href="{SPOTIFY}" target="_blank" rel="noopener noreferrer">Listen on Spotify</a>',
                  '<div class="art-cta-links">' + f'<a href="{YT}?sub_confirmation=1" target="_blank" rel="noopener">YouTube</a>' + SEP
                  + '<a href="#episodes-h">Starter episodes</a></div>'] if page["kind"] == "podcasts" else
                 [f'<a class="btn" href="{SUB}" target="_blank" rel="noopener">Subscribe on YouTube</a>',
                  '<div class="art-cta-links"><a href="#episodes-h">Browse this collection</a>' + SEP
                  + '<a href="/episodes/">All episodes</a></div>'])
    body = [body_top + '<div class="wrap" id="da-main">',
            '<header class="hero">',
            '<div class="moon" aria-hidden="true"></div>',
            '<div class="brand">Dreaming Ages History</div>',
            f'<p class="hub-crumb"><a href="/">Home</a> › <a href="/episodes/">Episodes</a> › {E(page["crumb"])}</p>',
            f'<h1>{E(page["h1"])}</h1>',
            f'<p>{E(fmt(page["tagline"]))}</p>',
            '<div class="jump art-cta">'] + hero_btns + ['</div>',
            '<p class="also-on">Also on <a href="' + SPOTIFY + '" target="_blank" rel="noopener noreferrer">Spotify</a> · <a href="' + APPLE + '" target="_blank" rel="noopener noreferrer">Apple Podcasts</a> · <a href="' + AMAZON + '" target="_blank" rel="noopener noreferrer">Amazon Music</a></p>',
            '</header>', '',
            '<section aria-labelledby="about-h">',
            f'<div class="sec-title"><h2 id="about-h">{E(page["about_h"])}</h2></div>',
            '<div class="prose">' + "".join(f"<p>{fmt(p)}</p>" for p in page["intro"]) + '</div>',
            '</section>', '']
    if page.get("listen"): body.append(listen_section().rstrip("\n") + "\n")
    body += ['<section aria-labelledby="episodes-h">',
             f'<div class="sec-title"><h2 id="episodes-h">{E(page["list_h"])}</h2><p>{E(fmt(page["list_sub"]))}</p></div>',
             '<ol class="hub-list ih-list">' + "\n".join(card(x) for x in members) + '</ol>',
             f'<div class="note">{plural(n)} in this collection, {page["order_note"]}. <a href="/episodes/">See all {total} live episodes</a> or <a href="/sleep/">download the free printable Companion Guides</a>.</div>',
             '<div class="hub-cta"><div class="jump">',
             f'<a class="btn" href="{SUB}" target="_blank" rel="noopener">Subscribe on YouTube</a>',
             '<a class="btn ghost" href="/sleep/">Free Companion Guides</a>',
             '</div>',
             '<p class="also-on">Also on <a href="' + SPOTIFY + '" target="_blank" rel="noopener noreferrer">Spotify</a> · <a href="' + APPLE + '" target="_blank" rel="noopener noreferrer">Apple Podcasts</a> · <a href="' + AMAZON + '" target="_blank" rel="noopener noreferrer">Amazon Music</a></p></div>',
             '</section>', '']
    if page.get("signup"): body.append(signup_section().rstrip("\n") + "\n")
    body += ['<section aria-labelledby="faq-h">',
             f'<div class="sec-title"><h2 id="faq-h">{E(page["faq_h"])}</h2></div>',
             '<div class="help-grid">' + "".join(f'<div class="hcard"><h3>{E(q)}</h3><p>{E(a)}</p></div>' for q, a in faqs) + '</div>',
             '</section>', '',
             '<section aria-labelledby="more-h">',
             '<div class="sec-title"><h2 id="more-h">More ways to browse</h2></div>',
             f'<div class="note">{more_links(page)}</div>',
             '</section>', '',
             SUPPORT.rstrip("\n"), '']
    return head + "\n".join(body) + "\n" + footer

# ---------- "Browse by mood & format" blocks on existing pages ----------
THEMES_RX = re.compile(r"[ \t]*<!--THEMES:START-->.*?<!--THEMES:END-->\n?", re.S)
LINK_PAGES = ["index.html", "episodes/index.html", "history-for-sleep/index.html", "bedtime-history-stories/index.html"] + [f"{s}/index.html" for s, _ in ERA_HUBS]

def themes_nav(labelled):
    links = " · ".join(f'<a href="/{p["slug"]}/">{E(p["nav"])}</a>' for p in PAGES)
    if (ROOT / "articles" / "index.html").is_file():   # 24 Dec 2026: illustrated history articles (phase 3)
        links += ' · <a href="/articles/">Illustrated history articles</a>'
    return ('<!--THEMES:START-->\n<nav class="da-hubs da-themes" aria-label="Browse by mood and format">'
            + ('<span class="lbl">Browse by mood &amp; format</span>' if labelled else "") + links + '</nav>\n<!--THEMES:END-->\n')

def place_themes(page, text):
    text = THEMES_RX.sub("", text)
    block = themes_nav(page in ("index.html", "episodes/index.html"))
    end = "<!--HUBS:END-->\n"
    if end in text:
        return text.replace(end, end + block, 1)
    if page in [f"{s}/index.html" for s, _ in ERA_HUBS]:
        anchor = '</div>\n</section>\n\n<footer>'
        i = text.find('<section aria-labelledby="more-h">')
        j = text.find(anchor, i)
        if i < 0 or j < 0: raise ValueError(f"{page}: era hub cross-link anchor not found")
        ins = '</div>\n' + block
        return text[:j] + ins + text[j + len('</div>\n'):]
    raise ValueError(f"{page}: HUBS block not found")

def main():
    check = "--check" in sys.argv
    cat, eps = H.load_eps()
    tpl = H.template_parts()
    writes = {}
    for page in PAGES:
        members = members_for(page["kind"], eps)
        if not members: sys.exit(f"{page['slug']}: no live episodes; refusing to write an empty hub")
        writes[f"{page['slug']}/index.html"] = build_page(page, members, tpl, len(eps))
        print(f"{page['slug']}: {len(members)} episodes: " + ", ".join(x["slug"] for x in members))
    for page in LINK_PAGES:
        t = (ROOT / page).read_text(encoding="utf-8")
        writes[page] = H.ensure_css_link(place_themes(page, t))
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
