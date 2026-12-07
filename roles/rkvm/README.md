# `roles/rkvm`

Installs and configures [rkvm](https://github.com/htrefil/rkvm) (Rust KVM) in `server` or `client` mode on Fedora/RedHat workstations.

## Prerequisites

- **COPR Repository**: `rkvm-server`, `rkvm-client`, and `rkvm-certificate-gen` RPM packages are provided by the `b08x/syncopated` COPR repository. The role enables this repository automatically when `rkvm_copr_enabled: true`.
- **Root Privileges**: Managing `/etc/rkvm`, `firewalld`, and system `systemd` units requires root (`become: true`).
- **Shared Password**: `rkvm_password` must be non-empty whenever `rkvm_mode` is `server` or `client`. `inventory/host_vars/gir.yml` and `inventory/host_vars/soundbot.yml` default to `rkvm_password: "{{ vault_rkvm_password | default('CHANGE_ME_STRONG_SHARED_PASSWORD') }}"` — provide `vault_rkvm_password` via `ansible-vault` or `-e vault_rkvm_password=...` before running live deployments on `gir` and `soundbot`.

## Safety Warning: Input Lockout Test

`rkvm-server` grabs keyboard and mouse input devices on startup. Before enabling and starting `rkvm-server.service` on a live workstation, test your `/etc/rkvm/server.toml` safely with a 15-second automatic shutdown:

```bash
sudo rkvm-server /etc/rkvm/server.toml --shutdown-after 15
```

If input is unexpectedly locked out, the process exits automatically after 15 seconds.

## Role Variables

| Variable | Default | Description |
| --- | --- | --- |
| `rkvm_mode` | `"none"` | Operating mode: `none`, `server`, or `client`. |
| `rkvm_assert_enabled` | `true` | Run pre-flight platform, privilege, and config assertions. |
| `rkvm_copr_enabled` | `true` | Enable `rkvm_copr_repo` before package installation. |
| `rkvm_copr_repo` | `"b08x/syncopated"` | COPR repository slug providing `rkvm-*` RPMs. |
| `rkvm_install_cert_gen` | `false` | Install `rkvm-certificate-gen` alongside the mode package. |
| `rkvm_listen_address` | `"0.0.0.0"` | Bind address for `rkvm-server`. |
| `rkvm_listen_port` | `5258` | TCP port for `rkvm-server` and `rkvm-client`. |
| `rkvm_server_host` | `""` | Server IP or hostname (required in `client` mode). |
| `rkvm_password` | `""` | Shared authentication password (required when active). |
| `rkvm_switch_keys` | `["LeftCtrl", "LeftAlt"]` | Key combination to switch input between hosts. |
| `rkvm_output_mode` | `"uinput"` | Virtual input output backend for `rkvm-client`. |
| `rkvm_tls_enabled` | `false` | Enable TLS encryption (disabled by default for trusted LAN). |
| `rkvm_tls_cert_path` | `"/etc/rkvm/cert.pem"` | Path to TLS certificate file on disk. |
| `rkvm_tls_key_path` | `"/etc/rkvm/key.pem"` | Path to TLS private key file on disk (`server` mode). |
| `rkvm_firewall_enabled` | `true` | Open `{{ rkvm_listen_port }}/tcp` (`5258/tcp`) in `firewalld` on server. |
| `rkvm_service_enabled` | `true` | Enable `rkvm-server` or `rkvm-client` systemd unit at boot. |
| `rkvm_service_state` | `"started"` | Desired systemd service state (`started` or `stopped`). |
| `rkvm_force_reconfigure` | `false` | Force service restart even when config files are unchanged. |

## Firewall & Optional TLS

- **Firewalld**: In `server` mode with `rkvm_firewall_enabled: true`, the role opens `5258/tcp` (or `{{ rkvm_listen_port }}/tcp`) permanently and immediately via `ansible.posix.firewalld`.
- **Optional TLS**: TLS is disabled by default (`rkvm_tls_enabled: false`) for password-authenticated use on a trusted LAN. When `rkvm_tls_enabled: true`, the role verifies that `rkvm_tls_cert_path` (and `rkvm_tls_key_path` on the server) exist before templating `/etc/rkvm/server.toml` or `/etc/rkvm/client.toml`.

## Example Usage

See [`inventory/host_vars/rkvm-server.yml.example`](../../inventory/host_vars/rkvm-server.yml.example) and [`inventory/host_vars/rkvm-client.yml.example`](../../inventory/host_vars/rkvm-client.yml.example).

```bash
# Syntax and pre-flight assertion check
ansible-playbook playbooks/rkvm.yml --syntax-check
ansible-playbook playbooks/rkvm.yml --tags assert --check -i inventory/hosts.yml --limit gir,soundbot

# Live deployment supplying vault_rkvm_password
ansible-playbook playbooks/rkvm.yml -i inventory/hosts.yml --limit gir,soundbot -e vault_rkvm_password="<your-strong-shared-password>"
```
