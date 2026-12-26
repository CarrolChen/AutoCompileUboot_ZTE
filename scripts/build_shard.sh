#!/usr/bin/env bash
# Build a shard (or seed list) of ZWRT U-Boot targets with maximum ccache reuse.
set -euo pipefail
unset BASH_ENV ENV || true

UBOOT_ROOT=""
MANIFEST_JSON=""
TARGETS_STR=""
OUT_DIR=""
SHARD_ID="0"
TOOLCHAIN_DIR="${TOOLCHAIN_DIR:-$HOME/.zwrt-toolchain}"
BUILD_INSTALLERS=1
BUILD_BOOTCTL=0
SEED_ONLY=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --uboot-root)       UBOOT_ROOT="$2"; shift 2 ;;
    --manifest)         MANIFEST_JSON="$2"; shift 2 ;;
    --targets)          TARGETS_STR="$2"; shift 2 ;;
    --out-dir)          OUT_DIR="$2"; shift 2 ;;
    --shard-id)         SHARD_ID="$2"; shift 2 ;;
    --toolchain-dir)    TOOLCHAIN_DIR="$2"; shift 2 ;;
    --no-installers)    BUILD_INSTALLERS=0; shift ;;
    --build-bootctl)    BUILD_BOOTCTL=1; shift ;;
    --seed-only)        SEED_ONLY=1; BUILD_INSTALLERS=0; shift ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "${UBOOT_ROOT}" || -z "${MANIFEST_JSON}" || -z "${OUT_DIR}" ]]; then
  echo "Usage: $0 --uboot-root <dir> --manifest <json> --targets '<slugs>' --out-dir <dir> [options]" >&2
  exit 2
fi

UBOOT_ROOT="$(cd "${UBOOT_ROOT}" && pwd)"
CROSS_COMPILE="aarch64-buildroot-linux-musl-"
TOOLCHAIN_BIN="${TOOLCHAIN_DIR}/bin"
JOBS="${JOBS:-$(nproc 2>/dev/null || echo 4)}"
DTC_BIN="$(command -v dtc)"
CCACHE_BIN_PATH="$(command -v ccache)"

# Configure ccache for maximum cross-board & cross-runner hit rate:
# - compiler_check=content: immune to mtime differences when actions/cache restores toolchain/apt
# - sloppiness: allows caching despite fresh checkout/autoconf.h mtimes & __DATE__/__TIME__
# - nohashdir + basedir: maximizes hits regardless of working dir
# - compress (zstd): keeps GitHub Actions cache compact and fast to save/restore
export CCACHE_DIR="${CCACHE_DIR:-$HOME/.cache/ccache}"
export CCACHE_MAXSIZE="${CCACHE_MAXSIZE:-1G}"
export CCACHE_COMPRESS="1"
export CCACHE_COMPRESSLEVEL="6"
export CCACHE_COMPILERCHECK="content"
export CCACHE_NOHASHDIR="1"
export CCACHE_BASEDIR="${UBOOT_ROOT}"
export CCACHE_SLOPPINESS="file_macro,time_macros,include_file_mtime,include_file_ctime,pch_defines,locale"
mkdir -p "${CCACHE_DIR}"

# Use ccache masquerade symlinks so CROSS_COMPILE stays clean (avoiding breaking gcc-ar/gcc-nm/ld/objdump)
# while BOTH target cross-compiler (CC) and host compiler (HOSTCC) hit ccache transparently.
CCACHE_MASQ="/tmp/zwrt-ccache-bin"
rm -rf "${CCACHE_MASQ}"
mkdir -p "${CCACHE_MASQ}"
for bin in "${CROSS_COMPILE}gcc" "${CROSS_COMPILE}g++" gcc cc g++ c++; do
  ln -sf "${CCACHE_BIN_PATH}" "${CCACHE_MASQ}/${bin}"
done
export PATH="${CCACHE_MASQ}:${TOOLCHAIN_BIN}:${PATH}"

# Deterministic timestamps from upstream commit: improves ccache hit rate & binary reproducibility
if [[ -z "${SOURCE_DATE_EPOCH:-}" ]]; then
  export SOURCE_DATE_EPOCH="$(git -C "${UBOOT_ROOT}" log -1 --format=%ct 2>/dev/null || date +%s)"
fi

