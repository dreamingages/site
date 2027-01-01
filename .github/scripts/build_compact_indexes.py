
#!/usr/bin/env python3
"""Compact, crawlable layouts for /articles/ and /sleep/.
Run from the site root: python3 .github/scripts/build_compact_indexes.py [--check]
All items remain ordinary links in the static HTML; native details elements reveal additional items.
"""
from pathlib import Path
from html.parser import HTMLParser
import base64, hashlib, html, json, re, sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
E = lambda s: html.escape(str(s or ""), quote=True)
U = html.unescape
CSS = '<link rel="stylesheet" href="/assets/da-index.css" id="da-index-css">'
JS = '<script defer src="/assets/da-index.js" id="da-index-js"></' + 'script>'

ERAS = [
    ("ancient", "Ancient world"),
    ("medieval", "Medieval world"),
    ("early", "Renaissance to the 18th century"),
    ("modern", "19th and 20th centuries"),
    ("across", "Across the ages"),
    ("other", "More history"),
]
ERA_MAP = {"ancient":"ancient","medieval":"medieval","renaissance":"early","early-modern":"early","victorian":"modern","twentieth":"modern"}
ARTICLE_FEATURED = ["why-did-people-have-two-sleeps", "what-was-ancient-rome-like-at-night", "tudor-kitchen-hampton-court"]

class Elements(HTMLParser):
    """Locate balanced elements while preserving the original source."""
    VOID = {"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
    def __init__(self, s):
        super().__init__(convert_charrefs=False)
        self.s=s; self.stack=[]; self.nodes=[]
        self.offsets=[0]
        for m in re.finditer("\n",s): self.offsets.append(m.end())
        self.feed(s)
    def pos(self):
        line,col=self.getpos()
        return self.offsets[line-1]+col
    def handle_starttag(self,tag,attrs):
        p=self.pos()
        n={"tag":tag,"attrs":dict(attrs),"start":p,"inner":p+len(self.get_starttag_text()),"end":None,"close":None}
        self.nodes.append(n)
        if tag in self.VOID:
            n["end"]=n["close"]=n["inner"]
        else:self.stack.append(n)
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if self.stack and self.stack[-1] is self.nodes[-1]:
            n=self.stack.pop();n["end"]=n["close"]=n["inner"]
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i]["tag"]==tag:
                n=self.stack[i];n["close"]=self.pos()
                end=self.s.find(">",n["close"])
                n["end"]=end+1 if end>=0 else len(self.s)
                del self.stack[i:]
                break
    def by_id(self,ident):
        for n in self.nodes:
            if n["attrs"].get("id")==ident:return n
        raise ValueError("Missing element #"+ident)
    def outer(self,n):return self.s[n["start"]:n["end"]]
    def inner(self,n):return self.s[n["inner"]:n["close"]]
    def cls(self,c):
        return [n for n in self.nodes if c in (n["attrs"].get("class") or "").split()]

def plain(s):
    return U(re.sub(r"<[^>]+>","",s or "")).strip()

def load(name):
    p=HERE/name
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}

ERAD={e["slug"]:e for e in load("episode_eras.json").get("episodes",[])}
LLMS=load("llms_catalog.json")

def year(text):
    text=text or ""
    # Prefer historical dates; ignore thousands written with separators.
    m=re.search(r"(?<![\d,])(\d{1,5})(?:\s*[–-]\s*\d+)?\s*(BCE|BC)\b",text,re.I)
    if m:return -int(m.group(1))
    m=re.search(r"\bAD\s*(\d{1,4})\b",text,re.I)
    if m:return int(m.group(1))
    m=re.search(r"\b(\d{1,4})s\b",text)
    if m and len(m.group(1))==4:return int(m.group(1))
    m=re.search(r"(?<![\d,])\b(\d{3,4})\b(?!,\d)",text)
    if m:return int(m.group(1))
    return None

