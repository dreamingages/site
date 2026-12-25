// Dreaming Ages site on Cloudflare (moved from GitHub Pages 5-6 Dec 2026).
// Static files are served straight from Workers static assets. This Worker runs first for /companions/* (PDF download counts) and /companions (exact page) plus /guides* (301 to /sleep/, query string kept)
// (wrangler.jsonc run_worker_first), to count real PDF downloads, and once a day (cron 03:00 UTC = 9 AM Bishkek)
// to email one download summary. Counts live in a SQLite Durable Object (no KV writes).
import { DurableObject } from "cloudflare:workers";

// Crawlers, link-preview fetchers, scripts and monitors are not counted.
const NOT_A_PERSON = /bot|crawl|spider|slurp|scrap|preview|externalhit|externalagent|facebookcatalog|whatsapp|telegram|slack|discord|skype|embedly|iframely|vkshare|pinterest|linkedin|twitter|outbrain|flipboard|tumblr|nuzzel|google-|googleother|feedfetcher|mediapartners|bingpreview|yandex|baidu|duckduck|applebot|petal|semrush|ahrefs|mj12|dotbot|bytespider|gptbot|chatgpt|oai-search|claude|anthropic|perplexity|ccbot|cohere|amazonbot|headless|phantom|puppeteer|playwright|selenium|lighthouse|pagespeed|gtmetrix|curl|wget|python|httpx|aiohttp|go-http|okhttp|java\/|libwww|node-fetch|axios|undici|postman|insomnia|http-client|uptime|monitor|pingdom|check|validator|scanner|site-move|dreamingages|da-ops|grok/i;

// 14 Dec 2026 (companion lock): the PDFs live at /companions/dl-<16 hex>/<slug>.pdf, linked only from the private Companion Library page. Only those are counted.
const SLUG_RE = /^\/companions\/dl-[a-f0-9]{16}\/([a-z0-9][a-z0-9-]{0,120})\.pdf$/;
// The retired public address /companions/<slug>.pdf never 404s: it is a permanent redirect to the signup page (Search Console 404 fix, 14 Dec 2026).
const OLD_PDF_RE = /^\/companions\/([a-z0-9][a-z0-9-]{0,120})\.pdf$/;
// 22 Dec 2026: 11 early episodes unlisted on YouTube and removed from the site (21 Dec) -> 301 to /episodes/.
const REMOVED_EPISODE_SLUGS = new Set(["ancient-troy", "day-of-the-dead", "dracula", "egypt", "feudal-japan", "machu-picchu", "pilgrims-on-the-camino", "pompeii", "the-house-of-wisdom-in-baghdad", "the-ottoman-sultans-palace", "vikings"]);
const REMOVED_PATH_RE = /^\/(?:episodes|reading)\/([a-z0-9-]+)(?:\/(?:index\.html)?)?$/;

// Private files: keep them out of search results even if a link ever leaks.
const PRIVATE_RE = /^\/companions\/(?:dl-[a-f0-9]{16}\/|library-[a-z0-9]+\/)/;
const DEDUPE_MS = 30 * 60 * 1000;   // the same browser fetching the same PDF again within 30 min is one download

function isRealDownload(req, res) {
  if (req.method !== "GET" || res.status !== 200 && res.status !== 206) return false;
  const ua = req.headers.get("user-agent") || "";
  if (ua.length < 20 || NOT_A_PERSON.test(ua)) return false;
  const purpose = (req.headers.get("purpose") || req.headers.get("sec-purpose") || "").toLowerCase();
  if (purpose.includes("prefetch") || purpose.includes("preview")) return false;
  const range = req.headers.get("range");
  if (range && !/^bytes=0-/i.test(range.trim())) return false;   // PDF viewers fetch the rest in byte ranges: only the first counts
  return true;
}

function cleanRef(r) {
  if (!r) return "";
  try { const u = new URL(r); return (u.host + u.pathname).slice(0, 200); } catch { return ""; }
}

async function sha(s) {
  const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(b)].slice(0, 12).map(x => x.toString(16).padStart(2, "0")).join("");
}

