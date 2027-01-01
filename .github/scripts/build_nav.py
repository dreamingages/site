#!/usr/bin/env python3
"""Shared Dreaming Ages header and footer. Applied by the page generators.
Run from the site root: python3 .github/scripts/build_nav.py [--check]"""
import re, subprocess, sys, os
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent

YT = "https://www.youtube.com/@DreamingAgesHistory"
YT_MUSIC = "https://music.youtube.com/playlist?list=PLDM7cZSRUIeE"
SPOT = "https://open.spotify.com/show/1yXCmMATNP3JGeYehVtYCt"
APPLE = "https://podcasts.apple.com/us/podcast/id6819722484"
RSS = "https://anchor.fm/s/1182cd9b8/podcast/rss"
BMC = "https://buymeacoffee.com/dreamingages"

def cur(cond):
    return ' aria-current="page"' if cond else ""

def page_url(f):
    f = f.replace(os.sep, "/")
    if f == "404.html": return "/404.html"
    return "/" + f[:-len("index.html")]

def header(f, old):
    url = page_url(f)
    ab = " abs" if "da-topnav abs" in old else ""
    logo = re.search(r'<a class="wm".*?</a>', old, re.S).group(0)
    logo = re.sub(r'\s*aria-current="[^"]*"', "", logo)
    if url == "/":
        logo = logo.replace('<a class="wm"', '<a class="wm" aria-current="page"', 1)
    if "wm-logo" not in logo:
        logo = logo.replace('>', '><img class="wm-logo" src="/img/logo_dusk_circle_256.webp" width="36" height="36" alt="">', 1)
    btn = re.search(r'<button type="button" class="da-theme".*?</button>', old, re.S)
    btn = btn.group(0) if btn else '<button type="button" class="da-theme" aria-label="Switch to Day mode" hidden><svg aria-hidden="true" focusable="false" width="18" height="18" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4.2" fill="currentColor"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg><span>Day mode</span></button>'
    eps = url == "/episodes/"
    arts = url == "/articles/"
    comp = url in ("/sleep/", "/companions/")
    return (f'<nav class="da-topnav{ab} da-nav2" aria-label="Main">{logo}'
        f'<input type="checkbox" id="da-menu-cb" class="da-menu-cb" aria-controls="da-menu" aria-label="Menu">'
        f'<label for="da-menu-cb" class="da-menu-btn" aria-hidden="true"><span class="da-bars"></span>Menu</label>'
        f'<div class="da-menu" id="da-menu">'
        f'<a href="/episodes/"{cur(eps)}>Episodes</a>'
        f'<a href="/articles/"{cur(arts)}>Articles</a>'
        f'<a href="/sleep/"{cur(comp)}>Companion Guides</a>'
        f'<details class="da-listen"><summary>Listen</summary><ul>'
        f'<li><a href="{YT_MUSIC}">YouTube Music</a></li><li><a href="{SPOT}">Spotify</a></li>'
        f'<li><a href="{APPLE}">Apple Podcasts</a></li><li><a href="{RSS}">RSS feed</a></li>'
        f'</ul></details>'
        f'<a class="da-cta" href="{YT}">Watch on YouTube</a>'
        f'</div>{btn}</nav>')

def li(href, text, url, ext=False):
    extra = ' target="_blank" rel="noopener"' if ext else ""
    return f'<li><a href="{href}"{cur(url == href)}{extra}>{text}</a></li>'

