#!/usr/bin/env bash
# Replace the runner's ephemeral WARP registration once and reconnect.
#
# Used only after the keyless law API route probe failed through an already
# verified WARP proxy (SOCKS "host unreachable" on every try). A fresh
# anonymous consumer registration can come up on a different egress. No
# credential is read or written; the existing cleanup step still deletes the
# registration after crawling.
set -Eeuo pipefail

readonly WARP_TRACE_URL="https://www.cloudflare.com/cdn-cgi/trace"

if ! command -v warp-cli >/dev/null 2>&1; then
  echo "warp-cli is not installed; nothing to rotate" >&2
  exit 1
fi

warp() {
  timeout --kill-after=5s "$1" warp-cli --accept-tos --no-ansi "${@:2}"
}

warp 15s disconnect >/dev/null 2>&1 || true
warp 15s registration delete >/dev/null 2>&1 || true

registered=false
for _ in {1..3}; do
  if warp 45s registration new >/dev/null 2>&1; then
    registered=true
    break
  fi
  sleep 2
done
if [[ "${registered}" != "true" ]]; then
  echo "WARP consumer re-registration failed" >&2
  exit 1
fi

warp 15s tunnel protocol set MASQUE >/dev/null
warp 15s proxy port 40000 >/dev/null
warp 15s mode proxy >/dev/null
warp 30s connect >/dev/null

for _ in {1..30}; do
  trace="$(
    curl --fail --silent --show-error --proto '=https' --tlsv1.2 \
      --connect-timeout 5 --max-time 10 \
      --noproxy '' --proxy socks5h://127.0.0.1:40000 \
      "${WARP_TRACE_URL}" 2>/dev/null || true
  )"
  warp_status="$(awk -F= '$1 == "warp" { print $2; exit }' <<<"${trace}")"
  warp_colo="$(awk -F= '$1 == "colo" && $2 ~ /^[A-Z]{3}$/ { print $2; exit }' <<<"${trace}")"
  if [[ "${warp_status}" == "on" || "${warp_status}" == "plus" ]]; then
    echo "WARP re-registered and proxy route verified colo=${warp_colo:-unknown}"
    exit 0
  fi
  sleep 2
done
echo "WARP route verification failed after re-registration" >&2
exit 1
