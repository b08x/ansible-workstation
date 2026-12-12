# 📦 syncopated role

[![ansible-core](https://img.shields.io/badge/ansible--core-%E2%89%A5%202.15-black.svg)](https://docs.ansible.com/ansible-core/devel/)
[![platform](https://img.shields.io/badge/platform-x86__64-lightgrey.svg)](https://en.wikipedia.org/wiki/X86-64)
[![mock chroots](https://img.shields.io/badge/mock%20chroots-fedora--44%20%C2%B7%20epel--10-blue.svg)](https://rpm-software-management.github.io/mock/)
[![Distrobox](https://img.shields.io/badge/Distrobox-ephemeral%20boxes-892CA0.svg)](https://github.com/89luca89/distrobox)
[![COPR](https://img.shields.io/badge/COPR-b08x%2Fsyncopated-512e5f.svg)](https://copr.fedorainfracloud.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](../../LICENSE)

RPM packaging workflow role for the Syncopated COPR project. Migrated from the
rpmbuilder repository (GitLab #31/#32): the pre-flight assert leg, package
catalog, and the SRPM, mock, COPR publish, and upstream update legs are all
implemented. The COPR publish and upstream update legs are independently
gated; update checks are read-only by default. Every mutating leg's
sanctioned invocation surface is the ephemeral distrobox contract
(`syncopated-tooling` / `syncopated-mock` boxes from the workspace
`Containerfile` image) — a recorded user decision that replaced the retired
compose stack.

## 🎬 Screencast

<!-- SCREENCAST: an asciinema or GitLab-embeddable recording of a full
     srpm + mock build run lands here. Reserve room for a 16:9 embed
     (e.g. 800x450) so the surrounding layout does not reflow when the
     player is dropped in. -->

<div align="center">

> 🎥 **SCREENCAST PLACEHOLDER** — a short demo will be embedded here.

</div>

## 🗂️ Layout

- `tasks/main.yml` — dispatcher: announce, catalog load, assert gate, then one
  gated `include_tasks` per leg (`srpm`, `mock`, `copr`, `updates`).
- `tasks/targets.yml` / `srpm_build.yml` / `mock_build.yml` — the shared
  topological build-order resolver and the per-package build/rebuild units
  included by the srpm and mock legs.
- `tasks/copr.yml` / `updates.yml` — COPR publication through the repo-local
  `copr_project` / `copr_package` modules (one package per invocation via the
  `syncopated_package` selector) and the upstream update check
  (`rpm_update_check`, read-only by default; opt-in version bumps via
  `rpm_bump`).
- `tasks/assert.yml` — fail-fast pre-flight: facts gathered, RedHat-family
  platform, effective root (`id -u`), `user.*` identity vars, catalog loaded,
  supported mock/COPR chroots, the package selector, and COPR identity
  (`syncopated_owner`/`syncopated_project` non-empty) plus absolute output
  paths (`syncopated_srpm_dir`/`syncopated_mock_result_dir`).
- `vars/catalog.yml` — the package catalog (28 packages, Tier 2 top key
  `syncopated_catalog`).
- `files/specs/` — verbatim RPM spec tree (`specs/b08x/syncopated/**`).
- `templates/*.spec.j2` — spec templates.
- `tests/` — smoke-test play (see below).

## 🧭 Diagrams

GitLab renders these `mermaid` blocks natively. Every node and edge below is
grounded in the role's task files, catalog, and the distrobox invocation
surface.

### Task architecture — dispatcher and legs

```mermaid
classDiagram
    class main_yml["tasks/main.yml — dispatcher"]
    class assert_yml["assert.yml — fail-fast pre-flight"]
    class srpm_yml["srpm.yml — SRPM leg"]
    class mock_yml["mock.yml — mock leg"]
    class targets_yml["targets.yml — build-order resolver (Kahn peel)"]
    class srpm_build_yml["srpm_build.yml — one SRPM per target"]
    class mock_build_yml["mock_build.yml — one rebuild per target per chroot"]
    class copr_yml["copr.yml — COPR publish leg (copr_project / copr_package)"]
    class updates_yml["updates.yml — upstream update leg (rpm_update_check / rpm_bump)"]

    main_yml --> assert_yml : "syncopated_assert_enabled"
    main_yml --> srpm_yml : "syncopated_srpm_enabled"
    main_yml --> mock_yml : "syncopated_mock_enabled"
    main_yml --> copr_yml : "syncopated_copr_enabled"
    main_yml --> updates_yml : "syncopated_updates_enabled"
    srpm_yml --> targets_yml : include
    mock_yml --> targets_yml : include
    srpm_yml --> srpm_build_yml : "loop over targets"
    mock_yml --> mock_build_yml : "loop over targets"
```

### Catalog data model — `vars/catalog.yml`

```mermaid
erDiagram
    syncopated_catalog ||--o{ package : contains
    package ||--o{ package : build_after
    package ||--|| update : has
    syncopated_catalog {
        string scope "Tier 2 role-prefixed top key"
    }
    package {
        string name
        string version
        string source_url
        string spec_path "resolves under syncopated_specs_root"
        string template
        list build_after "dependency edges, drive build order"
        list exclusions
    }
    update {
        string check "github-releases, github-tags, none"
        string url
        string repo
        string project
        string version_pattern
        string version_prefix
        boolean include_prerelease
        boolean auto_rebuild
    }
```

### Operator flow — distrobox invocations

The mutating legs never run on a workstation host. Their sanctioned invocation
surface is the ephemeral distrobox contract (the rpm-build-workflow
orchestration's `knowledge/distrobox-invocation.md`): two boxes created per
phase from the workspace tooling image and destroyed per phase, with the
pinned output dirs host-bound so artifacts survive box destruction. The
retired compose stack (`compose.yml`, services `tooling` and `mock`) stays on
disk but is never driven.

```mermaid
sequenceDiagram
    actor Operator
    participant Image as "podman build (Containerfile)"
    participant Tooling as "syncopated-tooling distrobox"
    participant Dispatcher as "tasks/main.yml"
    participant Targets as "targets.yml"
    participant SrpmBuild as "srpm_build.yml"
    participant MockBox as "syncopated-mock distrobox (privileged)"
    participant MockBuild as "mock_build.yml"

    Operator->>Image: podman build -f Containerfile -t syncopated/tooling:dev .
    Operator->>Tooling: distrobox create, --volume /tmp/srpm:/tmp/srpm:z
    Tooling->>Dispatcher: distrobox enter --no-tty -- srpm_enabled=true, --tags srpm
    Dispatcher->>Dispatcher: catalog load + assert gate
    Dispatcher->>Targets: resolve build_after order
    Targets-->>Dispatcher: _syncopated_build_targets
    Dispatcher->>SrpmBuild: rpmspec probe, spectool -g, rpmbuild -bs
    SrpmBuild-->>Tooling: SRPM in /tmp/srpm (host bind)
    Operator->>Tooling: distrobox rm --force --yes
    Operator->>MockBox: distrobox create, --privileged, both host binds
    MockBox->>Dispatcher: distrobox enter --no-tty -- mock_enabled=true, --tags mock
    Dispatcher->>MockBuild: per target, per chroot, mock --rebuild
    MockBuild-->>MockBox: RPMs in /tmp/mock-results (host bind)
    Operator->>MockBox: distrobox rm --force --yes
```

Both boxes are ephemeral and auto-destroyed: every phase that creates a box
removes it in the same phase (`distrobox rm <name> --force --yes`, success and
failure alike). No persistent caches are part of the distrobox surface; the
retired compose `mock-cache` profile's named volumes
(`syncopated-mock-cache`, `syncopated-dnf-cache`) are no longer driven —
removing them is a destructive operation that always asks first.

Canonical commands (workspace root):

```console
# Build the tooling image once (rebuild only when missing or the
# Containerfile changed)
$ podman build -f Containerfile -t syncopated/tooling:dev .

# Assert gate / smoke test (read-only, fail-fast)
$ distrobox create --name syncopated-tooling --image syncopated/tooling:dev \
    --yes --volume /tmp/srpm:/tmp/srpm:z
$ distrobox enter syncopated-tooling --no-tty -- ansible-playbook \
    roles/syncopated/tests/test.yml -i roles/syncopated/tests/inventory
$ distrobox rm syncopated-tooling --force --yes

# SRPM leg (unprivileged tooling box)
$ distrobox create --name syncopated-tooling --image syncopated/tooling:dev \
    --yes --volume /tmp/srpm:/tmp/srpm:z
$ distrobox enter syncopated-tooling --no-tty -- ansible-playbook \
    roles/syncopated/tests/test.yml -i roles/syncopated/tests/inventory \
    -e syncopated_srpm_enabled=true --tags srpm
$ distrobox rm syncopated-tooling --force --yes

# Mock leg (privileged mock box — mock needs CAP_SYS_ADMIN)
$ distrobox create --name syncopated-mock --image syncopated/tooling:dev \
    --yes --additional-flags "--privileged" \
    --volume /tmp/srpm:/tmp/srpm:z --volume /tmp/mock-results:/tmp/mock-results:z
$ distrobox enter syncopated-mock --no-tty -- ansible-playbook \
    roles/syncopated/tests/test.yml -i roles/syncopated/tests/inventory \
    -e syncopated_mock_enabled=true --tags mock
$ distrobox rm syncopated-mock --force --yes

# Read-only upstream update check (unprivileged tooling box)
$ distrobox enter syncopated-tooling --no-tty -- ansible-playbook \
    roles/syncopated/tests/test.yml -i roles/syncopated/tests/inventory \
    -e syncopated_updates_enabled=true --tags updates
```

The default output dirs (`syncopated_srpm_dir: /tmp/srpm`,
`syncopated_mock_result_dir: /tmp/mock-results`) are exactly the host binds,
so no `-e` path overrides are needed on the distrobox surface. Selectors and
force flags pass through unchanged (`-e syncopated_package=<key>`,
`-e syncopated_srpm_force=true` / `-e syncopated_mock_force=true`,
`-e syncopated_srpm_rpmlint_enabled=true`). The boxes are rootless podman
containers sharing the host home (so the workspace repository and
`~/.config/copr` are visible at their host paths); the effective root the
assert leg requires is reached through the box's passwordless sudo
(`become: true`), not by running the box as root.

The `updates` leg reports upstream status without changing repository files by
default (`syncopated_updates_check_only: true`). Setting it to `false` opts in
to spec/catalog version bumps for packages with `update.auto_rebuild: true`.

## 🔒 Templates are NOT rendered

`templates/*.spec.j2` are verbatim reference copies from rpmbuilder
(`roles/scaffold/templates`). **No task in this role renders them.** They are
migrated as data; the srpm leg stages verbatim spec trees from `files/specs/`
and dereferences no template by name.

## ⚠️ spec_path caveat

Catalog `spec_path` values (e.g. `specs/b08x/syncopated/cpulimit/cpulimit.spec`)
resolve as `{{ syncopated_specs_root }}/{{ spec_path }}` — i.e. against
`files/` in this role. The paths are catalog data, not repo-relative file
references: the catalog can still be read, validated, and diffed without the
spec files being opened. The build legs dereference them for real —
`targets.yml` materializes `spec_path` into `_syncopated_build_targets`, and
`srpm_build.yml` / `mock_build.yml` use it for the `rpmspec` artifact probes,
staging the package tree, and the rescue diagnostics.

## 🚫 Vendor-blob policy

Vendor blobs / source tarballs / theme packs are **NEVER stored in this
repository**. Sources are fetched at SRPM build time via the spec `Source:`
URLs; the rpmbuilder vendor task is retired. `.gitignore` carries explicit
blob-extension guards under `roles/syncopated/files/specs/` as a tripwire, and
the spec tree was migrated with `git archive` (blob-free by construction). RPM
`.spec` files themselves are tracked normally (the former global `*.spec`
ignore rule was removed; no negation rule is used or needed).

## 🧪 tests/ play — why it looks like this

- `connection: local` because implicit `localhost` would otherwise SSH into
  itself (the inventory-level default connection for this repo is `ssh`).
- `gather_facts: true` because the assert leg needs `ansible_facts`; repo
  `ansible.cfg` sets `gathering = smart` plus a jsonfile fact cache, which
  would silently mask missing facts unless they are forced fresh here.
- `become: true` for the effective-root assert (`id -u` must return 0).
- `user:` fixture inline because Tier 1 `group_vars/all.yml` does not load for
  implicit localhost — verified against this repo's inventory layout.

Run the smoke test (the assert gate; read-only and fail-fast) inside the
ephemeral `syncopated-tooling` distrobox — see the canonical commands above:

```console
$ distrobox create --name syncopated-tooling --image syncopated/tooling:dev \
    --yes --volume /tmp/srpm:/tmp/srpm:z
$ distrobox enter syncopated-tooling --no-tty -- ansible-playbook \
    roles/syncopated/tests/test.yml -i roles/syncopated/tests/inventory
$ distrobox rm syncopated-tooling --force --yes
```

## 🚦 Dispatch gates

All legs default to `false`. Enable explicitly (e.g. `-e
syncopated_srpm_enabled=true`). The copr leg additionally requires
`syncopated_package` to name a single catalog key — one SRPM per invocation, so
builds stay reviewable — and refuses to run without pre-built SRPMs in
`syncopated_srpm_dir`. The updates leg reports only while
`syncopated_updates_check_only` is true.

## 🛡️ Hardening guarantees

The role was hardened under a behavior-preserving pass (Phase 4) and the
guarantees were re-verified after the srpm and mock legs went live (GitLab
#34):

- **Undefined-var crash guards.** `error_on_undefined_vars = True` (this
  repo's `ansible.cfg`) makes every `assert.that` item template before the
  module runs, so an item like `user.name | length > 0` on an undefined `user`
  crashes with a templating traceback instead of failing as an assertion.
  Expressions that could be undefined in some execution path (e.g.
  `tasks_from: assert.yml` without the catalog include) are guarded with
  `| default(...)` — `is defined` tests and `and`/`or` short-circuits need no
  guard. Verdicts are unchanged whenever the variables are defined.
- **Fail-fast assert leg.** Before any leg runs, `assert.yml` verifies
  gathered facts, a RedHat-family platform, effective root, `user.*`
  identity, a loaded non-empty catalog, chroots drawn from the supported
  vocabulary, the package selector, COPR identity
  (`syncopated_owner`/`syncopated_project` non-empty), and absolute output
  paths (`syncopated_srpm_dir`/`syncopated_mock_result_dir`). An override to
  `""` or a relative path fails at pre-flight instead of surfacing as a
  mangled build in a leg.
- **Toolchain probes before any build.** The srpm leg probes
  `rpmbuild --version` and `spectool --version`; the mock leg probes
  `mock --version` and asserts every configured chroot has an installed
  `/etc/mock/<chroot>.cfg` site config. The version probes are read-only
  (`changed_when: false`, `check_mode: false`) and every check fails before
  the first target loop runs.
- **Skip-if-present with force overrides.** `srpm_build.yml` probes the
  artifact name with `rpmspec -q` and skips packages whose SRPM already sits
  in `syncopated_srpm_dir`; `mock_build.yml` skips packages whose
  `syncopated_mock_result_dir` already holds RPMs. `syncopated_srpm_force` /
  `syncopated_mock_force` override the skips and rebuild.
- **Source-fetch guard.** The `spectool -g` fetch fails on a non-zero exit
  code *or* on `Download failed` appearing in its stdout/stderr, so a broken
  spec `Source:` URL fails the single target instead of producing a
  half-staged tree.
- **Human-readable failures.** Both build units wrap the mutating work in
  `block:`/`rescue:`; the rescue prints the package, spec path, failed
  chroots (mock), and truncated tool stderr before failing. Post-build
  asserts confirm the SRPM artifact was produced and that every chroot
  yielded at least one RPM — a tool reporting success without an artifact
  fails.
- **Mutation stays inside ephemeral distroboxes.** The mutating legs stage the
  package tree (`ansible.builtin.copy`, `remote_src: true`), run
  `spectool` / `rpmbuild` / `mock`, and write only under
  `syncopated_srpm_dir` / `syncopated_mock_result_dir`. Their sanctioned
  invocations run inside the ephemeral `syncopated-tooling` (unprivileged) and
  `syncopated-mock` (`--privileged`, mock needs `CAP_SYS_ADMIN`) distroboxes
  built from the workspace `Containerfile` image
  (`syncopated/tooling:dev`), never on a workstation host; `/tmp/srpm` and
  `/tmp/mock-results` are host-bound so artifacts survive box destruction.
- **Check-mode posture.** The `id -u` probe and the read-only toolchain /
  artifact probes run with `check_mode: false`. The mutating builds
  themselves do not support `--check` — with no pre-existing artifacts a
  `--check` run fails at the post-build asserts, which is the honest
  outcome; run the legs for real inside the distrobox boxes. The copr leg
  behaves the same way: its modules support check mode and submit nothing,
  but the leg still fails at its SRPM-existence asserts without pre-built
  SRPMs. The updates leg is check-safe — `rpm_update_check` is read-only
  and `rpm_bump` writes only when check mode is off.
- **Tag selection.** `--tags assert` (and any leg tag such as `srpm` or
  `mock`) always runs the announce, catalog load, and assert block first,
  because those tasks carry `always`. Leg tags only *select* an include;
  the `syncopated_*_enabled` gate decides whether it runs — a leg tag with
  the gate off is a silent skip, which is correct (the tag is not the
  authority). The `catalog` tag is effectively redundant with `always` and
  kept for explicitness.
