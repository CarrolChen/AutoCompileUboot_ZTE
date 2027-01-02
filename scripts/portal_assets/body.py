"""页面 HTML 骨架：沿用 ZWRT 固件云编译中心的版式、卡片、表格与指南结构。"""

from __future__ import annotations

import datetime as _dt
import html
from typing import Any, Dict, Iterable, List


def _esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _fmt_num(value: Any) -> str:
    try:
        return f"{int(value):,}"
    except Exception:
        return "-"


def _fmt_cst(ts: str) -> str:
    if not ts:
        return "—"
    raw = str(ts).strip()
    dt = None
    try:
        dt = _dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except Exception:
        try:
            dt = _dt.datetime.strptime(raw, "%Y-%m-%d %H:%M UTC")
        except Exception:
            return raw
    if dt is None:
        return raw
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=_dt.timezone.utc)
    return dt.astimezone(_dt.timezone(_dt.timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")


def _workflow_url(data: Dict[str, Any], filename: str) -> str:
    return f"{data.get('repo_url', '')}/actions/workflows/{filename}"


def _badge(text: str, cls: str = "") -> str:
    c = f" {cls}" if cls else ""
    return f'<span class="badge{c}">{_esc(text)}</span>'


def _unique(values: Iterable[str]) -> List[str]:
    seen = set()
    out: List[str] = []
    for value in values:
        v = str(value if value is not None else "—")
        if v not in seen:
            seen.add(v)
            out.append(v)
    return out


def _render_header(data: Dict[str, Any]) -> str:
    latest = data.get("latest") or {}
    latest_tag = latest.get("tag") or "等待首次发布"
    version_badge = f"版本标识 {latest_tag}" if latest.get("tag") else f"U-Boot {data.get('uboot_version') or '—'}"
    repo_url = data.get("repo_url") or ""
    actions_url = f"{repo_url}/actions"
    releases_url = f"{repo_url}/releases"
    upstream_repo = data.get("upstream_repo") or "fxfall/zwrt-uboot"
    upstream_branch = "main"
    return f"""
<header>
  <div class="hero-main">
    <h1 class="hero-title">🧭 <span id="heroTitle">ZWRT U-Boot 云编译中心</span></h1>
    <p class="hero-sub" id="heroSub">CarrolChen 的自用 U-Boot 引导下载门户 · 基于 {_esc(upstream_repo)}@{_esc(upstream_branch)} 云编译 · 发布到 GitHub Releases</p>
    <div class="badges">
      <span class="badge blue">上游源 {_esc(upstream_repo)}@{_esc(upstream_branch)}</span>
      <span class="badge green">GitHub Actions 云编译</span>
      <span class="badge">{_esc(version_badge)}</span>
      <a class="badge purple badge-link" id="lnkRepo" href="{_esc(repo_url)}" target="_blank" rel="noopener">GitHub 仓库</a>
      <a class="badge amber badge-link" id="lnkActions" href="{_esc(actions_url)}" target="_blank" rel="noopener">Actions 构建记录</a>
      <a class="badge blue badge-link" id="lnkReleases" href="{_esc(releases_url)}" target="_blank" rel="noopener">全部 Release</a>
      <a class="badge cyan badge-link" id="lnkSibling" href="{_esc(data.get('sister_site'))}" target="_blank" rel="noopener">姊妹站 · ZWRT 固件云编译中心</a>
    </div>
  </div>
  <div class="toolbar header-toolbar">
    <button class="btn" id="themeToggle" type="button" title="切换浅色 / 深色">🌙 深色</button>
  </div>
</header>
"""


def _render_top_notice(data: Dict[str, Any]) -> str:
    stats = data.get("stats") or {}
    upstream_repo = data.get("upstream_repo") or "fxfall/zwrt-uboot"
    sync_url = _workflow_url(data, "sync.yml")
    build_url = _workflow_url(data, "build.yml")
    pages_url = _workflow_url(data, "pages.yml")
    return f"""
<div class="notice" id="topNotice">
  <span>ℹ️</span>
  <div><strong>构建流程：</strong>本仓库由维护者 {_esc(data.get('owner', 'CarrolChen'))} 云编译，<a href="{_esc(sync_url)}" target="_blank" rel="noopener"><code>Sync ZWRT U-Boot Source</code></a> 每 4 小时检查上游 <a href="{_esc(data.get('upstream_url'))}" target="_blank" rel="noopener">{_esc(upstream_repo)}@main</a> 更新；有更新才调用 <a href="{_esc(build_url)}" target="_blank" rel="noopener"><code>Build ZWRT U-Boot</code></a> 执行 prepare → 分片并行编译 → 回归验证、打包并发布 Release，成功后由 <a href="{_esc(pages_url)}" target="_blank" rel="noopener"><code>Deploy Pages Portal</code></a> 更新本页。全部目标须通过 0 编译器警告门禁、256 KiB（262,144 B）槽位上限门禁与上游宿主回归测试；当前覆盖 <strong>{stats.get('total_targets', 0)} 款正式版镜像</strong>、<strong>{stats.get('probe_targets', 0)} 款单板只读探针</strong>与 <strong>{stats.get('generic_probe_targets', 0)} 款通用探针</strong>。刷写 U-Boot 有风险：未验证机型请先用 3.3V USB-TTL 串口纯内存试跑，严禁在未备份前直接写 Flash。</div>
</div>
"""


def _render_status_cards(data: Dict[str, Any]) -> str:
    stats = data.get("stats") or {}
    latest = data.get("latest") or {}
    kit = data.get("kit") or {}
    verified = data.get("verified_slugs") or []
    latest_tag = latest.get("tag") or "暂无发布"
    latest_ver = latest.get("uboot_version") or data.get("uboot_version") or "—"
    latest_time = _fmt_cst(latest.get("published_at") or "")
    latest_url = latest.get("url") or f"{data.get('repo_url', '')}/releases"
    sha = latest.get("sha") or ""
    short_sha = latest.get("short_sha") or "—"
    upstream_url = f"{data.get('upstream_url', '')}/commit/{sha}" if sha else (data.get("upstream_url") or "")

    sha_html = (
        f'<a href="{_esc(upstream_url)}" target="_blank" rel="noopener"><code>{_esc(short_sha)}</code></a>'
        if sha else '<span class="muted">—</span>'
    )
    card_a = (
        '<div class="card">'
        '<div class="card-title">最新 U-Boot 发布 · Release 产物</div>'
        f'<div class="card-val"><a href="{_esc(latest_url)}" target="_blank" rel="noopener">{_esc(latest_tag)}</a>'
        f' {_badge("U-Boot " + str(latest_ver), "b-info")}'
        + (f' {_badge("预发布", "b-warn")}' if latest.get("is_prerelease") else '')
        + '</div>'
        f'<div class="card-sub">发布时间：{_esc(latest_time)}（北京时间）<br>'
        f'版本：<b>{_esc(latest_ver)}</b> · 附件 <b>{int(stats.get("latest_assets_count") or len(latest.get("assets") or []))}</b> 个<br>'
        f'Release：<a href="{_esc(latest_url)}" target="_blank" rel="noopener">查看 GitHub Release ↗</a></div></div>'
    )
    card_b = (
        '<div class="card">'
        f'<div class="card-title">上游提交 · {_esc(data.get("upstream_repo", ""))}@main</div>'
        f'<div class="card-val">{sha_html} {_badge("zwrt-uboot", "b-tag")}</div>'
        f'<div class="card-sub">本次 Release 锁定的上游提交：<code>{_esc(sha or "—")}</code><br>'
        f'来源：Release tag <code>v&lt;uboot_ver&gt;-g&lt;short_sha&gt;</code>；上游仓库 <a href="{_esc(data.get("upstream_url"))}" target="_blank" rel="noopener">{_esc(data.get("upstream_repo", ""))} ↗</a></div></div>'
    )
    card_c = (
        '<div class="card">'
        '<div class="card-title">构建目标统计（正式版 / 单板探针 / 通用探针）</div>'
        f'<div class="card-val">{int(stats.get("total_targets") or 0)} {_badge("正式版镜像", "b-ok")}</div>'
        f'<div class="card-sub">单板只读探针：<b>{int(stats.get("probe_targets") or 0)}</b> 款 · 通用只读探针：<b>{int(stats.get("generic_probe_targets") or 0)}</b> 款<br>'
        f'全部安装器归档：<a href="{_esc(kit.get("installer_archive") or latest_url)}" target="_blank" rel="noopener">zwrt-uboot-all-installers ↗</a><br>'
        '质量门禁：0 编译器警告 · 256 KiB 槽位上限 · 上游宿主回归测试</div></div>'
    )
    names = " · ".join(_esc(s) for s in verified) if verified else "—"
    card_d = (
        '<div class="card">'
        '<div class="card-title">上游实机已验证机型</div>'
        f'<div class="card-val"><span class="badge b-ok">★ {len(verified)} 款机型</span></div>'
        f'<div class="card-sub"><b>{names}</b><br>'
        '其余机型请先使用 3.3V USB-TTL 串口 + TFTP 纯内存试跑 PROBE-RO 探针，确认日志与硬件探测正常后再决定是否写入 Flash。</div></div>'
    )
    return f"""
<section aria-labelledby="overview-title">
  <div class="section-head">
    <div>
      <h2 id="overview-title">基础信息与构建状态 <span class="muted small">数据生成于 {_esc(_fmt_cst(data.get('generated_at') or ''))}（北京时间）</span></h2>
      <p>上游同步策略、最新发布概况、目标数量与质量门禁</p>
    </div>
  </div>
  <div class="cards" id="statusCards">{card_a}{card_b}{card_c}{card_d}</div>
</section>
"""


def _target_status(t: Dict[str, Any]) -> str:
    if not t.get("has_latest"):
        return "等待构建"
    if t.get("is_generic_probe"):
        return "通用探针"
    if t.get("is_probe"):
        return "单板只读探针"
    if t.get("verified_upstream"):
        return "上游实机已验证"
    return "待实机验证"


def _size_meter(uimg: Dict[str, Any]) -> str:
    size_val = int(uimg.get("size") or 0)
    headroom = int(uimg.get("headroom") or 0)
    pct = min(100.0, (size_val / 262144.0) * 100.0) if size_val else 0.0
    bar_cls = "ok" if headroom >= 16384 else ("warn" if headroom >= 4096 else "danger")
    return (
        '<div class="size-meter">'
        f'<div class="size-meter-head"><span>.uimg 体积 / 256 KiB 槽位</span><strong>{_esc(uimg.get("human_size") or "—")}</strong></div>'
        f'<div class="size-bar"><div class="size-bar-fill {bar_cls}" style="width:{pct:.1f}%"></div></div>'
        f'<div class="size-meter-foot"><span>上限 262,144 B</span><span>余量 <strong>{_fmt_num(headroom)} B</strong></span></div>'
        '</div>'
    )


def _target_row(t: Dict[str, Any], group: str, data: Dict[str, Any]) -> str:
    slug = t.get("slug") or ""
    soc = t.get("soc") or ""
    model = t.get("model") or slug
    layout = t.get("layout") or "—"
    vendor = t.get("vendor") or "—"
    compat = t.get("compat") or ""
    dts = t.get("default_dts") or ""
    verified = bool(t.get("verified_upstream")) and not t.get("is_probe")
    status = _target_status(t)
    is_probe = bool(t.get("is_probe"))
    is_generic = bool(t.get("is_generic_probe"))
    installer = t.get("installer")
    uimg = t.get("uimg")
    latest = data.get("latest") or {}

    type_badge = (
        _badge("通用探针", "b-purple") if is_generic
        else (_badge("单板只读探针", "b-info") if is_probe else _badge("正式版", "b-tag"))
    )
    badges = [type_badge]
    if verified:
        badges.append(_badge("★ 上游实机已验证", "b-ok"))
    elif not is_probe and not is_generic:
        badges.append(_badge("待实机验证", "b-tag"))
    if not t.get("has_latest"):
        badges.append(_badge("等待构建", "b-warn"))

    name_cell = f'<div class="name-primary">{_esc(model)}</div>'
    if compat:
        name_cell += f'<div class="name-extra"><span class="profile-chip">{_esc(compat)}</span></div>'
    if dts:
        name_cell += f'<div class="name-note">DTS：{_esc(dts)}</div>'

    status_cell = f'<div class="cap-list">{"".join(badges)}</div>'

    if t.get("has_latest") and (installer or uimg):
        fw = '<div class="fw-cell"><div class="dl-group">'
        if installer:
            fw += (
                f'<a class="btn btn-dl btn-sm" href="{_esc(installer.get("url"))}" target="_blank" rel="noopener" download>⬇ 安装器 · {_esc(installer.get("human_size"))}</a>'
            )
        if uimg:
            fw += (
                f'<a class="btn btn-dl btn-sm" href="{_esc(uimg.get("url"))}" target="_blank" rel="noopener" download>⬇ .uimg · {_esc(uimg.get("human_size"))}</a>'
            )
        fw += '</div><div class="meta-line">'
        release_tag = (installer or uimg or {}).get("release_tag") or latest.get("tag") or ""
        fw += (
            f'<a class="release-link" href="{_esc(latest.get("url") or "#")}" target="_blank" rel="noopener" title="发布版本：{_esc(release_tag)}">release ↗ {_esc(release_tag)}</a>'
        )
        if installer:
            cmd = (
                f"scp ./{installer.get('name')} root@192.168.1.1:/tmp/ && "
                f"ssh root@192.168.1.1 \"chmod +x /tmp/{installer.get('name')} && /tmp/{installer.get('name')} --flash\""
            )
            fw += (
                f'<button type="button" class="btn small-btn copy-btn" data-copy-text="{_esc(cmd)}" data-copy-label="已复制 scp 命令" title="复制 WinSCP / scp 上传与执行命令">复制 scp 命令</button>'
            )
        fw += '</div>'
        if uimg:
            fw += _size_meter(uimg)
        elif installer:
            fw += '<div class="fw-meta">仅提供单文件安装器</div>'
        fw += '</div>'
    else:
        fw = '<span class="not-yet" title="等待下一次同步或构建发布">未发布</span>'

    return (
        f'<tr data-group="{_esc(group)}" data-model="{_esc(slug)}" data-name="{_esc(model)}" '
        f'data-status="{_esc(status)}" data-layout="{_esc(layout)}" data-vendor="{_esc(vendor)}" data-soc="{_esc(soc)}">'
        f'<td class="model mono">{_esc(slug)}</td>'
        f'<td class="name-cell">{name_cell}</td>'
        f'<td>{status_cell}</td>'
        f'<td><span class="profile-chip">{_esc(layout)}</span></td>'
        f'<td>{_esc(vendor)}</td>'
        f'<td><span class="subtag {_esc(soc)}">{_esc(soc)}</span></td>'
        f'<td>{fw}</td></tr>'
    )


def _render_filter_select(group: str, field: str, values: List[str], aria: str) -> str:
    opts = ['<option value="">全部</option>']
    for v in values:
        opts.append(f'<option value="{_esc(v)}">{_esc(v)}</option>')
    return (
        f'<th><select class="field-filter" data-group="{_esc(group)}" data-field="{_esc(field)}" '
        f'aria-label="{_esc(aria)}">{"".join(opts)}</select></th>'
    )


def _render_target_table(
    data: Dict[str, Any],
    group: str,
    table_id: str,
    title: str,
    subtitle: str,
    notice: str,
    targets: List[Dict[str, Any]],
    summary: str,
) -> str:
    rows = "".join(_target_row(t, group, data) for t in targets)
    values = {
        "model": _unique(t.get("slug") for t in targets),
        "name": _unique(t.get("model") or t.get("slug") for t in targets),
        "status": _unique(_target_status(t) for t in targets),
        "layout": _unique(t.get("layout") or "—" for t in targets),
        "vendor": _unique(t.get("vendor") or "—" for t in targets),
        "soc": _unique(t.get("soc") or "—" for t in targets),
    }
    filters = "".join([
        _render_filter_select(group, "model", values["model"], "按 Model 筛选"),
        _render_filter_select(group, "name", values["name"], "按 Name 筛选"),
        _render_filter_select(group, "status", values["status"], "按能力与验证状态筛选"),
        _render_filter_select(group, "layout", values["layout"], "按布局筛选"),
        _render_filter_select(group, "vendor", values["vendor"], "按 Vendor 筛选"),
        _render_filter_select(group, "soc", values["soc"], "按 SoC 筛选"),
        "<th></th>",
    ])
    if not rows:
        rows = '<tr class="empty-row"><td colspan="7">当前分类暂无构建目标</td></tr>'
    return f"""
<section aria-labelledby="{_esc(table_id)}-title">
  <div class="section-head">
    <div>
      <h2 id="{_esc(table_id)}-title">{_esc(title)}</h2>
      <p>{_esc(subtitle)}</p>
    </div>
    <span class="muted small">{_esc(summary)}</span>
  </div>
  <div class="notice">
    <span>ℹ️</span>
    <div>{notice}</div>
  </div>
  <div class="toolbar-row">
    <span class="muted small" id="{_esc(table_id)}Count">共 {len(targets)} 款机型</span>
    <div class="toolbar-actions">
      <button class="btn small-btn" id="{_esc(table_id)}Reset" type="button" disabled>↺ 重置筛选</button>
    </div>
  </div>
  <div class="table-wrap">
    <table id="{_esc(table_id)}Table">
      <thead>
        <tr>
          <th>Model</th>
          <th>Name</th>
          <th>能力与验证</th>
          <th>布局</th>
          <th>Vendor</th>
          <th>SoC</th>
          <th>固件链接</th>
        </tr>
        <tr class="filter-row">{filters}</tr>
      </thead>
      <tbody id="{_esc(table_id)}Tbody">{rows}</tbody>
    </table>
  </div>
  <p class="muted small hidden" id="{_esc(table_id)}Empty">没有符合当前筛选条件的机型</p>
</section>
"""


def _render_targets(data: Dict[str, Any]) -> str:
    targets = data.get("targets") or []
    prod = [t for t in targets if not t.get("is_probe")]
    probes = [t for t in targets if t.get("is_probe") and not t.get("is_generic_probe")]
    generic = [t for t in targets if t.get("is_generic_probe")]
    built_prod = sum(1 for t in prod if t.get("has_latest"))
    built_probes = sum(1 for t in probes if t.get("has_latest"))
    built_generic = sum(1 for t in generic if t.get("has_latest"))

    prod_html = _render_target_table(
        data, "production", "production",
        "正式版镜像编译清单",
        "按上游 zte_*_defconfig / DTS / 板级资料自动发现的正式版目标；提供单文件安装器与 .uimg 原始镜像，全部受 256 KiB 槽位上限门禁约束",
        "本表优先展示可写入 Flash 的<strong>正式版 U-Boot 镜像</strong>及对应<strong>单文件安装器</strong>，最后一列为下载链接：已发布 Release 的机型显示安装器、.uimg 与 release 链接以及 256 KiB 槽位余量条，尚未发布的机型显示“未发布”。<strong>单文件安装器</strong>会探测布局并回读校验，推荐通过 WinSCP（SCP 协议）上传至 <code>/tmp/</code> 后执行；未经上游实机验证的机型请先做 TTL 串口纯内存试跑。",
        prod,
        f"正式版 {len(prod)} 款 · 已发布 {built_prod} 款",
    )
    probe_html = _render_target_table(
        data, "probe", "probe",
        "单板只读探针清单",
        "单板只读探针（PROBE-RO）用于在不刷写 Flash 的前提下验证引导与硬件探测，仅通过串口内存启动；按上游单板目标自动生成",
        "以下为<strong>单板只读探针</strong>：与正式版按相同单板标识组织，只读运行、不写 Flash；建议通过 3.3V USB-TTL 串口 + TFTP 加载后执行 <code>bootm</code> 试跑，并保存 <code>zwrtprobe</code> 日志。",
        probes,
        f"单板探针 {len(probes)} 款 · 已发布 {built_probes} 款",
    )
    generic_html = _render_target_table(
        data, "generic", "generic",
        "通用只读探针清单",
        "通用只读探针按 SoC 生成，适配未知兼容字符串的同类硬件快速探测；同样只在内存中运行，不写 Flash",
        "以下为<strong>通用只读探针</strong>：按 <code>zx279131</code> / <code>zx279132</code> / <code>zx279133</code> 三个 SoC 生成，适用于尚未识别到具体单板兼容字符串的同类硬件；仅用于串口内存试跑与硬件探测，不写 Flash。",
        generic,
        f"通用探针 {len(generic)} 款 · 已发布 {built_generic} 款",
    )
    return prod_html + probe_html + generic_html


_SHARED_LABELS = {
    "zwrt-uboot-all-installers": ("全部单文件安装器归档", "最新 Release 中全部 <code>zwrt-uboot-install-&lt;slug&gt;</code> 单文件安装器的归档包，解压后按机型选择对应安装器。"),
    "zwrt-uboot-all-uimgs": ("全部 .uimg 镜像归档", "最新 Release 中全部正式版镜像与单板只读探针的归档包。"),
    "zwrt-uboot-tools": ("辅助工具与 zwrt-bootctl 归档", "包含 <code>zwrt-bootctl</code>、<code>stitch_zte_mtd1.py</code>、<code>parse_zwrtprobe_log.py</code>、<code>install_via_telnet.py</code> 等辅助工具。"),
    "zwrt-uboot-symbols": ("全部符号表归档", "全部目标的符号表归档，供调试与问题定位使用。"),
}


def _shared_info(asset: Dict[str, Any]) -> tuple[str, str]:
    kind = asset.get("kind") or "other"
    if kind == "archive":
        group = asset.get("archive_group") or ""
        if group in _SHARED_LABELS:
            return _SHARED_LABELS[group]
        return ("归档包", "最新 Release 的归档附件。")
    if kind == "tool":
        return ("zwrt-bootctl（静态 ARM64 工具）", "静态链接的 ARM64 引导控制工具，可直接上传到光猫 <code>/tmp/</code> 使用。")
    if kind == "checksum":
        return ("SHA256 校验清单", "在同目录执行 <code>sha256sum -c SHA256SUMS.txt --ignore-missing</code> 即可校验下载的文件是否完整。")
    if kind == "notes":
        return ("发布说明", "包含上游提交信息、目标统计、正式版体积 / 余量表格与探针表。")
    return ("其他附件", "Release 附件。")


def _render_shared(data: Dict[str, Any]) -> str:
    latest = data.get("latest") or {}
    assets = latest.get("assets") or []
    shared = [a for a in assets if a.get("kind") in ("archive", "tool", "checksum", "notes", "other")]
    if not shared:
        cards = '<p class="muted">该 Release 没有共享附件。</p>'
    else:
        cards = ""
        for a in shared:
            label, hint = _shared_info(a)
            cards += (
                '<div class="card">'
                f'<div class="card-title">{label} · <span class="mono-name">{_esc(a.get("name"))}</span></div>'
                f'<div class="card-val"><a class="btn btn-dl btn-sm" href="{_esc(a.get("url"))}" target="_blank" rel="noopener" download>⬇ 下载 · {_esc(a.get("human_size"))}</a>'
                f'<button type="button" class="btn btn-sm copy-btn" data-url="{_esc(a.get("url"))}">复制链接</button></div>'
                f'<div class="card-sub">{hint}</div></div>'
            )
    return f"""
<h2>共享附件（归档 / 工具 / 校验） <span class="muted small" id="sharedSummary">来自最新 Release {_esc(latest.get('tag') or '—')} · 共 {len(shared)} 个共享附件</span></h2>
<div class="cards" id="sharedCards">{cards}</div>
"""


def _render_guides(data: Dict[str, Any]) -> str:
    kit = data.get("kit") or {}
    latest = data.get("latest") or {}
    release_url = kit.get("release_url") or f"{data.get('repo_url', '')}/releases"
    installer_archive = kit.get("installer_archive") or release_url
    tool_archive = kit.get("tool_archive") or release_url
    bootctl = kit.get("bootctl") or release_url
    checksums = kit.get("checksums") or release_url
    symbols = next(
        (a.get("url") for a in (latest.get("assets") or []) if a.get("kind") == "archive" and a.get("archive_group") == "zwrt-uboot-symbols"),
        release_url,
    )
    return f"""
<h2>刷机与使用指南</h2>
<div class="tabs" id="guideTabs">
  <button type="button" class="btn btn-sm active" data-tab="guide-installer">单文件安装器（推荐）</button>
  <button type="button" class="btn btn-sm" data-tab="guide-ttl">TTL 串口纯内存试跑</button>
  <button type="button" class="btn btn-sm" data-tab="guide-tools">工具与校验</button>
</div>

<div class="tab-panel active" id="guide-installer">
  <div class="guide-box">
    <div class="callout"><strong>安全红线：</strong>写入 U-Boot 前请先确认机型、SoC、布局与分区备份；<strong>未经上游实机验证的机型请先在 3.3V USB-TTL 串口下用 PROBE-RO 探针纯内存试跑</strong>，确认引导与硬件探测正常后再写入 Flash。严禁在未备份原厂分区的情况下操作，256 KiB（262,144 B）槽位上限门禁必须满足。</div>
    <ol>
      <li>从上方正式版清单或 <a href="{_esc(installer_archive)}" target="_blank" rel="noopener">全部单文件安装器归档</a> 下载对应机型的 <code>zwrt-uboot-install-&lt;slug&gt;</code>（静态 ARM64 musl，无依赖）。</li>
      <li>使用 WinSCP（SCP 协议，<code>root@192.168.1.1</code>）将安装器上传至光猫的 <code>/tmp/</code> 目录。</li>
      <li>SSH 登录光猫执行预检，确认偏移、布局与兼容性：</li>
    </ol>
<pre><code>chmod +x /tmp/zwrt-uboot-install-&lt;slug&gt; &amp;&amp; /tmp/zwrt-uboot-install-&lt;slug&gt; --check</code></pre>
    <ol start="4">
      <li>确认预检无误后执行 <code>--flash</code> 写入 U-Boot 分区；安装器内置偏移 / 布局探测与回读校验。</li>
      <li>写入完成后重启并在串口确认 U-Boot 启动日志正常；如异常，立即通过原厂 U-Boot / TTL 救砖流程恢复。</li>
    </ol>
  </div>
</div>

<div class="tab-panel" id="guide-ttl">
  <div class="guide-box">
    <div class="callout"><strong>TTL 接线注意：</strong>仅接 GND / TX / RX，使用 <strong>3.3V 电平</strong> USB-TTL，<strong>严禁接 VCC 电源脚</strong>；先在原厂 U-Boot 命令行确认串口可用与 Flash 参数。</div>
    <ol>
      <li>对未经上游实机验证的机型，优先使用 USB-TTL（3.3V）连接串口并进入原厂 U-Boot 命令行。</li>
      <li>在电脑上启动 TFTP 服务，将正式版 <code>.uimg</code> 或 <code>PROBE-RO</code> 探针放到 TFTP 根目录。</li>
      <li>在 U-Boot 命令行中通过 TFTP 加载到内存并启动：</li>
    </ol>
<pre><code>tftpboot 0x81000000 &lt;file&gt;.uimg
bootm 0x81000000</code></pre>
    <ol start="4">
      <li>探针版仅在内存运行，<strong>不写 Flash</strong>；确认串口日志与 <code>zwrtprobe</code> 输出正常后，再决定是否刷写。</li>
    </ol>
  </div>
</div>

<div class="tab-panel" id="guide-tools">
  <div class="guide-box">
    <h4>配套工具与校验</h4>
    <div class="table-wrap">
      <table>
        <thead><tr><th>附件 / 工具</th><th>说明</th></tr></thead>
        <tbody>
          <tr><td><a href="{_esc(tool_archive)}" target="_blank" rel="noopener"><code>zwrt-uboot-tools-g&lt;sha&gt;.tar.gz</code></a></td><td>辅助工具归档：包含 <code>zwrt-bootctl</code>、<code>stitch_zte_mtd1.py</code>、<code>parse_zwrtprobe_log.py</code>、<code>install_via_telnet.py</code> 等。</td></tr>
          <tr><td><a href="{_esc(bootctl)}" target="_blank" rel="noopener"><code>zwrt-bootctl-linux-arm64</code></a></td><td>静态 ARM64 引导控制工具，可直接上传到光猫 <code>/tmp/</code> 使用。</td></tr>
          <tr><td><a href="{_esc(checksums)}" target="_blank" rel="noopener"><code>SHA256SUMS.txt</code></a></td><td>覆盖全部发布文件的 SHA-256 校验清单，下载后请核对完整性。</td></tr>
          <tr><td><a href="{_esc(symbols)}" target="_blank" rel="noopener"><code>zwrt-uboot-symbols-g&lt;sha&gt;.tar.xz</code></a></td><td>全部目标的符号表归档，供调试与问题定位使用。</td></tr>
        </tbody>
      </table>
    </div>
    <h4>校验命令</h4>
<pre><code>sha256sum -c SHA256SUMS.txt --ignore-missing</code></pre>
  </div>
</div>
"""


def _render_releases(data: Dict[str, Any]) -> str:
    releases = data.get("releases") or []
    latest_tag = ((data.get("latest") or {}).get("tag")) or ""
    if not releases:
        rows = '<tr class="empty-row"><td colspan="7">暂无 Release 记录，首次云编译完成后将自动展示。</td></tr>'
    else:
        rows = ""
        for rel in releases:
            assets = rel.get("assets") or []
            installer_n = sum(1 for a in assets if a.get("kind") == "installer")
            uimg_n = sum(1 for a in assets if a.get("kind") == "uimg")
            checksum = next((a.get("url") for a in assets if a.get("kind") == "checksum"), "")
            sha = rel.get("sha") or ""
            sha_link = (
                f'<a href="{data.get("upstream_url", "")}/commit/{_esc(sha)}" target="_blank" rel="noopener"><code>{_esc(sha)}</code></a>'
                if sha else "—"
            )
            is_latest = rel.get("tag") == latest_tag
            tr_cls = ' class="row-primary"' if is_latest else ""
            rows += (
                f'<tr{tr_cls}>'
                f'<td><a href="{_esc(rel.get("url"))}" target="_blank" rel="noopener"><code>{_esc(rel.get("tag"))}</code></a>'
                + (' <span class="badge b-ok">最新</span>' if is_latest else '')
                + (' <span class="badge b-warn">预发布 / 自定义</span>' if rel.get("is_prerelease") else '')
                + '</td>'
                f'<td>{sha_link}</td>'
                f'<td>{_esc(rel.get("uboot_version"))}</td>'
                f'<td>{len(assets)} 个 <span class="muted small">(安装器 {installer_n} · .uimg {uimg_n})</span></td>'
                f'<td>{"预发布" if rel.get("is_prerelease") else "正式版"}</td>'
                f'<td>{_esc(_fmt_cst(rel.get("published_at") or ""))}</td>'
                f'<td>{f"<a href=\"{_esc(checksum)}\" target=\"_blank\" rel=\"noopener\">SHA256SUMS.txt</a>" if checksum else "—"}</td>'
                '</tr>'
            )
    return f"""
<h2>Release 历史 <span class="muted small" id="relSummary">最近 {len(releases)} 个 · 按发布时间倒序（共 {(data.get('stats') or {}).get('release_count', len(releases))} 个 Release）</span></h2>
<div class="table-wrap">
  <table>
    <thead>
      <tr>
        <th>Release / Tag</th>
        <th>上游提交</th>
        <th>U-Boot 版本</th>
        <th>附件</th>
        <th>发布类型</th>
        <th>发布时间（北京时间）</th>
        <th>校验清单</th>
      </tr>
    </thead>
    <tbody id="relTbody">{rows}</tbody>
  </table>
</div>
"""


_ASSET_GROUPS = [
    ("installer", "单文件安装器 · zwrt-uboot-install-&lt;slug&gt;（写入 U-Boot 分区推荐）"),
    ("uimg", "正式版 U-Boot 镜像 · .uimg（256 KiB 槽位门禁）"),
    ("probe", "单板只读探针 · PROBE-RO（串口内存试跑，不写 Flash）"),
    ("generic_probe", "通用只读探针（按 SoC 生成）"),
    ("archive", "归档包（全部安装器 / 全部镜像 / 工具 / 符号表）"),
    ("tool", "静态 ARM64 工具"),
    ("checksum", "校验清单"),
    ("notes", "发布说明"),
    ("other", "其他附件"),
]


def _render_assets(data: Dict[str, Any]) -> str:
    latest = data.get("latest") or {}
    assets = latest.get("assets") or []
    if not assets:
        return f"""
<h2>最新 Release 全量文件浏览器 <span class="muted small" id="assetSummary">最新 Release {_esc(latest.get('tag') or '—')} · 共 0 个附件</span></h2>
<div class="toolbar">
  <input type="search" id="assetSearch" placeholder="筛选文件名（例：g7615、probe、installer、sha256）" autocomplete="off">
  <span class="muted small" id="assetCount">显示 0 / 0 个文件</span>
</div>
<div id="assetGroups"><p class="muted">该 Release 没有附件。</p></div>
"""
    groups_html = ""
    for gid, title in _ASSET_GROUPS:
        items = [a for a in assets if (a.get("kind") or "other") == gid]
        if not items:
            continue
        rows = ""
        for a in items:
            extra = []
            if a.get("soc"):
                extra.append(a.get("soc"))
            if a.get("slug"):
                extra.append(a.get("slug"))
            extra_html = f'<br><span class="muted small">{_esc(" · ".join(extra))}</span>' if extra else ""
            rows += (
                f'<tr class="asset-row" data-name="{_esc(str(a.get("name") or "").lower())}">'
                f'<td><span class="mono-name">{_esc(a.get("name"))}</span>{extra_html}</td>'
                f'<td style="white-space:nowrap">{_esc(a.get("human_size"))}</td>'
                f'<td><div class="dl-group"><a class="btn btn-dl btn-sm" href="{_esc(a.get("url"))}" target="_blank" rel="noopener" download>⬇ 下载</a>'
                f'<button type="button" class="btn btn-sm copy-btn" data-url="{_esc(a.get("url"))}">复制链接</button></div></td></tr>'
            )
        groups_html += (
            f'<div class="asset-group" data-group="{_esc(gid)}">'
            f'<div class="grp-title"><span class="badge b-tag">{len(items)}</span>{title}</div>'
            f'<div class="table-wrap"><table><thead><tr><th>文件名</th><th>大小</th><th>操作</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div></div>'
        )
    return f"""
<h2>最新 Release 全量文件浏览器 <span class="muted small" id="assetSummary">最新 Release {_esc(latest.get('tag') or '—')} · 共 {len(assets)} 个附件</span></h2>
<div class="toolbar">
  <input type="search" id="assetSearch" placeholder="筛选文件名（例：g7615、probe、installer、sha256）" autocomplete="off">
  <span class="muted small" id="assetCount">显示 {len(assets)} / {len(assets)} 个文件</span>
</div>
<div id="assetGroups">
{groups_html}
<p class="muted asset-filter-empty hidden" id="assetFilterEmpty">没有匹配的文件。</p>
</div>
"""


def _render_footer(data: Dict[str, Any]) -> str:
    pages_url = _workflow_url(data, "pages.yml")
    repo_url = data.get("repo_url") or ""
    releases_url = f"{repo_url}/releases"
    upstream_repo = data.get("upstream_repo") or "fxfall/zwrt-uboot"
    firmware_repo_url = f"https://github.com/{data.get('owner', 'CarrolChen')}/AutoCompileFirmware_ZTE"
    return f"""
<footer id="siteFooter">
  <p>数据生成于 {_esc(_fmt_cst(data.get('generated_at') or ''))}（北京时间）· 由 <a href="{_esc(pages_url)}" target="_blank" rel="noopener">GitHub Actions（pages.yml）</a> 自动构建并部署到 GitHub Pages · 数据源：<a href="{_esc(releases_url)}" target="_blank" rel="noopener">GitHub Releases</a> · 目标清单来自上游 manifest</p>
  <p>上游 U-Boot：<a href="{_esc(data.get('upstream_url'))}" target="_blank" rel="noopener">{_esc(upstream_repo)}</a>（main 分支）· 姊妹站：<a href="{_esc(data.get('sister_site'))}" target="_blank" rel="noopener">ZWRT 固件云编译中心</a>（<a href="{_esc(firmware_repo_url)}" target="_blank" rel="noopener">{_esc(data.get('owner', 'CarrolChen'))}/AutoCompileFirmware_ZTE</a>）· U-Boot 写入与试跑风险请自行评估。</p>
</footer>
"""


def build_body_html(data: Dict[str, Any]) -> str:
    return (
        '<div class="wrap">\n'
        + _render_header(data)
        + """
<noscript>
  <div class="notice">本站点是静态生成的单页下载门户，建议启用 JavaScript 以使用筛选、搜索、指南页签与复制命令等功能；也可以直接前往 GitHub Releases 下载。</div>
</noscript>
"""
        + _render_top_notice(data)
        + _render_status_cards(data)
        + _render_targets(data)
        + _render_shared(data)
        + _render_guides(data)
        + _render_releases(data)
        + _render_assets(data)
        + _render_footer(data)
        + "\n</div>\n"
    )
