/* ==========================================================================
 * Riqtit Savings — Admin Control Plane helpers.
 * Vanilla JavaScript only; no external dependencies.
 * Exposes window.postJSON(url, body) for console/debug use.
 * ========================================================================== */
(function () {
  "use strict";

  function each(list, fn) {
    return Array.prototype.forEach.call(list, fn);
  }

  function byId(id) {
    return document.getElementById(id);
  }

  /* ------------------------------------------------------------------ */
  /* Flash banners                                                       */
  /* ------------------------------------------------------------------ */

  function showBanner(kind, text) {
    var area = byId("flashArea");
    if (!area) { return; }
    var existing = area.querySelector("[data-js-flash]");
    if (existing && existing.parentNode) {
      existing.parentNode.removeChild(existing);
    }
    var box = document.createElement("div");
    box.className = "flash-banner " + (kind === "error" ? "flash-error" : "flash-ok");
    box.setAttribute("data-js-flash", "1");

    var msg = document.createElement("span");
    msg.className = "flash-text";
    msg.textContent = String(text == null ? "" : text);

    var close = document.createElement("button");
    close.type = "button";
    close.className = "flash-close";
    close.setAttribute("aria-label", "Dismiss message");
    close.textContent = "\u00D7";
    close.addEventListener("click", function () {
      if (box.parentNode) { box.parentNode.removeChild(box); }
    });

    box.appendChild(msg);
    box.appendChild(close);
    area.appendChild(box);
  }

  function pickMessage(data, fallback) {
    if (data && typeof data === "object") {
      if (typeof data.message === "string" && data.message) { return data.message; }
      if (typeof data.detail === "string" && data.detail) { return data.detail; }
      if (data.detail && typeof data.detail === "object") {
        try { return JSON.stringify(data.detail); } catch (e) { /* fall through */ }
      }
      if (typeof data.error === "string" && data.error) { return data.error; }
    }
    return fallback;
  }

  /* ------------------------------------------------------------------ */
  /* Fetch helper                                                         */
  /*                                                                      */
  /* postJSON(url, body, opts)                                            */
  /*   opts.method  HTTP method (default "POST")                          */
  /*   opts.reload  reload the page after success (default true)          */
  /* Shows the returned message/error as a dismissible banner, then       */
  /* reloads when the request succeeded and reload was not disabled.      */
  /* ------------------------------------------------------------------ */

  function postJSON(url, body, opts) {
    opts = opts || {};
    var method = opts.method || "POST";
    var shouldReload = opts.reload !== false;
    return fetch(url, {
      method: method,
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body === undefined ? {} : body)
    }).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) {
        var httpOk = res.ok;
        var appOk = (data && typeof data.ok === "boolean") ? data.ok : true;
        var ok = httpOk && appOk;
        var fallback = ok ? "Done." : "Request failed (HTTP " + res.status + ").";
        var text = pickMessage(data, fallback);
        if (ok && data && typeof data.mode === "string" && data.mode) {
          text = text + " — mode: " + data.mode;
        }
        showBanner(ok ? "ok" : "error", text);
        if (httpOk && shouldReload) {
          window.setTimeout(function () { window.location.reload(); }, 1400);
        }
        return { ok: ok, httpOk: httpOk, status: res.status, data: data };
      });
    }).catch(function (err) {
      showBanner("error", "Network error: " + (err && err.message ? err.message : "request failed"));
      return { ok: false, httpOk: false, status: 0, data: {} };
    });
  }

  /* Expose for console/debug use. */
  window.postJSON = postJSON;

  /* ------------------------------------------------------------------ */
  /* Generic [data-post] action buttons                                   */
  /*                                                                      */
  /*   data-post="URL"            endpoint to POST (empty JSON body)      */
  /*   data-confirm="message"     ask window.confirm() before sending     */
  /*   data-noreload="1"          do not reload after success             */
  /*   data-loading-text="…"      label while the request is in flight    */
  /* ------------------------------------------------------------------ */

  function initPostButtons() {
    each(document.querySelectorAll("[data-post]"), function (btn) {
      btn.addEventListener("click", function () {
        if (btn.disabled) { return; }
        var url = btn.getAttribute("data-post");
        if (!url) { return; }
        var confirmText = btn.getAttribute("data-confirm");
        if (confirmText && !window.confirm(confirmText)) { return; }
        var noReload = btn.hasAttribute("data-noreload");
        var original = btn.textContent;
        var loadingText = btn.getAttribute("data-loading-text");
        btn.disabled = true;
        if (loadingText) { btn.textContent = loadingText; }
        postJSON(url, {}, { reload: !noReload }).then(function (result) {
          if (!(result.httpOk && !noReload)) {
            btn.disabled = false;
            btn.textContent = original;
          }
        });
      });
    });
  }

  /* ------------------------------------------------------------------ */
  /* Settings rows (PUT /admin/api/settings/<key>)                        */
  /* ------------------------------------------------------------------ */

  function initSettingForms() {
    each(document.querySelectorAll("form[data-setting-form]"), function (form) {
      var key = form.getAttribute("data-key") || "";
      var type = form.getAttribute("data-type") || "string";
      var control = form.querySelector('[name="value"]');
      var submit = form.querySelector('button[type="submit"]');
      if (!control) { return; }

      if (type === "bool") {
        control.addEventListener("change", function () {
          var label = form.querySelector("[data-toggle-text]");
          if (label) { label.textContent = control.checked ? "On" : "Off"; }
        });
      }

      form.addEventListener("submit", function (ev) {
        ev.preventDefault();
        var value;
        if (type === "bool") {
          value = control.checked === true;
        } else {
          value = String(control.value == null ? "" : control.value).trim();
          if (type === "json" && value) {
            try {
              JSON.parse(value);
            } catch (err) {
              showBanner("error", "Invalid JSON for " + key + ": " + err.message);
              return;
            }
          }
        }
        if (submit) { submit.disabled = true; }
        postJSON("/admin/api/settings/" + encodeURIComponent(key), { value: value }, { method: "PUT" })
          .then(function (result) {
            if (!result.httpOk && submit) { submit.disabled = false; }
          });
      });
    });
  }

  /* ------------------------------------------------------------------ */
  /* Merchants (add form + edit modal)                                    */
  /* ------------------------------------------------------------------ */

  function readMerchantForm(form) {
    var nameEl = form.querySelector('[name="name"]');
    var codeEl = form.querySelector('[name="paystack_subaccount_code"]');
    var pctEl = form.querySelector('[name="affiliate_split_pct"]');
    return {
      name: nameEl ? String(nameEl.value || "").trim() : "",
      code: codeEl ? String(codeEl.value || "").trim() : "",
      pct: pctEl ? parseFloat(pctEl.value) : NaN
    };
  }

  function validateMerchant(input) {
    if (!input.name) { return "Merchant name is required."; }
    if (!input.code) { return "Paystack subaccount code is required."; }
    if (!isFinite(input.pct) || input.pct < 3 || input.pct > 7) {
      return "Affiliate split must be between 3.0% and 7.0%.";
    }
    return "";
  }

  function closeModal(modal) {
    if (typeof modal.close === "function") { modal.close(); }
    else { modal.removeAttribute("open"); }
  }

  function initMerchants() {
    var addForm = document.querySelector("form[data-merchant-add]");
    if (addForm) {
      addForm.addEventListener("submit", function (ev) {
        ev.preventDefault();
        var input = readMerchantForm(addForm);
        var problem = validateMerchant(input);
        if (problem) { showBanner("error", problem); return; }
        var bps = Math.round(input.pct * 100);
        var submit = addForm.querySelector('button[type="submit"]');
        if (submit) { submit.disabled = true; }
        postJSON("/admin/api/merchants", {
          name: input.name,
          paystack_subaccount_code: input.code,
          affiliate_split_bps: bps
        }).then(function (result) {
          if (result.httpOk) {
            addForm.reset();
          } else if (submit) {
            submit.disabled = false;
          }
        });
      });
    }

    var modal = byId("merchantModal");
    var editForm = document.querySelector("form[data-merchant-edit-form]");

    each(document.querySelectorAll("[data-merchant-edit]"), function (btn) {
      btn.addEventListener("click", function () {
        if (!modal || !editForm) { return; }
        editForm.setAttribute("data-id", btn.getAttribute("data-id") || "");
        var nameEl = editForm.querySelector('[name="name"]');
        var codeEl = editForm.querySelector('[name="paystack_subaccount_code"]');
        var pctEl = editForm.querySelector('[name="affiliate_split_pct"]');
        if (nameEl) { nameEl.value = btn.getAttribute("data-name") || ""; }
        if (codeEl) { codeEl.value = btn.getAttribute("data-code") || ""; }
        var bps = parseFloat(btn.getAttribute("data-bps"));
        if (pctEl) { pctEl.value = isFinite(bps) ? String(bps / 100) : ""; }
        if (typeof modal.showModal === "function") { modal.showModal(); }
        else { modal.setAttribute("open", ""); }
      });
    });

    if (editForm) {
      editForm.addEventListener("submit", function (ev) {
        ev.preventDefault();
        var id = editForm.getAttribute("data-id") || "";
        if (!id) { return; }
        var input = readMerchantForm(editForm);
        var problem = validateMerchant(input);
        if (problem) { showBanner("error", problem); return; }
        var bps = Math.round(input.pct * 100);
        var submit = editForm.querySelector('button[type="submit"]');
        if (submit) { submit.disabled = true; }
        postJSON("/admin/api/merchants/" + encodeURIComponent(id), {
          name: input.name,
          paystack_subaccount_code: input.code,
          affiliate_split_bps: bps
        }, { method: "PUT" }).then(function (result) {
          if (result.httpOk) {
            if (modal) { closeModal(modal); }
          } else if (submit) {
            submit.disabled = false;
          }
        });
      });
    }

    if (modal) {
      each(modal.querySelectorAll("[data-modal-close]"), function (btn) {
        btn.addEventListener("click", function () { closeModal(modal); });
      });
    }
  }

  /* ------------------------------------------------------------------ */
  /* Mobile sidebar toggle                                                */
  /* ------------------------------------------------------------------ */

  function initSidebar() {
    var toggle = byId("sidebarToggle");
    var scrim = document.querySelector("[data-scrim]");

    function isOpen() { return document.body.classList.contains("nav-open"); }
    function closeNav() {
      document.body.classList.remove("nav-open");
      if (toggle) { toggle.setAttribute("aria-expanded", "false"); }
    }
    function openNav() {
      document.body.classList.add("nav-open");
      if (toggle) { toggle.setAttribute("aria-expanded", "true"); }
    }

    if (toggle) {
      toggle.addEventListener("click", function () {
        if (isOpen()) { closeNav(); } else { openNav(); }
      });
    }
    if (scrim) { scrim.addEventListener("click", closeNav); }
    each(document.querySelectorAll(".nav a, .sidebar-footer a"), function (a) {
      a.addEventListener("click", closeNav);
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") { closeNav(); }
    });
  }

  /* ------------------------------------------------------------------ */
  /* Active nav highlighting (client-side; no server variable needed)     */
  /* ------------------------------------------------------------------ */

  function initNavActive() {
    var path = window.location.pathname || "";
    each(document.querySelectorAll(".nav a"), function (a) {
      var href = a.getAttribute("href") || "";
      var match = false;
      if (href === "/admin") {
        match = path === "/admin" || path === "/";
      } else if (href) {
        match = path === href || path.slice(0, href.length + 1) === href + "/";
      }
      if (match) { a.classList.add("active"); }
    });
  }

  /* ------------------------------------------------------------------ */
  /* Payout status tabs                                                   */
  /* ------------------------------------------------------------------ */

  function initStatusTabs() {
    var tabs = document.querySelectorAll("[data-status-tab]");
    if (!tabs.length) { return; }
    var current = "";
    try {
      current = new URLSearchParams(window.location.search).get("status") || "";
    } catch (e) {
      current = "";
    }
    current = current.toUpperCase();
    each(tabs, function (tab) {
      var value = (tab.getAttribute("data-status-tab") || "").toUpperCase();
      if (value === current) { tab.classList.add("active"); }
    });
  }

  /* ------------------------------------------------------------------ */
  /* Copy helpers (rule hash)                                             */
  /* ------------------------------------------------------------------ */

  function initCopy() {
    each(document.querySelectorAll("[data-copy]"), function (el) {
      var hint = el.parentNode ? el.parentNode.querySelector("[data-copy-hint]") : null;
      var originalHint = hint ? hint.textContent : "";
      el.addEventListener("click", function () {
        var text = el.getAttribute("data-copy-value") || el.textContent || "";
        function feedback(message) {
          if (!hint) { return; }
          hint.textContent = message;
          window.setTimeout(function () { hint.textContent = originalHint; }, 2200);
        }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(function () {
            feedback("Copied!");
          }, function () {
            feedback("Copy failed — select the text manually.");
          });
        } else {
          feedback("Clipboard unavailable — select the text manually.");
        }
      });
    });
  }

  /* ------------------------------------------------------------------ */
  /* Server-rendered flash dismissal                                      */
  /* ------------------------------------------------------------------ */

  function initFlashDismiss() {
    each(document.querySelectorAll("[data-flash-close]"), function (btn) {
      btn.addEventListener("click", function () {
        var banner = btn.closest("[data-flash]");
        if (banner && banner.parentNode) { banner.parentNode.removeChild(banner); }
      });
    });
  }

  /* ------------------------------------------------------------------ */
  /* Boot                                                                 */
  /* ------------------------------------------------------------------ */

  function boot() {
    initFlashDismiss();
    initSidebar();
    initNavActive();
    initStatusTabs();
    initPostButtons();
    initSettingForms();
    initMerchants();
    initCopy();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
}());
