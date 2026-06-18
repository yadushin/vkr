#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS_DIR="${ROOT_DIR}/tools"
mkdir -p "${TOOLS_DIR}"

echo "[1/4] Installing OS dependencies..."
sudo apt update
sudo apt install -y build-essential gcc g++ make cmake git wget curl python3 python3-pip \
  automake libtool m4 unzip

echo "[2/4] Installing NIST STS 2.1.2..."
cd "${TOOLS_DIR}"
if [ ! -d "sts-2.1.2" ]; then
  wget -O sts-2_1_2.zip \
    "https://csrc.nist.gov/CSRC/media/Projects/Random-Bit-Generation/documents/sts-2_1_2.zip"
  unzip -o sts-2_1_2.zip
fi
if [ -d "sts-2.1.2/sts-2.1.2" ]; then
  cd "sts-2.1.2/sts-2.1.2"
  make || true
fi

echo "[3/4] Installing TestU01..."
sudo apt install -y libtestu01-0-dev testu01-bin testu01-data
sudo ldconfig

echo "[4/4] Verifying install..."
ls -l "${TOOLS_DIR}/sts-2.1.2/sts-2.1.2/assess" 2>/dev/null || true
ldconfig -p | grep -E "libtestu01|libprobdist|libmylib" || true
ls -l /usr/include/TestU01.h 2>/dev/null || true

echo "Setup complete."
