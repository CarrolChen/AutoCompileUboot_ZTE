"""Stylesheet for the ZWRT U-Boot download portal (light/dark aware, no external deps)."""

CSS = r"""
:root {
  --bg: #f5f7fb;
  --surface: #ffffff;
  --surface-2: #eef2f8;
  --border: #d9e0ec;
  --text: #162033;
  --muted: #5d6b82;
  --accent: #2563eb;
  --accent-2: #0ea5e9;
  --ok: #16a34a;
  --warn: #d97706;
  --danger: #dc2626;
  --shadow: 0 8px 24px rgba(22, 32, 51, 0.08);
  --radius: 14px;
  --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
  --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
}

html[data-theme="dark"] {
  --bg: #0b1020;
  --surface: #131a2c;
  --surface-2: #1a2338;
  --border: #26324d;
  --text: #e6edf9;
  --muted: #93a1bb;
  --accent: #60a5fa;
  --accent-2: #38bdf8;
  --ok: #4ade80;
  --warn: #fbbf24;
  --danger: #f87171;
  --shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
}

@media (prefers-color-scheme: dark) {
  html[data-theme="auto"] {
    --bg: #0b1020;
    --surface: #131a2c;
    --surface-2: #1a2338;
    --border: #26324d;
    --text: #e6edf9;
    --muted: #93a1bb;
    --accent: #60a5fa;
    --accent-2: #38bdf8;
    --ok: #4ade80;
    --warn: #fbbf24;
    --danger: #f87171;
    --shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
  }
}

* { box-sizing: border-box; }

html, body {
  margin: 0;
  padding: 0;
  background: var(--bg);
  color: var(--text);
  font-family: var(--sans);
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}

a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }

.mono { font-family: var(--mono); }
.hidden { display: none !important; }

.hero {
  background:
    radial-gradient(1100px 380px at 10% -10%, rgba(37, 99, 235, 0.28), transparent 60%),
    radial-gradient(900px 320px at 95% 0%, rgba(14, 165, 233, 0.22), transparent 60%),
    linear-gradient(160deg, #0b1533 0%, #10224a 55%, #0d1a3a 100%);
  color: #f0f6ff;
  padding: 28px 20px 42px;
}

.hero-inner { max-width: 1220px; margin: 0 auto; }

.hero-topline {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.hero .label {
  font-family: var(--mono);
  font-size: 12px;
  letter-spacing: 0.14em;
  color: #93c5fd;
}

.hero h1 {
  margin: 14px 0 8px;
  font-size: clamp(26px, 4vw, 40px);
  letter-spacing: -0.01em;
}

.hero-sub {
  margin: 0;
  max-width: 860px;
  color: #c7d7f5;
  font-size: 15px;
}
.hero-sub a { color: #93c5fd; }

.theme-toggle {
  border: 1px solid rgba(255, 255, 255, 0.25);
  background: rgba(255, 255, 255, 0.08);
  color: #f0f6ff;
  border-radius: 999px;
  padding: 6px 14px;
  font-size: 13px;
  cursor: pointer;
}
.theme-toggle:hover { background: rgba(255, 255, 255, 0.16); }

.container {
  max-width: 1220px;
  margin: -24px auto 0;
  padding: 0 20px 40px;
}

.status-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 18px;
}

@media (max-width: 980px) {
  .status-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 560px) {
  .status-grid { grid-template-columns: 1fr; }
}

.status-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px 18px;
  box-shadow: var(--shadow);
}

.status-card.primary { border-color: rgba(37, 99, 235, 0.45); }

.status-label {
  font-size: 12px;
  color: var(--muted);
  letter-spacing: 0.04em;
  margin-bottom: 6px;
}

.status-value {
  font-size: 24px;
  font-weight: 700;
  letter-spacing: -0.02em;
  word-break: break-word;
}
.status-value.small { font-size: 15px; font-weight: 600; line-height: 1.4; }

.status-meta {
  margin-top: 10px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  font-size: 12.5px;
  color: var(--muted);
}
.status-meta strong { color: var(--text); }

.toolbar {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 14px 16px;
  box-shadow: var(--shadow);
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 18px;
}

.tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.tab, .guide-tab {
  border: 1px solid var(--border);
  background: var(--surface-2);
  color: var(--text);
  border-radius: 999px;
  padding: 7px 14px;
  font-size: 13.5px;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s;
}
.tab:hover, .guide-tab:hover { border-color: var(--accent); }
.tab.active, .guide-tab.active {
  background: var(--accent);
  border-color: var(--accent);
  color: #ffffff;
}
.tab .count {
  opacity: 0.8;
  font-size: 12px;
  margin-left: 2px;
}

.search-box { display: flex; gap: 8px; flex-wrap: wrap; }
.search-box input, .search-box select {
  background: var(--surface-2);
  border: 1px solid var(--border);
  color: var(--text);
  border-radius: 10px;
  padding: 8px 12px;
  font-size: 13.5px;
  min-width: 170px;
}
.search-box input:focus, .search-box select:focus {
  outline: 2px solid rgba(37, 99, 235, 0.35);
  outline-offset: 1px;
}

.toolbar-links { display: flex; gap: 8px; flex-wrap: wrap; }
.pill {
  border: 1px solid var(--border);
  border-radius: 999px;
  padding: 6px 12px;
  font-size: 12.5px;
  color: var(--text);
  background: var(--surface-2);
}
.pill:hover { border-color: var(--accent); text-decoration: none; }
.pill.accent { border-color: var(--accent); color: var(--accent); }

.panel { display: none; }
.panel.active { display: block; }

.panel-note {
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 4px solid var(--accent-2);
  border-radius: 10px;
  padding: 10px 14px;
  color: var(--muted);
  font-size: 13px;
  margin-bottom: 14px;
}

.target-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(330px, 1fr));
  gap: 14px;
}

.target-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px;
  box-shadow: var(--shadow);
  display: flex;
  flex-direction: column;
  gap: 12px;
  transition: border-color 0.15s, transform 0.15s;
}
.target-card:hover { border-color: var(--accent); transform: translateY(-1px); }

.target-head { display: flex; justify-content: space-between; gap: 10px; align-items: flex-start; }
.target-slug { margin: 0; font-size: 17px; font-family: var(--mono); letter-spacing: -0.01em; }
.target-model { margin: 2px 0 0; font-size: 12.5px; color: var(--muted); }
.target-badges { display: flex; flex-wrap: wrap; gap: 5px; justify-content: flex-end; max-width: 62%; }

.badge {
  display: inline-block;
  border-radius: 6px;
  padding: 2px 7px;
  font-size: 11px;
  font-weight: 600;
  border: 1px solid transparent;
  white-space: nowrap;
}
.badge.soc { background: rgba(37, 99, 235, 0.12); color: var(--accent); border-color: rgba(37, 99, 235, 0.25); }
.badge.prod { background: rgba(22, 163, 74, 0.14); color: var(--ok); border-color: rgba(22, 163, 74, 0.3); }
.badge.probe { background: rgba(217, 119, 6, 0.14); color: var(--warn); border-color: rgba(217, 119, 6, 0.3); }
.badge.verified { background: rgba(14, 165, 233, 0.14); color: var(--accent-2); border-color: rgba(14, 165, 233, 0.3); }
.badge.layout { background: var(--surface-2); color: var(--muted); border-color: var(--border); }
.badge.pending { background: var(--surface-2); color: var(--muted); border-color: var(--border); }
.badge.warn { background: rgba(217, 119, 6, 0.14); color: var(--warn); border-color: rgba(217, 119, 6, 0.3); }

.size-meter { font-size: 12px; color: var(--muted); }
.size-meter-head, .size-meter-foot { display: flex; justify-content: space-between; gap: 8px; }
.size-meter-head strong { color: var(--text); font-family: var(--mono); }
.size-meter-foot strong { color: var(--text); font-family: var(--mono); }

.size-bar {
  height: 7px;
  background: var(--surface-2);
  border-radius: 999px;
  overflow: hidden;
  margin: 5px 0;
}
.size-bar-fill { height: 100%; border-radius: 999px; }
.size-bar-fill.ok { background: linear-gradient(90deg, #22c55e, #4ade80); }
.size-bar-fill.warn { background: linear-gradient(90deg, #f59e0b, #fbbf24); }
.size-bar-fill.danger { background: linear-gradient(90deg, #ef4444, #f87171); }

.target-actions { display: flex; flex-wrap: wrap; gap: 8px; }

.btn {
  border: 1px solid var(--border);
  border-radius: 9px;
  padding: 7px 12px;
  font-size: 13px;
  cursor: pointer;
  background: var(--surface-2);
  color: var(--text);
  transition: filter 0.15s, border-color 0.15s;
}
.btn:hover { filter: brightness(0.97); text-decoration: none; }
.btn.primary { background: var(--accent); border-color: var(--accent); color: #ffffff; }
.btn.secondary { background: var(--surface-2); color: var(--text); }
.btn.ghost { background: transparent; border-style: dashed; }
.btn.disabled { opacity: 0.55; cursor: not-allowed; }

.copy-row {
  background: var(--surface-2);
  border: 1px dashed var(--border);
  border-radius: 8px;
  padding: 8px 10px;
  overflow-x: auto;
}
.copy-row code { font-family: var(--mono); font-size: 11.5px; white-space: nowrap; }

.empty {
  background: var(--surface);
  border: 1px dashed var(--border);
  border-radius: var(--radius);
  padding: 36px 18px;
  text-align: center;
  color: var(--muted);
}

.release-list { display: flex; flex-direction: column; gap: 14px; }
.release-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px;
  box-shadow: var(--shadow);
}
.release-head { display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 10px; }
.release-head h3 { margin: 0; font-size: 16px; }
.release-meta { margin: 3px 0 0; font-size: 12px; color: var(--muted); }
.release-actions { display: flex; gap: 8px; align-items: center; }
.asset-list { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 6px; }
.asset-row {
  display: flex;
  gap: 8px;
  align-items: center;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 6px 9px;
  font-size: 12px;
  color: var(--text);
}
.asset-row:hover { border-color: var(--accent); text-decoration: none; }
.asset-kind { font-size: 10px; text-transform: uppercase; color: var(--muted); min-width: 68px; }
.asset-name { font-family: var(--mono); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; }
.asset-size { color: var(--muted); font-family: var(--mono); font-size: 11px; }

.guides {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px;
  box-shadow: var(--shadow);
  margin-top: 22px;
}
.guide-tabs { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
.guide-panel { display: none; }
.guide-panel.active { display: block; }
.steps { margin: 0; padding-left: 20px; font-size: 13.5px; }
.steps li { margin: 6px 0; }
.steps code { font-family: var(--mono); font-size: 12px; background: var(--surface-2); border: 1px solid var(--border); border-radius: 5px; padding: 1px 5px; }

.tools-section { margin-top: 22px; }
.tools-section h2 { font-size: 17px; margin: 0 0 10px; }
.tools-section h2 small { color: var(--muted); font-weight: 500; font-family: var(--mono); font-size: 12px; margin-left: 6px; }
.tool-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 10px; }
.tool-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 13px 15px;
  display: flex;
  flex-direction: column;
  gap: 3px;
  color: var(--text);
  box-shadow: var(--shadow);
}
.tool-card:hover { border-color: var(--accent); text-decoration: none; }
.tool-card strong { font-size: 14px; }
.tool-card span { font-size: 12px; color: var(--muted); }

.footer {
  margin-top: 28px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
  display: flex;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--muted);
}

.toast {
  position: fixed;
  left: 50%;
  bottom: 28px;
  transform: translateX(-50%);
  background: #111827;
  color: #f9fafb;
  padding: 9px 16px;
  border-radius: 999px;
  font-size: 13px;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
  z-index: 99;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.2s;
}
.toast.show { opacity: 1; }
"""
