#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"

echo "========================================"
echo "  BT 全速下載器 (aria2 + Web UI)"
echo "========================================"

if ! command -v python3 >/dev/null 2>&1; then
  echo "❌ 找不到 python3，請先安裝 Python 3。"
  exit 1
fi

if ! command -v aria2c >/dev/null 2>&1 && [ ! -x "./bin/aria2c" ]; then
  echo "⚙️  找不到 aria2c，正在嘗試自動安裝 aria2..."
  if [[ "$OSTYPE" == "darwin"* ]]; then
    if command -v brew >/dev/null 2>&1; then
      brew install aria2
    else
      echo "❌ 找不到 Homebrew，請先安裝 Homebrew (https://brew.sh) 後再執行，或手動安裝 aria2。"
      exit 1
    fi
  elif command -v apt-get >/dev/null 2>&1; then
    sudo apt-get update && sudo apt-get install -y aria2
  elif command -v dnf >/dev/null 2>&1; then
    sudo dnf install -y aria2
  elif command -v pacman >/dev/null 2>&1; then
    sudo pacman -S --noconfirm aria2
  else
    echo "❌ 無法自動識別套件管理器，請手動安裝 aria2 後再執行。"
    exit 1
  fi
fi

python3 server.py --open "$@"
