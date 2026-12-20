# Ansible Role: sway

Standalone Sway Wayland window manager role for Fedora and Enterprise Linux workstations, featuring the **Aphelion Systems Engineering Theme** (adapted from `elenapan/dotfiles`). Provisions Sway / SwayFX, an interactive Eww bar and overlay suite (quick-settings sidebar, multi-monitor layout modal, searchable hotkeys cheat sheet, runtime theme & font chooser, screen capture/recording, dictation sidebar, AI usage & battery status, powermenu), companion terminals (Kitty, Foot), Rofi launcher (list or 4×3 app-grid), Waybar fallback, greetd display manager, session environment variables, and modular user configuration.

![SwayFX Desktop & Eww Bottom Bar](docs/images/sway-desktop-overview.png)

---

## Architecture & Layering

The `sway` role establishes an opinionated, high-performance Wayland environment tailored for systems engineers. It coordinates repository enablement, package installation, display manager handoff, session lifecycle via `systemd --user`, and modular user configuration.

```
+--------------------------------------------------------------------------+
|                     User Compositor Configuration                        |
|       ~/.config/sway/config (Modular includes: 00-globals -> 90-bar)     |
|       ~/.config/sway/outputs/*.conf (Per-output & layout overrides)      |
|       ~/.config/sway/scripts/ (smart-split, move-to-edge, scratchpad)     |
+--------------------------------------------------------------------------+
                                    |
                                    v
+--------------------------------------------------------------------------+
|                     Widgets, Theming & Companions                        |
|       Eww Suite: bottom-bar, sidebar, outputs-layout, hotkeys,           |
|                  theme-chooser, dictation-sidebar, system-status,        |
|                  ai-usage, powermenu, calendar, audio, network           |
|       Runtime Themes: ~/.local/share/sway-themes/ (30 palettes + fonts)  |
|       Terminals: Kitty (kitty.conf, current-theme.conf), Foot (foot.ini) |
|       Launcher: Rofi (config.rasi, app-grid.rasi, colors.rasi)           |
|       Fallback Bar: Waybar (config, style.css)                           |
|       Helpers: ~/.local/bin/xdg-defaults, layered-include, volume-helper |
+--------------------------------------------------------------------------+
                                    |
                                    v
+--------------------------------------------------------------------------+
|                     Session Lifecycle & Services                         |
|       ~/.config/systemd/user/ (eww, sway-telemetry, kanshi)              |
|       gcr-ssh-agent.socket, sway-session.target & graphical-session      |
|       /etc/greetd/config.toml (tuigreet -> start-sway)                   |
|       /etc/sway/environment, ~/.config/sway/environment                  |
+--------------------------------------------------------------------------+
                                    |
                                    v
+--------------------------------------------------------------------------+
|                     Compositor Packages & Repositories                   |
|       COPR: copr:copr.fedorainfracloud.org:b08x:syncopated (Fedora)      |
|       Dual-track: SwayFX (rounded corners, shadows, blur) vs Sway        |
|       kitty, foot, eww, waybar, rofi / rofi-wayland, kanshi, mako,       |
|       grim, slurp, wf-recorder, gum, Flatpak pwvucontrol (Fedora)        |
+--------------------------------------------------------------------------+
                                    |
                                    v
+--------------------------------------------------------------------------+
|                     Host Operating System & Kernel                       |
|       Fedora 40+, AlmaLinux 9/10, Rocky Linux 9/10, systemd, DNF         |
+--------------------------------------------------------------------------+
```

### Design Patterns Implemented

