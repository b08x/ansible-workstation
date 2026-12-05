# Complexity Ledger (`radon-ansible-metrics`)

Static structural baseline across the repository's task files using [radon-ansible-metrics](https://github.com/b08x/radon-ansible-metrics). Its `readability_score` sums seven structural factors:

| Category | What it measures |
| :--------- | :----------------- |
| `blocks` | Nested block/rescue/always structures |
| `conditionals` | `when` clauses and complex conditionals |
| `loops` | `loop` / `with_*` constructs |
| `jinja2` | Inline `{{ }}` expressions, pipe chains, lookups |
| `commands` | `shell`/`command`/`raw` complexity (pipes, subshells) |
| `signatures` | Variable counts in `include_tasks`/`import_role`/`roles:` |
| `task_density` | Tasks without `name:` or spanning >15 lines |

The full measurement is checked in at [ansible-metrics-readability.csv](../../ansible-metrics-readability.csv) — all 131 task files in the repository, scored:

| Score Range | Complexity | Files | Typical residents |
| :-----------: | :----------- | ------: | :------------------ |
| 0–3 | Low — simple tasks, pure parameter passing | 51 | `roles/nas/tasks/rsync/*`, `roles/nas/tasks/samba/main.yml` |
| 4–8 | Medium — typical roles, some conditionals/loops | 39 | the working middle of the repo |
| 9–15 | High — complex conditionals, loops, Jinja2 | 31 | the candidates for decomposition |
| 16–22 | Very high — the refactoring queue | 10 | `roles/sway/tasks/greetd.yml` (22), `roles/gpu/tasks/nvidia_legacy.yml` (21) |

The corpus averages **6.28**. The refactoring queue is led by `roles/sway/tasks/greetd.yml` (22) and `roles/gpu/tasks/nvidia_legacy.yml` (21), with `roles/user/tasks/cargo/rustup.yml` and `roles/user/tasks/vscode-extensions.yml` close behind (19 each); eleven files score a clean zero.