if [[ -f "${UBOOT_ROOT}/.scmversion" ]]; then
  GIT_REV="$(tr -d '[:space:]' < "${UBOOT_ROOT}/.scmversion")"
  GIT_REV="${GIT_REV#-g}"
else
  GIT_REV="$(git -C "${UBOOT_ROOT}" rev-parse --short=7 HEAD)"
fi

UBOOT_VER="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["uboot_version"])' "${MANIFEST_JSON}")"

mkdir -p "${OUT_DIR}/uimgs" "${OUT_DIR}/symbols" "${OUT_DIR}/installers" "${OUT_DIR}/tools"
METRICS_FILE="${OUT_DIR}/metrics_shard_${SHARD_ID}.jsonl"
: > "${METRICS_FILE}"

# Fixed out-of-tree build directory path across all targets & shards for consistent compiler paths
BUILD_DIR="/tmp/zwrt-uboot-build"
trap 'rm -rf "${BUILD_DIR}"' EXIT

ccache -z >/dev/null

echo "[build] Shard ${SHARD_ID} | U-Boot ${UBOOT_VER} | rev g${GIT_REV} | jobs=${JOBS} | SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH}"
echo "[build] Cross CC: $(command -v "${CROSS_COMPILE}gcc") -> $("${CROSS_COMPILE}gcc" --version | head -n 1)"

if [[ -n "${TARGETS_STR// /}" ]]; then
  read -r -a TARGETS <<< "${TARGETS_STR}"
else
  TARGETS=()
fi

for slug in ${TARGETS[@]+"${TARGETS[@]}"}; do
  [[ -z "${slug}" ]] && continue
  t_start="$(date +%s)"

  meta_line="$(python3 - "${MANIFEST_JSON}" "${slug}" <<'PYEOF'
