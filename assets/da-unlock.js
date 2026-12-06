/* Dreaming Ages Companion Guide unlock.
   After a successful Kit signup (form 10038283) with a valid email, or on return
   visits to this browser, guides open on the spot. Flag only (da-guides=1) — no
   email, no cookies, no accounts. Unlock only on status:"success" after a well-formed email (Kit has returned
   success for empty/invalid posts, and "quarantined" when a recaptcha check is required). */
(function () {
  var KEY = "da-guides";
  var LIB = "/companions/library-tr0ipvmtge/";
  var EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

  function on() {
    try { return localStorage.getItem(KEY) === "1"; } catch (e) { return false; }
  }
  function setOn() {
    try { localStorage.setItem(KEY, "1"); } catch (e) {}
  }
  function okEmail(v) {
    return EMAIL.test(String(v || "").trim());
  }
  function pdfOf(el) {
    var d = el.getAttribute("data-pdf");
    if (d) return d;
    var href = el.getAttribute("href") || "";
    var m = href.match(/[?&]ref=(?:comp|ep)-([a-z0-9-]+)/i);
    return m ? "/companions/" + m[1] + ".pdf" : "";
  }
  function isEmailCta(a) {
    var href = a.getAttribute("href") || "";
    var label = (a.textContent || "").replace(/\s+/g, " ").trim();
    if (a.getAttribute("data-pdf")) return true;
    if (/#signup/.test(href) && /\/(companions|sleep)\/?/.test(href)) return true;
    return (
      label === "Get it free by email" ||
      label === "Get every guide by email" ||
      label === "Get the free companion guides" ||
      /^Get the .+ guide$/.test(label)
    );
  }
  function libraryOf(root) {
    var f = (root || document).querySelector("form.kit-placeholder, form[data-sv-form]");
    var lib = f && f.getAttribute("data-library");
    return lib || LIB;
  }
  function rewriteCtas(lib) {
    document.querySelectorAll("a").forEach(function (a) {
      if (a.getAttribute("data-da-rewritten")) return;
      if (!isEmailCta(a)) return;
      var label = (a.textContent || "").replace(/\s+/g, " ").trim();
      a.setAttribute("data-da-rewritten", "1");
      if (label === "Get every guide by email" || label === "Get the free companion guides") {
        a.href = lib;
        a.textContent = a.classList.contains("tl") ? "Open your companion guides" : "Open the library";
        return;
      }
      var pdf = pdfOf(a);
      if (pdf) {
        a.href = pdf;
        if (label === "Get it free by email" || a.classList.contains("getit")) a.textContent = "Download";
        else if (/^Get the .+ guide$/.test(label)) a.textContent = label.replace(/^Get the /, "Download the ") + " (PDF)";
        else a.textContent = "Download";
      }
    });
  }
  function swapForms(lib) {
    document.querySelectorAll("form.kit-placeholder, form[data-sv-form]").forEach(function (f) {
      if (f.getAttribute("data-da-unlocked")) return;
      f.setAttribute("data-da-unlocked", "1");
      var box = document.createElement("div");
      box.className = "da-unlock-ok";
      box.setAttribute("role", "status");
      box.innerHTML =
        "<p>You're in. Your guides are open on this device.</p>" +
        "<p>We've also emailed you a confirmation from hello@dreamingages.com. Check your inbox (and Promotions) and click the link, so next week's guide reaches you too.</p>" +
        '<p><a class="btn" href="' + lib + '">Open the Companion Guide library</a></p>';
      f.hidden = true;
      f.insertAdjacentElement("afterend", box);
    });
    document.querySelectorAll("p.consent, p.fine").forEach(function (p) {
      if (!/Already signed up\?/.test(p.innerHTML)) return;
      p.innerHTML =
        'Already signed up on this device? Your guides are unlocked. Your library link is also in your first email from <a href="mailto:hello@dreamingages.com">hello@dreamingages.com</a>.';
    });
  }
  function unlock() {
    var lib = libraryOf(document);
    document.documentElement.setAttribute("data-da-guides", "on");
    rewriteCtas(lib);
    swapForms(lib);
  }
  function arm() {
    setOn();
    unlock();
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
  function kitPost(action, fd) {
    if (!window.fetch) return Promise.reject({ net: 1 });
    fd.append("token", ""); fd.append("referrer", document.referrer || "");
    fd.append("host", location.href); fd.append("search", location.search);
    fd.append("user", uuid()); fd.append("ckjs_version", "6");
    var ctl = window.AbortController ? new AbortController() : null;
    var to = setTimeout(function () { if (ctl) ctl.abort(); }, 20000);
    return fetch(action || "https://app.kit.com/forms/10038283/subscriptions", {
      method: "POST", body: fd, headers: { Accept: "application/json", "X-CKJS-Version": "6" },
      signal: ctl ? ctl.signal : undefined
    }).then(
      function (r) {
        clearTimeout(to);
        return r.json().catch(function () { return {}; }).then(function (j) {
          var s = j && j.status;
          if (r.ok && s === "success") return j;
          if (r.ok && s === "quarantined" && j.url && /^https:\/\/app\.(kit|convertkit)\.com\//.test(j.url)) return guard(j.url).then(function () { return j; });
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
        var action = f.getAttribute("action") || "https://app.kit.com/forms/10038283/subscriptions";
        kitPost(action, fd)
          .then(function () { arm(); })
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
              btn.textContent = btn.getAttribute("data-old") || "Send me the Companion Guide library";
            }
          });
      });
    });
  }
  function boot() {
    if (on()) unlock();
    else if (/^\/welcome\/?$/.test(location.pathname) && /^https:\/\/(app|[a-z0-9-]+)\.(kit|convertkit)\.com\//.test(document.referrer || "")) arm();   // only when Kit just sent the visitor here, never for a plain visit
    wireForms();
  }

  window.daGuidesUnlock = { set: arm, on: on, key: KEY, lib: LIB, okEmail: okEmail };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
  addEventListener("storage", function (e) {
    if (e.key === KEY && e.newValue === "1") unlock();
  });
})();
