# Ansible Role: sway

Standalone Sway Wayland window manager role for Fedora and Enterprise Linux workstations, featuring the **Aphelion Systems Engineering Theme** (adapted from `elenapan/dotfiles`). Provisions Sway / SwayFX, an interactive Eww widget suite with backend systems telemetry (containers, KVM, GPU/VRAM, host metrics), companion terminals (Foot, Kitty), Rofi-wayland launcher, Waybar fallback, greetd display manager, session environment variables, and modular user configuration.

---

## Architecture & Layering

The `sway` role establishes an opinionated, high-performance Wayland environment tailored for systems engineers. It coordinates repository enablement, package installation, display manager handoff, session lifecycle via `systemd --user`, and modular user configuration.

```
+--------------------------------------------------------------------------+
|                     User Compositor Configuration                        |
|       ~/.config/sway/config (Modular includes: 00-globals -> 10-autostart)|
|       ~/.config/sway/scripts/ (smart-split, move-to-edge, scratchpad)     |
+--------------------------------------------------------------------------+
                                    |
                                    v
+--------------------------------------------------------------------------+
|                     Widgets, Theming & Companions                        |
|       Eww Widgets: bottom-bar, workspaces, powermenu, telemetry sidebar   |
|       Telemetry Daemons: containers (Podman/Docker), KVM, GPU/DRM, host  |
|       NetworkManager (nmcli), WirePlumber (wpctl)                        |
|       Terminals: Foot (foot.ini), Kitty (kitty.conf, colors.conf)        |
|       Launcher: Rofi-wayland (config.rasi, colors.rasi)                  |
|       Fallback Bar: Waybar (config, style.css)                           |
+--------------------------------------------------------------------------+
                                    |
                                    v
+--------------------------------------------------------------------------+
|                     Session Lifecycle & Services                         |
|       ~/.config/systemd/user/ (eww.service, sway-telemetry.service)      |
|       Integrated with sway-session.target & graphical-session.target     |
|       /etc/greetd/config.toml (tuigreet -> start-sway)                   |
|       /etc/sway/environment, ~/.config/sway/environment                  |
+--------------------------------------------------------------------------+
                                    |
                                    v
+--------------------------------------------------------------------------+
|                     Compositor Packages & Repositories                   |
|       COPR: copr:copr.fedorainfracloud.org:b08x:syncopated (Fedora)      |
|       Dual-track: SwayFX (rounded corners, shadows, blur) vs Sway        |
|       foot, kitty, eww, waybar, rofi-wayland, kanshi, mako, fonts        |
+--------------------------------------------------------------------------+
                                    |
                                    v
+--------------------------------------------------------------------------+
|                     Host Operating System & Kernel                       |
|       Fedora 40+, AlmaLinux 9/10, Rocky Linux 9/10, systemd, DNF         |
+--------------------------------------------------------------------------+
```

### Design Patterns Implemented

1. **Task Dispatcher Pattern**: `tasks/main.yml` acts as dispatcher routing to subtask files (`assert.yml`, `packages.yml`, `greetd.yml`, `environment.yml`, `config.yml`, `systemd.yml`).
2. **Pre-flight Assertion Pattern**: `tasks/assert.yml` validates OS family (RedHat), platform versions, DNF package manager, effective root UID (`_sway_effective_uid`), required user facts (`user.name`, `user.home`), valid `sway_compositor` (`swayfx`, `sway`), valid `sway_bar_engine` (`waybar`, `eww`), EL platform constraints, and a bundled `sway_theme`.
3. **Backup-on-Write Pattern**: All configuration files (`/etc/greetd/config.toml`, `/etc/sway/environment`, `~/.config/sway/config`, `~/.config/sway/config.d/*.conf`, `~/.config/eww/*`, `~/.config/systemd/user/*.service`) set `backup: true`.
4. **Tag-as-Select Pattern**: Role tasks carry `sway` and granular tags (`packages`, `greetd`, `environment`, `config`, `eww`, `apps`, `systemd`, `assert`).
5. **Idempotency Overrides**: Supports `sway_force_install` override variable.
6. **Private Fact Scoping**: Registered and internal facts use private role prefix `_sway_*` (distro package maps use `_sway_distro_*`).

---

## Modular Configuration Structure

User Sway configurations are split into modular files under `~/.config/sway/config.d/`, included by `~/.config/sway/config`:

