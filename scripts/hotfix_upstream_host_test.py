#!/usr/bin/env python3
"""Idempotent compatibility hotfixes and static preflight for upstream host tests.

The pinned upstream checkout (fxfall/zwrt-uboot) may contain typos in
tools/zwrt_zte/test_zwrt_uboot_host.py that only surface after a multi-hour
build, when the verify-and-release job finally runs the host regression suite.
This helper applies narrowly-scoped, idempotent fixes for known upstream
regressions and performs a stdlib-only undefined-global-name check so broken
upstream test scripts are caught early (prepare job) or before packaging.
"""

from __future__ import annotations

import argparse
import builtins
import symtable
import sys
from pathlib import Path

TEST_REL_PATH = Path("tools/zwrt_zte/test_zwrt_uboot_host.py")

# Each replacement targets a specific upstream typo pattern; all are no-ops
# when upstream has already fixed the script.
HOTFIXES: list[tuple[str, str, str]] = [
    (
        'open(f_probe_uimg, "wb").write(dummy)',
        'open(f_probe_uimg, "wb").write(uimg)',
        "PROBE-RO fixture writes generated uimg instead of undefined dummy",
    ),
    (
        "len(dummy)] == dummy",
        "len(uimg)] == uimg",
        "SR1010 assertion compares against generated uimg instead of undefined dummy",
    ),
    (
        '"--compat", "zte,sr1010", f_uimg, inst_sr]',
        '"--compat", "zte,sr1010", uimg, inst_sr]',
        "SR1010 installer build passes generated uimg instead of undefined f_uimg",
    ),
    (
        '    assert denali_off == ["zte_sr1010_defconfig"], (\n'
        '        f"Unexpected DENALI_NAND=n defconfigs: {denali_off}"\n'
        '    )',
        '    probes_denali_off = [f for f in denali_off if f.endswith("_probe_defconfig")]\n'
        '    prod_denali_off = [f for f in denali_off if not f.endswith("_probe_defconfig")]\n'
        '    assert not probes_denali_off, (\n'
        '        f"PROBE-RO defconfigs must keep DENALI_NAND enabled: {probes_denali_off}"\n'
        '    )\n'
        '    assert "zte_sr1010_defconfig" in prod_denali_off, (\n'
        '        "zte_sr1010_defconfig must keep DENALI_NAND disabled"\n'
        '    )\n'
        '    denali_required_prod = {\n'
        '        "zte_dcmg150_defconfig",\n'
        '        "zte_fxm6000_defconfig",\n'
        '        "zte_hx5_9salite_defconfig",\n'
        '        "zte_ruijie_t60g_defconfig",\n'
        '        "zte_sg350h_defconfig",\n'
        '    }\n'
        '    missing_denali = sorted(denali_required_prod & set(prod_denali_off))\n'
        '    assert not missing_denali, (\n'
        '        f"Denali/dual-NAND production defconfigs must keep DENALI_NAND enabled: {missing_denali}"\n'
        '    )',
        "DENALI_NAND gating assertion follows upstream pure-SPI-NAND production gating and keeps Denali/dual-NAND/PROBE builds enabled",
    ),
    (
        'print(f"  [PASS] NAND Kconfig gating matrix ({len(defconfigs)} defconfigs: SPIFC=n only fxm6000/dcmg150 prod, DENALI=n only sr1010)")',
        'print(f"  [PASS] NAND Kconfig gating matrix ({len(defconfigs)} defconfigs: SPIFC=n only fxm6000/dcmg150 prod, DENALI=n {len(denali_off)} pure-SPI-NAND prod, all PROBE-RO keep Denali)")',
        "NAND gating matrix log reflects upstream DENALI_NAND gating scope",
    ),
]


def undefined_global_names(source: str, filename: str) -> list[str]:
    """Return global names referenced by the module but never defined/imported."""
    table = symtable.symtable(source, filename, "exec")
    defined = set(dir(builtins)) | {"__file__", "__name__", "__package__", "__doc__"}
    for sym in table.get_symbols():
        if (
            sym.is_assigned()
            or sym.is_imported()
            or sym.is_namespace()
            or sym.is_parameter()
        ):
            defined.add(sym.get_name())

    referenced_globals: set[str] = set()

    def walk(tbl: symtable.SymbolTable) -> None:
        for sym in tbl.get_symbols():
            if (
                sym.is_referenced()
                and sym.is_global()
                and not (sym.is_assigned() or sym.is_imported() or sym.is_namespace())
            ):
                referenced_globals.add(sym.get_name())
        for child in tbl.get_children():
            walk(child)

    walk(table)
    return sorted(name for name in referenced_globals if name not in defined)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--uboot-root",
        required=True,
        help="Path to the pinned upstream zwrt-uboot checkout",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Apply fixes in memory and run static checks without modifying files",
    )
    args = parser.parse_args()

    test_path = Path(args.uboot_root) / TEST_REL_PATH
    if not test_path.is_file():
        print(f"[preflight] ERROR: upstream host test script not found: {test_path}", file=sys.stderr)
        return 2

    original = test_path.read_text(encoding="utf-8")
    patched = original
    applied: list[str] = []
    for old, new, desc in HOTFIXES:
        if old in patched:
            count = patched.count(old)
            patched = patched.replace(old, new)
            applied.append(f"{desc} (x{count})")

    try:
        compile(patched, str(test_path), "exec")
    except SyntaxError as exc:
        print(f"[preflight] ERROR: upstream host test script has syntax error: {exc}", file=sys.stderr)
        return 3

    undefined = undefined_global_names(patched, str(test_path))
    if undefined:
        print(
            "[preflight] ERROR: upstream host test script still references undefined names: "
            + ", ".join(undefined),
            file=sys.stderr,
        )
        print(
            "[preflight] Add a narrowly-scoped hotfix in scripts/hotfix_upstream_host_test.py "
            "or report the upstream regression before rebuilding.",
            file=sys.stderr,
        )
        return 3

    if applied:
        for item in applied:
            print(f"[preflight] Applied upstream host-test hotfix: {item}")
    else:
        print("[preflight] No known upstream host-test hotfix needed.")

    if not args.check_only and patched != original:
        test_path.write_text(patched, encoding="utf-8")
        print(f"[preflight] Patched {test_path}")
    elif args.check_only:
        print("[preflight] Check-only mode: upstream checkout left unmodified.")

    print("[preflight] Upstream host-test static undefined-name check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
