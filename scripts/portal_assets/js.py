"""前端交互：主题切换、机型表逐列筛选、指南页签、全量附件搜索、复制链接 / 命令与回到顶部。"""

JS = r"""
(function () {
  'use strict';

  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  /* ---------------- 主题（与固件云编译中心一致） ---------------- */
  var THEME_KEY = 'zwrt-uboot-portal-theme';

  function applyTheme(t) {
    var dark = t === 'dark';
    if (dark) document.documentElement.setAttribute('data-theme', 'dark');
    else document.documentElement.removeAttribute('data-theme');
    var b = $('#themeToggle');
    if (b) b.textContent = dark ? '☀️ 浅色' : '🌙 深色';
  }

  function initTheme() {
    var t = 'light';
    try {
      t = localStorage.getItem(THEME_KEY) || 'light';
    } catch (e) { /* ignore */ }
    applyTheme(t);
    var b = $('#themeToggle');
    if (b) b.addEventListener('click', function () {
      var cur = document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
      var next = cur === 'dark' ? 'light' : 'dark';
      applyTheme(next);
      try { localStorage.setItem(THEME_KEY, next); } catch (e) { /* ignore */ }
    });
  }

  /* ---------------- 回到顶部 ---------------- */
  function initBackToTop() {
    var btn = document.getElementById('backToTop');
    if (!btn) return;
    function update() {
      var y = window.pageYOffset || document.documentElement.scrollTop || 0;
      btn.classList.toggle('show', y > 360);
    }
    window.addEventListener('scroll', update, { passive: true });
    window.addEventListener('resize', update);
    btn.addEventListener('click', function () {
      try { window.scrollTo({ top: 0, behavior: 'smooth' }); }
      catch (e) { window.scrollTo(0, 0); }
    });
    update();
  }

  /* ---------------- 机型表逐列筛选 ---------------- */
  function initTableFilters() {
    ['production', 'probe', 'generic'].forEach(function (group) {
      var tbody = document.getElementById(group + 'Tbody');
      if (!tbody) return;
      var rows = $$('tr[data-group="' + group + '"]', tbody);
      if (!rows.length) return;
      var selects = $$('.field-filter[data-group="' + group + '"]');
      var reset = document.getElementById(group + 'Reset');
      var count = document.getElementById(group + 'Count');
      var empty = document.getElementById(group + 'Empty');
      var state = {};

      function apply() {
        var active = false;
        var visible = 0;
        var fields = Object.keys(state);
        fields.forEach(function (f) { if (state[f]) active = true; });
        rows.forEach(function (row) {
          var ok = true;
          fields.forEach(function (f) {
            if (state[f] && String(row.dataset[f] || '') !== state[f]) ok = false;
          });
          row.classList.toggle('hidden', !ok);
          if (ok) visible += 1;
        });
        if (count) {
          count.textContent = active
            ? ('匹配 ' + visible + ' / 共 ' + rows.length + ' 款机型')
            : ('共 ' + rows.length + ' 款机型');
        }
        if (reset) reset.disabled = !active;
        if (empty) empty.classList.toggle('hidden', visible > 0);
      }

      selects.forEach(function (sel) {
        var field = sel.dataset.field;
        state[field] = '';
        sel.addEventListener('change', function () {
          state[field] = sel.value;
          sel.classList.toggle('active', sel.value !== '');
          apply();
        });
      });
      if (reset) reset.addEventListener('click', function () {
        selects.forEach(function (sel) {
          sel.value = '';
          sel.classList.remove('active');
          state[sel.dataset.field] = '';
        });
        apply();
      });
      apply();
    });
  }

  /* ---------------- 指南页签 ---------------- */
  function initGuideTabs() {
    var tabs = $$('#guideTabs .btn');
    tabs.forEach(function (b) {
      b.addEventListener('click', function () {
        tabs.forEach(function (x) { x.classList.remove('active'); });
        b.classList.add('active');
        $$('.tab-panel').forEach(function (p) { p.classList.remove('active'); });
        var t = $('#' + b.getAttribute('data-tab'));
        if (t) t.classList.add('active');
      });
    });
  }

  /* ---------------- 全量附件搜索 ---------------- */
  function initAssetSearch() {
    var input = document.getElementById('assetSearch');
    var rows = $$('.asset-row');
    var groups = $$('.asset-group');
    var count = document.getElementById('assetCount');
    var empty = document.getElementById('assetFilterEmpty');
    if (!input) return;

    function apply() {
      var q = String(input.value || '').trim().toLowerCase();
      var visible = 0;
      rows.forEach(function (row) {
        var name = row.dataset.name || '';
        var ok = !q || name.indexOf(q) !== -1;
        row.classList.toggle('hidden', !ok);
        if (ok) visible += 1;
      });
      groups.forEach(function (g) {
        var any = !!g.querySelector('.asset-row:not(.hidden)');
        g.classList.toggle('hidden', !any);
      });
      if (count) count.textContent = '显示 ' + visible + ' / ' + rows.length + ' 个文件';
      if (empty) empty.classList.toggle('hidden', visible > 0 || rows.length === 0);
    }

    input.addEventListener('input', apply);
    apply();
  }

  /* ---------------- 复制链接 / 命令（事件委托） ---------------- */
  function copyText(text, done) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { window.prompt('复制内容：', text); });
    } else {
      window.prompt('复制内容：', text);
    }
  }

  document.addEventListener('click', function (ev) {
    var t = ev.target && ev.target.closest ? ev.target.closest('.copy-btn') : null;
    if (!t) return;
    var url = t.getAttribute('data-url') || '';
    var text = t.getAttribute('data-copy-text') || url;
    if (!text) return;
    var old = t.textContent;
    copyText(text, function () {
      t.textContent = t.getAttribute('data-copy-label') || '已复制 ✓';
      setTimeout(function () { t.textContent = old; }, 1400);
    });
  });

  function boot() {
    initTheme();
    initBackToTop();
    initTableFilters();
    initGuideTabs();
    initAssetSearch();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
"""