def era(slug, title="", kicker="", article_slug=""):
    if article_slug=="history-of-sleep-timeline-900-1900":return "across"
    rec=ERAD.get(slug,{})
    if rec.get("era") in ERA_MAP:return ERA_MAP[rec["era"]]
    info=LLMS.get("episodes",{}).get(slug,{})
    y=info.get("year")
    if y is None:
        for t in (kicker,title,slug.replace("-"," ")):
            y=year(t)
            if y is not None:break
    if y is not None:
        if y<=500:return "ancient"
        if y<=1450:return "medieval"
        if y<=1800:return "early"
        return "modern"
    t=" ".join([kicker,title,slug]).lower()
    for words,key in [
        (("ancient","roman","rome","prehistor","ice age","palaeolithic"),"ancient"),
        (("medieval","viking","byzant","celts"),"medieval"),
        (("tudor","renaissance"),"early"),
        (("victorian","edwardian"),"modern")]:
        if any(w in t for w in words):return key
    return "other"

def thumb(src):
    if not src or not src.startswith("/") or src.endswith(".pdf"):return src
    p=ROOT/src.lstrip("/")
    if not p.is_file():return src
    digest=hashlib.sha256(p.read_bytes()).hexdigest()[:12]
    rel="img/index-thumbs/"+digest+".webp"
    dest=ROOT/rel
    if dest.is_file():return "/"+rel
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return src
    if "--check" in sys.argv:return "/"+rel
    dest.parent.mkdir(parents=True,exist_ok=True)
    with Image.open(p) as im:
        im=ImageOps.fit(im.convert("RGB"),(320,180),method=Image.Resampling.LANCZOS)
        im.save(dest,"WEBP",quality=84,method=6)
    return "/"+rel


THUMBNAIL_OVERRIDES=load("index_thumbnail_overrides.json")

def glowed_thumbnail(im):
    # Brighten generated scenes while preserving their warm colors and contrast.
    from PIL import ImageEnhance
    im=im.convert("RGB")
    small=im.resize((64,36))
    data=list(small.getdata()) if not hasattr(small,"get_flattened_data") else list(small.get_flattened_data())
    gamma=1.0
    for step in range(0,71):
        gamma=1-step*.01
        ys=[.2126*(r/255)**gamma+.7152*(g/255)**gamma+.0722*(b/255)**gamma for r,g,b in data]
        if sum(ys)/len(ys)*255>=108:break
    lut=[round(255*(v/255)**gamma) for v in range(256)]
    return ImageEnhance.Color(im.point(lut*3)).enhance(1.08)

def graded_thumbnail(im, grade):
    if grade=="glow":return glowed_thumbnail(im)
    # Lift shadows and midtones while retaining black and white points.
    if not grade:return im
    if grade=="night":
        target=88.0
        warm=(1.12,1.035,.86)
        lift=5.0
    elif grade=="warm":
        target=112.0
        warm=(1.07,1.02,.91)
        lift=2.0
    elif grade=="tint":
        target=0.0
        warm=(1.08,1.01,.90)
        lift=0.0
    else:raise ValueError("Unknown thumbnail grade: "+str(grade))
    small=im.convert("RGB").resize((64,36))
    data=list(small.getdata()) if not hasattr(small,"get_flattened_data") else list(small.get_flattened_data())
    ys=[(.2126*r+.7152*g+.0722*b)/255 for r,g,b in data]
    def curve(x,gamma):
        return (x**gamma)*(1-lift/255)+(lift/255)*(1-(1-x)**3)
    gamma=1.0
    if target:
        for step in range(0,41):
            gamma=1-step*.01
            if sum(curve(y,gamma) for y in ys)/len(ys)*255>=target:break
    lut=[]
    for c in range(3):
        for v in range(256):
            x=v/255
            y=curve(x,gamma)
            # Warm midtones more than pure black or pure white.
            weight=4*x*(1-x)
            factor=1+(warm[c]-1)*(.35+.65*weight)
            out=255*y*factor
            lut.append(max(0,min(255,round(out))))
    return im.convert("RGB").point(lut)

def bright_card_image(article="",episode=""):
    entry=next((e for e in THUMBNAIL_OVERRIDES if (article and e.get("article")==article)),None)
    if entry is None and episode:
        entry=next((e for e in THUMBNAIL_OVERRIDES if e.get("episode")==episode),None)
    if entry is None:return ""
    p=ROOT/entry["source"]
    if not p.is_file():raise FileNotFoundError("Missing index thumbnail source: "+entry["source"])
    settings=json.dumps(dict(version=1,grade=entry.get("grade")),sort_keys=True).encode("utf-8")
    digest=hashlib.sha256(p.read_bytes()+b"bright-card-v1"+settings).hexdigest()[:12]
    rel="img/index-thumbs/"+digest+".webp"
    dest=ROOT/rel
    if dest.is_file():return "/"+rel
    try:
        from PIL import Image,ImageOps
    except ImportError:
        raise RuntimeError("Pillow is required to regenerate missing bright index thumbnail: "+rel)
    if "--check" in sys.argv:return "/"+rel
    dest.parent.mkdir(parents=True,exist_ok=True)
    with Image.open(p) as im:
        im=ImageOps.fit(im.convert("RGB"),(320,180),method=Image.Resampling.LANCZOS)
        im=graded_thumbnail(im,entry.get("grade"))
        im.save(dest,"WEBP",quality=84,method=6)
    return "/"+rel

