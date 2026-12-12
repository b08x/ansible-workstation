#!/usr/bin/env bash
# build-ripgrep-all.sh — thin wrapper around scripts/syncopated-build-publish.sh
# for the ripgrep-all package (phiresky/ripgrep-all, rga).
#
# Usage:
#   ./build-ripgrep-all.sh                 # build + mock-verify only (safe)
#   ./build-ripgrep-all.sh --publish       # also submit the SRPM to b08x/syncopated
#                                          # via copr-cli (explicit approval gate)
#   ./build-ripgrep-all.sh --reuse-boxes [--publish]
#                                          # opt-in: reuse boxes within this run
#
# All legs run inside ephemeral distroboxes from syncopated/tooling:dev; the
# role's copr leg is never driven. See scripts/syncopated-build-publish.sh.
set -euo pipefail
WS=/home/b08x/WorkspaceV3/Syncopated/ansibles/workstation
PUBLISH=0
EXTRA=()
for arg in "$@"; do
  case "$arg" in
    --publish) PUBLISH=1 ;;
    *) EXTRA+=("$arg") ;;
  esac
done
if [[ $PUBLISH -eq 1 ]]; then
  exec "$WS/scripts/syncopated-build-publish.sh" "${EXTRA[@]}" ripgrep-all
else
  exec "$WS/scripts/syncopated-build-publish.sh" --no-publish "${EXTRA[@]}" ripgrep-all
fi