1. **Task Dispatcher Pattern**: `tasks/main.yml` routes to `assert.yml`, `assert_config.yml`, `packages.yml`, `greetd.yml`, `environment.yml`, `config.yml` (which imports `config_sway.yml`, `config_eww.yml`, `config_eww_scripts.yml`, `config_apps.yml`, `config_toolkits.yml`, `config_themes.yml`), and `systemd.yml`.
2. **Pre-flight Assertion Pattern**: `tasks/assert.yml` and `tasks/assert_config.yml` validate OS family (`RedHat`), platform versions, DNF package manager, effective root UID (`_sway_effective_uid`), required user facts (`user.name`, `user.home`), valid `sway_compositor` (`swayfx`, `sway`), valid `sway_bar_engine` (`waybar`, `eww`), EL platform constraints, and theme/display manager configuration.
3. **Backup-on-Write Pattern**: Managed configs (`/etc/greetd/config.toml`, `/etc/sway/environment`, `~/.config/sway/config`, `~/.config/sway/config.d/*.conf`, `~/.config/eww/*`, companion terminal/rofi/waybar configs) set `backup: true`; `systemd --user` unit templates, `60-bindings-volume.conf`, `volume-helper`, and `sway-themes` bundles are rendered directly.
4. **Tag-as-Select Pattern**: Role tasks carry `sway` alongside granular domain tags (`assert`, `packages`, `greetd`, `environment`, `config`, `themes`, `eww`, `scripts`, `apps`, `systemd`, etc.).
5. **Idempotency Overrides**: Uses desired-state package installation and non-destructive `lineinfile`/`blockinfile` Kitty font & theme injection.
6. **Private Fact Scoping**: Registered and internal facts use the private role prefix `_sway_*` (distro package maps use `_sway_distro_*`).

---

## Modular Configuration Structure

User Sway configurations are split into modular files under `~/.config/sway/config.d/`, included by `~/.config/sway/config`:

| File | Purpose |
|---|---|
| `00-globals.conf` | Modifiers, default applications (`$term`, `$menu`), and workspace definitions. |
| `01-colors.conf` | Selected color palette (`$xbg`, `$xfg`, `$x0`–`$x15`) and window decoration borders. |
| `02-appearance.conf` | Gaps (`inner 4`, `outer 2`), pixel borders (`1px`), and SwayFX effects (corner radius, blur, shadows). |
| `03-output.conf` | Solid background color, `sway_workspace_output_map`, laptop lid switch (`eDP-1`), and `outputs/*.conf` includes. |
| `04-input.conf` | Keyboard options (`ctrl:nocaps`, `xkb_numlock enabled`, repeat rates), touchpad tap/scroll, and pointer sensitivity. |
| `05-idle.conf` | Screen locking and display DPMS power off via `scripts/idle-launch` (`sway_idle_lock_timeout`, `sway_idle_dpms_timeout`). |
| `06-modes.conf` | Modal controls for window resizing and moving containers to edges or workspaces. |
| `07-keys.conf` | Keybindings for tiling, smart splits, scratchpads, focus, `F1` / `$mod+q` kill, and workspace switching. |
| `08-rules.conf` | Window rules for dialogs, scratchpads, floating `blueman`/`handy`/Whisp/audio controls, PiP, and per-app max render times. |
| `09-eww.conf` | Eww overlay bindings (`$mod+Tab` sidebar, `$mod+Shift+d` displays, `$mod+slash` hotkeys, `$mod+t` theme chooser, `$mod+Shift+e` powermenu, `$mod+grave` mode indicator) and Waybar fallback. |
| `10-autostart.conf` | Session initialization (DBus environment, `wait-sni-ready`, `sway-xdg-autostart.target`, `gsettings` sync) and bar engine dispatch. |
| `60-bindings-volume.conf` | Hardware volume/mute keybindings routed through `sway_volume_helper_path`. |
| `90-bar.conf` | Overrides distro default `bar` block when `sway_bar_engine == 'eww'`. |

---

## Eww Widget Suite & Overlays

When `sway_bar_engine: "eww"`, the role installs and configures an Eww bar and overlay suite styled with the active `sway_theme` (default `"aphelion"`). Overlays are managed by `~/.config/eww/scripts/manage` (`init`, `show`, `hide`, `toggle`, `close-all`) with focused-output placement and single-overlay mutual exclusion over a fullscreen `overlay-backdrop`.