def thumb_source_is_overlay(src):
    return bool(re.search(r"(?:^/img/yt/|//i\d*\.ytimg\.com/|//img\.youtube\.com/)",src or "",re.I))

def clean_still(slug):
    if not slug:return ""
    p=ROOT/"img"/"index-thumbs"/"stills"/(slug+".webp")
    return "/"+str(p.relative_to(ROOT)) if p.is_file() else ""

def episode_image(slug):
    """Use a clean scene still. YouTube cover thumbnails can contain overlaid titles."""
    still=clean_still(slug)
    if still:return still
    for kind in ("episodes","reading"):
        p=ROOT/kind/slug/"index.html"
        if not p.is_file():continue
        s=p.read_text(encoding="utf-8")
        candidates=[]
        doc=Elements(s)
        for n in doc.nodes:
            if n["tag"]=="img":
                src=n["attrs"].get("src") or ""
                if src.startswith("/"+kind+"/"+slug+"/"):
                    candidates.append(src)
        for n in doc.nodes:
            if n["tag"]=="meta" and n["attrs"].get("property")=="og:image":
                candidates.append(n["attrs"].get("content") or "")
        for src in candidates:
            if src.startswith("https://dreamingages.com/"):
                src=src[len("https://dreamingages.com"):]
            if not src.startswith("/") or thumb_source_is_overlay(src):continue
            if ".pdf" in src.lower() or "/companions/" in src:continue
            if (ROOT/src.lstrip("/")).is_file():return thumb(src)
    return ""

