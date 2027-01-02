"""门户页面模板装配：沿用 ZWRT 固件云编译中心的外壳、样式与交互骨架。"""

from __future__ import annotations

import html
from typing import Any, Dict

from .body import build_body_html
from .css import CSS
from .js import JS

INDEX_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>__TITLE__</title>
  <meta name="description" content="__DESC__">
  <meta property="og:title" content="__TITLE__">
  <meta property="og:description" content="__DESC__">
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🧭</text></svg>">
  <link rel="preconnect" href="https://miaoda.feishu.cn">
  <link rel="stylesheet" href="https://miaoda.feishu.cn/fonts/css2?family=Noto+Sans+SC:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap">
  <style>__CSS__</style>
  <style>
    .back-to-top {
      position: fixed; right: 18px; bottom: 18px; width: 44px; height: 44px;
      display: inline-flex; align-items: center; justify-content: center;
      border-radius: 50%; border: 1px solid var(--line); background: var(--card); color: var(--brand);
      box-shadow: var(--shadow); cursor: pointer; z-index: 50;
      opacity: 0; visibility: hidden; pointer-events: none; transform: translateY(8px);
      transition: opacity .18s ease, transform .18s ease, visibility .18s ease, border-color .18s ease, background .18s ease;
    }
    .back-to-top.show { opacity: 1; visibility: visible; pointer-events: auto; transform: translateY(0); }
    .back-to-top:hover { border-color: var(--brand); background: var(--brand-soft); transform: translateY(-2px); }
    .back-to-top:focus-visible { outline: 2px solid var(--brand); outline-offset: 3px; }
    .badge.purple { color: var(--purple-fg); border-color: rgba(126,34,206,.24); background: var(--purple-bg); }
    .badge.cyan { color: #0e7490; border-color: rgba(14,165,183,.28); background: rgba(14,165,183,.12); }
    .badge.yellow { color: #854d0e; border-color: rgba(234,179,8,.55); background: #fef3c7; }
    [data-theme="dark"] .badge.cyan { color: #7ee7f5; border-color: rgba(53,199,216,.35); background: rgba(53,199,216,.14); }
    [data-theme="dark"] .badge.yellow { color: #fde68a; border-color: rgba(250,204,21,.45); background: rgba(250,204,21,.20); }
    .badge-link { font-weight: 700; letter-spacing: .1px; box-shadow: 0 2px 8px rgba(18, 38, 86, 0.06); transition: .18s ease; }
    a.badge-link:hover { transform: translateY(-1px); text-decoration: none; box-shadow: 0 4px 12px rgba(31, 94, 255, 0.16); }
    header { display: block; }
    .hero-main { text-align: center; }
    .hero-sub { margin: 0 auto; }
    .badges { justify-content: center; }
    .header-toolbar { position: absolute; top: 22px; right: 24px; z-index: 2; }
    @media (max-width: 560px) {
      header { padding-top: 64px; }
      .header-toolbar { top: 16px; right: 16px; }
      .back-to-top { right: 12px; bottom: 12px; width: 40px; height: 40px; }
    }
  </style>
</head>
<body>
__BODY__
<button type="button" id="backToTop" class="back-to-top" aria-label="回到页面顶部" title="回到顶部">
  <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="M12 19V5"></path>
    <path d="m5 12 7-7 7 7"></path>
  </svg>
</button>
<script>__JS__</script>
</body>
</html>
"""


def _esc(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def render_index_html(data: Dict[str, Any]) -> str:
    stats = data.get("stats", {})
    title = "ZWRT U-Boot 云编译中心 · U-Boot 下载门户"
    desc = (
        f"CarrolChen 的 ZWRT U-Boot 云编译下载门户：基于 fxfall/zwrt-uboot@main 的 GitHub Actions 云编译产物，"
        f"展示 {stats.get('total_targets', 0)} 款正式版镜像、{stats.get('probe_targets', 0)} 款单板只读探针、"
        f"{stats.get('generic_probe_targets', 0)} 款通用探针、单文件安装器、256 KiB 槽位余量、校验清单与 Release 历史。"
    )
    body = build_body_html(data)
    return (
        INDEX_TEMPLATE
        .replace("__TITLE__", _esc(title))
        .replace("__DESC__", _esc(desc))
        .replace("__CSS__", CSS)
        .replace("__BODY__", body)
        .replace("__JS__", JS)
    )
