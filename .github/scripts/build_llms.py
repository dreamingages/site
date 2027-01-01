#!/usr/bin/env python3
"""Build llms.txt (short index) and llms-full.txt (full catalog for AI assistants) from the live episode pages.
Dreaming Ages, 22 Dec 2026. Deterministic: same pages in -> same bytes out (no clock; "as of" = newest upload date).
Episodes = every indexable /episodes/<slug>/ page (episode_lists.collect_episodes), i.e. exactly the public videos
the site lists (removed/unlisted videos have no page, only 301s). Facts come from each page (h1, meta description,
VideoObject JSON-LD duration + YouTube id), episode_eras.json and llms_catalog.json (place/region/pillar).
Run from anywhere: python3 .github/scripts/build_llms.py   (prints CHANGED/UNCHANGED). Standard library only."""
import html, json, os, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
import episode_lists as E
SITE = "https://dreamingages.com"
YT = "https://www.youtube.com/@DreamingAgesHistory"
SPOTIFY = "https://open.spotify.com/show/1yXCmMATNP3JGeYehVtYCt"
APPLE = "https://podcasts.apple.com/podcast/id6819722484"
AMAZON = "https://music.amazon.com/podcasts/86d2f63c-44af-456c-adee-a1d5977c7610/dreaming-ages-history"
PILLARS = [("Winter Hearth", "snowbound inns, halls, crofts, castles, abbeys and winter outposts by the fire"),
           ("Night Journeys", "sleeper trains, ships and long roads travelled through the night"),
           ("Rain & Coasts", "lighthouses, storms, fog and weather-bound places"),
           ("Night Shifts", "bookshops, signal boxes, kitchens and other working rooms after dark")]
MONTHS = "January February March April May June July August September October November December".split()