SHORT_DESCRIPTIONS = {
    "why-did-people-have-two-sleeps": "Explore the debate over first and second sleep in Myddle, 1699.",
    "what-was-ancient-rome-like-at-night": "In Rome, the real traffic jam began after sunset.",
    "tudor-kitchen-hampton-court": "Step inside Hampton Court's kitchens at Christmas 1540.",
    "daily-life-in-ancient-mesopotamia": "Spend an evening in ancient Ur or Babylon under the moon god.",
    "what-were-the-vindolanda-tablets": "Discover letters preserved in Northumberland mud since AD 100.",
    "what-was-the-silk-road": "There was never a single Silk Road running from end to end.",
    "ancient-greece-minoan-crete-to-alexander": "Follow two millennia of history across the sunlit Aegean.",
    "how-did-ancient-humans-sleep-ice-age": "How Ice Age families stayed warm and safe on winter nights.",
    "roman-bathhouse-aquae-sulis-140": "See how Roman floors and a hot spring heated a bathhouse.",
    "mont-saint-michel-1228": "Cross the tidal sands to a Gothic abbey in winter.",
    "medieval-alchemists-making-gold": "Step inside a Paris alchemist's workshop after dark.",
    "medieval-castle-in-winter-1296": "Household rolls show how a castle was heated and fed.",
    "venice-canals-at-night-1600": "Explore Venice before civic oil streetlamps arrived in 1730.",
    "samhain-celtic-origins-of-halloween": "Separate medieval Irish evidence from myths about Halloween.",
    "constantinople-and-the-byzantine-empire": "Discover how Constantinople endured for a thousand years.",
    "anglo-saxon-yule-890": "Celebrate King Alfred's twelve-day Midwinter holiday in Wessex.",
    "medieval-all-hallows-eve-and-soul-cakes": "Hear the bells and share soul-cakes in rural England around 1500.",
    "great-frost-of-1709-versailles": "See how Versailles survived Europe's fiercest winter in centuries.",
    "life-aboard-a-1700s-pirate-ship": "Discover why merchant sailors signed onto Caribbean pirate ships.",
    "scottish-highland-croft-1765": "Sit by a peat fire in a Scottish Highland longhouse.",
    "great-snow-of-1717-new-england": "Four nor'easters buried Newbury under ten-foot snowdrifts.",
    "snowbound-coaching-inn-1795": "Warm up by the fire at a coaching inn during England's coldest month.",
    "joseon-hanok-snowfall-1590": "Discover how heated floors kept Korean houses warm in winter.",
    "great-smog-of-london-1952": "In December 1952, a five-day coal fog turned London blind.",
    "scott-hut-1911": "Spend the polar night with Scott's men at Cape Evans.",
    "highland-sleeper-train-1890": "Ride a sleeping train from London to snowy Inverness.",
    "bell-rock-lighthouse-1843": "Keep watch in a stone lighthouse eleven miles off Scotland.",
    "tower-of-london-1828": "Visit the Tower of London and its roaring Lion Tower menagerie.",
    "german-toymakers-village-1886": "See how a Saxon mining village became home to the nutcracker.",
    "japanese-onsen-inn-1900": "Visit a Japanese hot-spring inn without a single electric wire.",
    "great-blizzard-of-1888-new-york": "The storm that forced New York to build its subway.",
    "orient-express-winter-1927": "Travel three days and nights from Paris to Constantinople.",
    "britains-big-freeze-1963": "England and Wales endure their coldest winter since 1740.",
    "great-st-bernard-hospice-1810": "Meet the canons and the dog Barry at an unlocked Alpine refuge.",
    "victorian-signal-box-1895": "Spend a winter night alone in a Yorkshire railway signal box.",
    "biltmore-christmas-eve-1895": "Newspapers claimed 300 guests were coming; only 27 dined.",
    "victorian-london-christmas-eve-1843": "Spend a mild, gaslit Christmas Eve in London in 1843.",
    "edwardian-bookshop-christmas-eve-1906": "Browse a gaslit Charing Cross Road bookshop on Christmas Eve.",
    "windsor-castle-christmas-1848": "See Christmas Eve 1848 from below stairs at Windsor Castle.",
    "russian-village-1880": "Spend a winter night in a Russian log house with a warm brick stove.",
    "edinburgh-hogmanay-1905": "Discover why Scots welcomed the New Year with a lump of coal.",
    "edo-winter-1831": "Find warmth in quilts and bathhouses in paper-walled Edo.",
    "history-of-sleep-timeline-900-1900": "Follow a timeline of how people slept from AD 900 to 1900.",
    "@grand-canal-riverboat-1120": "An autumn night aboard a riverboat travelling to Hangzhou.",
    "@viking-longhouse-950": "Spend a winter as a guest in a Viking chieftain's longhouse."
}

def card_description(text, key=""):
    text=re.sub(r"\s+"," ",plain(text)).strip()
    if key in SHORT_DESCRIPTIONS:return SHORT_DESCRIPTIONS[key]
    if len(text)<=90 and not text.endswith(("…","...")):return text
    sentences=re.split(r"(?<=[.!?])\s+(?=[A-Z])",text)
    chosen=""
    for sentence in sentences:
        candidate=(chosen+" "+sentence).strip()
        if len(candidate)<=90:chosen=candidate
        else:break
    if chosen and len(chosen)>=25 and not chosen.endswith(("…","...")):
        return chosen
    # Prefer a natural clause boundary; leave the text available to the CSS fallback otherwise.
    boundaries=[m for m in re.finditer(r"(?:; |: | — | – |, )",text) if 30<=m.start()<=90]
    if boundaries:
        cut=text[:boundaries[-1].start()].rstrip(" ,;:—–-")
        if cut:return cut+"."
    return text


