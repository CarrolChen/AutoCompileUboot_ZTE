#!/usr/bin/env bash
# Run upstream host regression tests (including C installer E2E simulation),
# verify artifact integrity, create release bundles, SHA256SUMS.txt, and release notes.
set -euo pipefail

UBOOT_ROOT=""
ARTIFACTS_DIR=""
RELEASE_DIR=""
UPSTREAM_SHA=""
UPSTREAM_SHORT=""
RELEASE_TAG=""
MANIFEST_JSON=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --uboot-root)      UBOOT_ROOT="$2"; shift 2 ;;
    --artifacts-dir)   ARTIFACTS_DIR="$2"; shift 2 ;;
    --release-dir)     RELEASE_DIR="$2"; shift 2 ;;
    --upstream-sha)    UPSTREAM_SHA="$2"; shift 2 ;;
    --upstream-short)  UPSTREAM_SHORT="$2"; shift 2 ;;
    --release-tag)     RELEASE_TAG="$2"; shift 2 ;;
    --manifest)        MANIFEST_JSON="$2"; shift 2 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "${UBOOT_ROOT}" || -z "${ARTIFACTS_DIR}" || -z "${RELEASE_DIR}" || -z "${MANIFEST_JSON}" ]]; then
  echo "Missing required arguments" >&2
  exit 2
fi

UBOOT_ROOT="$(cd "${UBOOT_ROOT}" && pwd)"
ARTIFACTS_DIR="$(cd "${ARTIFACTS_DIR}" && pwd)"
mkdir -p "${RELEASE_DIR}"
RELEASE_DIR="$(cd "${RELEASE_DIR}" && pwd)"

STAGE_DIR="$(mktemp -d)"
trap 'rm -rf "${STAGE_DIR}"' EXIT

mkdir -p "${STAGE_DIR}/uimgs" "${STAGE_DIR}/installers" "${STAGE_DIR}/symbols" "${STAGE_DIR}/tools" "${STAGE_DIR}/test_uimgs"

# 1. Collect all shard outputs cleanly
find "${ARTIFACTS_DIR}" -type f -name '*.uimg' -exec cp -a {} "${STAGE_DIR}/uimgs/" \;
find "${ARTIFACTS_DIR}" -type f -name '*.sym' -exec cp -a {} "${STAGE_DIR}/symbols/" \;
find "${ARTIFACTS_DIR}" -type f -name 'zwrt-uboot-install-*' -exec cp -a {} "${STAGE_DIR}/installers/" \;
find "${ARTIFACTS_DIR}" -type f -name 'zwrt-bootctl-linux-arm64' -exec cp -a {} "${STAGE_DIR}/tools/" \;

# Copy upstream helper scripts into tools bundle
for helper in zwrt-boot stitch_zte_mtd1.py parse_zwrtprobe_log.py install_via_telnet.py; do
  if [[ -f "${UBOOT_ROOT}/tools/zwrt_zte/${helper}" ]]; then
    cp -a "${UBOOT_ROOT}/tools/zwrt_zte/${helper}" "${STAGE_DIR}/tools/"
  fi
done

shopt -s nullglob
uimgs=("${STAGE_DIR}/uimgs/"*.uimg)
installers=("${STAGE_DIR}/installers/"zwrt-uboot-install-*)
syms=("${STAGE_DIR}/symbols/"*.sym)
shopt -u nullglob

echo "[verify] Collected ${#uimgs[@]} .uimg files, ${#installers[@]} installers, ${#syms[@]} symbol maps."

