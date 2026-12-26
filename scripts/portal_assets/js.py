"""Client-side script for the ZWRT U-Boot download portal."""

JS = r"""
(function () {
  "use strict";

  // ---------- Theme ----------
  var THEME_KEY = "zwrt-uboot-portal-theme";
  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    try { localStorage.setItem(THEME_KEY, theme); } catch (e) {}
  }
  function initTheme() {
    var saved = "auto";
    try { saved = localStorage.getItem(THEME_KEY) || "auto"; } catch (e) {}
    applyTheme(saved);
    var btn = document.getElementById("theme-toggle");
    if (btn) {
      btn.addEventListener("click", function () {
        var cur = document.documentElement.getAttribute("data-theme") || "auto";
        var next = cur === "auto" ? "dark" : (cur === "dark" ? "light" : "auto");
        applyTheme(next);
        btn.textContent = next === "auto" ? "◐ 主题" : (next === "dark" ? "☾ 深色" : "☀ 浅色");
      });
    }
  }

  // ---------- Toast ----------
  var toastEl = null;
  function toast(msg) {
    if (!toastEl) {
      toastEl = document.createElement("div");
      toastEl.className = "toast";
      document.body.appendChild(toastEl);
    }
    toastEl.textContent = msg;
    toastEl.classList.add("show");
    clearTimeout(toastEl._t);
    toastEl._t = setTimeout(function () { toastEl.classList.remove("show"); }, 1800);
  }

  // ---------- Tabs (production / probes / generic / releases) ----------
  function initMainTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll(".tab"));
    var panels = {
      production: document.getElementById("panel-production"),
      probes: document.getElementById("panel-probes"),
      generic: document.getElementById("panel-generic"),
      releases: document.getElementById("panel-releases")
    };
    function activate(name) {
      tabs.forEach(function (t) { t.classList.toggle("active", t.getAttribute("data-tab") === name); });
      Object.keys(panels).forEach(function (k) {
        if (panels[k]) { panels[k].classList.toggle("active", k === name); }
      });
      var filterWrap = document.getElementById("search-input");
      var socFilter = document.getElementById("soc-filter");
      if (filterWrap && socFilter) {
        var disabled = name === "releases";
        filterWrap.disabled = disabled;
        socFilter.disabled = disabled;
      }
    }
    tabs.forEach(function (t) {
      t.addEventListener("click", function () {
        var name = t.getAttribute("data-tab") || "production";
        activate(name);
        if (history.replaceState) {
          history.replaceState(null, "", "#" + name);
        }
      });
    });
    var initial = (location.hash || "").replace(/^#/, "");
    if (initial && panels[initial]) { activate(initial); }
  }

  // ---------- Guide tabs ----------
  function initGuideTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll(".guide-tab"));
    tabs.forEach(function (t) {
      t.addEventListener("click", function () {
        var name = t.getAttribute("data-guide") || "telnet";
        tabs.forEach(function (x) { x.classList.toggle("active", x === t); });
        ["telnet", "ttl", "tools"].forEach(function (k) {
          var p = document.getElementById("guide-" + k);
          if (p) { p.classList.toggle("active", k === name); }
        });
      });
    });
  }

  // ---------- Search & filter ----------
  function initFilter() {
    var input = document.getElementById("search-input");
    var socSel = document.getElementById("soc-filter");
    if (!input && !socSel) { return; }

    function norm(s) { return (s || "").toLowerCase().trim(); }

    function applyFilter() {
      var q = norm(input && input.value);
      var soc = (socSel && socSel.value) || "";
      var cards = document.querySelectorAll(".target-card");
      var visibleCount = { production: 0, probes: 0, generic: 0 };
      cards.forEach(function (card) {
        var slug = norm(card.getAttribute("data-slug"));
        var model = norm((card.querySelector(".target-model") || {}).textContent);
        var cardSoc = norm(card.getAttribute("data-soc"));
        var group = card.getAttribute("data-tab-group");
        var okQ = !q || slug.indexOf(q) !== -1 || model.indexOf(q) !== -1 || cardSoc.indexOf(q) !== -1;
        var okS = !soc || cardSoc === soc;
        var show = okQ && okS;
        card.classList.toggle("hidden", !show);
        if (show && visibleCount[group] !== undefined) { visibleCount[group]++; }
      });
    }

    if (input) { input.addEventListener("input", applyFilter); }
    if (socSel) { socSel.addEventListener("change", applyFilter); }
    applyFilter();
  }

  // ---------- Copy scp command ----------
  function initCopyCommand() {
    document.querySelectorAll(".copy-cmd").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var row = btn.closest(".target-card") ? btn.closest(".target-card").querySelector(".copy-row") : null;
        if (!row) { return; }
        var code = row.querySelector("code");
        var text = code ? code.textContent : "";
        if (!text) { return; }
        var show = function () { row.classList.remove("hidden"); };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(function () {
            show();
            toast("已复制 scp 上传与执行命令");
          }).catch(function () {
            show();
            toast("请手动复制下方命令");
          });
        } else {
          show();
          toast("请手动复制下方命令");
        }
      });
    });
  }

  // ---------- Size meter immediate feedback (none needed, server-rendered) ----------

  // ---------- Bootstrap ----------
  document.addEventListener("DOMContentLoaded", function () {
    initTheme();
    initMainTabs();
    initGuideTabs();
    initFilter();
    initCopyCommand();
  });
})();
"""
