#!/usr/bin/env bash
# Install Ubuntu packages on a GitHub runner without letting a TEMPORARY network failure stop a whole production,
# while still failing loudly on a GENUINE dependency error.
#
# Why (2026-12-21): the 08:00 And Then What short died because packages.microsoft.com (a third-party list GitHub's
# runner image ships with; we never install from it) answered 403 during `apt-get update`; render (0) failed and
# fail-fast cancelled the other 19 render jobs.
#
#   1. `apt-get update`, up to 3 tries with a growing wait (transient mirror / network errors).
#   2. Still failing: update again from Ubuntu's own sources only (the third-party lists are skipped, with a
#      warning). If Ubuntu's own index can't be fetched either, that is a real outage: the job fails.
#   3. `apt-get install`, up to 3 tries (a .deb download that drops). A missing or broken package fails every
#      try the same way, so it still fails the job, with the apt error in the log.
#   4. Every requested package must really be installed afterwards (dpkg), or the job fails.
#
# Usage: apt.sh PACKAGE [PACKAGE ...]      Test hooks: APT_SH_SLEEP (seconds per wait step, default 15).
set -uo pipefail
[ $# -gt 0 ] || { echo "usage: apt.sh PACKAGE..."; exit 2; }
SLEEP=${APT_SH_SLEEP:-15}
SUDO=""; [ "$(id -u)" = 0 ] || SUDO="sudo"
APT=($SUDO apt-get -o Acquire::Retries=3 -o Acquire::http::Timeout=20 -o DPkg::Lock::Timeout=120)
EXTRA=()

try_update() {
  local i
  for i in 1 2 3; do
    "${APT[@]}" "${EXTRA[@]}" update -q && return 0
    [ "$i" -lt 3 ] && { echo "::warning::apt-get update failed (try $i of 3), retrying in $((i * SLEEP)) s"; sleep $((i * SLEEP)); }
  done
  return 1
}

if ! try_update; then
  ONLY=$(mktemp -d)
  for f in /etc/apt/sources.list.d/ubuntu.sources /etc/apt/sources.list; do
    [ -s "$f" ] && grep -qE '^[^#]*(ubuntu\.com|azure\.archive|ports\.ubuntu)' "$f" && cp "$f" "$ONLY/"
  done
  if ! ls "$ONLY"/* >/dev/null 2>&1; then
    echo "::error::apt-get update failed 3 times and no Ubuntu source list was found to fall back to"; exit 1
  fi
  echo "::warning::apt-get update kept failing (see the 'E:' lines above); retrying with Ubuntu's own sources only: $(ls "$ONLY" | tr '\n' ' ')"
  EXTRA=(-o Dir::Etc::sourcelist=/dev/null -o "Dir::Etc::sourceparts=$ONLY")
  try_update || { echo "::error::Ubuntu's own package index can't be fetched (real outage, not a third-party list)"; exit 1; }
fi

ok=""
for i in 1 2 3; do
  if "${APT[@]}" "${EXTRA[@]}" install -y -q --no-install-recommends "$@"; then ok=1; break; fi
  [ "$i" -lt 3 ] && { echo "::warning::apt-get install failed (try $i of 3), retrying in $((i * SLEEP)) s"; sleep $((i * SLEEP)); }
done
[ -n "$ok" ] || { echo "::error::apt-get install failed 3 times: a missing/broken package or a lasting outage (apt's E: lines above)"; exit 1; }

missing=()
for p in "$@"; do
  dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q "install ok installed" || missing+=("$p")
done
[ ${#missing[@]} -eq 0 ] || { echo "::error::not installed after apt-get: ${missing[*]}"; exit 1; }
echo "apt.sh: installed $*"
