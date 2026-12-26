#!/usr/bin/env python3
"""Discover all ZWRT U-Boot targets from configs/zte_*_defconfig and partition into build shards."""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from pathlib import Path


def parse_uboot_version(uboot_root: Path) -> str:
    makefile = uboot_root / "Makefile"
    version = ""
    patchlevel = ""
    if makefile.is_file():
        for line in makefile.read_text(encoding="utf-8", errors="replace").splitlines()[:30]:
            m_ver = re.match(r"^VERSION\s*=\s*(\S+)", line)
            m_pl = re.match(r"^PATCHLEVEL\s*=\s*(\S+)", line)
            if m_ver:
                version = m_ver.group(1)
            elif m_pl:
                patchlevel = m_pl.group(1)
    if version and patchlevel:
        return f"{version}.{patchlevel}"
    return "2026.10"


def parse_defconfig_meta(defconfig_path: Path) -> dict[str, str]:
    text = defconfig_path.read_text(encoding="utf-8", errors="replace")
    dts = ""
    board_sym = ""
    m_dts = re.search(r'^CONFIG_DEFAULT_DEVICE_TREE="([^"]+)"', text, re.MULTILINE)
    if m_dts:
        dts = m_dts.group(1)
    m_sym = re.search(r"^CONFIG_(ZWRT_BOARD_[A-Z0-9_]+)=y", text, re.MULTILINE)
    if m_sym:
        board_sym = m_sym.group(1)
    return {"default_dts": dts, "board_sym": board_sym}


def parse_verified_slugs(uboot_root: Path) -> set[str]:
    """Parse upstream README '已实机完整验证' section for verified board slugs."""
    default_verified = {"g7615av5", "f7005mv3", "sg350h"}
    readme = uboot_root / "README.md"
    if not readme.is_file():
        return default_verified
    txt = readme.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"已实机完整验证.*?(?=\n-\s+\*\*|\n---|\Z)", txt, re.DOTALL)
    if not m:
        return default_verified
    found = set(re.findall(r"`zte_([a-z0-9_]+)`", m.group(0)))
    return found or default_verified


def infer_layout(mtd1_size: int, stock_env_size: int) -> str:
    if mtd1_size >= 0x300000:
        return "3m"
    if mtd1_size >= 0x200000:
        return "2m-512k" if stock_env_size >= 0x80000 else "2m"
    return ""


def extract_standalone_meta(uboot_root: Path, slug: str, base_slug: str, cfg_meta: dict[str, str]) -> dict:
    soc = ""
    compat = ""
    model = base_slug
    vendor = base_slug.split("_")[0] if "_" in base_slug else "zte"
    mtd1_size = 0x200000
    stock_env_size = 0x20000
    nand_page_size = 2048
    has_zx279201 = False
    has_ext_lan1 = False

    # 1. Extract compatible & model from arch/arm/dts/<default_dts>.dts
    dts_name = cfg_meta.get("default_dts", "")
    if dts_name:
        m_soc = re.match(r"(zx27913\d)", dts_name)
        if m_soc:
            soc = m_soc.group(1)
        dts_path = uboot_root / "arch/arm/dts" / f"{dts_name}.dts"
        if dts_path.is_file():
            dts_txt = dts_path.read_text(encoding="utf-8", errors="replace")
            m_model = re.search(r'\bmodel\s*=\s*"([^"]+)"', dts_txt)
            if m_model:
                model = m_model.group(1)
            # Match root compatible string (first entry)
            m_compat = re.search(r'\bcompatible\s*=\s*"([^"]+)"', dts_txt)
            if m_compat:
                compat = m_compat.group(1)

    # 2. Check board/zte/zx27913x/profiles/*.h for hardware macros
    profiles_dir = uboot_root / "board/zte/zx27913x/profiles"
    if profiles_dir.is_dir():
        candidates = [profiles_dir / f"{base_slug}.h"]
        # Also match by trailing token (e.g. ruijie_t60g -> t60g.h)
        if "_" in base_slug:
            candidates.append(profiles_dir / f"{base_slug.split('_')[-1]}.h")
        for prof in candidates:
            if prof.is_file():
                ptxt = prof.read_text(encoding="utf-8", errors="replace")
                m_psoc = re.search(r'#define\s+BOARD_SOC_NAME\s+"([^"]+)"', ptxt)
                if m_psoc:
                    soc = m_psoc.group(1).lower()
                m_pmodel = re.search(r'#define\s+BOARD_MODEL\s+"([^"]+)"', ptxt)
                if m_pmodel:
                    model = m_pmodel.group(1)
                m_mtd1 = re.search(r"#define\s+BOARD_MTD1_SIZE\s+(0x[0-9a-fA-F]+|\d+)", ptxt)
                if m_mtd1:
                    mtd1_size = int(m_mtd1.group(1), 0)
                m_env = re.search(r"#define\s+BOARD_STOCK_ENV_SIZE\s+(0x[0-9a-fA-F]+|\d+)", ptxt)
                if m_env:
                    stock_env_size = int(m_env.group(1), 0)
                m_page = re.search(r"#define\s+BOARD_NAND_PAGE_SIZE\s+(\d+)", ptxt)
                if m_page:
                    nand_page_size = int(m_page.group(1))
                m_201 = re.search(r"#define\s+BOARD_HAS_ZX279201\s+(\d+)", ptxt)
                if m_201:
                    has_zx279201 = bool(int(m_201.group(1)))
                m_lan1 = re.search(r"#define\s+BOARD_HAS_EXT_LAN1\s+(\d+)", ptxt)
                if m_lan1:
                    has_ext_lan1 = bool(int(m_lan1.group(1)))
                break

    if not soc:
        if "132" in slug:
            soc = "zx279132"
        elif "131" in slug:
            soc = "zx279131"
        else:
            soc = "zx279133"

    return {
        "soc": soc,
        "compat": compat,
        "model": model,
        "vendor": vendor,
        "layout": infer_layout(mtd1_size, stock_env_size),
        "nand_page_size": nand_page_size,
        "has_zx279201": has_zx279201,
        "has_ext_lan1": has_ext_lan1,
    }


