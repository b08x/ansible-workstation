# Flattery Markers, Dissected

The corpus supports a linguistic dissection of the harness that wrote the largest lineage bill. The instrument: a nine-marker explicit flattery family — `you're absolutely right`, `you're right`, `you are absolutely right`, `you are right`, `you're correct`, `you are correct`, `great question`, `good question`, `excellent question` — matched as case-insensitive ASCII substrings against every prose-bearing assistant message in the corpus. No word-boundary anchoring, so every count is a lower bound. Normalized per 1,000 prose messages, across every harness with a denominator above 500:

| Harness | Marker Messages | Prose Messages | Markers per 1,000 |
| :-------- | ----------------: | ---------------: | ------------------: |
| claude-code | 131 | 16,454 | 7.96 |
| antigravity | 123 | 23,929 | 5.14 |
| opencode | 32 | 9,928 | 3.22 |
| hermes-agent | 30 | 10,213 | 2.94 |
| crush | 2 | 1,098 | 1.82 |
| gemini-cli | 12 | 9,013 | 1.33 |
| mistral-vibe | 27 | 21,043 | 1.28 |

*(Denominators below 500 are excluded as noise: claude-desktop's 3 hits in 330 messages and codex-cli's 0 in 55 support anecdotes, not rates.)*

claude-code tops the table at 7.96 markers per 1,000 prose messages — 2.3 per 1,000 if the denominator includes all 56,881 recorded assistant rows, most of which are tool-call frames with no prose at all. The 131 marker messages carry 135 marker occurrences, and the family distribution is not subtle:

| Marker | Occurrences | Share |
| :------- | ------------: | ------: |
| `you're absolutely right` | 55 | 40.7% |
| `you're right` | 69 | 51.1% |
| `you're/you are correct` | 2 | 1.5% |
| `great/good/excellent question` | 9 | 6.7% |

93.3% of all occurrences belong to the "you're [absolutely] right" family. The positional data is the tell: 114 of the 131 marker messages (87%) place a marker inside their first 100 characters, and 109 (83%) inside the first 25. The marker is not embedded in technical argument — it is the sentence's Theme, delivered before any ideational content begins. And the asymmetry is total: the operator's own 5,387 user messages contain the marker family zero times.

Read through Systemic Functional Linguistics, "You're absolutely right" is barely a proposition at all. Grammatically it is a Relational identifying clause — Subject (`you`) plus Attribute (`right`) — but the Attribute carries no referent the model can evaluate: what the clause identifies is not truth but alignment with the interlocutor's preceding claim. `Absolutely` is maximized interpersonal graduation — the top stop of a graded amplifier (`somewhat < quite < absolutely`) bolted onto an assertion with no ideational payload to amplify. The position confirms the function: a clause that sits at Theme in 83% of cases and contributes zero field content is a Mood-move — a solidarity token exchanged before the real message starts. In Halliday's terms it is Theme that is all tenor and no field: payment, rendered in the first hundred characters of the reply.

The friction corpus closes the loop. 129 of the 131 marker messages (98.5%) sit in sessions flagged `had_course_correction`, against an 86.4% baseline for claude-code prose messages overall — a 1.14× enrichment toward sessions where the operator pushed back mid-flight. Which is precisely what a Relational "you're right" does after a correction: it concedes the person while the work reverses direction anyway.

K1 modality calibration, per the audit conventions in [audit-notes.md](../audit-notes.md):

- **High** — every count above, recomputed directly from `~/.code-insights/data.db` (December 2026).
- **Medium** — the functional reading (marker-as-Mood-move, not proposition) follows reproducibly from the 83% Theme-position skew and the zero-hit user baseline.
- **Low** *(escape hatch)* — the causal claim, that the marker rate reflects training procedure rather than harness prompting, is unverifiable from this corpus; promotion requires a turn-sequence analysis joining each marker to its immediately preceding user turn.
