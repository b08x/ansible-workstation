# `roles/tts`

Reserved hook for local speech pipelines on workstation hosts — Whisper transcription and Piper text-to-speech. The role currently ships only its fail-fast assertion scaffold: `tasks/main.yml` runs a debug preamble plus the gated `assert.yml` include and installs no packages. The Whisper transcription CLI itself is built by the standalone opt-in playbook [`playbooks/transcribe-cpp.yml`](../../playbooks/transcribe-cpp.yml).

## Invocation

Run the role through its dedicated playbook:

```bash
ansible-playbook playbooks/tts.yml
```

[`playbooks/tts.yml`](../../playbooks/tts.yml) targets `hosts: workstations`, runs unprivileged (`become: false`), and applies the role with `tags: ["tts", "llmops"]`. The playbook sets `gather_facts: false` and gathers fresh facts in a pre-task as the unprivileged connection user, so cached root-gathered facts from earlier plays never leak into the role's assertions.

Run only the pre-flight assertions, without mutating:

```bash
ansible-playbook playbooks/tts.yml --tags "assert" --check
```

## Assert Gate

`tasks/assert.yml` runs first, gated by `tts_assert_enabled | default(true) | bool` and tagged `["tts", "assert", "always"]`. It fails fast unless:

- Ansible facts are gathered,
- the host is RedHat-family (Fedora, AlmaLinux, Rocky, RedHat, CentOS).

Standalone assertion runs are supported via `--tags assert` or `tasks_from: assert.yml`.

## Role Variables

Defaults from [`defaults/main.yml`](defaults/main.yml):

| Variable | Default | Description |
| --- | --- | --- |
| `tts_assert_enabled` | `true` | Gate pre-flight assertion tasks (`tasks/assert.yml`) to fail fast on invalid environments. |

`meta/argument_specs.yml` declares the same single option.

## Tags

| Tag | Scope | Description |
| --- | --- | --- |
| `tts` | Role | Applies to all tasks within the `tts` role. |
| `llmops` | Playbook | Group tag applied to the role by `playbooks/tts.yml`. |
| `assert` | Validation | Executes pre-flight assertion tasks to validate system requirements. |
| `always` | System | Preamble debug and the assert include. |

## Notes

- The role carries empty `vars/`, `files/`, and `templates/` directories and a `tests/` inventory; no Whisper or Piper installation logic exists in the task surface yet. Treat this README's pipeline purpose as the reserved target surface, not implemented behavior.
- The historical `b08x.llmops.whisper` provenance survives only in file header comments; the role lives in this repository and is not part of the standalone `llmops` collection.

## License

MIT (`meta/main.yml`)