### Persistent Bar & Core Overlays

- **Bottom Dock Bar (`bottom-bar.yuck.j2`)**: Distro menu button (`sway_eww_menu_icon` → `$menu`), workspace switcher, clock/date button (`calendar-popup`), `systray` (auto-hidden during screen recording), screenshot & recorder pills, speaker & mic audio pills (`audio-popup`), idle-inhibit toggle (`idle-toggle`), conditional dictation button, system-status button, and sidebar trigger.
- **System Controls Sidebar (`windows/sidebar.yuck`, `$mod+Tab`)**: Right-hand quick-settings pane with tiles for Network, Bluetooth (`blueman-manager`), Displays (`outputs-layout`), Audio (`audio-popup`), Screenshot, and Recorder, plus Speaker/Mic/Brightness sliders and Powermenu button.
- **System Status & AI Usage (`windows/system-status-sidebar.yuck`, `windows/ai-usage.yuck`)**: Bottom-right overlay displaying battery status and quota/usage meters across Antigravity CLI, Codex CLI, Mistral Vibe, and OpenRouter.
- **Interactive Powermenu (`windows/powermenu.yuck`, `$mod+Shift+e`)**: Overlay modal providing Lock (`swaylock`), Log Out (`swaymsg exit`), Suspend, Reboot, and Power Off actions with escape key handling.

![Eww System Controls Sidebar](docs/images/sway-eww-sidebar.png)

![Eww System Status & AI Usage](docs/images/sway-eww-system-status.png)

![Eww Interactive Powermenu](docs/images/sway-eww-powermenu.png)

### Multi-Monitor Displays & Layout Modal (`windows/outputs.yuck`, `$mod+Shift+d`)

Tabbed modal (`Display Settings` and `Arrange Layout`) backed by `scripts/output-control` and `scripts/outputs-status`:
- **Display Settings**: Toggle outputs on/off, adjust scale, rotation, and mode/refresh rate, set primary output, and save/apply per-output `~/.config/sway/outputs/*.conf` files.
- **Arrange Layout**: Visual monitor preview canvas with presets (`Extend Right`, `Extend Left`, `Stack Above`, `Stack Below`, `Mirror`, `Primary Only`, `External Only`), directional nudging, `kanshi` profile export (`save-kanshi`), and hotplug auto-open toggle.

![Multi-Monitor Displays & Layout Modal](docs/images/sway-outputs-modal.png)

> **[Screencast Placeholder — Multi-Monitor Arrange Layout Modal]**
> *Suggested capture:* Short screencast opening `$mod+Shift+d`, switching between `Display Settings` and `Arrange Layout`, selecting a preset, and saving to `outputs/*.conf` / `kanshi`.
> <!-- ![Outputs Layout Modal](docs/images/sway-outputs-modal.gif) -->

### Searchable Hotkeys Cheat Sheet (`windows/hotkeys.yuck`, `$mod+slash`)

Split modal with an app rail on the left and live text filtering across actions and key chords on the right. Loads JSON definitions from `~/.config/eww/hotkeys.d/` (`10-sway.json`, `20-spf.json`, `40-kitty.json`, `60-micro.json`, `70-ranger.json`, `80-yazi.json`, plus `_template.json` for custom entries).

![Hotkeys Cheat Sheet](docs/images/sway-hotkeys.png)

### Screen Capture & Recording (`scripts/screen-capture.j2`, `Print` key)

- **Screenshots**: `grim` + `slurp` saves to `~/Images/Screenshots/` and copies PNG data to the Wayland clipboard with a foreground `wl-copy` process in its own transient systemd unit. The bottom-bar screenshot pill selects Region (left-click), Window (right-click), or All screens (middle-click); the `Print` key keeps the Rofi mode picker.
- **Screen Recording**: Edit-friendly constant-frame-rate `wf-recorder` capture (H.264 MKV or ProRes MOV via `sway_screen_capture_profile`, optional mic audio) saving to `~/Videos/Screencasts/`, with live duration/status pill in the bottom bar.

