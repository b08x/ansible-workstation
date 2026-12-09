# Lab Notebook (retired README)

Retired from the root [`README.md`](../../README.md) in December 2026 when the documentation was restructured into an instruction manual.

Exercises I set for myself in configuration management on a development workstation, run over several years against three of my own machines (`tinybot`, `gir`, `soundbot`). I'm sharing them for anyone who struggles to come up with project ideas to deepen their understanding. A structured path, like a certification course, works well too, and I'd encourage it — this is just the method I use.

---

## 🌱 Where it started

This began as groundwork for a specialty distribution around audio engineering and live coding, and at that point it was meant to be reused. I didn't see a way to sustain an income on that, and as large language models and agentic AI became more prevalent, they took over my focus. The distribution idea was set aside and the repository kept going as an exercise. If you've done this kind of work, that was probably clear from the [`inventory/`](../../inventory/hosts.yml) file.

## 🕰️ The gap

I left IT roughly ten years ago after a burnout I wasn't able to recover from quickly. A decade is a significant amount of time in someone's life, and I'm not ashamed of any of it. Having said that, I don't care to talk much about it these days, but if I did I would basically be a mental health exercise in resolving the odd experience of what could best be described as psychedelic dysphoria. But, in the light, for the past several years this repository has been a self-directed lab with a curriculum reinvented week to week — built for the experience rather than a finished artifact — so the timeline is approximate.

## 🎯 The benefit for my own sake

> *"A constant practice in separation of concerns and how much should be declarative. For any configuration I come up with or read about, I can always think of a different way to do it within the same framework — which I wish wasn't so flexible sometimes."*

## 📓 Who wrote what

Generated prose rarely captures how I actually speak or write, so the distinction is explicit:

- **Block quotes** are dictated or typed by me (trimmed only for spoken filler).
- **Standard prose and tables** are drafted with language models and steered, edited, or discarded by me.
- **Session telemetry** — actual subscription spend vs. per-token estimates, lineage counts, and a linguistic look at assistant flattery markers — lives in [`docs/archive/`](./).

And this isn't an exact version science. Sometimes I really don't, uh, feel the need to make the distinction, uh, if I feel the information is not personal in nature. And I use a lot of filler words when I speak on complex topics, which is difficult to read and kind of annoying to edit.

I'm also still struggling with how to contextualize all of this in the most accurate, honest sense — sticking myself out there as an example while framing the work in a way that doesn't mislead or overinflate to compensate for the impostor syndrome that sets in after a while.

## 🧠 What I took from it

> *"Managing user configs through Ansible impeded a lot of progress. Where I would otherwise make the customization change, reboot, and keep working, having to stop and attend to the Ansible piece is inefficient. It worked out here because learning and refining Ansible was the goal."*

> *"While it's inefficient for a personal toolset, for a public specialty distribution that one person largely maintains — something like AV Linux — managing it with a DevOps toolset would make it easier for other people to contribute. Otherwise, I'm not sure it's any better than anything else."*

> *"A lot of this was also to compensate for a lack of equipment to experiment on. With a cluster to work with, I would have focused on Kubernetes or cache clusters; without those resources, I improvised with the machines in front of me."*

The notes below aren't offered as best practices — they're patterns that kept coming up across [23 logged failures](../failure-points.md), generalized past my specific hardware:

- **One owner per resource.** Two roles templating the same file is an ordering race regardless of how clean each role looks in isolation.
- **Every guard needs an override.** Presence and pre-flight checks that block the migration meant to fix a broken state deadlock themselves unless an explicit bypass ships alongside them.
- **"Started" is not "usable".** Probing whether a binary or service exists catches half the failures; executing the capability and wiring the result to its consumer catches the rest.
- **Don't restart what the operator is standing on.** Kernel swap devices and active graphical seats don't forgive blind handler restarts; stage changes and defer to reboot or idle seats.
- **Equivalent spellings still break idempotency.** When a tool accepts `1`, `True`, and `yes` for the same setting, pick one representation and hold it.
- **Automation scope is part of configuration.** Commits, service restarts, and host mutations require explicit human gates whether triggered by a script or an agent.

To establish a baseline for generated task code rather than guessing at sprawl, all 131 task files are scored statically in [`ansible-metrics-readability.csv`](../../ansible-metrics-readability.csv) (notes in [`complexity-ledger.md`](complexity-ledger.md)).

## ❓ Still open

There is no clean final answer to most of these — the tradeoffs are fractal:

- **Ansible vs. `yadm` vs. Nix-style declarative systems.** Each solves one layer cleanly and creates friction in the next.
- **Pull vs. local push.** `ansible-pull` buys very little over a boot script that clones the repository and runs locally, and gets awkward when a host isn't already in inventory.
- **Image-based Fedora (`bootc`).** Worth returning to once pieces like `/home` mapping to `/var/home` are sorted out across user tooling.
- **End state.** Once this project has served its purpose, the practical move is retiring this repository in favor of plain dotfiles on top of an image-based Fedora `bootc` base.