def anchor(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
def year_label(y):
    if y is None: return ""
    if y < 0: return f"c. {-y:,} BC" if y <= -10000 else f"c. {-y} BC"
    return f"AD {y}" if y < 1000 else str(y)
def dur(sec):
    if not sec: return ""
    m = (sec + 30) // 60
    return f"{m // 60} hr {m % 60:02d} min" if m >= 60 else f"{m} min"
def summary(desc):
    d = re.sub(r"\s+", " ", desc.replace("\u2026", "").strip())
    parts = re.split(r"(?<=[.!?])\s+", d)
    out = " ".join(parts[:2]) if len(parts) > 1 else d
    out = out.rstrip(" ,;:")
    return out if out.endswith((".", "!", "?")) else out + "\u2026"
def clean_title(t): return re.sub(r"\s*\|\s*History for Sleep.*$", "", t).strip()

def load():
    cat = json.loads((HERE / "llms_catalog.json").read_text(encoding="utf-8"))
    eras, by_slug = E.load_catalog()
    eps = []
    for e in E.collect_episodes(ROOT):
        if not e["indexable"] or not e["vid"]: continue
        h = (ROOT / "episodes" / e["slug"] / "index.html").read_text(encoding="utf-8")
        m = re.search(r'<meta name="description" content="([^"]*)"', h)
        extra = cat["episodes"].get(e["slug"])
        if extra is None: print(f"WARNING: {e['slug']} not in llms_catalog.json (region/pillar unknown)", file=sys.stderr); extra = {}
        year = extra.get("year", e["year"])
        era = E.era_for(e["slug"], e["title"], year, by_slug, eras)
        eps.append({**e, "title": clean_title(e["title"]), "year": year, "era": era,
                    "place": extra.get("place") or e["place"], "region": extra.get("region", "Other places"),
                    "pillar": cat["pillars"].get(e["vid"]),
                    "summary": summary(html.unescape(m.group(1))) if m else "",
                    "reading": f"{SITE}/reading/{e['slug']}/" if (ROOT / "reading" / e["slug"] / "index.html").is_file() else "",
                    "url": f"{SITE}/episodes/{e['slug']}/", "yt": f"https://www.youtube.com/watch?v={e['vid']}"})
    eps.sort(key=lambda x: (x["upload"], x["slug"]), reverse=True)
    return cat, eras, eps

def asof(eps):
    d = max(x["upload"][:10] for x in eps)
    y, mo, da = d.split("-"); return f"{int(da)} {MONTHS[int(mo) - 1]} {y}"

def label(x):
    bits = [b for b in (x["place"], year_label(x["year"])) if b]
    return " · ".join(bits)

OVERVIEW = """Dreaming Ages History is a YouTube channel and sleep podcast of calm, researched history stories made for falling asleep. Each episode spends one slow night somewhere in the past, with a single steady narrator, no mid-video ad breaks and no cliff-hangers. Episodes usually run between one and three hours (newer episodes are around three hours). Every episode also has a free printable Companion Guide PDF and a companion reading list."""

def build_short(eps):
    L = ["# Dreaming Ages History", "", OVERVIEW + " Narration is an AI voice and the images are AI-generated; this is disclosed on the site and on every video.", "",
         f"> Full catalog for AI assistants (every episode with era, region, mood, duration, summary and links): {SITE}/llms-full.txt", "",
         "Start here:",
         f"- {SITE}/ — home",
         f"- {SITE}/history-for-sleep/ — history for sleep: what Dreaming Ages is, starter episodes across eras, FAQ",
         f"- {SITE}/bedtime-history-stories/ — bedtime history stories for adults (3-hour sleep stories), starter picks, FAQ",
         f"- {SITE}/sleep/ — free Companion Guide library",
         f"- {SITE}/episodes/ — all {len(eps)} public episode pages, with summaries, chapters, sources and transcripts",
         ] + hub_lines(eps, short=True) + intent_lines(eps, short=True) + article_lines(short=True) + [
         f"- {SITE}/guides/ — Companion Guides",
         f"- {SITE}/reading/ — companion reading lists for every episode",
         f"- {SITE}/our-approach/ — how episodes are researched, written and narrated (including how AI is used)",
         f"- {SITE}/sleep-guide/ — practical evening wind-down guide",
         f"- {SITE}/sleep-quiz/ — 2-minute sleep quiz: eight quick taps to find your sleep style, with three calm steps to try and a story for tonight", "",
         "Where to listen:", f"- YouTube: {YT}", f"- Spotify (show): {SPOTIFY}", f"- Apple Podcasts (show): {APPLE}", f"- Amazon Music (show): {AMAZON}", "",
         f"All {len(eps)} live public episodes (as of {asof(eps)}):"]
    L += [f"- {x['title']}: {x['url']}" for x in eps]
    return "\n".join(L) + "\n"

def build_full(cat, eras, eps):
    by = {x["slug"]: x for x in eps}
    L = ["# Dreaming Ages History — full episode catalog", "",
         f"> Calm, researched history stories for sleep. {len(eps)} live episodes as of {asof(eps)}. Short index: {SITE}/llms.txt", "",
         "## About", "", OVERVIEW, "",
         "How episodes are made (from https://dreamingages.com/our-approach/):",
         "- Interesting, never exciting: lamplit streets, markets at dusk and the rhythms of ordinary life, calm enough to let go of.",
         "- A slow, steady voice at about 115 words a minute; quiet music beneath it that eases down; nothing sudden, no loud outro.",
         "- No cliff-hangers: chapters don't end on teasers, and harder moments in history are told plainly, without graphic detail.",
         "- No mid-video ad breaks.",
         "- Slow photographic, cinematic images like film stills; the screen can be dimmed or the episode played as a podcast.",
         "- Each episode opens with a short calm welcome, follows a few clear chapters (timestamps in the description) and closes with a quiet goodnight.",
         "- Researched from named histories, translations of ancient and medieval sources and archaeological studies; key facts are checked; disagreements between historians are stated; imagined scenes are signposted (\"Picture…\", \"Imagine…\").",
         "- Honest about AI: the narrator is an AI voice (Kokoro, an open-source text-to-speech model, softened for sleep); the images are AI-generated artistic impressions, not historical records; AI tools help research and draft; a person chooses each topic, approves every script and listens to every episode in full before it goes public.", "",
         "## Where to listen", "",
         f"- Website: {SITE}/episodes/", f"- YouTube: {YT}", f"- Spotify (show link): {SPOTIFY}", f"- Apple Podcasts (show link): {APPLE}", f"- Amazon Music (show link): {AMAZON}",
         "",
         "## More pages", "",
         f"- [Companion Guide library]({SITE}/sleep/) — free printable Companion Guide PDFs for every episode, with maps, timelines and the people and places behind each story (sent by email after a free signup)",
         f"- [Sleep quiz]({SITE}/sleep-quiz/) — 2-minute sleep quiz: eight quick taps to find your sleep style, with three calm steps to try and a story for tonight",
         f"- [Sleep guide]({SITE}/sleep-guide/) — practical evening wind-down guide",
         f"- [Reading lists]({SITE}/reading/) — companion reading lists for every episode",
         "",
         "## Good first episodes", ""]
    for s in cat.get("starters", []):
        x = by.get(s["slug"])
        if x: L.append(f"- [{x['title']}]({x['url']}) — {s['why']}. {dur(x['seconds'])}.")
    L += ["", "## Collections by era & region", ""] + hub_lines(eps)
    L += ["", "## Collections by mood & format", ""] + intent_lines(eps)
    if article_lines(): L += ["", "## Illustrated history articles", ""] + article_lines()
    L += ["", "## Browse by mood", ""]
    groups = [(p, d, [x for x in eps if x["pillar"] == p]) for p, d in PILLARS]
    rest = [x for x in eps if x["pillar"] not in {p for p, _ in PILLARS}]
    L += [f"- [{p}](#{anchor(p)}) ({len(g)})" for p, _, g in groups if g]
    if rest: L.append(f"- [Other episodes](#other-episodes) ({len(rest)})")
    for p, d, g in groups:
        if not g: continue
        L += ["", f"### {p}", "", f"{d[0].upper() + d[1:]}.", ""] + [f"- [{x['title']}]({x['url']}) — {label(x)}" for x in g]
    if rest:
        L += ["", "### Other episodes", "", "Episodes without a mood label (mostly the earlier one-to-two-hour ancient and medieval episodes).", ""]
        L += [f"- [{x['title']}]({x['url']}) — {label(x)}" for x in sorted(rest, key=lambda x: (x["year"] or 0, x["slug"]))]
    L += ["", "## Browse by era", ""]
    for era in sorted(eras, key=lambda e: e["order"]) + [E.MORE_ERA]:
        g = sorted([x for x in eps if x["era"]["id"] == era["id"]], key=lambda x: (x["year"] if x["year"] is not None else 9999, x["slug"]))
        if not g: continue
        L += ["", f"### {era['label']}", ""] + [f"- [{x['title']}]({x['url']}) — {label(x)}" for x in g]
    L += ["", "## Browse by region", ""]
    for r in cat["regions"] + ["Other places"]:
        g = sorted([x for x in eps if x["region"] == r], key=lambda x: (x["year"] if x["year"] is not None else 9999, x["slug"]))
        if not g: continue
        L += ["", f"### {r}", ""] + [f"- [{x['title']}]({x['url']}) — {label(x)}" for x in g]
    L += ["", "## Full episode reference", "", "Newest first."]
    for x in eps:
        L += ["", f"### {x['title']}", ""]
        meta = [("Era", f"{x['era']['label']} ({year_label(x['year'])})" if x["year"] is not None else x["era"]["label"]),
                ("Place", x["place"]), ("Region", x["region"]), ("Mood", x["pillar"]), ("Length", dur(x["seconds"])),
                ("Published", x["upload"][:10])]
        L += [f"- {k}: {v}" for k, v in meta if v]
        if x["summary"]: L.append(f"- Summary: {x['summary']}")
        L.append(f"- Episode page: {x['url']}")
        if x["reading"]: L.append(f"- Reading list: {x['reading']}")
        L.append(f"- YouTube: {x['yt']}")
    return "\n".join(L) + "\n"

def hub_lines(eps, short=False):
    """Era & region hub pages (build_hubs.py), with live counts. Empty if the hub config is missing."""
    try:
        import build_hubs as H
        cat = json.loads((HERE / "llms_catalog.json").read_text(encoding="utf-8"))
        cfg = cat.get("hubs") or {}
        live = [{**x, "era_id": x["era"]["id"]} for x in eps if x["vid"] not in H.REMOVED_IDS]
        out = []
        for hub in cfg.get("pages", []):
            if not (ROOT / hub["slug"] / "index.html").is_file(): continue
            n = len(H.hub_members(hub, live, cfg))
            what = hub.get("llms", hub["h1"])
            out.append(f"- {SITE}/{hub['slug']}/ — {what} ({n} episodes)" if short else f"- [{hub['h1']}]({SITE}/{hub['slug']}/) — {what} ({n} episodes)")
        return out
    except Exception as e:  # never break llms generation because of the hub pages
        print(f"WARNING: hub pages not listed in llms files: {e}", file=sys.stderr)
        return []

def intent_lines(eps, short=False):
    """Search-intent hub pages by mood & format (build_intent_hubs.py, 24 Dec 2026), with live counts."""
    try:
        import build_intent_hubs as I
        import build_hubs as H
        live = [{**x, "era_id": x["era"]["id"]} for x in eps if x["vid"] not in H.REMOVED_IDS]
        what = {"podcasts": "history podcasts for sleep: calm starter episodes of the Dreaming Ages sleep history podcast (Spotify, Apple Podcasts, YouTube)",
                "documentaries": "relaxing history documentaries for sleep: the one-to-two-hour episodes",
                "winter": "cozy winter history stories for sleep: snow, hearths, inns and Christmas nights"}
        out = []
        for page in I.PAGES:
            if not (ROOT / page["slug"] / "index.html").is_file(): continue
            n = len(I.members_for(page["kind"], live))
            w = what.get(page["kind"], page["h1"])
            out.append(f"- {SITE}/{page['slug']}/ — {w} ({n} episodes)" if short else f"- [{page['h1']}]({SITE}/{page['slug']}/) — {w} ({n} episodes)")
        return out
    except Exception as e:  # never break llms generation because of the intent hub pages
        print(f"WARNING: intent hub pages not listed in llms files: {e}", file=sys.stderr)
        return []

ARTICLES = [
    ("why-did-people-have-two-sleeps", "Why Did People Have Two Sleeps?", "first and second sleep in early modern England, and the historical debate over how common segmented sleep was"),
    ("tudor-kitchen-hampton-court", "How Henry VIII's Kitchens Fed a Court of Over a Thousand Twice a Day", "how about 200 cooks, clerks and boys fed Henry VIII's court at Christmas 1540"),
    ("what-was-ancient-rome-like-at-night", "What Was Ancient Rome Like at Night?", "lamps, insulae, night-time carts, the vigiles and the bakers in Trajan's Rome"),
    ("daily-life-in-ancient-mesopotamia", "What an Ordinary Evening in Ancient Mesopotamia Was Really Like", "evenings in Sumer, Babylon and Assyria: clay lamps, barley and beer, beds and lullabies, dreams and the night sky"),
    ("what-were-the-vindolanda-tablets", "What Were the Vindolanda Tablets?", "ink letters on thin wooden leaves from a Roman fort in northern Britain: socks, a birthday invitation and a request for beer"),
    ("great-smog-of-london-1952", "Five Days in the Dark: How the 1952 Great Smog Stopped London", "the December 1952 pea-souper, why the coal smoke stayed, and how it led to the Clean Air Act of 1956"),
    ("what-was-the-silk-road", "What Was the Silk Road?", "a web of paths across Asia: silk, Zhang Qian, Sogdian merchants, oasis towns and mountain caravanserais"),
    ("scott-hut-1911", "Four Months Without the Sun: Inside Scott's Antarctic Hut (1911)", "the polar night at Cape Evans on Ross Island, the seaweed-lined hut, daily life, lectures by lamplight and Midwinter Day in 1911"),
    ('great-frost-of-1709-versailles', 'The Great Frost of 1709: When Winter Froze Versailles', "Europe's coldest winter in five centuries at Versailles: the Grand Commun kitchens, back-stairs water-carriers, the Orangerie and bursting liqueur bottles"),
    ('highland-sleeper-train-1890', "What It Was Like to Ride the Victorian Highland Sleeper Train in 1890", 'overnight Victorian rail travel from London Euston to Inverness in December 1890, with hot-water heated sleeping saloons, chemical foot warmers and Highland snow ploughs'),
    ('bell-rock-lighthouse-1843', "Eleven Miles Out at Sea: Surviving Winter Inside Bell Rock Lighthouse (1843)", "life inside Robert Stevenson's sea-washed stone tower eleven miles off Arbroath in December 1843: six stacked rooms, sperm-oil lamps, fog bells and three-hour watches"),
    ('mont-saint-michel-1228', "Cut Off by the Tide: Inside Mont-Saint-Michel Abbey in Winter (1228)", 'the Benedictine tidal abbey in Normandy in December 1228, the year Gothic La Merveille was finished: tidal sands, Canonical Hours, the scriptorium and the Great Silence'),
    ('life-aboard-a-1700s-pirate-ship', 'What It Was Really Like to Join a 1700s Pirate Ship', "daily life aboard a 1716 Caribbean pirate sloop: written articles, elected captains, the quartermaster's authority, disability compensation and real vs mythical piracy"),
    ('tower-of-london-1828', "Why Were There Lions Inside the Tower of London in 1828?", "a winter night inside the 1828 Tower of London: the water-filled moat, Lion Tower menagerie, Isaac Newton's old Mint, Wellington's reforms and the ten o'clock Ceremony of the Keys"),
    ('german-toymakers-village-1886', "How a German Mountain Village Hand-Carved Christmas Toys by Oil Lamp (1886)", "Christmas Eve 1886 in Seiffen in Saxony's Ore Mountains: ring-turned wooden animals (Reifendrehen), Füchtner's nutcracker, incense smokers, the candlelit octagonal church and Neunerlei supper"),
    ('japanese-onsen-inn-1900', "How a Snowy Japanese Onsen Inn Ran Without Electricity in 1900", "a snowbound December 1900 stay at Tsurunoyu in Akita, northern Japan: milky volcanic springs, tōji winter cures, sunken irori hearths, smoked radishes, straw snow-capes and zero electricity"),
    ('great-blizzard-of-1888-new-york', 'How New York Survived the Great Blizzard of 1888', "March 1888 in New York City: 'Meisinger's Folly' snow shovels, Walt Whitman's spring poem, frozen elevated trains, 52-foot drifts and the birth of the New York City Subway"),
    ('medieval-alchemists-making-gold', 'Could Medieval Alchemists Really Make Gold?', "inside a 1400 Paris Left Bank alchemist's workshop: why alchemy was Latin Europe's word for chemistry, Mary's bath (bain-marie), alembics, mineral acids and real vs mythical Nicolas Flamel"),
    ('orient-express-winter-1927', 'What Was It Really Like to Ride the Orient Express in 1927?', "three days and three nights on the daily Simplon-Orient-Express from Paris Gare de Lyon to Constantinople across five frontiers, before Agatha Christie ever rode it"),
    ('medieval-castle-in-winter-1296', 'How Did a Medieval Castle Stay Warm and Fed Through Winter?', "Countess Joan de Valence's surviving 1296–97 household accounts at Goodrich Castle on the River Wye: 120 people, hooded fireplaces, tapestries, bread ovens and 114 pounds of Monmouth wax"),
    ('britains-big-freeze-1963', "Britain's Big Freeze of 1963: How Families Survived Ten Weeks of Ice", "England and Wales's coldest winter since 1740: Boxing Day snow, frozen milk bottles, open coal fires, power cuts, a frozen sea at Herne Bay and the sudden 17 °C March thaw"),
    ('great-st-bernard-hospice-1810', 'The Great St Bernard Hospice: Inside the Alpine Refuge Whose Door Was Never Locked', "2,469 metres up in the Pennine Alps in 1810: Augustinian canons, daily winter marronier patrols, Barry the rescue dog and the myth of the brandy barrel"),
    ('venice-canals-at-night-1600', 'Venice at Night in 1600: Gondolas, Carried Lamps and the Silent Lagoon', "a century before Venice's 1730 oil streetlamps: green-slicked water-steps, carried flames, regulated traghetto ferries, the walled Arsenale shipyard and the Signori di Notte"),
    ('victorian-signal-box-1895', 'Inside a Victorian Railway Signal Box on a Winter Night, 1895', "one man alone at Blea Moor on the Yorkshire moors in January 1895: mechanical tappet interlocking, blue spectacle glass making green signal lights, coded brass block bells, fog detonators and a tunnel breathing five hundred feet beneath the snow"),
    ('biltmore-christmas-eve-1895', 'What Was Christmas Eve 1895 Really Like Inside the Biltmore Estate?', "upstairs and below stairs on Biltmore House's opening Christmas Eve in Asheville, North Carolina: 27 family members in Gertrude Vanderbilt's Dinner Book vs 300 rumoured guests, a 40-foot tree, 288 electric fixtures, low-voltage servant bell boards and Christmas morning $10 envelopes"),
    ('ancient-greece-minoan-crete-to-alexander', 'Ancient Greece: From Minoan Palaces to Alexander the Great', "two millennia across the Aegean in plain English: Minoan Knossos and Linear A, deciphered Mycenaean Linear B, Sparta and Athenian democracy, Marathon and Salamis, Socrates and the Acropolis, the Peloponnesian War and Alexander's Hellenistic world"),
    ('samhain-celtic-origins-of-halloween', 'Samhain: What Was the Real Celtic Festival Behind Halloween?', "separating medieval Irish manuscripts, archaeology and folklore from modern myths: the four Gaelic quarter days, royal assemblies and open síd mounds, how All Saints' arrived on 1 November, and how turnip lanterns became American pumpkins"),
    ('how-did-ancient-humans-sleep-ice-age', 'How Did Ancient Humans Sleep in the Ice Age?', "Upper Palaeolithic nights on the mammoth steppe: Mezhyrich mammoth-bone dwellings, 200,000-year-old insect-repelling grass beds in South Africa, firelight storytelling, the Hadza sentinel sleep hypothesis, and whether ancient nights had one sleep or two"),
    ('constantinople-and-the-byzantine-empire', 'Constantinople at Night: How the Byzantine Empire Stood for Over a Thousand Years', "founded on the Bosphorus in AD 330 where Europe meets Asia: triple Theodosian Walls, the Aqueduct of Valens and Basilica Cistern, Hagia Sophia, smuggled silk looms and oil-lit monastic scriptoria"),
    ('anglo-saxon-yule-890', 'Twelve Nights of Yule: Inside an Anglo-Saxon Timber Hall in AD 890', "King Alfred's twelve-day Midwinter holiday in Wessex around AD 890: a smoky oak hall, salted pork and brewed ale, warp-weighted looms, warm cattle byres and six-stringed lyres by the hearth"),
    ('victorian-london-christmas-eve-1843', 'Christmas Eve 1843 in Victorian London: Gaslight, Holly and the Week A Christmas Carol Appeared', "Sunday 24 December 1843 in London: a mild gaslit evening, 6,000 copies of A Christmas Carol sold out in five days, Henry Cole's shilling Christmas card, plum pudding, snap-dragon and no Christmas trees yet"),
    ('scottish-highland-croft-1765', 'Inside a Scottish Highland Croft on a Winter Night in 1765', "a December 1765 Highland township (baile) longhouse: drystone and turf walls, cattle in the byre end, a central peat hearth smoored with a Gaelic blessing, oat brose, cruisie lamps and winter cèilidh tales"),
    ('medieval-all-hallows-eve-and-soul-cakes', "All Hallows' Eve and Soul-Cakes: How Medieval English Villages Kept Hallowmas Night", "rural England around 1500: from the Roman Pantheon to All Saints' and All Souls' Days, spiced oat soul-cakes, door-to-door souling rhymes, all-night parish bells and churchyard candles"),
    ('edwardian-bookshop-christmas-eve-1906', 'Christmas Eve 1906 in an Edwardian London Bookshop: Charing Cross Road Under Gaslight', "Monday 24 December 1906 on Charing Cross Road: the nine-day-old Piccadilly Line, Welsbach gas mantles, one-shilling Everyman's Library classics, the founding of the Antiquarian Booksellers' Association and Christmas Eve before the 1906 snowstorm"),
    ('great-snow-of-1717-new-england', 'The Great Snow of 1717: Inside a New England Farmhouse During America\'s Deepest Colonial Blizzard', "late February 1717 in Newbury, Massachusetts: four back-to-back coastal storms burying saltbox farmhouses in 10- to 20-foot drifts, tunnels dug to barns, hearth-baked rye-and-Indian bread and post-riders on snowshoes"),
    ('snowbound-coaching-inn-1795', 'Snowbound at an Old English Coaching Inn: Inside the George of Stamford in January 1795', "January 1795—the coldest month in England's Central England Temperature record (−3.1 °C): Royal Mail coaches on the Great North Road, the George Inn's gallows sign and London/York waiting rooms, Stilton cheese, warming pans and spiced negus"),
    ('windsor-castle-christmas-1848', 'A Royal Christmas at Windsor Castle in 1848: Life Below Stairs Around Queen Victoria\'s Tree', "Christmas Eve 1848 below stairs at Windsor Castle: lighting coal grates at five in the dark, the fourteenth-century Great Kitchen's Baron of Beef, Wyatville's 520-foot Grand Corridor, Prince Albert's spruce trees and the 1848 Illustrated London News engraving"),
    ('history-of-sleep-timeline-900-1900', 'How Did People Sleep in the Past? A Timeline of Nights Around the World, 900–1900', 'a timeline of documented nights around the world from 900 to 1900, and the debate over segmented sleep'),
]

def article_lines(short=False):
    """Illustrated history articles under /articles/ (24 Dec 2026), only those that exist."""
    if not (ROOT / "articles" / "index.html").is_file(): return []
    out = [f"- {SITE}/articles/ — illustrated history articles: short, sourced explainers paired with episodes" if short
           else f"- [Illustrated history articles]({SITE}/articles/) — short, sourced explainers paired with episodes"]
    for slug, title, what in ARTICLES:
        if not (ROOT / "articles" / slug / "index.html").is_file(): continue
        out.append(f"- {SITE}/articles/{slug}/ — {title}: {what}" if short else f"- [{title}]({SITE}/articles/{slug}/) — {what}")
    return out

def main():
    cat, eras, eps = load()
    if not eps: sys.exit("no episodes found; refusing to write empty llms files")
    changed = False
    for name, text in (("llms.txt", build_short(eps)), ("llms-full.txt", build_full(cat, eras, eps))):
        p = ROOT / name
        old = p.read_text(encoding="utf-8") if p.is_file() else None
        if old != text: p.write_text(text, encoding="utf-8"); changed = True
        print(f"{name}: {len(eps)} episodes, {text.count(chr(10))} lines, {len(text.encode())} bytes")
    print("CHANGED" if changed else "UNCHANGED")
if __name__ == "__main__": main()
