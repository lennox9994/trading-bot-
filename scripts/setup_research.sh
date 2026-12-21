#!/bin/bash
# Installs the research tools a cloud session needs (not the live bot, which runs on GitHub Actions):
#   TradingAgents CLI  -> ~/.local/bin/tradingagents (checksum checked against the release)
#   NautilusTrader     -> pip, for research/nautilus_check.py (needs Python >= 3.13)
# The Tauric key is not stored here: set TAURIC_API_KEY or run `tradingagents key tauric`.
set -euo pipefail
dir="$HOME/.local/bin"; mkdir -p "$dir"
if ! command -v tradingagents >/dev/null 2>&1 && [ ! -x "$dir/tradingagents" ]; then
  tmp=$(mktemp -d); rel=https://github.com/TauricResearch/TradingAgents/releases/latest/download
  case $(uname -m) in x86_64|amd64) a=x64;; arm64|aarch64) a=arm64;; *) echo "unsupported cpu"; exit 1;; esac
  n="tradingagents-linux-$a"
  curl -fsSL --proto '=https' -o "$tmp/SHA256SUMS" "$rel/SHA256SUMS"
  curl -fsSL --proto '=https' -o "$tmp/$n" "$rel/$n"
  exp=$(grep -E "^[0-9a-f]{64}  $n\$" "$tmp/SHA256SUMS" | cut -d' ' -f1)
  [ "$(sha256sum "$tmp/$n" | cut -d' ' -f1)" = "$exp" ] || { echo "checksum mismatch"; exit 1; }
  install -m 755 "$tmp/$n" "$dir/tradingagents"; rm -rf "$tmp"
fi
"$dir/tradingagents" --version
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 13) else 1)' &&
  pip install -q "nautilus_trader==1.231.0" || echo "NautilusTrader skipped (needs Python >= 3.13)"