export default {
  async fetch(req, env, ctx) {
    const url0 = new URL(req.url);
    // 25 Dec 2026 (Ian approved /sleep/ in the sitemap): /sleep/ is the canonical Companion Guide library page (served as a file).
    // The old library address /companions/ (exact page only, never /companions/dl-* or library pages) 301s to /sleep/, query string kept.
    if (url0.pathname === "/companions" || url0.pathname === "/companions/" || url0.pathname === "/companions/index.html") {
      return Response.redirect("https://dreamingages.com/sleep/" + url0.search, 301);
    }
    if (url0.pathname === "/guides" || url0.pathname === "/guides/" || url0.pathname === "/guides/index.html") {
      return Response.redirect("https://dreamingages.com/sleep/" + url0.search, 301);
    }
    const old = OLD_PDF_RE.exec(url0.pathname);
    // 24 Dec 2026 (Google organic SEO): the retired PDF address also says noindex, so search engines drop it.
    if (old) return new Response(null, { status: 301, headers: { "Location": "https://dreamingages.com/sleep/?ref=pdf-" + old[1] + "#signup", "X-Robots-Tag": "noindex, nofollow" } });
    const rem = REMOVED_PATH_RE.exec(url0.pathname);
    if (rem && REMOVED_EPISODE_SLUGS.has(rem[1])) return Response.redirect("https://dreamingages.com/episodes/", 301);
    let res = await env.ASSETS.fetch(req);
    if (PRIVATE_RE.test(url0.pathname)) { res = new Response(res.body, res); res.headers.set("X-Robots-Tag", "noindex, nofollow, noarchive"); }
    // 24 Dec 2026 (Android download fix): /companions/dl-<token>/<slug>.pdf?download=1 is sent as an attachment so phones save the file
    // instead of only opening it in the browser's PDF viewer. The bare URL stays inline for reading in the browser.
    const dlm = SLUG_RE.exec(url0.pathname);
    if (dlm && url0.searchParams.get("download") === "1" && (res.status === 200 || res.status === 206)) {
      res = new Response(res.body, res);
      res.headers.set("Content-Disposition", `attachment; filename="${dlm[1]}.pdf"`);
    }
    try {
      const url = new URL(req.url);
      const m = SLUG_RE.exec(url.pathname);
      if (m && isRealDownload(req, res)) {
        const ip = req.headers.get("cf-connecting-ip") || "";
        const day = new Date().toISOString().slice(0, 10);
        // visitor key: hashed with the day and slug, never stored raw
        const k = await sha(`${ip}|${req.headers.get("user-agent") || ""}|${m[1]}|${day}`);
        // self-test requests (header x-da-count-test) are stored under a "zz-test-" slug that the summary ignores
        const test = req.headers.has("x-da-count-test");
        const ev = { slug: (test ? "zz-test-" : "") + m[1], ts: Date.now(), country: (req.cf && req.cf.country) || "", ref: cleanRef(req.headers.get("referer")), k: (test ? "t" : "") + k };
        const p = stats(env).record(ev).catch(e => { console.error("record failed", String(e && e.message || e).slice(0, 200)); return "error"; });
        if (!test) ctx.waitUntil(p);
        else { const r = new Response(res.body, res); r.headers.set("x-da-counted", String(await p)); return r; }
      } else if (m && req.headers.has("x-da-count-test")) {
        const r = new Response(res.body, res); r.headers.set("x-da-counted", "filtered"); return r;
      }
    } catch (e) { console.error("count error", String(e && e.message || e).slice(0, 200)); }
    return res;
  },

  async scheduled(event, env, ctx) {
    ctx.waitUntil(dailySummary(env, event.scheduledTime || Date.now()));
  },
};

function stats(env) { return env.SITE_STATS.get(env.SITE_STATS.idFromName("site")); }

const titleOf = slug => slug.split("-").map(w => /^\d+$/.test(w) ? w : w.charAt(0).toUpperCase() + w.slice(1)).join(" ");

