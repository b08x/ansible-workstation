# syncopated role

RPM packaging workflow role for the Syncopated COPR project. Migrated from the
rpmbuilder repository (GitLab #31/#32) as a skeleton: the pre-flight assert leg
and the package catalog are live; the SRPM, mock, COPR, and updates legs are
fail-fast stubs gated by their dispatch flags.

## Layout

- `tasks/main.yml` — dispatcher: announce, catalog load, assert gate, then one
  gated `include_tasks` per leg (`srpm`, `mock`, `copr`, `updates`).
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

## Templates are NOT rendered

`templates/*.spec.j2` are verbatim reference copies from rpmbuilder
(`roles/scaffold/templates`). **No task in this role renders them.** They are
migrated as data for the future srpm leg; nothing in the skeleton dereferences
a template by name.

## spec_path caveat

Catalog `spec_path` values (e.g. `specs/b08x/syncopated/cpulimit/cpulimit.spec`)
resolve as `{{ syncopated_specs_root }}/{{ spec_path }}` — i.e. against
`files/` in this role. **No task dereferences `spec_path` until the srpm leg
exists.** The paths are data, not file references: the catalog can be read,
validated, and diffed without the spec files ever being opened. Treat `spec_path`
strings as opaque identifiers until the build leg lands.

## Vendor-blob policy

Vendor blobs / source tarballs / theme packs are **NEVER stored in this
repository**. Sources are fetched at SRPM build time via the spec `Source:`
URLs; the rpmbuilder vendor task is retired. `.gitignore` carries explicit
blob-extension guards under `roles/syncopated/files/specs/` as a tripwire, and
the spec tree was migrated with `git archive` (blob-free by construction). RPM
`.spec` files themselves are tracked normally (the former global `*.spec`
ignore rule was removed; no negation rule is used or needed).

## tests/ play — why it looks like this

- `connection: local` because implicit `localhost` would otherwise SSH into
  itself (the inventory-level default connection for this repo is `ssh`).
- `gather_facts: true` because the assert leg needs `ansible_facts`; repo
  `ansible.cfg` sets `gathering = smart` plus a jsonfile fact cache, which
  would silently mask missing facts unless they are forced fresh here.
- `become: true` for the effective-root assert (`id -u` must return 0).
- `user:` fixture inline because Tier 1 `group_vars/all.yml` does not load for
  implicit localhost — verified against this repo's inventory layout.

Run the smoke test with:

```console
$ ansible-playbook roles/syncopated/tests/test.yml -i roles/syncopated/tests/inventory
```

## Dispatch gates

All legs default to `false`. Enable explicitly (e.g. `-e
syncopated_srpm_enabled=true`) — a stub leg fails loudly rather than silently
no-op-ing, because reaching it means the operator asked for the work.

## Hardening guarantees

The skeleton was hardened under a behavior-preserving pass (Phase 4):

- **Undefined-var crash guards.** `error_on_undefined_vars = True` (this
  repo's `ansible.cfg`) makes every `assert.that` item template before the
  module runs, so an item like `user.name | length > 0` on an undefined `user`
  crashes with a templating traceback instead of failing as an assertion.
  Expressions that could be undefined in some execution path (e.g.
  `tasks_from: assert.yml` without the catalog include) are guarded with
  `| default(...)` — `is defined` tests and `and`/`or` short-circuits need no
  guard. Verdicts are unchanged whenever the variables are defined.
- **COPR identity + output paths are asserted.** `syncopated_owner` /
  `syncopated_project` (consumed by the copr leg) must be non-empty strings;
  `syncopated_srpm_dir` / `syncopated_mock_result_dir` must be absolute paths.
  An override to `""` or a relative path now fails at pre-flight instead of
  surfacing as a mangled publish/build in a future leg.
- **Check-mode safe.** No task escapes check mode except the intentional
  `id -u` probe (`check_mode: false`, read-only, `changed_when: false`).
  The four `fail` stubs still fail in `--check` runs — that is by design.
- **Idempotent by construction.** The skeleton mutates nothing: no
  copy/template/package/service tasks exist; `include_vars`, asserts, and
  debug are convergent, and the stub legs halt before any mutation could
  happen. No `*_force_install` override is needed until a mutating leg lands.
- **Tag selection.** `--tags assert` (and any leg tag such as `srpm` or
  `mock`) always runs the announce, catalog load, and assert block first,
  because those tasks carry `always`. Leg tags only *select* an include;
  the `syncopated_*_enabled` gate decides whether it runs — a leg tag with
  the gate off is a silent skip, which is correct (the tag is not the
  authority). The `catalog` tag is effectively redundant with `always` and
  kept for explicitness.