def footer(f):
    url = page_url(f)
    cols = [
        ("Explore", [li("/episodes/", "Episodes", url), li("/articles/", "Articles", url), li("/sleep/", "Companion Guides", url), li("/reading/", "Reading lists", url), li("/sleep-quiz/", "Sleep quiz", url)]),
        ("Sleep", [li("/history-for-sleep/", "History for sleep", url), li("/bedtime-history-stories/", "Bedtime stories", url), li("/sleep-guide/", "Sleep guide", url)]),
        ("Listen", [f'<li><a href="{YT_MUSIC}">YouTube Music</a></li>', f'<li><a href="{SPOT}">Spotify</a></li>', f'<li><a href="{APPLE}">Apple Podcasts</a></li>', f'<li><a href="{RSS}">RSS feed</a></li>']),
        ("About", [li("/our-approach/", "Our approach", url), f'<li><a href="{BMC}" target="_blank" rel="noopener">Support the channel</a></li>', li("/accessibility/", "Accessibility", url), li("/privacy/", "Privacy", url), li("/terms/", "Terms", url)]),
    ]
    colhtml = "".join(f'<div class="da-foot-col"><h2>{h}</h2><ul>{"".join(items)}</ul></div>' for h, items in cols)
    return ('<nav class="da-site da-foot2" aria-label="Footer"><div class="da-foot-top">'
        '<div class="da-foot-brand"><div class="da-foot-copy">'
        '<p class="da-news-h">Quiet history, by email</p>'
        '<p class="da-news-p">Sign up to receive the free Companion Guide library.</p></div>'
        '<div class="da-foot-signup"><form class="kit-placeholder da-kit da-foot-kit" action="https://app.kit.com/forms/10038283/subscriptions" method="post" data-sv-form="10038283" data-uid="d09dc2b5c3" data-ref="footer">'
        '<label class="da-fl" for="da-foot-email">Email address</label>'
        '<input id="da-foot-email" type="email" name="email_address" placeholder="Your email" required autocomplete="email">'
        '<button type="submit">Subscribe</button></form></div></div>'
        f'<div class="da-foot-cols">{colhtml}</div></div>'
        '<div class="da-foot-base"><span>Every episode and guide is free.</span><a href="mailto:hello@dreamingages.com">hello@dreamingages.com</a></div></nav>')

HEAD_LINKS = '<link rel="stylesheet" href="/assets/da-nav.css"><script src="/assets/da-nav.js" defer></script>'

def apply(f, s):
    f = str(f)
    if f.startswith("./"): f = f[2:]
    if f == "guides/index.html":
        return s
    m = re.search(r'<nav class="da-topnav[^"]*".*?</nav>', s, re.S)
    if not m:
        return s
    s = s[:m.start()] + header(f, m.group(0)) + s[m.end():]

    # Remove redundant older mini-footers; keep AI disclosures and sources.
    s = re.sub(r'<footer><a href="https://www\.youtube\.com/@DreamingAgesHistory(?:\?sub_confirmation=1)?">Listen on YouTube</a> · <a href="https://buymeacoffee\.com/dreamingages">Buy (?:me|us) a coffee</a></footer>', "", s)
    if f in ("privacy/index.html", "terms/index.html"):
        s = s.replace('<footer><a href="/">Dreaming Ages</a></footer>', "")
    s = re.sub(r'<p>Also see: <a href="/(?:bedtime-history-stories|history-for-sleep)/">[^<]*</a> · <a href="/sleep-guide/">Sleep guide</a> · <a href="/reading/">Reading lists</a></p>\n?', "", s)

    s = re.sub(r'\n<!--DA-SITE-FOOTER:START-->.*?<!--DA-SITE-FOOTER:END-->', "", s, flags=re.S)
    s = re.sub(r'<nav class="da-site[^"]*".*?</nav>', "", s, flags=re.S)
    block = "\n<!--DA-SITE-FOOTER:START-->" + footer(f) + "<!--DA-SITE-FOOTER:END-->"
    idx = s.rfind("</body>")
    if idx < 0:
        raise ValueError(f"{f}: no closing body")
    s = s[:idx] + block + s[idx:]

    # Keep assets beside the readability stylesheet, away from the generated entity block at the end of <head>.
    if HEAD_LINKS not in s:
        readable = '<link rel="stylesheet" href="/assets/da-readable.css">'
        if readable in s:
            s = s.replace(readable, readable + HEAD_LINKS, 1)
        else:
            idx = s.find("<!--DA-ENTITY:START-->")
            if idx < 0:
                idx = s.find("</head>")
            s = s[:idx] + HEAD_LINKS + s[idx:]
    s = s.replace('<html lang="en" class="da-nojs"', '<html lang="en"', 1)
    if f == "sleep-quiz/index.html" and 'class="da-quiz-page"' not in s:
        s = s.replace("<body>", '<body class="da-quiz-page">', 1)
    return s

def pages():
    tracked = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.html"], cwd=ROOT, text=True).splitlines()
    return sorted(set(tracked))

def main():
    check = "--check" in sys.argv
    changed = []
    for f in pages():
        p = ROOT / f
        if not p.is_file(): continue
        s = p.read_text(encoding="utf-8")
        n = apply(f, s)
        if n != s:
            changed.append(f)
            if not check:
                p.write_text(n, encoding="utf-8")
    print(f"{len(changed)} pages {'would change' if check else 'changed'}")
    if check and changed:
        print("\n".join(changed))
        sys.exit(1)

if __name__ == "__main__":
    main()