def discover_targets(uboot_root: Path, boards_filter: str = "") -> list[dict]:
    manifest_path = uboot_root / "tools/zwrt_zte/zwrt_boards_manifest.json"
    manifest_by_slug: dict[str, dict] = {}
    ordered_slugs: list[str] = []

    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for b in manifest.get("boards", []):
            manifest_by_slug[b["slug"]] = b
            ordered_slugs.append(b["slug"])
            ordered_slugs.append(f"{b['slug']}_probe")
        for p in manifest.get("generic_probe_targets", []):
            p_copy = dict(p)
            p_copy["is_generic_probe"] = True
            manifest_by_slug[p["slug"]] = p_copy
            ordered_slugs.append(p["slug"])

    defconfig_files = sorted(glob.glob(str(uboot_root / "configs/zte_*_defconfig")))
    all_cfg_slugs: list[str] = []
    for path_str in defconfig_files:
        name = os.path.basename(path_str)
        slug = name[len("zte_") : -len("_defconfig")]
        all_cfg_slugs.append(slug)

    cfg_set = set(all_cfg_slugs)
    # Preserve manifest order first, then append standalone/extra defconfigs in sorted order
    final_order = [s for s in ordered_slugs if s in cfg_set]
    for s in all_cfg_slugs:
        if s not in final_order:
            final_order.append(s)

    if boards_filter.strip():
        raw_tokens = re.split(r"[\s,]+", boards_filter.strip())
        wanted = []
        for tok in raw_tokens:
            if not tok:
                continue
            tok = tok.removeprefix("zte_").removesuffix("_defconfig")
            if tok in cfg_set:
                wanted.append(tok)
            else:
                raise SystemExit(
                    f"ERROR: Requested target '{tok}' not found in configs/zte_*_defconfig"
                )
        final_order = list(dict.fromkeys(wanted))

    verified_slugs = parse_verified_slugs(uboot_root)
    targets: list[dict] = []
    for slug in final_order:
        is_probe = slug.endswith("_probe")
        base_slug = slug[: -len("_probe")] if is_probe else slug
        entry = manifest_by_slug.get(slug) or manifest_by_slug.get(base_slug)
        cfg_meta = parse_defconfig_meta(uboot_root / "configs" / f"zte_{slug}_defconfig")

        if entry:
            is_generic_probe = bool(entry.get("is_generic_probe"))
            if entry.get("soc_tag"):
                soc = str(entry["soc_tag"]).lower()
            elif entry.get("is_zx279132"):
                soc = "zx279132"
            else:
                soc = "zx279133"
            compatibles = entry.get("compatibles") or []
            compat = compatibles[0] if (compatibles and not is_generic_probe) else ""
            model = entry.get("model") or base_slug
            vendor = str(entry.get("vendor") or "zte")
            mtd1_size = int(entry.get("mtd1_size") or 0)
            stock_env_size = int(entry.get("stock_env_size") or 0)
            layout = "" if is_generic_probe else infer_layout(mtd1_size, stock_env_size)
            nand_page_size = int(entry.get("nand_page_size") or 2048)
            has_zx279201 = bool(entry.get("has_zx279201"))
            has_ext_lan1 = bool(entry.get("has_ext_lan1"))
        else:
            is_generic_probe = is_probe and (base_slug not in cfg_set)
            extra = extract_standalone_meta(uboot_root, slug, base_slug, cfg_meta)
            soc = extra["soc"]
            compat = "" if is_generic_probe else extra["compat"]
            model = extra["model"]
            vendor = extra["vendor"]
            layout = "" if is_generic_probe else extra["layout"]
            nand_page_size = extra["nand_page_size"]
            has_zx279201 = extra["has_zx279201"]
            has_ext_lan1 = extra["has_ext_lan1"]

        targets.append(
            {
                "slug": slug,
                "base_slug": base_slug,
                "defconfig": f"zte_{slug}_defconfig",
                "soc": soc,
                "compat": compat,
                "model": model,
                "vendor": vendor,
                "layout": layout,
                "nand_page_size": nand_page_size,
                "has_zx279201": has_zx279201,
                "has_ext_lan1": has_ext_lan1,
                "verified_upstream": (not is_generic_probe) and (base_slug in verified_slugs),
                "is_probe": is_probe,
                "is_generic_probe": is_generic_probe,
                "default_dts": cfg_meta["default_dts"],
            }
        )

    return targets


