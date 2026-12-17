#!/bin/bash
# Starts a separate local-only Ollama service for Nyame. No login or admin required.
set -euo pipefail
[[ $(uname -s) == Darwin ]] || { echo "Run this launcher on macOS."; exit 1; }
export OLLAMA_HOST=127.0.0.1:11435
export OLLAMA_ORIGINS=https://nyame-data.streamlit.app
export OLLAMA_NO_CLOUD=1
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
work=$(mktemp -d)
cleanup() {
  if [[ -n "${server:-}" ]]; then kill "$server" 2>/dev/null || true; fi
  if [[ -d "$work/disk" ]]; then hdiutil detach "$work/disk" >/dev/null 2>&1 || true; fi
  rm -f "$work/Ollama.dmg"
  rmdir "$work" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 0' INT TERM
bin=$(command -v ollama || true)
for app in "/Applications/Ollama.app" "$HOME/Applications/Ollama.app"; do
  if [[ -x "$app/Contents/Resources/ollama" ]]; then bin="$app/Contents/Resources/ollama"; break; fi
done
if [[ -z "$bin" ]]; then
  echo "Downloading Ollama from ollama.com…"
  curl --fail --location --proto '=https' --retry 2 https://ollama.com/download/Ollama.dmg -o "$work/Ollama.dmg"
  hdiutil attach -nobrowse -readonly -mountpoint "$work/disk" "$work/Ollama.dmg"
  app="$work/disk/Ollama.app"
  codesign --verify --deep --strict "$app"
  spctl --assess --type execute "$app"
  mkdir -p "$HOME/Applications"
  dest="$HOME/Applications/Ollama.app"
  [[ ! -e "$dest" ]] || { echo "Existing Ollama app needs attention. No files replaced."; exit 1; }
  ditto "$app" "$dest"
  bin="$dest/Contents/Resources/ollama"
  hdiutil detach "$work/disk"
fi
echo "Starting local Ollama. Leave this window open while using Nyame."
"$bin" serve &
server=$!
for i in {1..45}; do
  sleep 1
  kill -0 "$server" 2>/dev/null || { echo "Server stopped. Check whether Nyame is already running."; exit 1; }
  if curl -fsS "http://$OLLAMA_HOST/api/version" >/dev/null 2>&1; then break; fi
done
"$bin" show llama3.2:3b >/dev/null 2>&1 || "$bin" pull llama3.2:3b
echo "Installing Gemma 3 4B for video analysis…"
"$bin" show gemma3:4b >/dev/null 2>&1 || "$bin" pull gemma3:4b || echo "Video unavailable. Rerun to retry."
echo "Testing a local response…"
"$bin" run llama3.2:3b 'Reply with just the word Ready.'
echo "In Nyame, select Ask Nyame and Check connection. Press Control-C here to stop."
open https://nyame-data.streamlit.app/
wait "$server"
