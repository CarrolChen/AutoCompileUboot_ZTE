#!/usr/bin/env bash
# Download, verify, extract, relocate, and prune Bootlin aarch64 musl cross-toolchain.
# Designed to live at a fixed path ($HOME/.zwrt-toolchain) so actions/cache restores it
# pre-relocated with zero re-extraction or relocation overhead.
set -euo pipefail

TOOLCHAIN_DIR="${TOOLCHAIN_DIR:-$HOME/.zwrt-toolchain}"
TOOLCHAIN_NAME="${TOOLCHAIN_NAME:-aarch64--musl--stable-2025.08-1}"
TOOLCHAIN_URL="${TOOLCHAIN_URL:-https://toolchains.bootlin.com/downloads/releases/toolchains/aarch64/tarballs/${TOOLCHAIN_NAME}.tar.xz}"
TOOLCHAIN_SHA256="${TOOLCHAIN_SHA256:-defba831ffa1175236f137069333e21ed46d4d19feb5080a90cf248b6fc2cb08}"
CROSS_PREFIX="aarch64-buildroot-linux-musl-"

GCC_BIN="${TOOLCHAIN_DIR}/bin/${CROSS_PREFIX}gcc"

if [[ -x "${GCC_BIN}" ]]; then
  echo "[toolchain] Cache hit: ${TOOLCHAIN_DIR}"
  "${GCC_BIN}" --version | head -n 1
  exit 0
fi

echo "[toolchain] Cache miss: downloading ${TOOLCHAIN_NAME}..."
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

TARBALL="${TMP_DIR}/${TOOLCHAIN_NAME}.tar.xz"
curl -fsSL --retry 5 --retry-delay 3 --retry-all-errors -o "${TARBALL}" "${TOOLCHAIN_URL}"

echo "${TOOLCHAIN_SHA256}  ${TARBALL}" | sha256sum -c -

rm -rf "${TOOLCHAIN_DIR}"
mkdir -p "${TOOLCHAIN_DIR}"
tar -xJf "${TARBALL}" --strip-components=1 -C "${TOOLCHAIN_DIR}"

if [[ -x "${TOOLCHAIN_DIR}/relocate-sdk.sh" ]]; then
  (cd "${TOOLCHAIN_DIR}" && ./relocate-sdk.sh)
fi

# Prune unneeded debug/doc files before actions/cache saves the toolchain (~35% smaller & faster restores)
rm -rf \
  "${TOOLCHAIN_DIR}/bin/"*gdb* \
  "${TOOLCHAIN_DIR}/share/gdb" \
  "${TOOLCHAIN_DIR}/share/doc" \
  "${TOOLCHAIN_DIR}/share/man" \
  "${TOOLCHAIN_DIR}/share/info" \
  "${TOOLCHAIN_DIR}/share/locale"

if [[ ! -x "${GCC_BIN}" ]]; then
  echo "ERROR: Expected compiler not found at ${GCC_BIN}" >&2
  exit 1
fi

echo "[toolchain] Installed and relocated toolchain at ${TOOLCHAIN_DIR} ($(du -sh "${TOOLCHAIN_DIR}" | awk '{print $1}'))"
"${GCC_BIN}" --version | head -n 1