import json, sys
m = json.load(open(sys.argv[1], "r", encoding="utf-8"))
t = m["targets"][sys.argv[2]]
print("\t".join([
    t["base_slug"],
    t["soc"],
    t["compat"],
    t["model"],
    "1" if t["is_probe"] else "0",
    "1" if t["is_generic_probe"] else "0",
]))
PYEOF
)"
  IFS=$'\t' read -r base_slug soc compat model is_probe is_generic_probe <<< "${meta_line}"

  wlog="/tmp/zwrt-warn-${slug}.log"
  rm -rf "${BUILD_DIR}" "${wlog}"

  make -C "${UBOOT_ROOT}" O="${BUILD_DIR}" \
    CROSS_COMPILE="${CROSS_COMPILE}" \
    DTC="${DTC_BIN}" \
    "zte_${slug}_defconfig" >/dev/null

  make -C "${UBOOT_ROOT}" O="${BUILD_DIR}" \
    CROSS_COMPILE="${CROSS_COMPILE}" \
    DTC="${DTC_BIN}" \
    -j"${JOBS}" \
    u-boot.bin >/dev/null 2>"${wlog}"

  # Enforce upstream compiler warning gate
  if grep -i "warning:" "${wlog}" | grep -qvE "tools/(relocate-rela|proftool|imagetool)\.c|ignoring duplicate libraries|-Wmacro-redefined|/Library/Developer/CommandLineTools/SDKs/"; then
    echo "ERROR: Compiler warning(s) detected on zte_${slug}_defconfig:" >&2
    cat "${wlog}" >&2
    exit 1
  fi
  rm -f "${wlog}"

  if [[ "${SEED_ONLY}" -eq 1 ]]; then
    t_end="$(date +%s)"
    echo "  [SEED] ${slug} (${soc}) warmed in $((t_end - t_start))s"
    continue
  fi

  if [[ "${is_generic_probe}" == "1" ]]; then
    uimg_name="${soc}-probe-uboot${UBOOT_VER}-g${GIT_REV}.uimg"
    label="${soc} PROBE-RO g${GIT_REV}"
  elif [[ "${is_probe}" == "1" ]]; then
    uimg_name="${base_slug}-${soc}-probe-ro-uboot${UBOOT_VER}-g${GIT_REV}.uimg"
    label="${base_slug} PROBE-RO g${GIT_REV}"
  else
    soc_upper="$(printf '%s' "${soc}" | tr '[:lower:]' '[:upper:]')"
    uimg_name="${slug}-${soc}-uboot${UBOOT_VER}-g${GIT_REV}.uimg"
    label="${slug} ${soc_upper} g${GIT_REV}"
  fi

  uimg_path="${OUT_DIR}/uimgs/${uimg_name}"
  sym_path="${OUT_DIR}/symbols/${uimg_name%.uimg}.sym"

  "${BUILD_DIR}/tools/mkimage" -A arm64 -O u-boot -T standalone -C none \
    -a 0x81000000 -e 0x81000000 \
    -n "${label:0:31}" \
    -d "${BUILD_DIR}/u-boot.bin" "${uimg_path}" >/dev/null

  uimg_size="$(stat -c%s "${uimg_path}")"
  if (( uimg_size > 262144 )); then
    echo "ERROR: ${uimg_name} (${uimg_size} B) exceeds 256 KiB (262144 B) slot limit!" >&2
    exit 1
  fi

  "${CROSS_COMPILE}objdump" -t "${BUILD_DIR}/u-boot" > "${sym_path}"

  inst_name=""
  inst_size=0
  if [[ "${BUILD_INSTALLERS}" -eq 1 && "${is_probe}" == "0" ]]; then
    inst_name="zwrt-uboot-install-${slug}"
    inst_path="${OUT_DIR}/installers/${inst_name}"
    inst_args=(--board "${slug}" --soc "${soc}" --cc "${CROSS_COMPILE}gcc")
    if [[ -n "${compat}" ]]; then
      inst_args+=(--compat "${compat}")
    fi
    STRIP="${CROSS_COMPILE}strip" \
      "${UBOOT_ROOT}/tools/zwrt_zte/build_installer.sh" \
      "${inst_args[@]}" \
      "${uimg_path}" \
      "${inst_path}" >/dev/null
    inst_size="$(stat -c%s "${inst_path}")"
  fi

  t_end="$(date +%s)"
  elapsed=$((t_end - t_start))
  headroom=$((262144 - uimg_size))

  if [[ -n "${inst_name}" ]]; then
    printf "  [OK] %-54s %6d B (headroom %5d B) | installer %6d B | %2ds\n" \
      "${uimg_name}" "${uimg_size}" "${headroom}" "${inst_size}" "${elapsed}"
  else
    printf "  [OK] %-54s %6d B (headroom %5d B) | %2ds\n" \
      "${uimg_name}" "${uimg_size}" "${headroom}" "${elapsed}"
  fi

  python3 - "${slug}" "${soc}" "${model}" "${is_probe}" "${is_generic_probe}" \
    "${uimg_name}" "${uimg_size}" "${headroom}" "${inst_name}" "${inst_size}" "${elapsed}" >> "${METRICS_FILE}" <<'PYEOF'
import json, sys
print(json.dumps({
    "slug": sys.argv[1],
    "soc": sys.argv[2],
    "model": sys.argv[3],
    "is_probe": sys.argv[4] == "1",
    "is_generic_probe": sys.argv[5] == "1",
    "uimg_name": sys.argv[6],
    "uimg_size": int(sys.argv[7]),
    "headroom": int(sys.argv[8]),
    "installer_name": sys.argv[9],
    "installer_size": int(sys.argv[10]),
    "elapsed_s": int(sys.argv[11]),
}, ensure_ascii=False))
PYEOF
done

if [[ "${BUILD_BOOTCTL}" -eq 1 ]]; then
  bootctl_out="${OUT_DIR}/tools/zwrt-bootctl-linux-arm64"
  "${CROSS_COMPILE}gcc" -static -Os -s -Wall -Wextra -Werror \
    "${UBOOT_ROOT}/tools/zwrt_zte/zwrt_bootctl.c" \
    -o "${bootctl_out}"
  chmod 0755 "${bootctl_out}"
  printf "  [OK] %-54s %6d B (static musl ARM64 ELF)\n" \
    "zwrt-bootctl-linux-arm64" "$(stat -c%s "${bootctl_out}")"
fi

echo "=== ccache statistics (Shard ${SHARD_ID}) ==="
ccache -s

if [[ -n "${GITHUB_STEP_SUMMARY:-}" && "${SEED_ONLY}" -eq 0 ]]; then
  {
    echo "### Shard ${SHARD_ID} Build Summary"
    echo '```text'
    ccache -s
    echo '```'
  } >> "${GITHUB_STEP_SUMMARY}"
fi