> **[Screencast Placeholder — Screen Capture & Recording Flow]**
> *Suggested capture:* Short clip triggering the screenshot/record picker from the bar pill or `Print`, showing region selection and the active recording indicator in `bottom-bar`.
> <!-- ![Screen Capture Flow](docs/images/sway-screen-capture.gif) -->

### Dictation Sidebar & Whisp Scratchpad (`windows/dictation-sidebar.yuck`)

When `sway_eww_dictation_paste_command` or `sway_eww_dictation_postprocess_command` is configured, the bottom bar exposes a dictation toggle button that opens `dictation-sidebar.yuck` for toggling live transcription (`paste`) and AI post-processing (`postprocess`) modes (integrated with Handy and Whisp floating/scratchpad rules).

![Eww Dictation Sidebar](docs/images/sway-eww-dictation.png)

---

## Theming, Runtime Theme Chooser & Rofi Integration

### Bundled Palettes (30 Themes)

Set `sway_theme` in inventory to select a static default palette from `roles/sway/vars/themes/` (default: `aphelion`):

- **Dark**: `0x96f`, `aphelion`, `ayu-dark`, `blood`, `catppuccin-frappe`, `catppuccin-macchiato`, `catppuccin-mocha`, `clinical-dark`, `dracula`, `everforest-dark-hard`, `everforest-dark-medium`, `gruvbox`, `gruvbox-dark-hard`, `hacks`, `kaolin`, `matcha-blue`, `matcha-green`, `matcha-leaf`, `matcha-red`, `monokai`, `nord`, `nordic-bluish-accent`, `onedark`, `poimandres`, `rose-pine`, `rose-pine-moon`, `sugarplum`, `tokyonight`.
- **Light**: `catppuccin-latte`, `rose-pine-dawn`.

Provisioning renders Sway borders, wallpaper and lock colors, the selected bar, Foot, Kitty, Rofi, Mako, GTK 2/3/4, and Kvantum from the chosen palette. Inventory overrides take precedence over palette defaults, and Sway syncs GTK, icon, cursor, font, and color-scheme settings via `gsettings` at startup and reload.

```yaml
sway_theme: clinical-dark
sway_gui_font: "Hack 10"
sway_term_font: "Hack"
sway_term_font_size: 10
```

### Runtime Theme & Font Chooser (`windows/theme-chooser.yuck`, `$mod+t`)

`tasks/config_themes.yml` aggregates all 30 palettes into `~/.local/share/sway-themes/themes.json` and pre-renders per-theme bundles (`meta.env`, `eww-colors.scss`, `kitty-theme.conf`, `rofi-colors.rasi`). At runtime, pressing `$mod+t` opens the **Theme & Font Chooser**:

- Browse theme swatch cards (Light/Dark badge + 8-color ANSI/accent strip).
- Step monospace font families discovered via `fc-list` and font sizes (`8pt`–`16pt`).
- Toggle target app groups (`Shell`, `Terminals`, `Toolkits`, `Browser`, `Editor/CLI`).
- Click **Apply** (`scripts/apply-theme`) to symlink-swap active theme files and live-reload:
  - **Shell**: Symlinks `eww-colors.scss` → `~/.config/eww/colors.scss` and `rofi-colors.rasi` → `~/.config/rofi/colors.rasi`, writes `~/.config/sway/config.d/99-font-override.conf`, and reloads Sway (`swaymsg reload`) and Eww (`eww reload`).
  - **Terminals**: Symlinks `kitty-theme.conf` → `~/.config/kitty/current-theme.conf`, writes `~/.config/kitty/font-override.conf` and `~/.config/foot/font-override.ini`, and sends `SIGUSR1` to Kitty.
  - **Toolkits**: Sources `meta.env` and updates `gsettings` (`color-scheme`, `gtk-theme`, `icon-theme`, `monospace-font-name`).
  - *(Note: `apply-theme` also includes hooks for `sway-colors.conf`, `waybar-colors.css`, `foot-colors.ini`, `mako-config`, and Browser/Editor bundles, skipping any bundle file not yet rendered in `config_themes.yml`.)*

