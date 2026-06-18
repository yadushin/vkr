#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS_DIR="${ROOT_DIR}/tools"
mkdir -p "${TOOLS_DIR}"

echo "[1/5] Installing OS dependencies..."
sudo apt update
sudo apt install -y gzip xz-utils zstd curl ca-certificates

echo "[2/5] Verifying gzip installation..."
if command -v gzip >/dev/null; then
  GZIP_BIN="$(command -v gzip)"
  echo "gzip found at: ${GZIP_BIN}"
else
  echo "gzip not found after installation."
  exit 1
fi

echo "[3/5] Verifying lzma2 (xz) installation..."
if command -v xz >/dev/null; then
  XZ_BIN="$(command -v xz)"
  echo "xz (lzma2) found at: ${XZ_BIN}"
else
  echo "xz not found after installation."
  exit 1
fi

echo "[4/5] Verifying zstd installation..."
if command -v zstd >/dev/null; then
  ZSTD_BIN="$(command -v zstd)"
  echo "zstd found at: ${ZSTD_BIN}"
else
  echo "zstd not found after installation."
  exit 1
fi

echo "[5/5] Done."
echo ""
echo "Installation complete!"
echo "gzip:    ${GZIP_BIN}"
echo "xz (lzma2): ${XZ_BIN}"
echo "zstd:    ${ZSTD_BIN}"
echo ""
echo "Usage examples:"
echo "  gzip:"
echo "    compress:   gzip -k input           (keeps original, produces input.gz)"
echo "    decompress: gzip -d input.gz        (or gunzip input.gz)"
echo ""
echo "  xz (lzma2):"
echo "    compress:   xz -k input             (produces input.xz)"
echo "    decompress: xz -d input.xz          (or unxz input.xz)"
echo "    multithr:   xz -T0 input            (use all cores)"
echo ""
echo "  zstd:"
echo "    compress:   zstd input              (produces input.zst)"
echo "    decompress: zstd -d input.zst       (or unzstd input.zst)"
echo "    high level: zstd -19 input          (maximum compression)"


