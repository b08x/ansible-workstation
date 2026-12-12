#!/usr/bin/env bash
# rebuild-remaining.sh — build + verify (optionally publish) the remaining
# updated syncopated packages, per the pinned distrobox invocation contract.
#
# Thin wrapper over scripts/syncopated-build-publish.sh, which owns the
# sanctioned ephemeral-distrobox pipeline (assert + lint gates, srpm leg in
# the unprivileged syncopated-tooling box, mock leg in the privileged
# syncopated-mock box, copr-cli publish in the tooling box). Nothing here
# runs on the host, enters a persistent/personal box, or drives a leg by hand.
#
# Usage: ./rebuild-remaining.sh [--reuse-boxes] [--publish]
#   --reuse-boxes  per-run opt-in box reuse across phases (passthrough;
#                  default is the recorded ephemeral per-phase lifecycle)
#   --publish      also run the copr-cli publish phase to b08x/syncopated.
#                  Passing this flag at run time IS the explicit publication
#                  approval; without it the script stops after mock.
#
# NOTE: catalog versions for these packages in
# roles/syncopated/vars/catalog.yml still hold the OLD versions; version bumps
# re-enter through the release pipeline with user confirmation
# (syncopated_updates_check_only stays true). The build legs use the spec
# files directly, which are already bumped.
set -euo pipefail

WS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Remaining updated packages, in the confirmed order (matio stays commented
# as in the original list):
PACKAGES=(
  # matio
  python3-evdev
  python3-scikit-build-core
  vips
  yaru-theme
)

PUBLISH=0
PIPE_ARGS=()
for arg in "$@"; do
  case "$arg" in
    --reuse-boxes) PIPE_ARGS+=(--reuse-boxes) ;;
    --publish)     PUBLISH=1 ;;
    -h|--help)
      sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "unknown argument: $arg (see --help)" >&2; exit 2 ;;
  esac
done
[[ $PUBLISH -eq 0 ]] && PIPE_ARGS+=(--no-publish)

exec "$WS/scripts/syncopated-build-publish.sh" "${PIPE_ARGS[@]}" "${PACKAGES[@]}"