![Runtime Theme & Font Chooser](docs/images/sway-theme-chooser.png)

> **[Screencast Placeholder — Runtime Theme & Font Chooser (`$mod+t`)]**
> *Suggested capture:* Short screencast opening `theme-chooser.yuck` with `$mod+t`, selecting a new theme and font size, clicking Apply, and showing Eww, Rofi, and Kitty update immediately.
> <!-- ![Runtime Theme & Font Chooser](docs/images/sway-theme-chooser.gif) -->

### Rofi List vs. App-Grid (`sway_app_grid_enabled`)

Both `~/.config/rofi/config.rasi` (vertical list) and `~/.config/rofi/app-grid.rasi` (4×3 icon grid, enabled when `sway_app_grid_enabled: true`) import `@theme "colors"` (`~/.config/rofi/colors.rasi`), including `@muted` for search placeholders, so runtime theme changes from the Eww theme chooser apply immediately to Rofi.

![Rofi Standard List](docs/images/sway-rofi-list.png)

![Rofi App-Grid](docs/images/sway-rofi-app-grid.png)

---

## Companion Utilities & Helpers

- **`~/.local/bin/xdg-defaults`**: Interactive `gum` + `xdg-mime` TUI for inspecting and setting default applications across 9 MIME categories (Browser, Terminal, File Manager, Editor, PDF, Images, Video, Audio, Email).
- **`~/.local/bin/layered-include`**: Helper script for layered include resolution on Fedora.
- **`~/.local/share/applications/micro.desktop`**: Desktop entry for the `micro` terminal editor.

---

## systemd User Service Lifecycle

Session daemons are managed via `systemd --user` units linked to `sway-session.target` (provided by `sway-systemd`):

- `eww.service` *(when `sway_bar_engine == 'eww'`)*: Launches `/usr/bin/eww daemon --no-daemonize` on login and reloads via `eww reload`.
- `sway-telemetry.service` *(when `sway_bar_engine == 'eww'`)*: Runs the background `system-metrics` polling script.
- `kanshi.service`: Enabled for dynamic output profile switching.
- `gcr-ssh-agent.socket` *(when `sway_ssh_agent_enabled: true`)*: Enabled and started for SSH key agent forwarding.

Units start when Sway initializes and terminate automatically upon session logout.

---

## Requirements

- **Ansible Core**: `>= 2.15.0`
- **Target OS**: Fedora 40+, AlmaLinux 9/10, Rocky Linux 9/10, CentOS Stream 9/10.
- **Privileges**: Root access via `become: true` for packages, greetd, and repository setup.
- **Variables**: Tier 1 host variables `user.name` and `user.home` must both be defined.

---

## Role Variables

### Tier 1 Variables (Host / Global Scope)

| Variable | Type | Description |
|---|---|---|
| `user.name` | `string` | Primary workstation user account name. |
| `user.home` | `string` | Primary workstation user home directory (required by `tasks/assert.yml`). |
| `desktop_environment` | `string` | Desktop environment selector (`none`, `gnome`, `cosmic`, `sway`). |

### Tier 2 Variables (Role Defaults in `defaults/main.yml`)

#### Core, Compositor & Launcher

