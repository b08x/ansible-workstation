# The Bill for the Experiment (AI Session Billing)

Through guided context engineering across multiple agentic coding harnesses (OpenCode, Claude Code, Antigravity, Charm Crush, and Mistral Vibe), models operated across vanilla configurations, runtime-invoked skills, tailored persona designs, and multi-agent workflows. Within the local code-insights analytics database (`~/.code-insights/data.db`), the entire experiment is recorded — and the first figure worth reconciling is not what the models' tokens were *estimated* to cost, but what actually landed on the invoice. Actual invoiced cost vs. what the same activity would look like if it were all priced at per-token API rates:

| Tool | Real Billing | Active Window | Months | Actual Spend | Sessions | Actual $/Session | Est. at Per-Token API Rates |
| :----- | :------------- | :-------------- | :------: | -------------: | ---------: | -----------------: | ------------: |
| claude-code | $20/mo sub | Mar 13 – Nov 4 | ~8 | ~$160 | 609 | ≈$0.26 | $7,626.80 |
| codex-cli | $20/mo sub | Feb 14 – Dec 3 | ~10 | ~$200 | 45 | ≈$4.44 | $0.00 † |
| gemini-cli → antigravity | $20/mo sub | Jan 30 – Dec 3 | ~11 | ~$220 | 1,860 | ≈$0.12 | $8,426.69 |
| mistral-vibe | $15/mo sub | Apr 15 – Dec 3 | ~8 | ~$120 | 1,582 | ≈$0.08 | $1,126.36 |
| opencode/hermes | free tier or OpenRouter per-token | — | — | $248/yr (~$90 last 6 mo) | — | per-token | $109.45 combined |
| **Total** | | | | **≈$950** | | | **≈$17,742** |

*(Subscription windows are taken from each harness's first-to-last recorded session. gemini-cli was eventually renamed antigravity-cli — both names sit on one $20/month subscription, so they are billed as a single line and their estimates are combined. † codex-cli's $0.00 is a metering gap, not a free tier — the flat $20/month is real.)*

Two things fall out of that:

1. **Pricing flat-fee usage at per-token API rates overstates subscription tools by ~19×** ($17.7k hypothetical vs ~$950 actual) — the meter treats a $20/month seat as if every token were bought at retail. The "claude-code cost more than all others combined" line was true only in those per-token terms — every estimate carries that caveat.
2. **On money alone, the claude-code→codex switch is neutral, not a saving**: both are $20/mo, so you save that $20/mo only by cancelling claude-code, not by switching. And per session it actually goes the other way — claude-code amortized to ≈$0.26/session on 609 sessions, codex to ≈$4.44 on 45 — pure volume economics, not price. So the $ figures were never the reason to switch; they just stop being a reason against it once the metering artifact is corrected.