def select_seed_targets(targets: list[dict]) -> list[str]:
    """Select minimal representative targets to warm shared ccache (core + host tools + probe + SoC drivers)."""
    if len(targets) <= 4:
        return []

    seeds: list[str] = []
    # 1. Primary production target (warms all shared U-Boot core, host tools, and zx27913x ETH/NAND drivers)
    prod_133 = next((t["slug"] for t in targets if not t["is_probe"] and t["soc"] == "zx279133"), None)
    if prod_133:
        seeds.append(prod_133)
    else:
        seeds.append(targets[0]["slug"])

    # 2. A probe target (warms CONFIG_ZWRT_PROBE_EDITION code paths)
    probe_t = next((t["slug"] for t in targets if t["is_probe"] and t["soc"] == "zx279133"), None)
    if probe_t and probe_t not in seeds:
        seeds.append(probe_t)

    # 3. A ZX279131 target if present (warms CONFIG_ZTE_ZX279131_ETH driver)
    t131 = next((t["slug"] for t in targets if not t["is_probe"] and t["soc"] == "zx279131"), None)
    if t131 and t131 not in seeds:
        seeds.append(t131)

    return seeds


def partition_shards(targets: list[dict], num_shards: int) -> list[dict]:
    """Group by (soc, is_probe) for maximum intra-shard ccache locality, then split into balanced shards."""
    if not targets:
        return []

    actual_shards = max(1, min(num_shards, len(targets)))
    # Sort by (soc, is_probe, slug) so similar configs compile back-to-back on the same runner
    grouped = sorted(targets, key=lambda t: (t["soc"], t["is_probe"], t["slug"]))

    shards: list[dict] = []
    n = len(grouped)
    base, rem = divmod(n, actual_shards)
    idx = 0
    for i in range(actual_shards):
        size = base + (1 if i < rem else 0)
        chunk = grouped[idx : idx + size]
        idx += size
        if not chunk:
            continue
        socs = sorted({t["soc"] for t in chunk})
        shards.append(
            {
                "id": i + 1,
                "name": f"shard-{i + 1} ({len(chunk)} targets: {','.join(socs)})",
                "targets": " ".join(t["slug"] for t in chunk),
                "count": len(chunk),
            }
        )
    return shards


def main() -> int:
    parser = argparse.ArgumentParser(description="Discover ZWRT U-Boot targets and build matrix")
    parser.add_argument("--uboot-root", required=True, help="Path to cloned zwrt-uboot repository")
    parser.add_argument("--shards", type=int, default=4, help="Number of parallel build shards")
    parser.add_argument("--boards-filter", default="", help="Optional space/comma-separated target filter")
    parser.add_argument("--manifest-out", required=True, help="Output JSON path for normalized target metadata")
    parser.add_argument("--matrix-out", required=True, help="Output JSON path for GitHub Actions matrix")
    args = parser.parse_args()

    uboot_root = Path(args.uboot_root).resolve()
    targets = discover_targets(uboot_root, args.boards_filter)
    if not targets:
        raise SystemExit("ERROR: No configs/zte_*_defconfig targets found!")

    uboot_version = parse_uboot_version(uboot_root)
    shards = partition_shards(targets, args.shards)
    seeds = select_seed_targets(targets)

    manifest_data = {
        "uboot_version": uboot_version,
        "total_targets": len(targets),
        "targets": {t["slug"]: t for t in targets},
        "target_order": [t["slug"] for t in targets],
    }
    matrix_data = {
        "uboot_version": uboot_version,
        "total_targets": len(targets),
        "seed_targets": " ".join(seeds),
        "shards": shards,
    }

    Path(args.manifest_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.manifest_out).write_text(json.dumps(manifest_data, indent=2) + "\n", encoding="utf-8")

    Path(args.matrix_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.matrix_out).write_text(json.dumps(matrix_data, indent=2) + "\n", encoding="utf-8")

    prod_cnt = sum(1 for t in targets if not t["is_probe"])
    probe_cnt = sum(1 for t in targets if t["is_probe"])
    print(
        f"Discovered {len(targets)} targets ({prod_cnt} production, {probe_cnt} probe) "
        f"for U-Boot {uboot_version}, split into {len(shards)} shard(s)."
    )
    for s in shards:
        print(f"  - {s['name']}")
    if seeds:
        print(f"Seed warmup targets: {' '.join(seeds)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
