"""HTML body rendering for the ZWRT U-Boot download portal."""

from __future__ import annotations

import html
from typing import Any, Dict, List


def _esc(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def _fmt_num(value: Any) -> str:
    try:
        return f"{int(value):,}"
    except Exception:
        return "-"


def _badge(text: str, cls: str = "") -> str:
    return f'<span class="badge {cls}">{_esc(text)}</span>'


def _render_status_cards(data: Dict[str, Any]) -> str:
    stats = data.get("stats", {})
    latest = data.get("latest") or {}
    kit = data.get("kit", {})
    verified = data.get("verified_slugs", [])
    latest_tag = latest.get("tag") or "暂无发布"
    latest_ver = latest.get("uboot_version") or data.get("uboot_version") or "-"
    latest_time = latest.get("published_fmt") or "等待首次编译"
    latest_url = latest.get("url") or data.get("repo_url", "") + "/releases"
    upstream_short = latest.get("short_sha") or "-"
    upstream_url = f"{data.get('upstream_url', '')}/commit/{latest.get('sha')}" if latest.get("sha") else data.get("upstream_url", "")
    return f"""
    <section class="status-grid" aria-label="构建状态">
      <div class="status-card primary">
        <div class="status-label">最新 U-Boot 发布</div>
        <div class="status-value" id="latest-tag">{_esc(latest_tag)}</div>
        <div class="status-meta">
          <span>版本 <strong>{_esc(latest_ver)}</strong></span>
          <span>发布 <strong>{_esc(latest_time)}</strong></span>
          <a href="{_esc(latest_url)}" target="_blank" rel="noopener">Release 详情 ↗</a>
        </div>
      </div>
      <div class="status-card">
        <div class="status-label">上游提交</div>
        <div class="status-value mono" id="upstream-sha">{_esc(upstream_short)}</div>
        <div class="status-meta">
          <a href="{_esc(upstream_url)}" target="_blank" rel="noopener">{_esc(data.get('upstream_repo', ''))} ↗</a>
        </div>
      </div>
      <div class="status-card">
        <div class="status-label">构建目标</div>
        <div class="status-value" id="target-count">{stats.get('total_targets', 0)}</div>
        <div class="status-meta">
          <span>正式版</span>
          <span>单板探针 <strong>{stats.get('probe_targets', 0)}</strong></span>
          <span>通用探针 <strong>{stats.get('generic_probe_targets', 0)}</strong></span>
        </div>
      </div>
      <div class="status-card">
        <div class="status-label">上游实机已验证机型</div>
        <div class="status-value small" id="verified-names">{' · '.join(_esc(s) for s in verified)}</div>
        <div class="status-meta">
          <span>{len(verified)} 款机型</span>
          <span>其余机型请先 TTL 串口纯内存试跑</span>
        </div>
      </div>
    </section>
    """


def _render_filter_bar(data: Dict[str, Any]) -> str:
    stats = data.get("stats", {})
    sisters = data.get("sister_site", "")
    return f"""
    <section class="toolbar" aria-label="筛选与搜索">
      <div class="tabs" role="tablist">
        <button class="tab active" data-tab="production" role="tab">正式版 <span class="count">{stats.get('total_targets', 0)}</span></button>
        <button class="tab" data-tab="probes" role="tab">单板只读探针 <span class="count">{stats.get('probe_targets', 0)}</span></button>
        <button class="tab" data-tab="generic" role="tab">通用探针 <span class="count">{stats.get('generic_probe_targets', 0)}</span></button>
        <button class="tab" data-tab="releases" role="tab">历史发布 <span class="count">{stats.get('release_count', 0)}</span></button>
      </div>
      <div class="search-box">
        <input id="search-input" type="search" placeholder="搜索机型 slug / SoC / 型号…" autocomplete="off">
        <select id="soc-filter" aria-label="按 SoC 筛选">
          <option value="">全部 SoC</option>
          <option value="zx279133">ZX279133</option>
          <option value="zx279132">ZX279132</option>
          <option value="zx279131">ZX279131</option>
        </select>
      </div>
      <div class="toolbar-links">
        <a class="pill" href="{_esc(data.get('repo_url'))}" target="_blank" rel="noopener">源码仓库 ↗</a>
        <a class="pill" href="{_esc(data.get('upstream_url'))}" target="_blank" rel="noopener">上游 zwrt-uboot ↗</a>
        <a class="pill accent" href="{_esc(sisters)}" target="_blank" rel="noopener">姊妹站：ZWRT 固件下载门户 ↗</a>
      </div>
    </section>
    """


def _target_card(t: Dict[str, Any], data: Dict[str, Any]) -> str:
    slug = t.get("slug", "")
    soc_upper = (t.get("soc") or "").upper()
    model = t.get("model") or slug
    verified = bool(t.get("verified_upstream")) and not t.get("is_probe")
    installer = t.get("installer")
    uimg = t.get("uimg")
    is_probe = bool(t.get("is_probe"))
    is_generic = bool(t.get("is_generic_probe"))

    badges = []
    badges.append(_badge(soc_upper, "soc"))
    if is_generic:
        badges.append(_badge("通用探针", "probe"))
    elif is_probe:
        badges.append(_badge("单板只读探针", "probe"))
    else:
        badges.append(_badge("正式版", "prod"))
    if verified:
        badges.append(_badge("上游实机已验证", "verified"))
    if t.get("layout"):
        badges.append(_badge("布局 " + str(t.get("layout")), "layout"))
    if not t.get("has_latest"):
        badges.append(_badge("等待构建", "pending"))

    size_html = ""
    if uimg:
        size_val = uimg.get("size") or 0
        headroom = uimg.get("headroom") or 0
        pct = min(100.0, (size_val / 262144.0) * 100.0) if size_val else 0.0
        bar_cls = "ok" if headroom >= 16384 else ("warn" if headroom >= 4096 else "danger")
        size_html = f"""
        <div class="size-meter">
          <div class="size-meter-head"><span>.uimg 体积</span><strong>{_esc(uimg.get('human_size'))}</strong></div>
          <div class="size-bar"><div class="size-bar-fill {bar_cls}" style="width:{pct:.1f}%"></div></div>
          <div class="size-meter-foot"><span>上限 256 KiB (262,144 B)</span><span>余量 <strong>{_fmt_num(headroom)} B</strong></span></div>
        </div>
        """

    dl_buttons = []
    if installer:
        dl_buttons.append(
            f'<a class="btn primary" href="{_esc(installer.get("url"))}" download>下载单文件安装器</a>'
        )
        dl_buttons.append(
            f'<button class="btn ghost copy-cmd" data-name="{_esc(installer.get("name"))}" data-size="{_esc(installer.get("size"))}">复制 scp 上传命令</button>'
        )
    if uimg:
        dl_buttons.append(
            f'<a class="btn secondary" href="{_esc(uimg.get("url"))}" download>下载 .uimg 原始镜像</a>'
        )
    if not dl_buttons:
        dl_buttons.append('<span class="btn disabled">暂无最新构建资产</span>')

    cmd = ""
    if installer:
        cmd = f"scp ./{installer.get('name')} root@192.168.1.1:/tmp/ && ssh root@192.168.1.1 \"chmod +x /tmp/{installer.get('name')} && /tmp/{installer.get('name')} --flash\""

    return f"""
    <article class="target-card" data-slug="{_esc(slug)}" data-soc="{_esc(t.get('soc'))}" data-tab-group="{'generic' if is_generic else ('probes' if is_probe else 'production')}" data-verified="{'1' if verified else '0'}">
      <header class="target-head">
        <div>
          <h3 class="target-slug">{_esc(slug)}</h3>
          <p class="target-model">{_esc(model)}</p>
        </div>
        <div class="target-badges">{''.join(badges)}</div>
      </header>
      {size_html}
      <div class="target-actions">{''.join(dl_buttons)}</div>
      <div class="copy-row hidden">
        <code>{_esc(cmd)}</code>
      </div>
    </article>
    """


def _render_targets(data: Dict[str, Any]) -> str:
    targets = data.get("targets", [])
    prod = [t for t in targets if not t.get("is_probe")]
    probes = [t for t in targets if t.get("is_probe") and not t.get("is_generic_probe")]
    generic = [t for t in targets if t.get("is_generic_probe")]

    def grid(items: List[Dict[str, Any]]) -> str:
        if not items:
            return '<div class="empty">当前分类暂无构建目标。</div>'
        return "<div class=\"target-grid\">" + "".join(_target_card(t, data) for t in items) + "</div>"

    return f"""
    <section id="panel-production" class="panel active">
      {grid(prod)}
    </section>
    <section id="panel-probes" class="panel">
      <div class="panel-note">单板只读探针（PROBE-RO）用于在不刷写 Flash 的前提下验证引导与硬件探测，仅通过串口内存启动。</div>
      {grid(probes)}
    </section>
    <section id="panel-generic" class="panel">
      <div class="panel-note">通用只读探针按 SoC 生成，适配未知兼容字符串的同类硬件快速探测。</div>
      {grid(generic)}
    </section>
    """


def _render_releases(data: Dict[str, Any]) -> str:
    releases = data.get("releases", [])
    if not releases:
        return """
        <section id="panel-releases" class="panel">
          <div class="empty">暂无 Release 记录，首次云编译完成后将自动展示。</div>
        </section>
        """
    cards = []
    for rel in releases:
        assets = rel.get("assets", [])
        asset_rows = []
        for a in assets:
            asset_rows.append(
                f'<a class="asset-row" href="{_esc(a.get("url"))}" download><span class="asset-kind">{_esc(a.get("kind"))}</span><span class="asset-name">{_esc(a.get("name"))}</span><span class="asset-size">{_esc(a.get("human_size"))}</span></a>'
            )
        pre = _badge("预发布" + (" · 自定义" if rel.get("custom") else ""), "warn") if rel.get("is_prerelease") else ""
        cards.append(
            f"""
            <article class="release-card">
              <header class="release-head">
                <div>
                  <h3 class="mono">{_esc(rel.get('tag'))}</h3>
                  <p class="release-meta">U-Boot {_esc(rel.get('uboot_version'))} · 上游 {_esc(rel.get('short_sha'))} · {_esc(rel.get('published_fmt'))}</p>
                </div>
                <div class="release-actions">
                  {pre}
                  <a class="btn secondary" href="{_esc(rel.get('url'))}" target="_blank" rel="noopener">GitHub Release ↗</a>
                </div>
              </header>
              <div class="asset-list">{''.join(asset_rows)}</div>
            </article>
            """
        )
    return f"""
    <section id="panel-releases" class="panel">
      <div class="release-list">{''.join(cards)}</div>
    </section>
    """


def _render_guides(data: Dict[str, Any]) -> str:
    kit = data.get("kit", {})
    installer_archive = kit.get("installer_archive") or kit.get("release_url") or "#"
    tool_archive = kit.get("tool_archive") or kit.get("release_url") or "#"
    bootctl = kit.get("bootctl") or kit.get("release_url") or "#"
    checksums = kit.get("checksums") or kit.get("release_url") or "#"
    return f"""
    <section class="guides" aria-label="刷机指南">
      <div class="guide-tabs" role="tablist">
        <button class="guide-tab active" data-guide="telnet">单文件安装器（推荐）</button>
        <button class="guide-tab" data-guide="ttl">TTL 串口纯内存试跑</button>
        <button class="guide-tab" data-guide="tools">工具与校验</button>
      </div>
      <div class="guide-panel active" id="guide-telnet">
        <ol class="steps">
          <li>从上方列表或 <a href="{_esc(installer_archive)}">全部安装器归档</a> 下载对应机型的 <code>zwrt-uboot-install-&lt;slug&gt;</code>（静态 ARM64 musl，无依赖）。</li>
          <li>使用 WinSCP（SCP 协议，root@192.168.1.1）将安装器上传至光猫的 <code>/tmp/</code> 目录。</li>
          <li>SSH 登录光猫执行：<code>chmod +x /tmp/zwrt-uboot-install-&lt;slug&gt; &amp;&amp; /tmp/zwrt-uboot-install-&lt;slug&gt; --check</code> 预检分区与兼容性。</li>
          <li>确认无误后执行 <code>--flash</code> 写入 U-Boot 分区；安装器内置偏移/布局探测与回读校验。</li>
        </ol>
      </div>
      <div class="guide-panel" id="guide-ttl">
        <ol class="steps">
          <li>对未经上游实机验证的机型，优先使用 USB-TTL（3.3V）连接串口并进入原厂 U-Boot 命令行。</li>
          <li>用 TFTP 将正式版 <code>.uimg</code> 或 <code>PROBE-RO</code> 探针加载到内存：<code>tftpboot 0x81000000 &lt;file&gt;.uimg</code>。</li>
          <li>执行 <code>bootm 0x81000000</code> 纯内存试跑；探针版仅在内存运行，不写 Flash。</li>
          <li>确认串口日志与 <code>zwrtprobe</code> 输出正常后，再决定是否刷写。</li>
        </ol>
      </div>
      <div class="guide-panel" id="guide-tools">
        <ul class="steps">
          <li><a href="{_esc(tool_archive)}">辅助工具归档</a>：包含 <code>zwrt-boot</code>、<code>stitch_zte_mtd1.py</code>、<code>parse_zwrtprobe_log.py</code>、<code>install_via_telnet.py</code>。</li>
          <li><a href="{_esc(bootctl)}">zwrt-bootctl-linux-arm64</a>：静态 ARM64 引导控制工具。</li>
          <li><a href="{_esc(checksums)}">SHA256SUMS.txt</a>：下载后请核对 SHA-256 完整性。</li>
        </ul>
      </div>
    </section>
    """


def _render_tools(data: Dict[str, Any]) -> str:
    kit = data.get("kit", {})
    latest = data.get("latest") or {}
    if not latest:
        return ""
    cards = []
    defs = [
        ("全部单文件安装器", kit.get("installer_archive"), "zwrt-uboot-all-installers"),
        ("辅助工具包", kit.get("tool_archive"), "zwrt-bootctl + Python 脚本"),
        ("SHA256SUMS.txt", kit.get("checksums"), "发布资产完整性校验"),
    ]
    for title, url, desc in defs:
        if not url:
            continue
        cards.append(
            f'<a class="tool-card" href="{_esc(url)}" download><strong>{_esc(title)}</strong><span>{_esc(desc)}</span></a>'
        )
    return f"""
    <section class="tools-section" aria-label="配套工具">
      <h2>配套工具与归档 <small>{_esc(latest.get('tag'))}</small></h2>
      <div class="tool-grid">{''.join(cards)}</div>
    </section>
    """


def build_body_html(data: Dict[str, Any]) -> str:
    generated_at = data.get("generated_at", "")
    return f"""
<header class="hero">
  <div class="hero-inner">
    <div class="hero-topline">
      <span class="label">ZWRT · U-BOOT CLOUD BUILDER</span>
      <button id="theme-toggle" class="theme-toggle" type="button" aria-label="切换深色/浅色模式">◐ 主题</button>
    </div>
    <h1>ZWRT U-Boot 云编译中心</h1>
    <p class="hero-sub">自动跟踪上游 <a href="{_esc(data.get('upstream_url'))}" target="_blank" rel="noopener">fxfall/zwrt-uboot</a>：有新提交才触发分片编译，0 警告 / 256 KiB 门禁 / 宿主回归测试全部通过后发布。</p>
  </div>
</header>
<main class="container">
  {_render_status_cards(data)}
  {_render_filter_bar(data)}
  {_render_targets(data)}
  {_render_releases(data)}
  {_render_guides(data)}
  {_render_tools(data)}
  <footer class="footer">
    <span>由 GitHub Actions 自动生成 · 数据更新于 {_esc(generated_at)}</span>
    <span>姊妹站：<a href="{_esc(data.get('sister_site'))}" target="_blank" rel="noopener">ZWRT 固件下载门户</a></span>
  </footer>
</main>
"""
