# Features

A detailed guide to all user-facing features of py-tray-command-launcher.

---

## Hierarchical Command Menu

Commands are organised into categories and displayed as submenus in the system tray. Each category can have a custom icon and contain any number of named command entries.

- Categories appear as submenus when you right-click (or left-click, depending on desktop environment) the tray icon.
- Categories can contain nested subgroups, which the command manager manages through full dot-separated paths; commands can be placed at any depth and are edited, deleted, and reordered through the command manager.
- Category and command icons are loaded from the paths specified in `commands.json`.

---

## Command Execution

### Basic execution

Click any command in the menu to run it. The command is executed via the system shell.

### Output display

Set `"showOutput": true` on a command to capture its stdout/stderr and display results in a scrollable output window after execution. Useful for diagnostic commands such as `df -h` or `uname -a`.

ANSI SGR output uses separate light and dark color palettes. In explicit light and dark themes, the output window uses the same surface and inherited text colors as the theme's `QTextEdit` styles. In `system` mode, the surface and inherited text come from the active Qt application palette's `Base` and `Text` roles; the Base color's relative luminance selects the light or dark ANSI palette. Standalone output windows without a theme manager use this same system-palette behavior.

For each output run, foreground contrast is checked against the active ANSI background or the inherited output surface. If the requested foreground would fall below WCAG's 4.5:1 contrast ratio, it is rendered in whichever of black or white provides higher contrast. This safeguard also applies to inherited text and background-only ANSI sequences; it does not change the requested ANSI background color, including bright white and neutral background colors. Existing output windows keep the rendering context captured when they were created, so close and reopen them after changing the application theme to refresh their colors.

### Output history and high-volume batching

Each process output tab retains the most recent output up to a configurable character cap (`output_history.max_output_chars`, default 1,000,000). When the cap is exceeded, the oldest content is pruned first (head-first trimming), including whole inserts and, at the very cap boundary, a partial slice of the oldest insert. ANSI formatting of the retained content is never mutated by trimming.

Chunk batching is applied by default: live chunks are coalesced into a pending buffer and flushed in batches (when the buffer reaches `batch_chunk_count` chunks, when a 50 ms single-shot timer fires, or when adding a chunk would exceed the cap). The ANSI state machine parses the concatenated stream as one unit, so per-chunk style state is preserved exactly. Auto-scroll is applied once per batch flush (or per chunk when batching is disabled), preserving the user's preference with far fewer document updates.

The legacy `show_output` bulk path bypasses the batch queue so the window is populated immediately; the character cap still bounds the document. The relevant `output_history` settings and their defaults are:

- `max_output_chars`: maximum retained character count per tab (default: 1,000,000; oldest-first pruning).
- `batch_enabled`: whether live chunks are coalesced into batched flushes (default: true).
- `batch_chunk_count`: number of chunks that trigger an immediate flush (default: 200).
- `batch_delay_ms`: single-shot flush timer delay in milliseconds (default: 50).

A partial ANSI escape sequence split by the cap boundary is dropped; complete sequences after the boundary are untouched. See `src/ui/output_window.py` for the implementation details.

### Confirmation dialogs

Set `"confirm": true` on a command to require the user to confirm before execution. Recommended for destructive or irreversible commands such as reboot or shutdown.

### User input prompts

Use `{promptInput}` anywhere in a command string to request user input at runtime. An input dialog appears first; whatever the user types replaces `{promptInput}` before the command runs.

```json
"SSH to Host": {
  "command": "ssh user@{promptInput}",
  "prompt": "Enter hostname:"
}
```

---

## Command Palette and tray navigation

The tray menu starts with **Command Palette**, **Favorites**, and **Recent
Commands**, followed by configured command categories. Management actions and
Tools are grouped separately; **Settings**, the active process indicator, and
**Exit** follow those groups.

Open **Command Palette** for the single searchable Commands and Apps surface.
Type to filter, use Tab to move focus between the Commands and Apps tab
buttons, use the arrow keys (↑/↓) to move through results, and press Enter to
launch the selected result. Press Escape to dismiss the palette. The Apps view
uses the same keyboard-operable palette rather than opening a second search
window.

Command results and launch shortcuts can show **Confirm**, **Input**, and
**Output** cues when the configured command uses `confirm`, `prompt`, or
`showOutput`. These presentation cues do not rename the configured command or
change its execution behavior. Confirmation, prompt input, and output handling
continue to use the existing command execution flow.

---

## Update checks

The tray tooltip includes the running application version. **Check for updates**
manually checks the latest stable GitHub release even when automatic checks are
disabled. Automatic checks run at startup and then at the configured interval
(24 hours by default). The request goes to the public
`api.github.com/repos/DewaldOosthuizen/py-tray-command-launcher/releases/latest`
endpoint; no account or credential is sent.

