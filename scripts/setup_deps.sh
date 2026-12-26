#!/usr/bin/env bash
# Install host build dependencies using cached .deb packages to skip apt-get update on cache hits.
set -euo pipefail

CACHE_DIR="${APT_DEB_CACHE_DIR:-$HOME/.cache/apt-debs}"
PKGS=(
  ccache
  device-tree-compiler
  bison
  flex
  libssl-dev
  bc
  cpio
)

mkdir -p "${CACHE_DIR}"

verify_tools() {
  command -v ccache >/dev/null 2>&1 \
    && command -v dtc >/dev/null 2>&1 \
    && command -v bison >/dev/null 2>&1 \
    && command -v flex >/dev/null 2>&1 \
    && command -v bc >/dev/null 2>&1 \
    && command -v cpio >/dev/null 2>&1 \
    && [[ -f /usr/include/openssl/evp.h ]]
}

if verify_tools; then
  echo "[deps] All required host tools already present."
  exit 0
fi

shopt -s nullglob
cached_debs=("${CACHE_DIR}"/*.deb)
shopt -u nullglob

if (( ${#cached_debs[@]} > 0 )); then
  echo "[deps] Restoring ${#cached_debs[@]} cached .deb packages via dpkg (no apt-get update)..."
  if sudo DEBIAN_FRONTEND=noninteractive dpkg -i --skip-same-version "${cached_debs[@]}" >/dev/null 2>&1 && verify_tools; then
    echo "[deps] Installed host dependencies from cache."
    exit 0
  fi
  echo "[deps] Cached .deb set incomplete for current runner image; refreshing via apt-get..."
fi

rm -rf "${CACHE_DIR:?}"/*
mkdir -p "${CACHE_DIR}/partial"

sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
  -o "Dir::Cache::archives=${CACHE_DIR}" \
  -o "APT::Keep-Downloaded-Packages=true" \
  "${PKGS[@]}"

# Keep only pure .deb archives in cache directory for compact, deterministic actions/cache saves
sudo rm -rf "${CACHE_DIR}/partial" "${CACHE_DIR}/lock"
sudo chown -R "$(id -u):$(id -g)" "${CACHE_DIR}"

if ! verify_tools; then
  echo "ERROR: Required host build dependencies are still missing after apt-get install!" >&2
  exit 1
fi

echo "[deps] Installed and cached host dependencies ($(ls -1 "${CACHE_DIR}"/*.deb 2>/dev/null | wc -l) .deb files)."
