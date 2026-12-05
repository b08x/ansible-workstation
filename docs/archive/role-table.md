# Role Matrix & Companion Repositories

| Role | Purpose | Distribution Support | Fail-Fast Pre-Flight Assertions |
| :----- | :-------- | :--------------------- | :-------------------------------- |
| [roles/cis](../../roles/cis/) | CIS Level 2 hardening: auditd, sshd, crypto policies, PAM/limits, security packages | Fedora 44, AlmaLinux 10, Rocky Linux 10 | OS family, package manager (`dnf`/`dnf5`), effective root (`id -u == 0`) |
| [roles/tuning](../../roles/tuning/README.md) | Low-latency audio, ZRAM swap generation, sysctl, cpupower drop-ins | Fedora 44, AlmaLinux 10, Rocky Linux 10 | Effective root, init system (`systemd`), hardware memory checks |
| [roles/networking](../../roles/networking/README.md) | NetworkManager profiles, DNS, interface bindings, firewall baseline | Fedora 44, AlmaLinux 10, Rocky Linux 10 | NetworkManager presence, firewall state |
| [roles/containerd](../../roles/containerd/README.md) | Container runtime engines (`podman`, `docker`, `none`), nerdctl | Fedora 44, AlmaLinux 10, Rocky Linux 10 | Kernel namespace support, subuid/subgid allocation |
| [roles/libvirt](../../roles/libvirt/README.md) | KVM/QEMU virtualization, daemon security, virtual bridges, storage pools | Fedora 44, AlmaLinux 10, Rocky Linux 10 | Hardware virtualization (`/dev/kvm`), libvirt group |
| [roles/theme](../../roles/theme/README.md) | Shared wallpapers, GTK/icon themes, cursor, font baselines | Fedora 44, AlmaLinux 10, Rocky Linux 10 | Graphical target verification, effective root (`id -u == 0`) |
| [roles/gnome](../../roles/gnome/README.md) | GNOME desktop core stack, GDM display manager, seat-safe handlers | Fedora 44, AlmaLinux 10, Rocky Linux 10 | Graphical target verification, seat-session query |
| [roles/cosmic](../../roles/cosmic/README.md) | COSMIC desktop environment, `cosmic-greeter`, skeleton seeding | Fedora 44, AlmaLinux 10, Rocky Linux 10 | Graphical target verification, seat-session query |
| [roles/sway](../../roles/sway/README.md) | Sway / SwayFX compositor, Waybar / Eww bar engine, input/output config | Fedora 44, AlmaLinux 10, Rocky Linux 10 | Graphical target verification, effective root (`id -u == 0`) |
| [roles/gpu](../../roles/gpu/README.md) | Optional hardware acceleration: Intel oneAPI/SYCL and NVIDIA CUDA stacks | Fedora 44, AlmaLinux 10, Rocky Linux 10 | PCI device detection (`0x10de`, `0x8086`), driver compiler check |
| [roles/tools](../../roles/tools/README.md) | Developer utilities, CLI tools, IDEs, input-remapper | Fedora 44, AlmaLinux 10, Rocky Linux 10 | Package availability, target architecture (`x86_64`) |
| [roles/user](../../roles/user/README.md) | Unprivileged user space: uv Python, bun, go, cargo, firstboot suite deployment | Fedora 44, AlmaLinux 10, Rocky Linux 10 | User existence, Tier 1 identity preconditions (`user.name`, `user.home`) |
| [roles/nas](../../roles/nas/README.md) | Storage protocols: NFSv4, Samba, Rsync, localized firewall rules | Fedora 44, AlmaLinux 10, Rocky Linux 10 | Export directories existence, storage mount points |
| [roles/tts](../../roles/tts/README.md) | Local text-to-speech engine: Whisper / Piper audio pipelines | Fedora 44, AlmaLinux 10, Rocky Linux 10 | Audio subsystem, python virtualenv environment |

## Companion Repositories

| Repository | Purpose | Pipeline Status |
| :----------- | :-------- | :---------------- |
| [osbuild](https://gitlab.com/syncopatedX/osbuild) | Declarative image composition: ISO, appliance, disk images, realtime progress TUI | ISO pipeline functional; bootc pipeline in progress |
| [rpmbuild](https://gitlab.com/syncopatedX/rpmbuild) | Native RPM packaging: rpm_dev role, mock build chroots | Maintained |
| [llmops](https://gitlab.com/syncopatedX/llmops) | LLM telemetry and remediation: Dify, Langfuse, Hermes, Ollama | Maintained |