| Variable | Default | Description |
|---|---|---|
| `sway_assert_enabled` | `true` | Gate execution of pre-flight assertion tasks. |
| `sway_mod` | `"Mod4"` | Sway modifier key (`Mod4` = Super / Logo). |
| `sway_terminal` | `"kitty"` | Default terminal emulator binary. |
| `sway_menu` | `"rofi -show drun"` | Fallback application launcher command when `sway_app_grid_enabled` is `false`. |
| `sway_app_grid_enabled` | `false` | Use the 4×3 Rofi `app-grid.rasi` theme for the Sway `$menu` keybinding. |
| `sway_menu_command` | *(computed)* | Effective `$menu` command (`app-grid.rasi` when `sway_app_grid_enabled`, else `sway_menu`). |
| `sway_font` | `"pango:monospace 10"` | Font specification for window borders and UI. |
| `sway_compositor` | `"swayfx"` (Fedora) / `"sway"` (EL) | Active compositor (`swayfx` or `sway`). |
| `sway_bar_engine` | `"waybar"` | Active bar engine (`waybar` or `eww`). |
| `sway_fx_blur` | `false` | Enable SwayFX background blur effect. |
| `sway_fx_shadows` | `true` | Enable SwayFX drop shadows on windows and UI popups. |
| `sway_fx_corner_radius` | `5` | Corner radius in pixels for rounded window corners. |
| `sway_workspace_output_map` | `{}` | Mapping of workspace number to output connector name (e.g. `"1": "DP-7"`). |
| `sway_idle_lock_timeout` | `300` | Seconds of inactivity before `swaylock` engages. |
| `sway_idle_dpms_timeout` | `600` | Seconds of inactivity before displays power off via DPMS. |
| `sway_config_custom_includes` | `[]` | List of optional glob paths for custom Sway includes. |
| `sway_extra_config` | `""` | Extra configuration appended to `~/.config/sway/config`. |

#### Theming, Toolkits & Notifications

| Variable | Default | Description |
|---|---|---|
| `sway_theme` | `"aphelion"` | Palette name under `vars/themes/`. |
| `sway_gtk_theme` | `""` | GTK theme override. |
| `sway_icon_theme` | `""` | Icon theme override. |
| `sway_cursor_theme` | `""` | Cursor theme override. |
| `sway_kvantum_theme` | `""` | Kvantum theme override. |
| `sway_gui_font` | `""` | GUI font description including size. |
| `sway_term_font` | `""` | Terminal and launcher font family. |
| `sway_term_font_size` | `10` | Terminal and launcher size in points. |
| `sway_mako_default_timeout` | `5000` | Mako notification timeout in milliseconds. |
| `sway_mako_width` | `320` | Mako notification popup width in pixels. |
| `sway_mako_height` | `120` | Mako notification popup max height in pixels. |
| `sway_mako_border_size` | `1` | Mako notification border width in pixels. |
| `sway_mako_padding` | `"10,12"` | Mako internal padding. |
| `sway_mako_margin` | `"10"` | Mako outer margin. |

#### Packages, Display Manager & Environment

| Variable | Default | Description |
|---|---|---|
| `sway_install_companions` | `true` | Install Waybar, Kanshi, Rofi (`rofi` on Fedora / `rofi-wayland` on EL), Mako. |
| `sway_install_tools` | `true` | Install `grim`, `slurp`, `wl-clipboard`, `wf-recorder`, `playerctl`, `pwvucontrol` (Flatpak on Fedora / `pavucontrol` RPM on EL), etc. |
| `sway_install_greetd` | `true` | Install `greetd` and `tuigreet` packages. |
| `sway_manage_display_manager` | `true` | Configure `greetd` and disable conflicting display managers. |
| `sway_manage_environment` | `true` | Deploy session environment files and Ozone Electron/Chrome flags. |
| `sway_conflicting_display_managers` | `["gdm", "cosmic-greeter", "sddm", "lightdm"]` | Display manager services to stop and disable when `greetd` is enabled. |
| `sway_journald_logging` | `true` | Wrap Sway launch command in `systemd-cat` for `systemd-journald` logging. |
| `sway_journald_identifier` | `"sway"` | Journald identifier passed to `systemd-cat --identifier=...`. |
| `sway_debug_logging` | `false` | Pass `--debug` to `sway` for verbose diagnostics. |
| `sway_greetd_command` | *(computed)* | Greeter command for `greetd` composed from logging/debug flags. |
| `sway_greetd_user` | `"greetd"` | Daemon user for `greetd`. |
| `sway_greetd_vt` | `1` | Virtual terminal for `greetd` greeter. |
| `sway_environment_vars` | *(dict)* | Environment key-value mapping for Wayland sessions. |
| `sway_ozone_flags` | `["--enable-features=UseOzonePlatform", "--ozone-platform=wayland"]` | Flags written to `chrome-flags.conf` and `code-flags.conf`. |
| `sway_volume_step` | `5` | Volume adjustment step percentage for WirePlumber bindings. |
| `sway_volume_limit` | `"1.0"` | Maximum volume limit passed to WirePlumber volume helper. |
| `sway_volume_helper_path` | `"{{ user.home \| default('/home/' ~ user.name) }}/.local/bin/volume-helper"` | Destination path for WirePlumber volume helper script. |
| `sway_ssh_agent_enabled` | `true` | Enable and start the configured SSH agent systemd user socket. |
| `sway_ssh_agent_socket` | `"gcr-ssh-agent.socket"` | Systemd user socket unit name to enable for `user.name`. |

