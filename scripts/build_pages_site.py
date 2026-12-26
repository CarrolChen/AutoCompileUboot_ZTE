#!/usr/bin/env python3
"""Build the static ZWRT U-Boot download portal (index.html) from a target manifest and GitHub Release assets.

Architecture
------------
* Pure-standard-library generator.
* ``collect_releases_data()`` gathers normalized build/target/release data.
* ``portal_assets`` package holds HTML template, body copy, CSS and JS as Python
  modules so the generator can be shipped without extra data files.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

# Allow running as ``python3 scripts/build_pages_site.py`` from repo root.
_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from portal_assets.template import render_index_html  # noqa: E402

DEFAULT_OWNER = "CarrolChen"
DEFAULT_REPO = "AutoCompileUboot_ZTE"
DEFAULT_UPSTREAM_REPO = "fxfall/zwrt-uboot"
DEFAULT_PAGES_BASE = f"https://{DEFAULT_OWNER.lower()}.github.io/{DEFAULT_REPO}/"
DEFAULT_SISTER_SITE = "https://carrolchen.github.io/AutoCompileFirmware_ZTE/"

TAG_RE = re.compile(r"^v(?P<uboot>[0-9]+(?:\.[0-9]+)*)-g(?P<sha>[0-9a-fA-F]{7,40})(?P<custom>-custom)?$")

# Asset classification patterns (aligned with upstream/reference artifact naming)
ASSET_INSTALLER_RE = re.compile(r"^zwrt-uboot-install-(?P<slug>[a-z0-9_]+)$")
ASSET_UIMG_RE = re.compile(
    r"^(?P<base>[a-z0-9]+(?:[-_][a-z0-9]+)*)-(?P<soc>zx27913[123])-(?P<kind>probe-ro-)?uboot(?P<ver>[0-9.]+)-g(?P<sha>[0-9a-f]+)\.uimg$"
)
ASSET_GENERIC_PROBE_RE = re.compile(
    r"^(?P<soc>zx27913[123])-probe-uboot(?P<ver>[0-9.]+)-g(?P<sha>[0-9a-f]+)\.uimg$"
)
ASSET_ARCHIVE_RE = re.compile(
    r"^(?P<name>zwrt-uboot-(?:all-installers|all-uimgs|tools|symbols))-g(?P<sha>[0-9a-f]+)\.(?P<ext>tar\.gz|tar\.xz)$"
)

SIZE_LIMIT_UI = 262144  # 256 KiB slot limit


def _http_get_json(url: str, token: str = "", timeout: int = 30, accept: str = "application/vnd.github+json") -> Any:
    headers = {
        "Accept": accept,
        "User-Agent": "zwrt-uboot-portal-builder/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    return json.loads(raw)


def _api_base() -> str:
    return os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")


def _server_base() -> str:
    return os.environ.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")


def _parse_release_tag(tag: str) -> Optional[dict]:
    m = TAG_RE.match(tag or "")
    if not m:
        return None
    return {
        "uboot_version": m.group("uboot"),
        "sha": m.group("sha").lower(),
        "short_sha": m.group("sha").lower()[:7],
        "custom": bool(m.group("custom")),
    }


def _parse_dt(ts: str) -> Optional[_dt.datetime]:
    if not ts:
        return None
    try:
        return _dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        return None


def _human_size(num: int) -> str:
    if num is None:
        return "-"
    n = float(num)
    for unit in ["B", "KiB", "MiB", "GiB"]:
        if abs(n) < 1024 or unit == "GiB":
            if unit == "B":
                return f"{int(n)} B"
            return f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{num} B"


def _classify_asset(name: str, download_url: str, size: int, release_tag: str) -> Optional[dict]:
    if name == "SHA256SUMS.txt":
        return {
            "name": name,
            "kind": "checksum",
            "size": size,
            "human_size": _human_size(size),
            "url": download_url,
            "label": "SHA256SUMS.txt",
        }
    if name == "RELEASE_NOTES.md":
        return {
            "name": name,
            "kind": "notes",
            "size": size,
            "human_size": _human_size(size),
            "url": download_url,
            "label": "发布说明",
        }
    m = ASSET_INSTALLER_RE.match(name)
    if m:
        slug = m.group("slug")
        return {
            "name": name,
            "kind": "installer",
            "slug": slug,
            "is_probe": slug.endswith("_probe"),
            "size": size,
            "human_size": _human_size(size),
            "url": download_url,
            "label": f"单文件安装器 · {slug}",
            "release_tag": release_tag,
        }
    m = ASSET_GENERIC_PROBE_RE.match(name)
    if m:
        return {
            "name": name,
            "kind": "generic_probe",
            "slug": f"{m.group('soc')}-probe",
            "soc": m.group("soc"),
            "is_probe": True,
            "is_generic_probe": True,
            "size": size,
            "human_size": _human_size(size),
            "headroom": SIZE_LIMIT_UI - size if size else None,
            "url": download_url,
            "label": f"通用只读探针 ({m.group('soc').upper()})",
            "release_tag": release_tag,
        }
    m = ASSET_UIMG_RE.match(name)
    if m:
        base = m.group("base")
        is_probe = bool(m.group("kind"))
        slug = f"{base}_probe" if is_probe else base
        return {
            "name": name,
            "kind": "probe" if is_probe else "uimg",
            "slug": slug,
            "base_slug": base,
            "soc": m.group("soc"),
            "is_probe": is_probe,
            "is_generic_probe": False,
            "size": size,
            "human_size": _human_size(size),
            "headroom": SIZE_LIMIT_UI - size if size else None,
            "url": download_url,
            "label": (
                f"单板只读探针 · {base}" if is_probe else f"正式版 U-Boot · {base}"
            ),
            "release_tag": release_tag,
        }
    m = ASSET_ARCHIVE_RE.match(name)
    if m:
        group = m.group("name")
        label_map = {
            "zwrt-uboot-all-installers": "全部单文件安装器归档",
            "zwrt-uboot-all-uimgs": "全部 .uimg 镜像归档",
            "zwrt-uboot-tools": "辅助工具与 zwrt-bootctl 归档",
            "zwrt-uboot-symbols": "全部符号表归档",
        }
        return {
            "name": name,
            "kind": "archive",
            "archive_group": group,
            "size": size,
            "human_size": _human_size(size),
            "url": download_url,
            "label": label_map.get(group, group),
            "release_tag": release_tag,
        }
    if name == "zwrt-bootctl-linux-arm64":
        return {
            "name": name,
            "kind": "tool",
            "size": size,
            "human_size": _human_size(size),
            "url": download_url,
            "label": "zwrt-bootctl（静态 ARM64 工具）",
            "release_tag": release_tag,
        }
    return {
        "name": name,
        "kind": "other",
        "size": size,
        "human_size": _human_size(size),
        "url": download_url,
        "label": name,
        "release_tag": release_tag,
    }


def _extract_notes_info(body: str) -> dict:
    info = {"upstream_sha": "", "upstream_short": "", "target_count": None}
    if not body:
        return info
    m = re.search(r"zwrt-uboot@([0-9a-f]{7,40})", body)
    if m:
        info["upstream_short"] = m.group(1)[:7]
        info["upstream_sha"] = m.group(1)
    m = re.search(r"共\s*\*\*(\d+)\*\*\s*个镜像", body)
    if m:
        info["target_count"] = int(m.group(1))
    return info


def collect_releases_data(
    owner: str,
    repo: str,
    manifest: Optional[dict] = None,
    releases: List[dict] = None,
    upstream_repo: Optional[str] = None,
    sister_site: Optional[str] = None,
    pages_base: Optional[str] = None,
) -> Dict[str, Any]:
    """Normalize manifest + GitHub releases into portal data."""
    releases = releases or []
    upstream_repo = upstream_repo or DEFAULT_UPSTREAM_REPO
    sister_site = sister_site or DEFAULT_SISTER_SITE
    pages_base = pages_base or f"https://{owner.lower()}.github.io/{repo}/"
    server = _server_base()

    manifest = manifest or {}
    manifest_targets: Dict[str, dict] = manifest.get("targets", {}) or {}
    uboot_version = manifest.get("uboot_version", "")

    normalized_releases: List[dict] = []
    all_assets: List[dict] = []
    for rel in releases:
        tag = rel.get("tag_name", "")
        parsed = _parse_release_tag(tag)
        if not parsed:
            continue
        rel_assets_raw = rel.get("assets", []) or []
        assets = []
        for a in rel_assets_raw:
            asset = _classify_asset(
                a.get("name", ""),
                a.get("browser_download_url", ""),
                int(a.get("size") or 0),
                tag,
            )
            if asset:
                asset["updated_at"] = a.get("updated_at", "")
                assets.append(asset)

        notes = rel.get("body") or ""
        notes_info = _extract_notes_info(notes)
        published = rel.get("published_at") or rel.get("created_at") or ""
        rel_info = {
            "tag": tag,
            "name": rel.get("name") or tag,
            "url": rel.get("html_url") or f"{server}/{owner}/{repo}/releases/tag/{tag}",
            "published_at": published,
            "published_fmt": _fmt_dt(published),
            "is_prerelease": bool(rel.get("prerelease")) or parsed["custom"],
            "uboot_version": parsed["uboot_version"],
            "sha": parsed["sha"],
            "short_sha": parsed["short_sha"],
            "custom": parsed["custom"],
            "notes": notes,
            "notes_info": notes_info,
            "assets": assets,
        }
        normalized_releases.append(rel_info)
        for a in assets:
            a_copy = dict(a)
            a_copy["release_tag"] = tag
            a_copy["release_url"] = rel_info["url"]
            all_assets.append(a_copy)

    normalized_releases.sort(key=lambda r: _parse_dt(r["published_at"]) or _dt.datetime.min.replace(tzinfo=_dt.timezone.utc), reverse=True)
    latest = normalized_releases[0] if normalized_releases else None

    # Map asset slug -> asset for latest release
    latest_installer: Dict[str, dict] = {}
    latest_uimg: Dict[str, dict] = {}
    latest_probe: Dict[str, dict] = {}
    latest_generic_probe: Dict[str, dict] = {}
    if latest:
        for a in latest["assets"]:
            if a["kind"] == "installer" and not a.get("is_probe"):
                latest_installer[a["slug"]] = a
            elif a["kind"] == "uimg":
                latest_uimg[a["slug"]] = a
            elif a["kind"] == "probe":
                latest_probe[a["slug"]] = a
            elif a["kind"] == "generic_probe":
                latest_generic_probe[a["slug"]] = a

    # Build target list from manifest + assets discovered in releases
    discovered_slugs: List[str] = []
    for slug in manifest.get("target_order", []) or list(manifest_targets.keys()):
        discovered_slugs.append(slug)
    for rel in normalized_releases:
        for a in rel["assets"]:
            slug = a.get("slug")
            if slug and slug not in discovered_slugs:
                discovered_slugs.append(slug)

    targets: List[dict] = []
    for slug in discovered_slugs:
        meta = dict(manifest_targets.get(slug, {}))
        if not meta:
            base_slug = slug[:-6] if slug.endswith("_probe") else slug
            meta = dict(manifest_targets.get(base_slug, {}))
            if meta:
                meta["slug"] = slug
                meta["is_probe"] = slug.endswith("_probe")
                meta["is_generic_probe"] = False
        base_slug = meta.get("base_slug") or (slug[:-6] if slug.endswith("_probe") else slug)
        is_probe = bool(meta.get("is_probe")) or slug.endswith("_probe")
        is_generic_probe = bool(meta.get("is_generic_probe"))
        soc = meta.get("soc") or ("zx279133" if not is_generic_probe else "zx279133")

        asset = latest_installer.get(base_slug) if not is_probe else None
        if is_probe and not is_generic_probe:
            asset = latest_probe.get(slug)
        if is_generic_probe:
            asset = latest_generic_probe.get(slug)
        uimg_asset = latest_uimg.get(base_slug) if not is_probe else None
        if is_probe and not is_generic_probe:
            uimg_asset = latest_probe.get(slug)
        if is_generic_probe:
            uimg_asset = latest_generic_probe.get(slug)

        targets.append(
            {
                "slug": slug,
                "base_slug": base_slug,
                "soc": soc,
                "soc_upper": soc.upper(),
                "model": meta.get("model") or base_slug,
                "compat": meta.get("compat") or "",
                "vendor": meta.get("vendor") or "zte",
                "layout": meta.get("layout") or "",
                "verified_upstream": bool(meta.get("verified_upstream")),
                "is_probe": is_probe,
                "is_generic_probe": is_generic_probe,
                "default_dts": meta.get("default_dts") or "",
                "installer": asset,
                "uimg": uimg_asset,
                "has_latest": bool(asset or uimg_asset),
            }
        )

    # Sort: latest available first, production first (but keep probe/generic in separate tabs)
    targets.sort(
        key=lambda t: (
            0 if t["is_generic_probe"] else (1 if t["is_probe"] else 0),
            0 if t["has_latest"] else 1,
            t["soc"],
            t["slug"],
        )
    )

    verified_slugs: List[str] = []
    for t in targets:
        if t["verified_upstream"] and not t["is_probe"]:
            verified_slugs.append(t["slug"])
    if not verified_slugs:
        verified_slugs = ["g7615av5", "f7005mv3", "sg350h"]

    stats = {
        "total_targets": len([t for t in targets if not t["is_probe"]]),
        "probe_targets": len([t for t in targets if t["is_probe"] and not t["is_generic_probe"]]),
        "generic_probe_targets": len([t for t in targets if t["is_generic_probe"]]),
        "release_count": len(normalized_releases),
        "asset_count": len(all_assets),
    }

    # Kit / helper references
    latest_tag = latest["tag"] if latest else ""
    latest_short = latest["short_sha"] if latest else ""
    latest_ver = latest["uboot_version"] if latest else (uboot_version or "2026.10")
    kit = {
        "tag": latest_tag,
        "short_sha": latest_short,
        "uboot_version": latest_ver,
        "release_url": latest["url"] if latest else f"{server}/{owner}/{repo}/releases",
        "installer_archive": next(
            (a["url"] for a in (latest["assets"] if latest else []) if a["kind"] == "archive" and a.get("archive_group") == "zwrt-uboot-all-installers"),
            "",
        ),
        "tool_archive": next(
            (a["url"] for a in (latest["assets"] if latest else []) if a["kind"] == "archive" and a.get("archive_group") == "zwrt-uboot-tools"),
            "",
        ),
        "bootctl": next(
            (a["url"] for a in (latest["assets"] if latest else []) if a["kind"] == "tool"),
            "",
        ),
        "checksums": next(
            (a["url"] for a in (latest["assets"] if latest else []) if a["kind"] == "checksum"),
            "",
        ),
    }

    return {
        "owner": owner,
        "repo": repo,
        "repo_url": f"{server}/{owner}/{repo}",
        "upstream_repo": upstream_repo,
        "upstream_url": f"{server}/{upstream_repo}",
        "sister_site": sister_site,
        "pages_base": pages_base,
        "generated_at": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "uboot_version": uboot_version or latest_ver,
        "latest": latest,
        "releases": normalized_releases,
        "targets": targets,
        "verified_slugs": verified_slugs,
        "stats": stats,
        "kit": kit,
        "all_assets": all_assets,
    }


def _fmt_dt(ts: str) -> str:
    dt = _parse_dt(ts)
    if not dt:
        return ""
    return dt.strftime("%Y-%m-%d %H:%M UTC")


def fetch_releases(owner: str, repo: str, token: str = "") -> List[dict]:
    url = f"{_api_base()}/repos/{owner}/{repo}/releases?per_page=30"
    try:
        return _http_get_json(url, token=token)
    except urllib.error.HTTPError as exc:
        print(f"[portal] GitHub API returned HTTP {exc.code}; continuing with empty release list", file=sys.stderr)
        return []
    except Exception as exc:  # pragma: no cover - network issues shouldn't fail the deploy
        print(f"[portal] Failed to fetch releases: {exc}; continuing with empty release list", file=sys.stderr)
        return []


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ZWRT U-Boot download portal")
    parser.add_argument("--manifest", required=True, help="Target manifest JSON generated by discover_targets.py")
    parser.add_argument("--out-dir", required=True, help="Output directory for generated index.html")
    parser.add_argument("--owner", default=os.environ.get("GITHUB_REPOSITORY_OWNER") or DEFAULT_OWNER)
    parser.add_argument("--repo", default=(os.environ.get("GITHUB_REPOSITORY") or f"/{DEFAULT_REPO}").split("/")[-1])
    parser.add_argument("--upstream-repo", default=DEFAULT_UPSTREAM_REPO)
    parser.add_argument("--sister-site", default=DEFAULT_SISTER_SITE)
    parser.add_argument("--pages-base", default="")
    parser.add_argument("--releases-json", default="", help="Local releases JSON file (offline/test mode)")
    parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""))
    args = parser.parse_args()

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    if args.releases_json:
        releases = json.loads(Path(args.releases_json).read_text(encoding="utf-8"))
    else:
        releases = fetch_releases(args.owner, args.repo, token=args.token)

    pages_base = args.pages_base or f"https://{args.owner.lower()}.github.io/{args.repo}/"
    data = collect_releases_data(
        owner=args.owner,
        repo=args.repo,
        manifest=manifest,
        releases=releases,
        upstream_repo=args.upstream_repo,
        sister_site=args.sister_site,
        pages_base=pages_base,
    )

    html = render_index_html(data)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_text(html, encoding="utf-8")
    # Helpful for debugging/verification; harmless public metadata
    (out_dir / "portal-data.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[portal] Built index.html: {data['stats']['total_targets']} production targets, "
        f"{data['stats']['probe_targets']} single-board probes, "
        f"{data['stats']['generic_probe_targets']} generic probes, "
        f"{data['stats']['release_count']} releases, {data['stats']['asset_count']} assets."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
