# Quick Start: Two Commands to Converge

Ah, the classic sysadmin's journey:

1. **Denial**: "I'll just manually configure this one machine"
2. **Anger**: "Why does every machine drift differently?!"
3. **Bargaining**: "Maybe I can copy-paste my dotfiles this time..."
4. **Depression**: Staring at three machines with three different states at 3 AM
5. **Acceptance**: Realizing you need declarative convergence
6. **This Repository**: Where we automate all the things you should have automated yesterday

> *"Idempotency is just a suggestion until you run the same playbook twice. Then it becomes something to do."*

## 1. Validate Everything First (Touch Nothing)

Validate preconditions across the entire workstation inventory in under one second without mutating host state:

```bash
# Sub-second fail-fast precondition validation (dry-run check mode)
ansible-playbook playbooks/workstation.yml --tags assert --check
```

## 2. Converge the Workstation

Once assertions pass, converge the workstation to declared state:

```bash
# Full workstation convergence
ansible-playbook -K playbooks/workstation.yml
```

## 3. Or Let the Machine Converge Itself (Pull-Based)

For local bare-metal provisioning or cloud-init bootstrap without an external control node:

```bash
# Converge privileged system configuration
sudo ansible-pull -U https://github.com/b08x/workstation.git --tags system local.yml

# Converge unprivileged user environment
ansible-pull -U https://github.com/b08x/workstation.git --tags user local.yml
```

Specific subsystems can be filtered cleanly using primary functional tags:
`--tags repos`, `--tags cis`, `--tags tuning`, `--tags gpu`, `--tags networking`,
`--tags containerd`, `--tags libvirt`, `--tags theme`, `--tags gnome`, `--tags cosmic`,
`--tags sway`, `--tags tools`, `--tags user`.