Only valid CalVer versions (`YYYY.MM.DD` or `YYYY.MM.DD.N`) are compared.
Development and non-CalVer builds do not show an update indicator. A newer
release appears as **Update available: <version>** and is announced once per
release version.

Linux x86_64 releases currently provide an AppImage. The application downloads
that asset to `~/Downloads` in the background, checks its byte size against
GitHub release metadata, and verifies its SHA256 against the matching filename
entry in the release's `SHA256SUMS` manifest. The verified file is shown in the
Downloads folder and is never executed or used to replace the running app. If
the platform has no matching asset (including Windows until such an asset is
published), or a download cannot be verified, the release page is opened
instead. Update checks and downloads use HTTPS and only accept GitHub asset
hosts supplied by the release API.

Disable **Check for updates automatically** in Settings to opt out of startup
and periodic requests; the manual check remains available.

---

## Favorites

Mark any command as a favorite to pin it to the Favorites submenu near the top
of the tray menu for quick access.

- Access "Add to Favorites" from the command's context menu or from the Command Creator.
- Favorites persist between sessions in `favorites.json`.
- Remove a favorite from the Favorites section or from the command's context menu.

---

## Recent Commands

The **Recent Commands** submenu shows the last commands you ran, ordered by most recent. Click any entry to re-run it immediately.

- History is capped at a fixed 10 entries. The `history_limit` setting (config default 50) is read by the settings UI but is not yet enforced by history recording (planned in issue #1).
- History persists between sessions in `history.json`.

---

## Command Creator

Create new commands through a graphical dialog without editing JSON directly.

1. Open **Create Command** from the tray menu.
2. Choose or create a category. Group selection accepts nested group paths
   separated by ` / ` (for example `System / Tools` or `System / Tools / New`);
   intermediate groups are auto-created as needed.
3. Fill in the command name, shell command, icon path, and toggle options
   (showOutput, confirm).
4. Click **Save** — the command appears in the tray immediately. The Command
   Manager remains the canonical editor for nested group paths, including
   editing, renaming, and deleting them.

The shell-command field is a resizable multiline editor. Commands may contain
embedded newlines; saving and reloading preserves the entered command string.

---

## Command Manager

Open **Manage Commands** from the tray menu to review and manage configured
commands. Use the search field to filter by command name, group name or nested
group path, and command text. Matching commands remain visible with their
ancestor groups; clear the query to restore the complete hierarchy. If no
commands match, the manager displays an empty-results message.

Select a command to inspect its full configured details, including its exact
group path and options, in the read-only preview. Searching and previewing are
presentation-only and do not save configuration or rebuild the tray menu;
configuration changes are saved only through explicit management actions.
The Add and Edit forms use a resizable multiline shell-command editor and
preserve embedded newlines when saving and reloading commands.

---

## Backup and Restore

### Create a backup

Select **Backup Commands** from the tray menu to save a timestamped copy of `commands.json` to the `backups/` subdirectory inside your config directory.

### Restore from backup

Select **Restore Commands** to choose a previous backup and replace the current configuration.

### Import / Export

- **Export**: Save the current command set (or a selected category) to a `.json` file anywhere on disk—useful for sharing configurations.
- **Import**: Load a `.json` file into the current command set, merging or replacing categories as needed.

---

## File Encryption

Encrypt and decrypt files or entire folders using a password-derived key (PBKDF2 + Fernet/AES).

### How it works

1. Open **File Encryption** from the tray menu.
2. Select a file or folder to encrypt.
3. Enter (and confirm) a password.
4. The original file is replaced by a `.enc` encrypted version. A `.salt` file is stored alongside it to enable decryption.

### Decryption

1. Open **File Encryption** and switch to **Decrypt**.
2. Select the `.enc` file and enter the same password.
3. The original file is restored and the `.enc` file is removed.

Encryption runs in a background thread so the UI stays responsive on large files or directories. Progress is shown via a progress bar.

### Salt Format and Migration

Each encrypted file is accompanied by a `.salt` file that stores the parameters needed for decryption.

**Current format (20 bytes):** a 4-byte big-endian `uint32` holding the PBKDF2 iteration count (currently 600 000) followed by 16 bytes of random salt.

**Legacy format (16 bytes):** files encrypted before the iteration-count upgrade contain only the 16-byte salt. The application automatically recognises this format and uses the original 100 000 iteration count for decryption.

**In-app upgrade path:** after successfully decrypting a legacy file, the application offers to re-encrypt it using the current standard (600 000 iterations). Accepting the prompt opens a password dialog; the re-encryption is performed atomically — new encrypted and salt files are written to temporary files first, then renamed into place, so the original plaintext is never removed unless both writes succeed.

---

## Command Scheduling

Schedule any command to run automatically at a specific time on selected days of the week using the system cron daemon.

### Create a schedule

1. Open **Schedule Command** from the tray menu.
2. Select a command from the dropdown (all categories are listed).
3. Choose the time (HH:MM) and tick the days of the week.
4. Click **Schedule** — a cron entry is added for your user.

### View / manage schedules

Open **View Schedules** to see a list of all scheduled commands. Remove a schedule from this dialog to delete the corresponding cron entry.

On Linux, deletion matches the schedule's stored `cron_line` against the
crontab line that follows its `# py-tray-command-launcher: <label>` comment
marker. Both must match exactly: a manual edit to the crontab, a blank line
between the marker and the cron line, or a stale entry means nothing was
removed and the dialog reports "Scheduled entry not found in crontab;
nothing was deleted". The crontab is not rewritten in that case. On Windows
the task is removed with `schtasks /delete` after its task name passes
`validate_task_name_for_deletion`.

### Safe scheduling

Scheduled command payloads are validated before being handed to the scheduler.
The raw command string is scanned character by character, and shell control
operators and substitution are rejected (`;`, `&`, `|`, `$`, backticks,
parentheses, braces, redirections and newlines/CR). Backslashes are rejected
on POSIX because they are shell escape characters, but accepted on Windows
where they separate path components. The history-expansion token `!` is also
rejected. Path-name glob metacharacters (`*`, `?`, `[`, `]`) are allowed:
they are pathname expansion operators and are not injection vectors. Because
the scan runs on the raw string before `shlex.split`, quoted metacharacters
such as `echo 'a;b'` are rejected too,
even though the shell would treat them literally; supporting them would
require tokenization-aware validation. Multi-token payloads such as
`echo hello` or `python script.py` are accepted. The command is **not**
shell-quoted, so the scheduler's shell interprets the command line (Linux cron
runs it via `/bin/sh -c`; on Windows the command line is registered verbatim
with `schtasks /tr`). On Linux the task label is embedded in a
`shlex.quote`d comment marker, and a label containing control characters is
rejected before the crontab is written. Windows task names are validated with
`validate_task_name` and passed to `schtasks` as a single argv element, never
shell-quoted: `*` and `?` are safe glob characters in a command but are not
valid in a Windows task name, so a label containing them cannot be scheduled
as a Windows task. Deletion uses
`validate_task_name_for_deletion`, which allows `"`, `/` and `:` so tasks created
before that check existed can still be removed; `*` and `?` remain rejected there.
A task name containing globs may already exist: names were validated with
`validate_command` between 46fb51d and 535a8af, and a hand-edited `commands.json`
can contain them. Such legacy tasks are not deleted through the app because
schtasks might expand wildcards and delete more than one task (that behavior
could not be verified here), so they must be deleted outside the app.

