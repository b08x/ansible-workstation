# Eww Hotkeys Overlay — Adding New Apps

The Sway Eww hotkeys overlay (`Super+/` via `$eww/manage toggle hotkeys`) renders a split-pane cheatsheet: a persistent app rail on the left and a filterable, sectioned keycap list on the right.

All app bindings live as standalone JSON files in `hotkeys.d/` rather than inside Yuck templates, so adding a new application requires no changes to `hotkeys.yuck`, `eww.yuck`, or `eww.scss`.

---

## Architecture & File Map

| Component | Repo Path | Deployed Path |
| --- | --- | --- |
| Overlay window | `roles/sway/files/home/.config/eww/windows/hotkeys.yuck` | `~/.config/eww/windows/hotkeys.yuck` |
| Loader & CLI | `roles/sway/files/home/.config/eww/scripts/hotkeys-control` | `~/.config/eww/scripts/hotkeys-control` |
| Overlay manager | `roles/sway/files/home/.config/eww/scripts/manage` | `~/.config/eww/scripts/manage` |
| Styles | `roles/sway/files/home/.config/eww/eww.scss` | `~/.config/eww/eww.scss` |
| Sway keybinding | `roles/sway/templates/home/.config/sway/config.d/09-eww.conf.j2` | `~/.config/sway/config.d/09-eww.conf` |
| App registry | `roles/sway/files/home/.config/eww/hotkeys.d/*.json` | `~/.config/eww/hotkeys.d/*.json` |
| Template | `roles/sway/files/home/.config/eww/hotkeys.d/_template.json` | `~/.config/eww/hotkeys.d/_template.json` |
| Ansible deploy | `roles/sway/tasks/config_eww.yml` | — |

`hotkeys-control` reads every `*.json` file in `hotkeys.d/` sorted by filename, skipping any file whose name starts with `_` (such as `_template.json`).

---

## Workflow: Adding a New App (e.g. `herdr-annotate`)

### 1. Scaffold the JSON file

Run `hotkeys-control new` to generate a skeleton from `_template.json`:

```bash
~/.config/eww/scripts/hotkeys-control new herdr-annotate "herdr-annotate" "Annotation overlay keybindings"
```

This creates `~/.config/eww/hotkeys.d/herdr-annotate.json`.

> **Rail ordering:** Files are loaded in lexicographical order. Prefix the filename with a two-digit number (for example `40-herdr-annotate.json`) if you want a specific position in the left rail after `10-sway.json`, `20-spf.json`, and `30-herdr.json`.

### 2. Populate `sections` and `chords`

Edit the generated JSON file following this schema:

```json
{
  "id": "herdr-annotate",
  "label": "herdr-annotate",
  "subtitle": "Annotation overlay keybindings",
  "sections": [
    {
      "title": "Navigation",
      "items": [
        { "action": "Next / previous annotation", "chords": [["n"], ["p"]] },
        { "action": "Jump to top / bottom", "chords": [["g", "g"], ["G"]] }
      ]
    },
    {
      "title": "Actions",
      "items": [
        { "action": "Submit review", "chords": [["ctrl", "Enter"]] },
        { "action": "Cancel / close", "chords": [["Esc"]] }
      ]
    }
  ]
}
```

#### Schema Rules

- `id` *(string, required)*: Unique identifier passed to `hotkeys-control select <id>`. Files without `id` are ignored.
- `label` *(string)*: Display name shown in the left rail and header (`<label> hotkeys`).
- `subtitle` *(string)*: Short context line in the header (e.g. prefix key or app summary).
- `sections` *(array)*:
  - `title` *(string)*: Section heading.
  - `items` *(array)*:
    - `action` *(string)*: Human-readable description (matched by the live filter).
    - `chords` *(array of arrays of strings)*: One or more key chords for the action.
      - Single chord with two keys: `[["ctrl", "Enter"]]` renders `ctrl` `Enter`.
      - Alternative bindings: `[["n"], ["p"]]` renders `n` and `p` side-by-side.
      - Modifier keys (`$mod`, `ctrl`, `Shift`, `Alt`, `super`) are automatically styled with the `.mod` accent class.

### 3. Verify locally without restarting Sway

Test that `hotkeys-control` parses the file and filters cleanly:

```bash
~/.config/eww/scripts/hotkeys-control load herdr-annotate | python3 -m json.tool
```

Press `Super+/` (or run `~/.config/eww/scripts/manage toggle hotkeys`). Opening the window runs `hotkeys-control refresh` automatically, so the new app appears in the rail immediately.

### 4. Persist in the Ansible repository

To keep the new app managed across hosts and re-provisions:

1. Copy the file into the role:
   ```bash
   cp ~/.config/eww/hotkeys.d/40-herdr-annotate.json \
      roles/sway/files/home/.config/eww/hotkeys.d/40-herdr-annotate.json
   ```
2. Register the file in `roles/sway/tasks/config_eww.yml` under `Deploy Eww configuration and window definitions`:
   ```yaml
   - hotkeys.d/40-herdr-annotate.json
   ```
3. Validate before committing:
   ```bash
   ansible-lint roles/sway/tasks/config_eww.yml
   ansible-playbook playbooks/workstation.yml --syntax-check
   ```

---

## Troubleshooting

- **App missing from the rail:** Ensure the filename ends in `.json`, does not start with `_`, contains valid JSON, and defines a non-empty `"id"` field.
- **Test against a custom directory:** Override `EWW_HOTKEYS_DIR` when testing in-repo changes without touching `~/.config/eww`:
  ```bash
  EWW_HOTKEYS_DIR=roles/sway/files/home/.config/eww/hotkeys.d \
    python3 roles/sway/files/home/.config/eww/scripts/hotkeys-control load sway
  ```
- **Inspect live Eww state:**
  ```bash
  eww get hotkeys_active_app
  eww logs
  ```