| File | Purpose |
|---|---|
| `00-globals.conf` | Modifiers, default applications (`$term`, `$menu`), and workspace definitions. |
| `01-colors.conf` | Selected color palette (`$xbg`, `$xfg`, `$x0`–`$x15`) and window decoration borders. |
| `02-appearance.conf` | Gaps (`inner 8`, `outer 4`), pixel borders (2px), and SwayFX effects (corner radius, blur, shadows). |
| `03-output.conf` | Wallpaper solid background and per-app max render times for responsive input. |
| `04-input.conf` | Keyboard options (`ctrl:nocaps`, repeat rates), touchpad tap/scroll, and pointer sensitivity. |
| `05-idle.conf` | Screen locking (300s) and display DPMS power off (600s) via `swayidle` and `swaylock`. |
| `06-modes.conf` | Modal controls for window resizing and moving containers to edges or workspaces. |
| `07-keys.conf` | Keybindings for tiling, smart splits, scratchpads, focus, and workspace switching. |
| `08-rules.conf` | Window rules for dialogs, scratchpads, floating volume/audio controls, and PiP. |
| `09-eww.conf` | Eww widget keybindings (sidebar, powermenu) and powermenu modal controls. |
| `10-autostart.conf` | Session initialization (DBus environment update) and bar engine dispatch (Eww vs Waybar). |

---

## Eww Widget Suite & Systems Engineering Telemetry

When `sway_bar_engine: "eww"`, the role installs and configures an Eww widget system styled with the active `sway_theme` (default `"aphelion"`):

- **Bottom Dock Bar (`bottom-bar.yuck`)**: Minimalist status bar displaying active workspace buttons, current window title, clock, network status (`nmcli`), audio volume (`wpctl`), and toggle buttons.
- **Systems Telemetry Sidebar (`sidebar.yuck`)**: Slide-out pane dedicated to systems engineering observability:
  - **Containers**: Active Podman or Docker container counts and health status (`containers-status`).
  - **Virtual Machines**: Active KVM / libvirt domain counts via `virsh` (`kvm-status`).
  - **GPU & Acceleration**: GPU utilization and VRAM usage via `nvidia-smi` or DRM sysfs (`gpu-status`).
  - **Host Health**: 1/5/15 min load averages, RAM percentage, and failed systemd units (`system-metrics`).
- **Interactive Powermenu (`powermenu.yuck`)**: Overlay modal providing Lock (`swaylock`), Suspend, Reboot, and Power Off actions with escape key handling.
- **Fail-Safe Telemetry Daemons**: Telemetry scripts under `~/.config/eww/scripts/daemons/` return clean JSON and exit `0` even when virtualization, containers, or dedicated GPUs are absent.

---

## Theming & Application Integration

Set `sway_theme` in inventory to select a palette from `vars/themes/`. The default is
`aphelion`. Other choices are `catppuccin-frappe`, `catppuccin-latte`, `catppuccin-macchiato`,
`catppuccin-mocha`, `dracula`, `matcha-blue`, `matcha-green`, `matcha-leaf`, `matcha-red`,
and `nordic-bluish-accent`.

Provisioning renders Sway borders, wallpaper and lock colors, the selected bar, Foot, Kitty,
Rofi, Mako, GTK 2/3/4 and Kvantum from the same palette. Inventory overrides take precedence
over the toolkit and font settings in the palette. Sway applies the GTK, icon, cursor, font
and color-scheme settings through `gsettings` at session startup and reload. Custom toolkit
themes and fonts must be available on the workstation.

```yaml
sway_theme: catppuccin-latte
sway_gui_font: "Cantarell 11"
sway_term_font_size: 12
```

---

## systemd User Service Lifecycle

Session daemons are managed via `systemd --user` units linked to `sway-session.target` (provided by `sway-systemd`):

- `eww.service`: Launches `/usr/bin/eww daemon --no-daemonize` on login and reloads via `eww reload`.
- `sway-telemetry.service`: Runs the background systems telemetry polling daemon.

Units cleanly start when Sway initializes and terminate automatically upon session logout.

---

## Requirements

- **Ansible Core**: `>= 2.14`
- **Target OS**: Fedora 40+, AlmaLinux 9/10, Rocky Linux 9/10, CentOS Stream 9/10.
- **Privileges**: Root access via `become: true` for packages, greetd, and repository setup.
- **Variables**: Tier 1 host variable `user.name` and optional `user.home` must be defined.

---

## Role Variables

### Tier 1 Variables (Host / Global Scope)

| Variable | Type | Description |
|---|---|---|
| `user.name` | `string` | Primary workstation user account name. |
| `user.home` | `string` | Primary workstation user home directory (defaults to `/home/{{ user.name }}`). |
| `desktop_environment` | `string` | Desktop environment selector (`none`, `gnome`, `cosmic`, `sway`). |

### Tier 2 Variables (Role Defaults in `defaults/main.yml`)