---

## Settings Dialog

The settings sections are hosted in one resizable scroll area, so lower settings
remain reachable on short or high-DPI displays. Save and Cancel stay outside the
scroll area. The dialog is sized and initially positioned using the available
geometry of the display containing the cursor when Settings is opened, with the
primary display as a fallback. Its size is limited to 80% of that geometry and
at most 860 by 720 Qt logical pixels; the minimum width is clamped on narrow
displays, with the existing 420 px fallback retained when no usable screen is
available.

### Live Preview

The Appearance section of the Settings dialog applies the selected theme
immediately as a live preview. The preview is a reversible draft: the selected
theme is only persisted when the user clicks **Save**. If the dialog is closed
without saving — either by clicking **Cancel** or by closing the window with the
system close control — the original theme is restored, so the running
application's appearance always matches the saved settings in
`settings.json`.

---

## Single-Instance Enforcement

Only one instance of the application can run at a time.

- On launch, the app checks for an existing instance using a shared memory key.
- If another instance is detected and its PID is still alive, a dialog informs the user and the new instance exits.
- If a stale lock is detected (the recorded PID is no longer running), the user may be prompted to confirm **Force Unlock** before the lock is cleared and the new instance can start. You can also use `--force-unlock` to clear the stale lock.

---

## JSON Editor

Open the raw `commands.json` in your system's default text editor directly from the tray menu. After saving the file, use **Restart App** to reload the configuration.

---

## App Restart

Select **Restart App** from the tray menu to reload the application process. Use this after manually editing `commands.json` or `settings.json`.

---

## App Launcher

The App Launcher palette lists all installed applications discovered from XDG `.desktop` files on Linux, or from Windows Start Menu `.lnk` shortcuts on Windows. It is powered by the `AppDiscovery` module (`src/modules/app_discovery.py`).

