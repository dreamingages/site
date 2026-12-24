/* Dreaming Ages Companion Library signup (Kit form).
   14 Dec 2026 (Ian approved the lock): companion PDFs are no longer opened by a device flag. A signup posts to Kit (real success only);
   Kit's own confirmation + incentive email carries the link to the private Companion Library. 15 Dec 2026: the thank-you also shows that library link at once (see done()); no PDF address is known here.
   Unlock only on status:"success" after a well-formed email (Kit has returned success for empty/invalid posts, and "quarantined" when a
   recaptcha check is required). No email, cookies or accounts are stored on the device. */
(function () {
  var EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
  var FORM_DEFAULT = "https://app.kit.com/forms/10038283/subscriptions";

  function okEmail(v) {
    return EMAIL.test(String(v || "").trim());
  }
  // 15 Dec 2026 (Ian approved): after a real Kit success the thank-you gives the private library link at once, names the welcome email's
  // subject and points to Promotions/Spam. 24 Dec 2026 (Ian approved): single opt-in, so no confirm step; the welcome email subject is
  // "Your Companion Guide library is ready \uD83C\uDF19". Keep WELCOME_SUBJECT identical to the subject of the Kit welcome email.
  var WELCOME_SUBJECT = "Your Companion Guide library is ready \uD83C\uDF19";
  var LIB_PATH = atob("L2NvbXBhbmlvbnMvbGlicmFyeS0xbHMwem4wM2sya2JyNy8=");   // the private Companion Library; only ever shown after a successful signup
  function ensureCss() {
    if (document.getElementById("da-unlock-css")) return;
    var st = document.createElement("style");
    st.id = "da-unlock-css";
    st.textContent =
      ":root:root body .da-unlock-ok a.da-lib-btn{display:block;box-sizing:border-box;max-width:30rem;margin:.9rem auto 1rem;padding:.8rem 1rem;border-radius:8px;background:#d9c98f;color:#141a30;font:inherit;font-weight:bold;text-align:center;text-decoration:none}" +
      ":root:root body .da-unlock-ok a.da-lib-btn:hover,:root:root body .da-unlock-ok a.da-lib-btn:focus{filter:brightness(1.08);text-decoration:underline}" +
      ":root:root[data-theme=\"day\"] body .da-unlock-ok a.da-lib-btn{background:#7a5200;color:#fffdf6}";
    document.head.appendChild(st);
  }
  function done(f) {
    if (f.getAttribute("data-da-done")) return;
    f.setAttribute("data-da-done", "1");
    ensureCss();
    var box = document.createElement("div");
    box.className = "da-unlock-ok";
    box.setAttribute("role", "status");
    box.innerHTML =
      "<p><strong>Thank you. Your library is ready.</strong></p>" +
      '<p><a class="da-lib-btn" href="' + LIB_PATH + '">Open the Companion Library</a></p>' +
      "<p>We have also emailed you from hello@dreamingages.com. The subject is \u201C" + WELCOME_SUBJECT + "\u201D, with the link to your Companion Guide library. If you do not see it within a few minutes, check your Promotions or Spam folder.</p>";
    f.hidden = true;
    f.insertAdjacentElement("afterend", box);
    var m = f.parentNode && f.parentNode.querySelector(".da-unlock-msg");
    if (m) m.remove();
  }
  function failMsg(f, text) {
    var msg = f.parentNode && f.parentNode.querySelector(".da-unlock-msg");
    if (!msg) {
      msg = document.createElement("p");
      msg.className = "da-unlock-msg consent";
      msg.setAttribute("role", "alert");
      f.insertAdjacentElement("afterend", msg);
    }
    msg.textContent = text;
    return msg;
  }

/* ---- Kit client (what Kit's own ck.js does) -------------------------------
     Kit answers a post with status "success", "quarantined" (security check
     needed) or "failed". A quarantined post only becomes a subscriber after the
     visitor passes the check in Kit's own page, shown here in a dialog. Only a
     real success (or a confirmed check) resolves, so only that unlocks. */
  var KIT_ORIGINS = ["https://app.kit.com", "https://app.convertkit.com"];
  function uuid() {
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
      var r = (Math.random() * 16) | 0;
      return (c === "x" ? r : (r & 3) | 8).toString(16);
    });
  }
  function guard(url) {
    return new Promise(function (resolve, reject) {
      var prev = document.activeElement;
      var wrap = document.createElement("div");
      wrap.setAttribute("role", "dialog");
      wrap.setAttribute("aria-modal", "true");
      wrap.setAttribute("aria-label", "Quick security check");
      wrap.style.cssText = "position:fixed;inset:0;z-index:2147483000;background:rgba(5,8,20,.82);display:flex;align-items:center;justify-content:center;padding:12px";
      var box = document.createElement("div");
      box.style.cssText = "position:relative;background:#fff;border-radius:12px;width:100%;max-width:440px;height:min(560px,92vh);overflow:hidden";
      var x = document.createElement("button");
      x.type = "button"; x.textContent = "Close"; x.setAttribute("aria-label", "Close the security check");
      x.style.cssText = "position:absolute;top:6px;right:6px;z-index:2;padding:6px 12px;border:1px solid #888;border-radius:999px;background:#fff;color:#222;font:14px Georgia,serif;cursor:pointer";
      var fr = document.createElement("iframe");
      fr.title = "Security check"; fr.style.cssText = "border:0;width:100%;height:100%;display:block";
      fr.src = url;
      box.appendChild(fr); box.appendChild(x); wrap.appendChild(box); document.body.appendChild(wrap);
      x.focus();
      function done(ok) {
        removeEventListener("message", onMsg); removeEventListener("keydown", onKey);
        wrap.remove(); if (prev && prev.focus) prev.focus();
        ok ? resolve() : reject({ kit: 1, closed: 1 });
      }
      function onMsg(e) {
        if (KIT_ORIGINS.indexOf(e.origin) < 0 || e.source !== fr.contentWindow) return;
        if (e.data && e.data.name === "ckjs:guard:confirmed") done(true);
      }
      function onKey(e) { if (e.key === "Escape") done(false); }
      x.addEventListener("click", function () { done(false); });
      addEventListener("message", onMsg); addEventListener("keydown", onKey);
    });
  }
  // 15 Dec 2026: GA4 click events. Enhanced-measurement file_download/click did not fire on the API-created stream in headless tests, so these are explicit.
  document.addEventListener("click", function (e) {
    try {
      if (!window.gtag) return;
      var a = e.target && e.target.closest ? e.target.closest("a[href]") : null;
      if (!a) return;
      var u = new URL(a.getAttribute("href"), location.href);
      if (a.classList && a.classList.contains("da-lib-btn")) window.gtag("event", "library_open", { link_url: u.href, page_path: location.pathname });
      else if (/\.pdf$/i.test(u.pathname)) window.gtag("event", "pdf_download", { file_name: u.pathname.split("/").pop(), link_url: u.href, page_path: location.pathname });
      else if (/(^|\.)(youtube\.com|youtu\.be|youtube-nocookie\.com)$/i.test(u.hostname)) window.gtag("event", "youtube_click", { link_url: u.href, link_domain: u.hostname, page_path: location.pathname });
      // 22 Dec 2026 (#4): Subscribe CTAs (?sub_confirmation=1) also fire youtube_subscribe_click; the click still counts as youtube_click above.
      if (/(^|\.)youtube\.com$/i.test(u.hostname) && u.searchParams.get("sub_confirmation") === "1") window.gtag("event", "youtube_subscribe_click", { page_path: location.pathname, link_url: u.href, link_domain: u.hostname, method: "subscribe_cta" });
      // 22 Dec 2026 (#4): podcast-app links (show or episode) fire podcast_click with method spotify / apple_podcasts.
      else if (/(^|\.)spotify\.com$/i.test(u.hostname)) window.gtag("event", "podcast_click", { page_path: location.pathname, link_url: u.href, link_domain: u.hostname, method: "spotify" });
      else if (/(^|\.)podcasts\.apple\.com$/i.test(u.hostname)) window.gtag("event", "podcast_click", { page_path: location.pathname, link_url: u.href, link_domain: u.hostname, method: "apple_podcasts" });
    } catch (err) {}
  }, true);
  function trackSignUp() {   // 15 Dec 2026: GA4 sign_up (key event) once Kit accepts the form
    try { if (window.gtag) window.gtag("event", "sign_up", { method: "kit_form", page_path: location.pathname }); } catch (e) {}
  }
  function trackFormView(f) {   // 15 Dec 2026: GA4 form_view the first time a signup form scrolls into view (once per form per page view)
    var fire = function () { try { if (window.gtag) window.gtag("event", "form_view", { form_id: f.getAttribute("data-sv-form") || "kit", page_path: location.pathname }); } catch (e) {} };
    if (!("IntersectionObserver" in window)) return;
    var io = new IntersectionObserver(function (es) {
      for (var i = 0; i < es.length; i++) if (es[i].isIntersecting) { io.disconnect(); fire(); return; }
    }, { threshold: 0.5 });
    io.observe(f);
  }
  function kitPost(action, fd) {
    if (!window.fetch) return Promise.reject({ net: 1 });
    fd.append("token", ""); fd.append("referrer", document.referrer || "");
    fd.append("host", location.href); fd.append("search", location.search);
    fd.append("user", uuid()); fd.append("ckjs_version", "6");
    var ctl = window.AbortController ? new AbortController() : null;
    var to = setTimeout(function () { if (ctl) ctl.abort(); }, 20000);
    return fetch(action || FORM_DEFAULT, {
      method: "POST", body: fd, headers: { Accept: "application/json", "X-CKJS-Version": "6" },
      signal: ctl ? ctl.signal : undefined
    }).then(
      function (r) {
        clearTimeout(to);
        return r.json().catch(function () { return {}; }).then(function (j) {
          var s = j && j.status;
          if (r.ok && s === "success") { trackSignUp(); return j; }
          if (r.ok && s === "quarantined" && j.url && /^https:\/\/app\.(kit|convertkit)\.com\//.test(j.url)) return guard(j.url).then(function () { trackSignUp(); return j; });
          throw { kit: 1 };
        });
      },
      function () { clearTimeout(to); throw { net: 1 }; }
    );
  }
  window.daKit = { post: kitPost };

  function wireForms() {
    document.querySelectorAll("form.kit-placeholder, form[data-sv-form]").forEach(function (f) {
      if (f.getAttribute("data-da-wired")) return;
      f.setAttribute("data-da-wired", "1");
      trackFormView(f);
      f.addEventListener("submit", function (e) {
        e.preventDefault();
        var email = f.querySelector("[name=email_address], input[type=email]");
        var btn = f.querySelector("[type=submit], button");
        var v = email && String(email.value || "").trim();
        if (!okEmail(v)) {
          failMsg(f, "Please enter a full email address, like name@example.com.");
          if (email) email.focus();
          return;
        }
        failMsg(f, "");
        if (btn) {
          btn.disabled = true;
          if (!btn.getAttribute("data-old")) btn.setAttribute("data-old", btn.textContent);
          btn.textContent = "One moment…";
        }
        var fd = new FormData(f);
        var action = f.getAttribute("action") || FORM_DEFAULT;
        kitPost(action, fd)
          .then(function () { done(f); })
          .catch(function (err) {
            failMsg(
              f,
              err && err.net
                ? "We couldn’t reach our email service just now. Please check your connection and try again. If it keeps happening, write to hello@dreamingages.com."
                : err && err.closed
                ? "The security check wasn’t finished, so nothing was sent. Please try again."
                : "That didn’t go through. Please check your email address and try again. If it keeps happening, write to hello@dreamingages.com."
            );
            if (btn) {
              btn.disabled = false;
              btn.textContent = btn.getAttribute("data-old") || "Email me the Companion Library";
            }
          });
      });
    });
  }
  function boot() { wireForms(); }

  // kept for the sleep quiz, which calls set() after its own signup; there is nothing to open on the device any more
  window.daGuidesUnlock = { set: function () {}, on: function () { return false; }, okEmail: okEmail };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
