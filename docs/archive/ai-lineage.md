# The Lineage Slice (Repository Session Share)

A heuristic query matching 76 project lineage path patterns captures 1,643 recorded AI-assisted sessions (90,341 messages at a model-estimated token cost of ~$2,414.09), documenting instances where language model harnesses executed file mutations against POSIX system state:

| Coding Tool / Harness | Sessions | Messages | Avg Msgs/Session | Est. Token Cost |
|:----------------------|:--------:|:--------:|:----------------:|:---------------:|
| antigravity           | 678      | 45,861   | 67.6             | $1.56           |
| mistral-vibe          | 520      | 24,465   | 47.0             | $239.80         |
| opencode              | 281      | 5,341    | 19.0             | $3.67           |
| claude-code           | 104      | 9,772    | 94.0             | $1,413.59       |
| gemini-cli            | 25       | 3,897    | 155.9            | $648.74         |
| crush                 | 20       | 192      | 9.6              | $0.51           |
| codex-cli             | 12       | 185      | 15.4             | $0.00 †         |
| claude-desktop        | 3        | 628      | 209.3            | $106.22         |
| **Total Lineage**     | **1,643**| **90,341** | **55.0**       | **~$2,414.09**  |

*(Note: Session metrics are queried via heuristic path and name LIKE patterns from `~/.code-insights/data.db`, capturing instrumented AI-assisted sessions across 76 project lineage entries while omitting untracked tools and direct manual commits, as documented in [audit-notes.md](../audit-notes.md). The corpus records `gemini-cli` and `antigravity` as separate tools — they are the same harness before and after its rename to antigravity-cli. Token costs in this table are model-based estimates priced at per-token API rates — the invoiced reality is in [ai-billing.md](ai-billing.md).)*
