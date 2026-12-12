#!/usr/bin/env bash
# syncopated-build-publish.sh — build + verify + publish syncopated catalog
# packages through the sanctioned ephemeral-distrobox surface.
#
# Usage:
#   scripts/syncopated-build-publish.sh [--reuse-boxes] [--build-only | --publish-only]
#                                       [--all | <pkg> ...]
#
#   (default package: ripgrep-all; default mode: full pipeline)
#   --all           every key in syncopated_catalog (srpm/mock legs run once
#                   with an empty selector, which the role resolves to the
#                   whole build_after-ordered catalog)
#   <pkg> ...       one or more catalog keys, built per package
#   --reuse-boxes   keep the distroboxes alive across phases within this run
#                   and remove them once at the end (see deviation note)
#   --build-only    run gates + SRPM + mock legs only, then stop (build and
#                   verify; the copr-cli publish phase is the explicit-approval
#                   gate). Alias: --no-publish
#   --publish-only  skip gates/SRPM/mock entirely; publish the SRPMs already
#                   staged under /tmp/srpm/<pkg>-*.src.rpm via copr-cli
#
# Pipeline (per knowledge/distrobox-invocation.md — legs never run on a
# host; boxes are force-removed after use):
#   0. tooling image present (build only if missing)
#   1. assert + ansible-lint gates   (syncopated-tooling box)
#   2. SRPM leg                      (syncopated-tooling box, unprivileged)
#   3. mock leg, all pinned chroots  (syncopated-mock box, privileged:
#                                      fedora-44-x86_64, epel-10-x86_64)
#   4. copr-cli publish to b08x/syncopated, one SRPM per copr-cli build
#      (fresh/reused syncopated-tooling box; the role's copr leg is NEVER
#      driven)
#
# DEVIATION NOTE (--reuse-boxes): the recorded distrobox decision is
# ephemeral per-phase boxes (every phase creates and removes its own box).
# The default mode of this script follows that contract. --reuse-boxes is
# an explicit operator opt-in for one run: boxes are created once, reused
# across phases, and ALWAYS removed by the EXIT trap at the end (success or
# failure). A stale same-name box is force-removed before creation.
#
# Publication to COPR is a gated action: confirm with the operator before
# running the publish phase for real.
set -euo pipefail

WS="/home/b08x/WorkspaceV3/Syncopated/ansibles/workstation"
IMAGE="syncopated/tooling:dev"
COPR_PROJECT="b08x/syncopated"
TOOLING_BOX="syncopated-tooling"
MOCK_BOX="syncopated-mock"

REUSE=0
ALL=0
BUILD=1
PUBLISH=1
SEEN_BUILD_ONLY=0
SEEN_PUBLISH_ONLY=0
PKGS=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --reuse-boxes)            REUSE=1; shift ;;
    --build-only|--no-publish) BUILD=1; PUBLISH=0; SEEN_BUILD_ONLY=1; shift ;;
    --publish-only)           BUILD=0; PUBLISH=1; SEEN_PUBLISH_ONLY=1; shift ;;
    --all)                    ALL=1; shift ;;
    -h|--help)                awk 'NR==1 {next} /^#/ {print; next} {exit}' "$0"; exit 0 ;;
    *)                        PKGS+=("$1"); shift ;;
  esac
done
if [[ $SEEN_BUILD_ONLY -eq 1 && $SEEN_PUBLISH_ONLY -eq 1 ]]; then
  echo "error: --build-only/--no-publish and --publish-only are mutually exclusive" >&2
  exit 2