# Verify expected count matches manifest
expected_total="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["total_targets"])' "${MANIFEST_JSON}")"
if (( ${#uimgs[@]} != expected_total )); then
  echo "ERROR: Expected ${expected_total} .uimg files, found ${#uimgs[@]}!" >&2
  exit 1
fi

# Verify all installers and zwrt-bootctl are valid static ARM64 ELF binaries (also restore +x after artifact download)
for bin in ${installers[@]+"${installers[@]}"} "${STAGE_DIR}/tools/zwrt-bootctl-linux-arm64"; do
  [[ -f "${bin}" ]] || continue
  chmod 0755 "${bin}"
  info="$(file -b "${bin}")"
  if [[ "${info}" != *"ELF 64-bit LSB executable, ARM aarch64"* || "${info}" != *"statically linked"* ]]; then
    echo "ERROR: Unexpected binary type for $(basename "${bin}"): ${info}" >&2
    exit 1
  fi
done

# 2. Run upstream host regression tests against all real .uimg artifacts + C installer E2E aliases
for u in "${uimgs[@]}"; do
  ln -sf "${u}" "${STAGE_DIR}/test_uimgs/$(basename "${u}")"
done

# Create canonical alias symlinks expected by test_zwrt_uboot_host.py Section 5 (C installer E2E simulation)
for board in sg350h g7615v2 g7615; do
  match="$(find "${STAGE_DIR}/uimgs" -maxdepth 1 -type f -name "${board}-zx27913*-uboot*.uimg" ! -name '*probe*' | head -n 1 || true)"
  if [[ -n "${match}" ]]; then
    ln -sf "${match}" "${STAGE_DIR}/test_uimgs/u-boot-zwrt-${board}.uimg"
  fi
done

# Upstream host regression test compatibility hotfix:
# test_zwrt_uboot_host.py section 5d builds a PROBE-RO fixture with
# `open(f_probe_uimg, "wb").write(dummy)` while the generated image variable is
# named `uimg`; patch the pinned checkout in place so the full suite can run.
HOST_TEST_PY="${UBOOT_ROOT}/tools/zwrt_zte/test_zwrt_uboot_host.py"
if [[ -f "${HOST_TEST_PY}" ]] && grep -Fq 'open(f_probe_uimg, "wb").write(dummy)' "${HOST_TEST_PY}"; then
  python3 - "${HOST_TEST_PY}" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
text = path.read_text(encoding="utf-8")
old = 'open(f_probe_uimg, "wb").write(dummy)'
new = 'open(f_probe_uimg, "wb").write(uimg)'
if text.count(old) != 1:
    raise SystemExit(f"unexpected occurrence count for upstream test hotfix: {text.count(old)}")
path.write_text(text.replace(old, new), encoding="utf-8")
PY
  echo "[verify] Applied upstream host-test hotfix: PROBE-RO fixture now uses generated uimg."
fi

echo "[verify] Running upstream host regression test suite (test_zwrt_uboot_host.py)..."
python3 "${HOST_TEST_PY}" "${STAGE_DIR}/test_uimgs/"*.uimg

# 3. Populate release directory with direct-download assets + convenient archives
cp -a "${STAGE_DIR}/uimgs/"*.uimg "${RELEASE_DIR}/"
if (( ${#installers[@]} > 0 )); then
  cp -a "${STAGE_DIR}/installers/"zwrt-uboot-install-* "${RELEASE_DIR}/"
fi
if [[ -f "${STAGE_DIR}/tools/zwrt-bootctl-linux-arm64" ]]; then
  cp -a "${STAGE_DIR}/tools/zwrt-bootctl-linux-arm64" "${RELEASE_DIR}/"
fi

# Generate per-folder checksums before creating archives
(cd "${STAGE_DIR}/uimgs" && sha256sum *.uimg | sort -k2 > SHA256SUMS.txt)
if (( ${#installers[@]} > 0 )); then
  (cd "${STAGE_DIR}/installers" && sha256sum zwrt-uboot-install-* | sort -k2 > SHA256SUMS.txt)
  tar -czf "${RELEASE_DIR}/zwrt-uboot-all-installers-g${UPSTREAM_SHORT}.tar.gz" -C "${STAGE_DIR}/installers" .
fi
tar -czf "${RELEASE_DIR}/zwrt-uboot-all-uimgs-g${UPSTREAM_SHORT}.tar.gz" -C "${STAGE_DIR}/uimgs" .
tar -czf "${RELEASE_DIR}/zwrt-uboot-tools-g${UPSTREAM_SHORT}.tar.gz" -C "${STAGE_DIR}/tools" .
if (( ${#syms[@]} > 0 )); then
  tar -cJf "${RELEASE_DIR}/zwrt-uboot-symbols-g${UPSTREAM_SHORT}.tar.xz" -C "${STAGE_DIR}/symbols" .
fi

# Master SHA256SUMS.txt covering every single release asset
(
  cd "${RELEASE_DIR}"
  find . -maxdepth 1 -type f ! -name 'SHA256SUMS.txt' ! -name 'RELEASE_NOTES.md' -printf '%f\n' \
    | sort \
    | xargs -r sha256sum > SHA256SUMS.txt
)

# 4. Generate rich Markdown release notes with board table and upstream commit info
COMMIT_SUBJECT="$(git -C "${UBOOT_ROOT}" log -1 --format='%s')"
COMMIT_DATE="$(git -C "${UBOOT_ROOT}" log -1 --format='%ci')"
COMMIT_AUTHOR="$(git -C "${UBOOT_ROOT}" log -1 --format='%an')"

python3 - "${ARTIFACTS_DIR}" "${RELEASE_DIR}/RELEASE_NOTES.md" \
  "${RELEASE_TAG}" "${UPSTREAM_SHA}" "${UPSTREAM_SHORT}" \
  "${COMMIT_SUBJECT}" "${COMMIT_DATE}" "${COMMIT_AUTHOR}" <<'PYEOF'
import glob, json, os, sys

artifacts_dir, out_md, tag, sha, short_sha, subject, cdate, author = sys.argv[1:9]

rows = []
for p in sorted(glob.glob(os.path.join(artifacts_dir, "**", "metrics_shard_*.jsonl"), recursive=True)):
    with open(p, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))

rows.sort(key=lambda r: (r["is_generic_probe"], r["is_probe"], r["soc"], r["slug"]))
prod_rows = [r for r in rows if not r["is_probe"]]
probe_rows = [r for r in rows if r["is_probe"] and not r["is_generic_probe"]]
generic_rows = [r for r in rows if r["is_generic_probe"]]

lines = [
    f"## ZWRT U-Boot 自动构建发布 (`{tag}`)",
    "",
    f"- **上游源码**: [fxfall/zwrt-uboot@{short_sha}](https://github.com/fxfall/zwrt-uboot/commit/{sha})",
    f"- **上游提交**: `{subject}` ({author}, {cdate})",
    f"- **构建目标**: 共 **{len(rows)}** 个镜像（**{len(prod_rows)}** 款正式版 + 单文件安装器、**{len(probe_rows)}** 款单板只读探针、**{len(generic_rows)}** 款通用只读探针）",
    f"- **验证状态**: 全部镜像通过 0 警告门禁、256 KiB 体积门禁及 `test_zwrt_uboot_host.py` 宿主回归测试（含 C 安装器 E2E 仿真）",
    "",
    "### 打包归档说明",
    "",
    f"- `zwrt-uboot-all-installers-g{short_sha}.tar.gz`: 全部静态 ARM64 musl 单文件安装器 (`zwrt-uboot-install-*`)",
    f"- `zwrt-uboot-all-uimgs-g{short_sha}.tar.gz`: 全部独立 `.uimg` 镜像（含正式版与 `PROBE-RO` 只读探针）",
    f"- `zwrt-uboot-tools-g{short_sha}.tar.gz`: `zwrt-bootctl-linux-arm64` 及上游 Python/Shell 辅助工具",
    f"- `zwrt-uboot-symbols-g{short_sha}.tar.xz`: 全部 U-Boot 符号表 (`.sym`)",
    "- `SHA256SUMS.txt`: 所有发布文件的 SHA-256 校验值",
    "",
    "> **⚠️ 刷机安全提示**：请务必参考 [fxfall/zwrt-uboot README](https://github.com/fxfall/zwrt-uboot#readme) 中的设备验证状态说明；未经实机验证的机型请优先使用 TTL 串口纯内存 `tftpboot` 试跑后再执行 `--flash`。",
    "",
    "### 正式版镜像与单文件安装器列表",
    "",
    "| 机型 (`slug`) | SoC | 设备型号 | `.uimg` 体积 (余量) | 单文件安装器 | 安装器体积 |",
    "| --- | --- | --- | ---: | --- | ---: |",
]

for r in prod_rows:
    inst_col = f"`{r['installer_name']}`" if r["installer_name"] else "-"
    inst_sz = f"{r['installer_size']:,} B" if r["installer_size"] else "-"
    lines.append(
        f"| `{r['slug']}` | `{r['soc'].upper()}` | {r['model']} "
        f"| {r['uimg_size']:,} B (+{r['headroom']:,} B) | {inst_col} | {inst_sz} |"
    )

if generic_rows:
    lines += [
        "",
        "### 通用只读探针 (`PROBE-RO`)",
        "",
        "| 目标 | SoC | 文件名 | `.uimg` 体积 (余量) |",
        "| --- | --- | --- | ---: |",
    ]
    for r in generic_rows:
        lines.append(
            f"| `{r['slug']}` | `{r['soc'].upper()}` | `{r['uimg_name']}` "
            f"| {r['uimg_size']:,} B (+{r['headroom']:,} B) |"
        )

if probe_rows:
    lines += [
        "",
        "<details>",
        f"<summary>展开查看全部 {len(probe_rows)} 款单板只读探针 (PROBE-RO) 体积详情</summary>",
        "",
        "| 机型 (`slug`) | SoC | 文件名 | `.uimg` 体积 (余量) |",
        "| --- | --- | --- | ---: |",
    ]
    for r in probe_rows:
        lines.append(
            f"| `{r['slug']}` | `{r['soc'].upper()}` | `{r['uimg_name']}` "
            f"| {r['uimg_size']:,} B (+{r['headroom']:,} B) |"
        )
    lines += ["", "</details>"]

with open(out_md, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print(f"[verify] Wrote release notes to {out_md} ({len(rows)} targets summarized).")
PYEOF

if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
  cat "${RELEASE_DIR}/RELEASE_NOTES.md" >> "${GITHUB_STEP_SUMMARY}"
fi

echo "[verify] Packaging complete: $(find "${RELEASE_DIR}" -maxdepth 1 -type f ! -name 'RELEASE_NOTES.md' | wc -l) release assets ready."