def card(it, featured=False):
    kind=it["kind"]
    title=it["title"]
    image=it.get("image","")
    img=(f'<img src="{E(image)}" alt="" width="320" height="180" loading="{"eager" if featured else "lazy"}" decoding="async">' if image else "")
    thumb_html=f'<a class="ix-thumb" href="{E(it["href"])}" tabindex="-1" aria-hidden="true">{img}</a>' if img else ""
    meta=it.get("meta","")
    if kind=="article":
        ep=f'<a class="ix-action" href="{E(it["episode"])}" aria-label="{E("Episode: "+title)}">Episode</a>' if it.get("episode") else ""
    else:
        ep=f'<a class="ix-action" href="{E(it["href"])}" aria-label="{E(it.get("action","Unlock →")+" — "+title)}">{E(it.get("action","Unlock →"))}</a>'
    extra=""
    if kind=="companion":
        extra=f' data-ix-order="{it["order"]}" data-ix-original="{it["original"]}"'
        if it.get("month"):extra+=f' data-ix-month="{E(it["month"])}"'
    search=" ".join([title,meta,it.get("search",""),it.get("desc","")])
    desc=it.get("desc","")
    blurb=f'<p class="ix-blurb">{E(card_description(desc,it.get("desc_key","")))}</p>' if desc else ""
    return (f'<li class="ix-card{"" if img else " ix-noimg"}" data-ix-search="{E(search.lower())}"{extra}>'
            +thumb_html+f'<div class="ix-copy"><div class="ix-meta"><span title="{E(meta)}">{E(meta)}</span>{ep}</div>'
            +f'<h3><a class="ix-title" href="{E(it["href"])}">{E(title)}</a></h3>{blurb}</div></li>')

def grid(items, featured=False):
    return '<ul class="ix-grid'+(' ix-featured-grid' if featured else '')+'">'+"\n".join(card(i,featured) for i in items)+'</ul>'

def catalog(items, featured, kind):
    noun="articles" if kind=="article" else "guides"
    section_id="articles-h" if kind=="article" else "ix-browse-h"
    feature_title="Start reading" if kind=="article" else "Latest Companion Guides"
    out=[f'<div class="ix-catalog" data-ix-kind="{kind}">',
         f'<section class="ix-section" aria-labelledby="ix-featured-h"><div class="ix-heading"><h2 id="ix-featured-h">{feature_title}</h2></div>',
         grid(featured,True),'</section>']
    chosen={id(i) for i in featured}
    rest=[i for i in items if id(i) not in chosen]
    groups=[(k,label,[i for i in items if id(i) not in chosen and i["era"]==k]) for k,label in ERAS]
    groups=[g for g in groups if g[2]]
    filter_id="ix-filter" if kind=="article" else "da-filter"
    status_id="ix-status" if kind=="article" else "da-filter-status"
    out.append(f'<div class="ix-browse"><div class="ix-toolbar"><h2 id="{section_id}">Browse by era <span>{len(items)} {noun}</span></h2>'
               f'<form class="ix-search" role="search" hidden><label class="ix-sr" for="{filter_id}">Search {noun}</label>'
               f'<input id="{filter_id}" type="search" autocomplete="off" placeholder="Search {noun}"></form></div>')
    out.append(f'<p class="ix-status" id="{status_id}" aria-live="polite"></p>')
    for k,label,ents in groups:
        out.append(f'<section class="ix-era" id="ix-{k}" aria-labelledby="ix-{k}-h"><div class="ix-group">'
                   f'<div class="ix-group-head"><h3 id="ix-{k}-h">{E(label)}</h3>'
                   f'<span class="ix-count" data-total="{len(ents)}">{len(ents)} {noun if len(ents)!=1 else noun[:-1]}</span></div>'
                   '<div class="ix-group-body">')
        initial,remaining=ents[:2],ents[2:]
        if len(remaining)==1:
            initial,remaining=ents,[]
        out.append(grid(initial))
        if remaining:
            out.append(f'<details class="ix-more"><summary><span class="ix-show">Show {len(remaining)} more {noun if len(remaining)!=1 else noun[:-1]}</span>'
                       f'<span class="ix-hide">Show fewer {noun}</span></summary>{grid(remaining)}</details>')
        out.append('</div></div></section>')
    out.append('</div></div>')
    return "\n".join(out)

def assets(s):
    if 'id="da-index-css"' not in s:s=s.replace("</head>",CSS+"</head>",1)
    s=s.replace(JS,"")
    return s.replace("</head>",JS+"</head>",1)


def articles_catalog(articles):
    items=[]
    for a in articles:
        bright=bright_card_image(article=a["slug"],episode=a.get("ep","") if a["slug"]!="history-of-sleep-timeline-900-1900" else "")
        if not bright:
            image=clean_still(a.get("ep","")) or a.get("hero") or episode_image(a.get("ep",""))
            if thumb_source_is_overlay(image):image=episode_image(a.get("ep",""))
        href=f'/articles/{a["slug"]}/'
        ep=f'/episodes/{a["ep"]}/' if a.get("ep") else ""
        items.append(dict(kind="article",key=a["slug"],title=a["h1"],href=href,episode=ep,
                          image=bright or (image if image.startswith("/img/index-thumbs/stills/") else thumb(image)),desc_key=a["slug"],meta=a["kicker"],desc=plain(a.get("card_desc") or a["desc"]),
                          era=era(a.get("ep",""),a["h1"],a["kicker"],a["slug"]),search=a.get("ep","").replace("-"," ")))
    featured=[i for key in ARTICLE_FEATURED for i in items if i["key"]==key]
    for i in items:
        if len(featured)>=3:break
        if i not in featured:featured.append(i)
    return catalog(items,featured,"article")

