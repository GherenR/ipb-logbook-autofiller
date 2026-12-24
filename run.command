#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

echo "=============================================================="
echo "  IPB Logbook Kampus Merdeka - Auto Filler v4.0 (macOS)"
echo "=============================================================="
echo ""

# Cari Python 3.10+
PY_CMD=""
for candidate in python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if command -v "$candidate" >/dev/null 2>&1; then
    if "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
      PY_CMD="$candidate"
      break
    fi
  fi
done

if [ -z "$PY_CMD" ]; then
  echo "[ERROR] Python 3.10+ belum terinstall di Mac ini!"
  echo ""
  echo "Cara install cepat:"
  echo "  - Download dari: https://www.python.org/downloads/macos/"
  echo "  - Atau via Homebrew: brew install python"
  echo ""
  read -r -p "Tekan ENTER untuk menutup jendela ini..."
  exit 1
fi

# Auto-repair jika .venv belum ada atau terputus di tengah jalan
if [ ! -x ".venv/bin/python" ] || ! ".venv/bin/python" -m pip --version >/dev/null 2>&1; then
  if [ -d ".venv" ]; then
    echo "[!] Folder .venv tidak lengkap. Memperbaiki otomatis..."
    rm -rf ".venv"
  fi
  echo "[*] Menyiapkan environment Python pertama kali, mohon tunggu..."
  "$PY_CMD" -m venv .venv
fi

if ! ".venv/bin/python" -c "import selenium, colorama" >/dev/null 2>&1; then
  echo "[*] Menginstall library ringan: selenium dan colorama..."
  ".venv/bin/python" -m pip install -r requirements.txt
fi

echo "[*] Menjalankan IPB Logbook Auto-Filler..."
echo ""
".venv/bin/python" main.py "$@" || true

echo ""
read -r -p "Selesai. Tekan ENTER untuk menutup jendela ini..."