| Variable | Default | Description |
|---|---|---|
| `sway_assert_enabled` | `true` | Gate execution of pre-flight assertion tasks. |
| `sway_force_install` | `false` | Force reinstall packages even if present. |
| `sway_mod` | `"Mod4"` | Sway modifier key (`Mod4` = Super / Logo). |
| `sway_terminal` | `"foot"` | Default terminal emulator binary. |
| `sway_menu` | `"rofi -show drun"` | Application launcher command. |
| `sway_app_grid_enabled` | `false` | Use the multi-column Rofi `app-grid.rasi` theme for the Sway `$menu` keybinding. |
| `sway_font` | `"pango:monospace 10"` | Font specification for window borders and UI. |
| `sway_compositor` | `"swayfx"` (Fedora) / `"sway"` (EL) | Active compositor (`swayfx` or `sway`). |
| `sway_bar_engine` | `"waybar"` | Active bar engine (`waybar` or `eww`). |
| `sway_theme` | `"aphelion"` | Palette name under `vars/themes/`. |
| `sway_gtk_theme` | `""` | GTK theme override. |
| `sway_icon_theme` | `""` | Icon theme override. |
| `sway_cursor_theme` | `""` | Cursor theme override. |
| `sway_kvantum_theme` | `""` | Kvantum theme override. |
| `sway_gui_font` | `""` | GUI font description including size. |
| `sway_term_font` | `""` | Terminal and launcher font family. |
| `sway_term_font_size` | `10` | Terminal and launcher size in points. |
| `sway_fx_blur` | `false` | Enable SwayFX background blur effect. |
| `sway_fx_shadows` | `true` | Enable SwayFX drop shadows on windows and UI popups. |
| `sway_fx_corner_radius` | `10` | Corner radius in pixels for rounded window corners. |
| `sway_install_companions` | `true` | Install Waybar, Kanshi, Rofi-wayland, Mako. |
| `sway_install_tools` | `true` | Install grim, slurp, wl-clipboard, pavucontrol, playerctl, etc. |
| `sway_install_greetd` | `true` | Install greetd and tuigreet packages. |
| `sway_manage_display_manager` | `true` | Configure greetd and disable conflicting display managers (GDM). |
| `sway_manage_environment` | `true` | Deploy session environment files. |
| `sway_conflicting_display_managers` | `["gdm", "cosmic-greeter", "sddm", "lightdm"]` | Display manager services to stop and disable when greetd is enabled. |
| `sway_journald_logging` | `true` | Wrap Sway launch command in `systemd-cat` to forward stdout/stderr to `systemd-journald`. |
| `sway_journald_identifier` | `"sway"` | Syslog/journald identifier passed to `systemd-cat --identifier=...` (queryable via `journalctl -t <id>`). |
| `sway_debug_logging` | `false` | Pass `--debug` to `sway` for verbose compositor/wlroots diagnostics. |
| `sway_greetd_command` | `"tuigreet --time --remember --remember-user-session --cmd 'systemd-cat --identifier=sway sway'"` | Greeter command for `greetd` (composed from `sway_journald_logging`, `sway_journald_identifier`, and `sway_debug_logging`). |
| `sway_greetd_user` | `"greetd"` | Daemon user for greetd. |
| `sway_greetd_vt` | `1` | Virtual terminal for greetd greeter. |
| `sway_environment_vars` | *(dict)* | Environment key-value mapping for Wayland sessions. |
| `sway_volume_step` | `5` | Volume adjustment step percentage for WirePlumber bindings. |
| `sway_volume_limit` | `"1.0"` | Maximum volume limit passed to WirePlumber volume helper. |
| `sway_volume_helper_path` | `"{{ user.home \| default('/home/' ~ user.name) }}/.local/bin/volume-helper"` | Destination path for WirePlumber volume helper script. |
| `sway_config_custom_includes` | `[]` | List of optional glob paths for custom Sway includes. |
| `sway_extra_config` | `""` | Extra configuration appended to `~/.config/sway/config`. |
| `sway_ssh_agent_enabled` | `true` | Enable and (when a user systemd runtime bus is active) start the configured SSH agent systemd user socket. |
| `sway_ssh_agent_socket` | `"gcr-ssh-agent.socket"` | Systemd user socket unit name to enable for `user.name`. |

---

## Example Playbook

```yaml
- name: Provision Sway Workstation
  hosts: workstations
  become: true
  roles:
    - role: sway
      when: desktop_environment | default('none') == 'sway'
      tags: ["sway", "desktop", "system"]
```

---

## Tags

| Tag | Purpose |
|---|---|
| `sway` | Executes all tasks in the sway role. |
| `assert` | Executes pre-flight assertion validation. |
| `packages` | Installs compositor and companion RPM packages. |
| `greetd` | Configures greetd display manager and services. |
| `environment` | Configures Wayland session environment files. |
| `config` | Generates user Sway configuration and directories. |
| `eww` | Configures Eww widgets, templates, and telemetry daemons. |
| `apps` | Deploys terminal (Foot, Kitty), Rofi, and Waybar configurations. |
| `systemd` | Deploys user session systemd services. |
