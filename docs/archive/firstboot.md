# Firstboot: How a Fresh Machine Converges Itself

```
[ Fresh host: OS installed, booted to multi-user.target ]
       │
       ▼ (first console login on tty1)
[ /usr/local/bin/syncopated-firstboot runs ]
       │  - Network wait & DNF system upgrade
       │  - sudo ansible-pull -U <repo> --tags system local.yml
       │  - Hardware auto-detection & toolchain installation
       │  - Sets default target: graphical.target
       │  - Drops checkpoint: ~/.initial-firstboot
       ▼ (reboot)
[ Converged workstation ]
```

1. **Console firstboot**: On first console login on `tty1`, `/usr/local/bin/syncopated-firstboot` (deployed by `roles/user`) executes `local.yml` via `ansible-pull`, which acts as the sole authorized writer of `~/.initial-firstboot` in the primary user's home directory.
2. **The Pristine Checkpoint Barrier**: The presence of `~/.initial-firstboot` locks provisioning. Subsequent boots skip system provisioning. That checkpoint is a root-owned (`root:root 0644`) marker file stat-checked by non-root console login scripts without requiring sudo escalation, with exactly one writer (`roles/user/tasks/firstboot.yml`).

System initialization is consolidated under single-role ownership in `roles/user` (ADR-5, ADR-6). The role deploys the firstboot suite (`syncopated-firstboot`, `syncopated-toolchains`, autostart launchers, and profile scripts).