The first time the Apps tab is opened, installed applications are discovered in a background thread so the palette remains responsive. A loading message is shown while the scan runs. If discovery fails, the Apps tab displays the error and a **Retry** button; select **Retry** to start another background scan. The current search query is preserved while loading and applied when results arrive.

### Default search directories (Linux)

On Linux, AppDiscovery scans the following directories for `.desktop` files by default:

1. `~/.local/share/applications` — derived from `$XDG_DATA_HOME` (default: `~/.local/share`)
2. `/usr/local/share/applications` — first entry from `$XDG_DATA_DIRS` (default: `/usr/local/share:/usr/share`)
3. `/usr/share/applications` — second entry from `$XDG_DATA_DIRS`

These defaults match the XDG Base Directory Specification. The search path is constructed at `src/modules/app_discovery.py` lines 130-136 by reading `$XDG_DATA_HOME` and `$XDG_DATA_DIRS`.

### Customising the search path

Users on non-standard distributions (NixOS, Guix, Flatpak-heavy setups) or those who install applications to custom locations can extend the search path by setting `$XDG_DATA_DIRS` before launching the application:

```bash
XDG_DATA_DIRS=/usr/local/share:/usr/share:/home/user/my-apps python3 src/main.py
```

The variable is a colon-separated list of base directories; each is suffixed with `/applications` and scanned for `.desktop` files. `$XDG_DATA_HOME` can also be set to override the per-user applications directory.

### Excluded entries

`.desktop` entries with the following fields are intentionally skipped and do not appear in the palette:

- `NoDisplay=true` — the application exists but the desktop entry author indicates it should not be shown in menus (checked at `src/modules/app_discovery.py` lines 219-220)
- `Hidden=true` — the entry has been marked as hidden/disabled (checked at lines 221-222)
- `Type` not equal to `Application` — launchers, links, and other non-application entry types are skipped (line 217)

### Diagnosing missing applications

If an installed application does not appear in the App Launcher palette, use the following steps to diagnose:

1. **Increase the log level** to DEBUG by either:
   - Setting `"logging.level": "DEBUG"` in `settings.json` (`docs/configuration.md`), or
   - Using the environment variable override: `PY_TRAY_LOG_LEVEL=DEBUG python3 src/main.py`

2. **Check the application load summary** — look for a log line like:
   ```
   AppDiscovery (Linux): loaded N applications
   ```
   (logged at `src/modules/app_discovery.py` line 152). This confirms how many applications were found in total.

3. **Check for parsing warnings** — malformed `.desktop` files that fail to parse produce warnings like:
   ```
   Skipping malformed .desktop file /path/to/bad.desktop: <error>
   ```
   (logged at line 201). These files are silently skipped.

4. **Verify the file is in a scanned directory** — confirm the `.desktop` file lives under one of the directories listed above (or under a custom `$XDG_DATA_DIRS` path you have configured).

5. **Check for exclusion flags** — open the `.desktop` file and confirm it does not contain `NoDisplay=true` or `Hidden=true`, and that `Type=Application` is present.

## Command Palette

The command palette is a spotlight-style popup overlay that displays commands
and installed applications. It opens from a global hotkey and is searchable as
you type.

### Placement

The palette opens on the screen that owns the cursor. When no screen owns the
cursor (or the cursor is on the primary display), the primary screen is used as
a fallback. The window is therefore anchored to the display the user is working
on rather than always the primary display.

### Sizing and containment

The palette's size and position are clamped to the selected screen's
`availableGeometry()` so it is always fully visible:

- **Minimum width**: the lesser of 520 px and the selected display's width, so a
  narrow display still receives a usable window instead of one that overruns the
  right edge.
- **Maximum width**: the selected display's width, preventing horizontal
  overflow.
- **Maximum height**: the lesser of 460 px and the selected display's height, so
  the window never overflows the bottom edge.

The window is centred horizontally on the selected display and, vertically,
retains the historical one-quarter offset from the top of the screen. A window
created with no screen available (for example, a headless environment with no
screen at all) is shown without an anchor rather than blocking the hotkey.

> **Note:** the offscreen CI platform provides a single virtual screen whose
> geometry cannot be narrowed. The genuinely narrow-display case is therefore
> exercised manually on a real multi-display machine and is documented here as an
> outstanding manual check.

## Branding

Branded assets live under `resources/icons/branding/` (base `icon.png`, optional `icon-running.png`/`icon-error.png` variants). They are consumed by: tray icon, window icon, badge manager, desktop entry, and the packaged executable. Swap them by replacing the PNG files in that directory; `resources/icons/icon.png` remains as a legacy fallback.