def extract_companions(s):
    m=re.search(r"<!-- LIBRARY:START -->(.*?)<!-- LIBRARY:END -->",s,re.S)
    if not m:raise ValueError("Companion library markers missing")
    body=m.group(1)
    doc=Elements(body)
    months={}
    for n in doc.nodes:
        if n["tag"]=="section" and "month" in (n["attrs"].get("class") or "").split():
            months[(n["start"],n["end"])]=n["attrs"].get("id","")
    result=[]
    for order,n in enumerate(n for n in doc.nodes if n["tag"]=="li"):
        attrs=n["attrs"]
        classes=(attrs.get("class") or "").split()
        if "ix-card" in classes:
            original=base64.b64decode(attrs["data-ix-original"]).decode("utf-8")
            result.append((int(attrs["data-ix-order"]),original,attrs.get("data-ix-month","")))
        elif "era-item" in classes:
            month=next((v for (a,b),v in months.items() if a<=n["start"]<b),"")
            result.append((order,doc.outer(n),month))
    result.sort(key=lambda x:x[0])
    return result

def companion_items(s):
    try:
        from articles_text import ARTICLES
    except ImportError:
        ARTICLES=[]
    by_ep={}
    for a in ARTICLES:
        if a.get("ep") and a.get("slug")!="history-of-sleep-timeline-900-1900":
            by_ep.setdefault(a["ep"],a)
    items=[]
    for order,original,month in extract_companions(s):
        d=Elements(original)
        links=[n for n in d.nodes if n["tag"]=="a"]
        if not links:raise ValueError("Companion item has no link: "+original)
        link=next((n for n in links if "getit" in (n["attrs"].get("class") or "").split()),links[-1])
        href=link["attrs"]["href"]
        mains=d.cls("comp-main")
        if not mains:raise ValueError("Companion item has no title")
        title=plain(d.inner(mains[0]))
        match=re.search(r"[?&]ref=comp-([^&#]+)",href)
        if match:slug=match.group(1)
        else:
            slug=Path(href.split("?")[0]).stem
            # Open sample links may use private paths; match the known public slug.
            for known in sorted(set(ERAD)|set(by_ep)|{p.name for p in (ROOT/"episodes").iterdir() if p.is_dir()},key=len,reverse=True):
                if known in href:
                    slug=known;break
        a=by_ep.get(slug,{})
        image=bright_card_image(episode=slug)
        if not image:
            image=clean_still(slug)
            if not image and a.get("hero") and not thumb_source_is_overlay(a["hero"]):
                image=thumb(a["hero"])
            if not image:image=episode_image(slug)
        info=LLMS.get("episodes",{}).get(slug,{})
        rec=ERAD.get(slug,{})
        meta=a.get("kicker") or info.get("place") or rec.get("place") or ""
        desc=plain(a.get("card_desc") or a.get("desc") or "")
        ep_desc=""
        ep_path=ROOT/"episodes"/slug/"index.html"
        if ep_path.is_file():
            ep_html=ep_path.read_text(encoding="utf-8")
            dm=re.search(r'<meta\s+name=["\']description["\']\s+content=["\']([^"\']*)',ep_html,re.I)
            if dm:ep_desc=U(dm.group(1))
        if not desc and ep_desc:
            desc=re.sub(r"^.*?history for sleep:\s*","",ep_desc,flags=re.I)
            desc=desc[:1].upper()+desc[1:]
        if not meta:
            y=year(title)
            label=dict(ERAS)[era(slug,title)]
            meta=(label+" · "+("AD "+str(y) if 0<y<1000 else str(-y)+" BCE" if y<0 else str(y))) if y else label
        meta=meta[0].upper()+meta[1:] if meta else ""
        action=plain(d.inner(link)) if "getit" in (link["attrs"].get("class") or "").split() else "Open guide →"
        clean=re.sub(r"\s*🌙\s*"," — ",title).strip(" —")
        items.append(dict(kind="companion",desc_key=a["slug"] if a.get("slug") and desc==plain(a.get("card_desc") or a.get("desc") or "") else "@"+slug,title=clean,href=href,action=action,image=image,meta=meta,desc=desc,
                          era=era(slug,title,a.get("kicker","")),search=d.nodes[0]["attrs"].get("data-search","")+" "+title,
                          order=order,original=base64.b64encode(original.encode("utf-8")).decode("ascii"),month=month))
    return items