fi
[[ $ALL -eq 0 && ${#PKGS[@]} -eq 0 ]] && PKGS=(ripgrep-all)

cd "$WS"

cleanup() {
  distrobox rm "$TOOLING_BOX" --force --yes 2>/dev/null || true
  distrobox rm "$MOCK_BOX"    --force --yes 2>/dev/null || true
}
trap cleanup EXIT

create_tooling_box() {
  distrobox rm "$TOOLING_BOX" --force --yes 2>/dev/null || true
  distrobox create --name "$TOOLING_BOX" --image "$IMAGE" --yes \
    --volume /tmp/srpm:/tmp/srpm:z
}
create_mock_box() {
  distrobox rm "$MOCK_BOX" --force --yes 2>/dev/null || true
  distrobox create --name "$MOCK_BOX" --image "$IMAGE" --yes \
    --additional-flags "--privileged" \
    --volume /tmp/srpm:/tmp/srpm:z --volume /tmp/mock-results:/tmp/mock-results:z
}
box_exists() { distrobox list 2>/dev/null | grep -q "^$1[ |]"; }

# run_srpm <pkg|ALL> — one entry-play invocation; ALL uses the empty selector
run_srpm() {
  local sel=()
  [[ "$1" != "ALL" ]] && sel=(-e "syncopated_package=$1")
  distrobox enter "$TOOLING_BOX" --no-tty -- ansible-playbook \
    roles/syncopated/tests/test.yml -i roles/syncopated/tests/inventory \
    -e syncopated_srpm_enabled=true -e syncopated_srpm_rpmlint_enabled=true \
    "${sel[@]}" --tags srpm
}
run_mock() {
  local sel=()
  [[ "$1" != "ALL" ]] && sel=(-e "syncopated_package=$1")
  distrobox enter "$MOCK_BOX" --no-tty -- ansible-playbook \
    roles/syncopated/tests/test.yml -i roles/syncopated/tests/inventory \
    -e syncopated_mock_enabled=true "${sel[@]}" --tags mock
}

# 0. Tooling image (rebuild only when missing)
if ! podman image exists "$IMAGE"; then
  podman build -f Containerfile -t "$IMAGE" .
fi

if [[ $REUSE -eq 1 ]]; then
  # Opt-in deviation: create both boxes once, reuse across phases, remove at end.
  create_tooling_box
  create_mock_box
else
  : # boxes are created/removed per phase below (recorded ephemeral contract)
fi

# 1-3. Build phases (gates, SRPM, mock) — skipped entirely in --publish-only mode
if [[ $BUILD -eq 1 ]]; then
# 1. Gates: assert leg + ansible-lint
if [[ $REUSE -eq 0 ]]; then create_tooling_box; fi
distrobox enter "$TOOLING_BOX" --no-tty -- ansible-playbook \
  roles/syncopated/tests/test.yml -i roles/syncopated/tests/inventory --tags assert
distrobox enter "$TOOLING_BOX" --no-tty -- ansible-lint roles/syncopated
if [[ $REUSE -eq 0 ]]; then distrobox rm "$TOOLING_BOX" --force --yes; fi

# 2. SRPM leg
if [[ $REUSE -eq 0 ]]; then create_tooling_box; fi
if [[ $ALL -eq 1 ]]; then
  run_srpm ALL
else
  for pkg in "${PKGS[@]}"; do run_srpm "$pkg"; done
fi
if [[ $REUSE -eq 0 ]]; then distrobox rm "$TOOLING_BOX" --force --yes; fi

# 3. Mock leg
if [[ $REUSE -eq 0 ]]; then create_mock_box; fi
if [[ $ALL -eq 1 ]]; then
  run_mock ALL
else
  for pkg in "${PKGS[@]}"; do run_mock "$pkg"; done
fi
if [[ $REUSE -eq 0 ]]; then distrobox rm "$MOCK_BOX" --force --yes; fi
fi # BUILD

# 4. Publish: copr-cli directly inside the tooling box (role copr leg never driven)
if [[ $PUBLISH -eq 1 ]]; then
  if [[ $ALL -eq 1 ]]; then
    mapfile -t PKGS < <(python3 -c \
      "import yaml; print('\n'.join(sorted(yaml.safe_load(open('roles/syncopated/vars/catalog.yml'))['syncopated_catalog'])))")
  fi
  # Resolve every SRPM up front so a missing artifact fails before any box is created
  declare -A SRPMS=()
  for pkg in "${PKGS[@]}"; do
    SRPM="$(ls -t /tmp/srpm/${pkg}-*.src.rpm 2>/dev/null | head -n1 || true)"
    if [[ -z "$SRPM" ]]; then
      echo "error: no staged SRPM for '$pkg' under /tmp/srpm (run without --publish-only first)" >&2
      exit 2
    fi
    SRPMS[$pkg]="$SRPM"
  done
  if [[ $REUSE -eq 0 ]]; then create_tooling_box; fi
  for pkg in "${PKGS[@]}"; do
    echo ">> publishing ${SRPMS[$pkg]} to $COPR_PROJECT"
    distrobox enter "$TOOLING_BOX" --no-tty -- copr-cli build "$COPR_PROJECT" "${SRPMS[$pkg]}"
  done
  if [[ $REUSE -eq 0 ]]; then distrobox rm "$TOOLING_BOX" --force --yes; fi
  echo ">> done: ${PKGS[*]} submitted to $COPR_PROJECT"
else
  echo ">> done (--build-only): ${PKGS[*]} built and mock-verified in all chroots; SRPMs in /tmp/srpm"
fi
