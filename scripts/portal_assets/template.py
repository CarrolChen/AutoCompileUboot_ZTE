"""HTML template for the ZWRT U-Boot download portal."""

from __future__ import annotations

from typing import Any, Dict

from .body import build_body_html
from .css import CSS
from .js import JS


def _esc(value: Any) -> str:
    import html

    return html.escape(str(value or ""), quote=True)


def render_index_html(data: Dict[str, Any]) -> str:
    stats = data.get("stats", {})
    latest = data.get("latest") or {}
    title = "ZWRT U-Boot 云编译中心"
    desc = (
        f"ZWRT U-Boot 自动云编译与下载门户：{stats.get('total_targets', 0)} 款正式版镜像、"
        f"{stats.get('probe_targets', 0)} 款单板只读探针、{stats.get('generic_probe_targets', 0)} 款通用探针。"
    )
    body = build_body_html(data)
    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="auto">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(title)}</title>
<meta name="description" content="{_esc(desc)}">
<meta property="og:title" content="{_esc(title)}">
<meta property="og:description" content="{_esc(desc)}">
<style>
{CSS}
</style>
</head>
<body>
{body}
<script>
{JS}
</script>
</body>
</html>
"""