def companions(s):
    items=companion_items(s)
    if not items:raise ValueError("No companion guides found")
    featured=items[:3]
    content=catalog(items,featured,"companion")
    months=[]
    for i in items:
        if i["month"] and i["month"] not in months:months.append(i["month"])
    anchors="".join(f'<span id="{E(m)}" hidden></span>' for m in months)
    if "<!-- IX-COMPANIONS:START -->" not in s:
        d=Elements(s)
        main=d.by_id("da-main")
        signup=d.by_id("signup")
        library=d.by_id("library")
        intro=s[main["inner"]:signup["start"]]
        intro=re.sub(r'<div class="brand">.*?</div>',"",intro,flags=re.S).strip()
        intro=re.sub(r'<div class="sub">.*?</div>',
          '<div class="sub">Free printable guides with maps, timelines, and the people and places behind each episode. Enter your email to get the whole library. Full sleep story transcripts are on many of the <a href="/episodes/">episode pages</a>.</div>',
          intro,flags=re.S)
        top=f'<div class="ix-companion-top"><header class="ix-intro">{intro}</header>{d.outer(signup)}</div>'
        lib=('<div class="ix-library" id="library"><!-- LIBRARY:START -->'+anchors+content+'<!-- LIBRARY:END --></div>')
        s=s[:main["start"]]+'<main id="da-main" tabindex="-1" class="ix-page ix-companions"><!-- IX-COMPANIONS:START -->'+top+lib+'<!-- IX-COMPANIONS:END -->'+s[library["end"]:]
    else:
        s=re.sub(r"<!-- LIBRARY:START -->.*?<!-- LIBRARY:END -->",
                 lambda _: "<!-- LIBRARY:START -->"+anchors+content+"<!-- LIBRARY:END -->",s,count=1,flags=re.S)
    s=s.replace('placeholder="First name (optional)"','placeholder="First name"',1)
    s=re.sub(r'<script[^>]+id="da-grouped-js"[^>]*>.*?<\/script>',"",s,flags=re.S)
    return assets(s)

def article_page(s):
    if 'id="da-index-css"' not in s:
        s=s.replace("</head>",CSS+"</head>",1)
    return assets(s)

def main():
    check="--check" in sys.argv
    import build_articles
    from build_nav import apply
    outputs={
        "articles/index.html":apply("articles/index.html",build_articles.hub_page()),
        "sleep/index.html":companions((ROOT/"sleep/index.html").read_text(encoding="utf-8")),
    }
    # Keep the legacy redirect page's companion cards identical to /sleep/.
    legacy=ROOT/"companions/index.html"
    if legacy.is_file():
        old_sleep=(ROOT/"sleep/index.html").read_text(encoding="utf-8")
        old_legacy=legacy.read_text(encoding="utf-8")
        pattern=r"<!-- LIBRARY:START -->.*?<!-- LIBRARY:END -->"
        new_library=re.search(pattern,outputs["sleep/index.html"],re.S)
        old_library=re.search(pattern,old_sleep,re.S)
        legacy_library=re.search(pattern,old_legacy,re.S)
        if new_library and old_library and legacy_library and old_library.group(0)==legacy_library.group(0):
            outputs["companions/index.html"]=old_legacy[:legacy_library.start()]+new_library.group(0)+old_legacy[legacy_library.end():]
    changed=[]
    for f,s in outputs.items():
        p=ROOT/f
        if p.read_text(encoding="utf-8")!=s:
            changed.append(f)
            if not check:p.write_text(s,encoding="utf-8")
    print(f'{len(changed)} index pages '+("would change" if check else "changed")+(": "+", ".join(changed) if changed else ""))
    if check and changed:sys.exit(1)

if __name__=="__main__":main()