#### Eww, Dictation, Whisp & Screen Capture

| Variable | Default | Description |
|---|---|---|
| `sway_eww_menu_icon` | *(computed)* | Distro glyph shown on the `bottom-bar` launcher button (Fedora vs Arch). |
| `sway_eww_dictation_paste_command` | `""` | Command run by the Eww dictation sidebar paste toggle. |
| `sway_eww_dictation_postprocess_command` | `""` | Command run by the Eww dictation sidebar post-process toggle. |
| `sway_whisp_app_id` | `"whisp"` | `app_id` matched for floating Whisp scratchpad rules. |
| `sway_whisp_spawn_command` | `"whisp"` | Command used to launch Whisp in the scratchpad. |
| `sway_whisp_toggle_key` | `"$mod+Shift+w"` | Sway keybinding to toggle the Whisp scratchpad. |
| `sway_whisp_float_size` | `"800 500"` | Floating window dimensions (`width height`) for Whisp. |
| `sway_screen_capture_profile` | `"h264"` | Screen recording profile (`h264` MKV or `prores` MOV). |
| `sway_screen_capture_fps` | `30` | Target constant frame rate for `wf-recorder`. |
| `sway_screen_capture_crf` | `18` | H.264 CRF quality when `sway_screen_capture_profile == 'h264'`. |
| `sway_screen_capture_preset` | `"veryfast"` | libx264 encoding speed preset. |
| `sway_screen_capture_gop` | `30` | Keyframe interval (GOP size) for edit-friendly scrubbing. |
| `sway_screen_capture_pix_fmt` | `"yuv420p"` | Output pixel format for H.264 recordings. |
| `sway_screen_capture_prores_profile` | `2` | `prores_ks` profile integer (`0`=proxy, `1`=lt, `2`=standard, `3`=hq). |
| `sway_screen_capture_audio_codec` | `"aac"` | Audio codec for screen capture when audio input is enabled. |
| `sway_screen_capture_audio_sample_rate` | `48000` | Audio sample rate in Hz for screen capture. |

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
| `assert` | Executes pre-flight assertion validation (`assert.yml` and `assert_config.yml`). |
| `packages` | Installs compositor, companion, and tool RPMs (`flatpaks` / `flathub` for Flatpaks). |
| `greetd` | Configures greetd display manager and services. |
| `environment` | Configures Wayland session environment files and `ozone` browser/IDE flags. |
| `config` | Generates user Sway configuration and directories. |
| `themes` | Renders `themes.json` and per-theme bundles under `~/.local/share/sway-themes/`. |
| `eww` | Configures Eww windows, SCSS, `hotkeys.d/` JSONs, and `scripts` / daemons. |
| `apps` | Deploys terminal (`foot`, `kitty`), `rofi`, `waybar`, `mako`, and `micro` configurations. |
| `systemd` | Deploys and enables user session systemd services (`eww`, `sway-telemetry`, `kanshi`, SSH agent). |