async function dailySummary(env, when) {
  const end = when, start = end - 24 * 3600 * 1000;
  const s = stats(env);
  // rows before COUNT_FROM (set at the switch-over) were set-up tests and are never reported
  const from = Date.parse(env.COUNT_FROM || "") || 0;
  const sum = await s.summary(start, end, from);
  if (!sum.total) { await s.note("last_email", JSON.stringify({ at: new Date().toISOString(), skipped: "no downloads" })); return; }
  const bkk = t => new Date(t + 6 * 3600 * 1000).toISOString().replace("T", " ").slice(0, 16) + " Bishkek";
  const lines = sum.bySlug.map(r => `${r.n}  ${titleOf(r.slug)}`);
  const countries = sum.byCountry.map(r => `${r.country || "unknown"} ${r.n}`).join(", ");
  const refs = sum.byRef.map(r => `${r.n}  ${r.ref || "direct / no referrer"}`);
  const text = [
    `Companion PDF downloads, ${bkk(start)} to ${bkk(end)}`,
    ``,
    `Total: ${sum.total} download${sum.total === 1 ? "" : "s"} (${sum.allTime} all-time since tracking began)`,
    ``,
    ...lines,
    ``,
    `Countries: ${countries}`,
    ``,
    `Where they came from:`,
    ...refs,
    ``,
    `Crawlers, link previews and repeat fetches within 30 minutes are not counted.`,
  ].join("\n");
  const esc = x => String(x).replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
  const html = `<div style="font-family:Arial,sans-serif;font-size:15px;color:#222">
<p>Companion PDF downloads, ${esc(bkk(start))} to ${esc(bkk(end))}</p>
<p><b>Total: ${sum.total}</b> <span style="color:#666">(${sum.allTime} all-time since tracking began)</span></p>
<table cellpadding="4" style="border-collapse:collapse">${sum.bySlug.map(r => `<tr><td style="text-align:right"><b>${r.n}</b></td><td>${esc(titleOf(r.slug))}</td></tr>`).join("")}</table>
<p>Countries: ${esc(countries)}</p>
<p>Where they came from:<br>${refs.map(esc).join("<br>")}</p>
<p style="color:#888;font-size:12px">Crawlers, link previews and repeat fetches within 30 minutes are not counted.</p></div>`;
  const subject = `Dreaming Ages: ${sum.total} companion download${sum.total === 1 ? "" : "s"} in the last 24 hours`;
  try {
    await env.SUMMARY_EMAIL.send({ from: { email: env.SUMMARY_FROM, name: "Dreaming Ages" }, to: env.SUMMARY_TO, subject, text, html });
    await s.note("last_email", JSON.stringify({ at: new Date().toISOString(), sent: true, total: sum.total }));
  } catch (e) {
    const err = String(e && (e.code || "") + " " + (e.message || e)).slice(0, 300);
    console.error("summary email failed", err);
    await s.note("last_email", JSON.stringify({ at: new Date().toISOString(), sent: false, error: err, total: sum.total }));
  }
}

export class SiteStats extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    this.sql.exec(`CREATE TABLE IF NOT EXISTS dl (id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, slug TEXT NOT NULL, country TEXT, ref TEXT, k TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS dl_ts ON dl(ts);
      CREATE INDEX IF NOT EXISTS dl_k ON dl(k, ts);
      CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, val TEXT)`);
  }
  record(ev) {
    const dup = this.sql.exec("SELECT 1 FROM dl WHERE k = ? AND ts > ? LIMIT 1", ev.k, ev.ts - DEDUPE_MS).toArray();
    if (dup.length) return false;
    this.sql.exec("INSERT INTO dl (ts, slug, country, ref, k) VALUES (?, ?, ?, ?, ?)", ev.ts, ev.slug, ev.country, ev.ref, ev.k);
    return true;
  }
  summary(start, end, from) {
    const q = (s, ...a) => this.sql.exec(s, ...a).toArray();
    return {
      total: q("SELECT COUNT(*) n FROM dl WHERE ts >= ? AND ts < ? AND slug NOT LIKE 'zz-test-%' AND ts >= ?", start, end, from)[0].n,
      allTime: q("SELECT COUNT(*) n FROM dl WHERE slug NOT LIKE 'zz-test-%' AND ts >= ?", from)[0].n,
      bySlug: q("SELECT slug, COUNT(*) n FROM dl WHERE ts >= ? AND ts < ? AND slug NOT LIKE 'zz-test-%' AND ts >= ? GROUP BY slug ORDER BY n DESC, slug", start, end, from),
      byCountry: q("SELECT country, COUNT(*) n FROM dl WHERE ts >= ? AND ts < ? AND slug NOT LIKE 'zz-test-%' AND ts >= ? GROUP BY country ORDER BY n DESC LIMIT 10", start, end, from),
      byRef: q("SELECT ref, COUNT(*) n FROM dl WHERE ts >= ? AND ts < ? AND slug NOT LIKE 'zz-test-%' AND ts >= ? GROUP BY ref ORDER BY n DESC LIMIT 10", start, end, from),
    };
  }
  note(key, val) { this.sql.exec("INSERT OR REPLACE INTO meta (key, val) VALUES (?, ?)", key, val); }
}
