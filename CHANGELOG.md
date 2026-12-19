# Changelog

All notable changes to this project will be documented in this file.

The format roughly follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project aims to follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- **The prompt shows which server you're on.** Over ssh, the hostname is a pill in that server's accent color: `SSH_TINTS` entries take an optional bright accent after the tint (`kcmesh=#4a1212:#e75351`), and with the same `config.env` on the server, its shell points starship at a copy of the config with that accent filled in (`~/.cache/franklin/starship.toml`), so the window tint and the pill match. `|` gives one entry several names (`kcmesh|161.35.226.162`), since a host reached by IP knows itself by name. Entries without an accent work as before.

### Changed

- **The prompt no longer shows the username**, over ssh or as root.

## [2.3.0] - 2026-12-15

### Added

- **Franklin tells you when it's out of date.** About once a day the MOTD starts a detached background `git fetch --tags` of the install (no startup delay, no output when offline) and, when `main` has merges the install lacks, shows `Franklin is N updates behind. Run franklin update`. `franklin doctor` reports the same under `Updates`. Opt out with `UPDATE_CHECK="0"` in `config.env`. The first check unshallows the default `--depth 1` install so release tags are reachable. (#36)
- **The MOTD and `franklin doctor` show where the install actually is between releases**, e.g. `2.2.0+4 (dfb75c9)` (four merges past `v2.2.0`) instead of a bare `2.2.0` that stayed put while fixes landed on `main`. (#36)
- **Per-host SSH window tint.** Set `SSH_TINTS="campfire=#22262d,kiosk=#10222b,*=#1f1a2b"` in `config.env` and interactive shells wrap `ssh` so the terminal background (OSC 11) takes the destination's color while connected and resets (OSC 111) on disconnect; Ghostty's title bar follows. Hosts resolve through `ssh -G`, so `~/.ssh/config` aliases, `user@host` and remote commands all work. Off unless `SSH_TINTS` is set. `franklin doctor` warns when `~/.franklin.local.zsh` defines its own `ssh()`, which would override the wrapper. (#35)

### Fixed

- **`cat` is plain `cat` again.** Franklin aliased `cat` to `bat`, which doesn't accept cat's flags, so `cat -v`, `cat -A` and `cat -e` failed with `unexpected argument` in interactive shells. Run `bat` for highlighting; on Debian/Ubuntu `bat` still maps to `batcat`.
- **Global CLIs no longer get stranded when Node's LTS moves.** `npm install -g` puts CLIs inside one Node version, so when `node = "lts"` moved, `pnpm` and friends failed with `No version is set for shim`. `install.sh` now creates `~/.config/mise/conf.d/global-cli.toml` (never overwritten) as the place to list them as mise tools, and the local-overrides stub and README explain why not to use `npm install -g`. (#32)
- **`update-all --system` now actually updates mise runtimes.** Its help promised "mise runtimes, and Node", but no step ran mise. It now runs `mise upgrade` and `mise reshim` after the OS packages, and `mise self-update` first when mise isn't Homebrew-managed (on Debian it's installed via `curl | sh`, so apt never upgraded it). The help text now describes what the command does. (#33)
- **oh-my-zsh plugins can use their cache again.** Franklin loads them through sheldon without `oh-my-zsh.sh`, which is what sets `ZSH_CACHE_DIR`, so it was unset and the git plugin's once-a-day `git version` cache never wrote anything. The zshrc now sets `ZSH_CACHE_DIR` (default `~/.cache/zsh`, honoring `XDG_CACHE_HOME`) and creates it before plugins load. (#34)
- **CI now runs the pytest suite** on macOS and Ubuntu; previously it only ran CLI smokes, so test regressions went unnoticed. The tests also invoke the CLI with `sys.executable` instead of whatever `python3` is first on `PATH`, which made them fail outside an activated venv.
- **The MOTD's bottom border no longer wraps.** It was printed as one space plus a full-width rule, so it was one character wider than the terminal and spilled a lone `─` onto the next line. It keeps its indent and is now exactly the terminal width.
- **`command not found: compdef` errors at shell startup (v2.2.0 regression).** Moving sheldon before `compinit` (so `zsh-completions` lands in `fpath` in time) broke plugins that call `compdef` at source time — oh-my-zsh's git plugin registers ten completions that way, and `compdef` only exists once `compinit` has run. The zshrc now installs a queueing stub before plugins load and replays the captured `compdef` calls right after `compinit` defines the real one, so both orderings' requirements are satisfied: `fpath` extensions precede `compinit`, and every plugin completion still registers.
- **`[WARN] Error parsing format string git_status.stashed` on every prompt.** The starship config set `stashed = "$"`, and a bare `$` starts a variable in starship format strings. It is now escaped (`"\\$"`), so the stash indicator renders as a literal `$` without the warning.

## [2.2.0] - 2026-07-15

### Added

- **`franklin uninstall`** restores the pre-Franklin shell setup: removes the Franklin-managed symlinks (`~/.zshrc`, sheldon `plugins.toml`, `starship.toml`, mise `config.toml`, `~/.local/bin/franklin` — only when they actually point into the Franklin install), restores the most recent pre-install backup of `.zshrc`/`.zprofile`/`.zshenv`, and prints the on-disk paths (install root, config, local overrides) left for manual removal.
- **`franklin config --services "nginx,redis"`** sets the MOTD `MONITORED_SERVICES` list from the CLI (pass `""` to clear). Previously the only way to configure monitored services was hand-editing `config.env`.
- **`franklin doctor` checks more of what `install.sh` sets up**: git (required by `franklin update`), mise, eza (informational — ls aliases degrade gracefully), and whether `~/.zshrc` is actually the Franklin-managed symlink. `doctor --json` output now includes a `"status": "ok"/"fail"` field so scripts don't have to rely solely on the exit code.
- **`install.sh`'s interactive color picker now shows all 14 Campfire colors** (previously 7 + custom), generated from the same `constants.py` table that drives `--color` matching. The legacy "Black Rock" alias is hidden from the menu (it duplicates Stone) but still accepted by `--color`.

### Fixed

- **Re-running `bootstrap.sh` no longer destroys your backups.** Pre-install snapshots live at `<install root>/backups`, inside the directory bootstrap `rm -rf`s on reinstall. Bootstrap now stashes `backups/` to a temp dir before removal and restores it into the fresh clone (or back in place if the clone fails).
- **`bootstrap.sh` reports failure when `git clone` fails even under plain `sh`.** The clone's output is piped through `sed`; under a shell without effective `pipefail` (the documented `curl | sh` invocation) the pipeline's exit status was sed's, so a bad `--ref` or network failure sailed past "✔ Franklin fetched" and died later with a confusing `cd` error. Bootstrap now guards the pipeline and verifies the clone landed before proceeding.
- **Custom install locations (`bootstrap.sh --dir`) now work end-to-end.** The zshrc resolves `FRANKLIN_ROOT` from the `~/.zshrc` symlink target (falling back to the default path if the file was copied), and `install.sh` keys the venv and backup dirs off the actual install root instead of hardcoding `~/.local/share/franklin`.
- **The Franklin venv no longer shadows mise/system Python in every shell.** The zshrc previously put `<root>/venv/bin` first on `PATH`, so its `python3`/`pip` symlinks won over mise-managed Python and a bare `pip install` landed packages in Franklin's venv. Now only the `franklin` entrypoint is exposed, via a symlink in `~/.local/bin` created by `install.sh`.
- **Sheldon plugins now load before `compinit`**, so `zsh-completions` (which extends `fpath`) actually takes effect. Previously plugins loaded after the completion system had already been initialised.
- **History substring search now works.** The `zsh-history-substring-search` plugin defines widgets but does not bind keys; the zshrc bound the arrows to plain `up-line-or-search` and assumed the plugin would "enhance" them. Up/Down now bind to `history-substring-search-up/down` when the plugin is loaded, with the prefix-search fallback kept for when it isn't.
- **`franklin update` / `update-all` re-sync the venv after pulling.** New dependencies declared in `pyproject.toml` now install via `pip install -e`; previously an editable install picked up code changes but silently missed new dependencies.
- **`franklin config` no longer discards unknown keys in `config.env`.** Color and services updates now edit their keys in place and preserve everything else; previously the file was rewritten from scratch keeping only `MONITORED_SERVICES`.
- **The first-run color prompt no longer fires from `franklin motd` or `franklin doctor`** (it could block shell startup or a `--json` pipeline if `config.env` was missing), and it requires stdin to be a TTY.
- **A pre-existing `.zshrc` symlink's target is recorded in the backup** (`.zshrc.symlink-target`) before the installer replaces it; previously symlinked dotfiles (e.g. into a dotfiles repo) were removed with no record.
- **The zshrc `TERM` fallback is skipped when `infocmp` is missing**, instead of rewriting a valid `TERM` on systems without ncurses-bin.
- **Menu input pasted with bracketed-paste markers** (`\x1b[200~5`) now parses correctly in the CLI color pickers.
- **`update-all --dry-run --system` on Fedora** no longer reports a false failure: `dnf upgrade --assumeno` exits 1 when updates were available and declined, which is now treated as success for the dry run.
- **MOTD layout degrades gracefully with long hostnames** (padding is clamped instead of going negative), the `VERSION` file is also looked up via the install root (not just the repo-relative path), and `install.sh`'s eza step refreshes the apt index if the main install skipped it.

### Changed

- `show_color` in `lib/ui.sh` honors `NO_COLOR`/non-TTY instead of always emitting ANSI swatches.
- Stale references to nonexistent `FRANKLIN_UPDATE_MODE` / `FRANKLIN_UPDATE_TIMEOUT` / `FRANKLIN_BACKUP_DIR` env vars and `update-all.sh` were removed from the `~/.franklin.local.zsh` stub.

## [2.1.5] - 2026-05-14

### Fixed

- **MOTD RAM/disk no longer collapses to `0G/0G` on sub-1GiB devices.** Both `get_memory_stats()` and `get_disk_stats()` formatted gigabytes with `{:.0f}`, so a Raspberry Pi Zero 2W (512MB RAM) rounded both used and total to `0G`. A new `format_bytes_pair()` helper picks an adaptive unit — sub-1GiB totals render in `M`, multi-GiB totals keep the existing `G` format — so the Pi Zero now shows e.g. `RAM 200M/512M` and normal machines remain unchanged. (#23)
- **Starship no longer warns on slow ARM SBCs.** The default `scan_timeout` of 30ms was too tight for a Pi Zero 2W's single-core ARM CPU, so every prompt printed `Scanning current directory timed out`. `franklin/config/starship.toml` now sets `scan_timeout = 500`, which comfortably covers slow devices while still aborting on truly stuck filesystems. Fast machines are unaffected — the setting is a ceiling, not a delay. (#24)

## [2.1.4] - 2026-05-12

### Fixed

- **Custom hex MOTD colors now actually render.** `franklin config --color "#abcdef"` previously wrote `MOTD_COLOR_NAME="custom"` and `MOTD_COLOR="#abcdef"` to the config, but `load_motd_color()` only read `MOTD_COLOR_NAME` — since `"custom"` isn't a known palette name, it silently fell back to the default Cello banner. The loader now reads `MOTD_COLOR` when the name is `"custom"` (or any unknown name with a valid hex stored), synthesizes `dark`/`light` variants via HLS shifts to preserve the MOTD's visual hierarchy, and returns them. Verified with a round-trip test.
- **First-run color picker no longer warns on valid input.** `_parse_numeric_selection` previously stripped non-digits, so `1abc` returned `1` — coincidentally the default. The "invalid choice" heuristic at the call site then misfired for `1` itself too. The parser now returns a `(index, was_valid)` tuple, and both call sites print the warning only on genuinely unparseable input.

### Changed

- **`franklin update` and `update-all` now run `git pull --ff-only`.** A regular `git pull` will create a merge commit if the upstream history has been rewritten or a malicious remote is configured. `--ff-only` refuses to merge unfamiliar history and surfaces the problem as an error, so the install tree never silently absorbs unverified changes.
- **MOTD primary-IP detection no longer dials Google DNS.** `get_ip_address()` previously opened a UDP socket to `8.8.8.8:80` on every shell start to discover the outbound interface IP. It now walks `psutil.net_if_addrs()` for the first non-loopback IPv4 address on an up interface — fully offline, no third-party reference, no surprising telemetry from a shell prompt.
- **`bin/franklin` shim prefers the Franklin-managed venv Python.** Previously it always ran `python3 -m lib.main`, which on most systems means system Python — without `typer`, `rich`, or `psutil`. Now it execs `~/.local/share/franklin/venv/bin/python3` when present, falling back to system Python only if the venv hasn't been set up yet.
- **`install.sh` color name → hex table is generated from `lib/constants.py`** rather than duplicated as a 15-entry bash case statement. The CLI and the shell installer now share a single source of truth: `python3 lib/constants.py` emits `NAME|BASE|DARK|LIGHT` lines (stdlib-only so it works pre-venv), and `install.sh` parses that. A test (`test_constants_emit_format`) guards against drift.
- **`bootstrap.sh` now uses `set -euo pipefail`** (was `set -e`) to match the project style guide and fail loudly when pipelines like `git clone … | sed …` swallow non-zero status from the upstream command.

### Security

- **`bootstrap.sh --dir` is now validated** before the script invokes `rm -rf` on it. Empty strings, `/`, `$HOME` itself, and paths outside `$HOME`/`/tmp`/`/var/tmp` are refused with a clear error. A typo in the documented `curl | sh -s -- --dir <path>` entry point can no longer silently nuke `/`, `/etc`, or the user's home directory.

### Internal

- Narrowed the broad `except Exception:` clauses in `motd.py` (disk stats, memory stats, services lookup) to specific `(OSError, psutil.Error, subprocess.SubprocessError, …)` tuples, so real bugs surface as crashes instead of being swallowed into MOTD `??` placeholders.
- Removed two local `import re` statements in `main.py` that shadowed the module-level import.

## [2.1.3] - 2026-04-18

### Changed

- **Truecolor is advertised via `COLORTERM=truecolor`** whenever the zshrc `TERM` fallback kicks in. The fallback only triggers when an unknown (almost always modern) terminal is connecting, and every modern terminal — Ghostty, Kitty, WezTerm, iTerm2, Alacritty — renders 24-bit color escapes natively regardless of terminfo. Apps that check `$COLORTERM` (Starship, bat, nvim, fzf, delta, …) will now emit truecolor sequences in the fallback case instead of quantising to the 256-color palette implied by `TERM=xterm-256color`. Uses `: "${COLORTERM:=truecolor}"` so any value the client actually set (passed through via SSH's `SendEnv`, for instance) is preserved.

### Added

- **`install.sh` installs Ghostty's terminfo into `~/.terminfo`** (best-effort) so that SSH'ing into a Franklin-managed host from Ghostty gets full-fidelity terminal support out of the box. Uses the upstream terminfo source from `ghostty-org/ghostty` and compiles it via `tic -x -o ~/.terminfo`; no sudo required. If the fetch fails (no network, no `tic`, etc.), the install warns and shows Ghostty's official one-liner from the docs at https://ghostty.org/docs/help/terminfo: `infocmp -x xterm-ghostty | ssh user@host -- tic -x -`. The zshrc `TERM=xterm-256color` fallback (also new in this release) catches anything that slips through. Works alongside the official "ssh-terminfo" Ghostty shell-integration feature, which auto-pushes terminfo on first connect when enabled on the client.

### Fixed

- **Unknown `$TERM` values now fall back to `xterm-256color`** in the Franklin zshrc. Previously, SSH'ing into a Franklin-managed host from a terminal advertising a `TERM` value the host's terminfo didn't know (most commonly Ghostty's `xterm-ghostty` connecting to a host without ghostty terminfo installed) caused two compounding visible failures: zsh's line editor mis-computed column widths, so each keystroke duplicated characters in the redraw (`claude` rendering as `claudellaauudde`), and color escapes were emitted literally because the terminfo entry didn't claim 256-color support. The zshrc now probes the active `TERM` with `infocmp -q` early in startup and exports `TERM=xterm-256color` if it's unknown — preserving 256-color support and a sane line editor without requiring per-host terminfo installation.

## [2.1.2] - 2026-04-17

### Changed

- **`install.sh` detects already-installed dependencies before shelling out to the package manager.** Previously every run issued the full `brew install …` / `apt-get update && apt-get install …` / `dnf install …` command, even on machines where git/curl/zsh/python3/bat were already present. On a re-run (or any non-fresh box) this is wasted work and noisy output. The installer now walks each core tool with `command -v` first, builds a `MISSING` list per platform, and only calls the package manager when something's actually needed. Special-cases: Debian's `bat` package installs the binary as `batcat` (either satisfies the check); `python3-venv` is a module detected via `python3 -c "import venv"`; `python3-pip` is detected via `pip3` / `python3 -m pip`. When `MISSING` is empty we skip `apt-get update` entirely, which is the biggest win on slow/metered connections (e.g. Raspberry Pi over Wi-Fi). Existing `eza` / `sheldon` / `starship` blocks on Debian/Fedora already had `command -v` guards and are unchanged.

### Fixed

- **`chsh` password prompt is now actually visible.** The v2.1.1 chsh step piped chsh's stderr through `sed` to indent it, but `chsh`'s PAM `Password:` prompt has no trailing newline. `sed` is line-buffered, so it held the prompt in its buffer until a newline arrived — the user saw nothing, hit Enter thinking the script had hung, and PAM rejected the empty password with `Authentication failure`. The installer now runs `chsh` without piping (no indentation, but the prompt appears immediately), redirects stdin **and** stderr to `/dev/tty` so the prompt is guaranteed visible and readable even under `curl | bash`, and pre-announces "chsh will prompt for your login password below" so the user knows to expect it. The `/etc/shells` registration step also stops swallowing stderr (`2>/dev/null`) so any sudo prompt there is visible too.

## [2.1.1] - 2026-04-17

### Changed

- **`--non-interactive` now means "install everything" instead of "skip anything optional".** Previously, running `install.sh --non-interactive` silently skipped Claude Code — you had to add `--with-claude` to get it. That made the flag awkward: a user automating a fresh install had to remember every opt-in flag just to get the same result an interactive TTY would produce by default. The new model is: non-interactive mode installs every optional piece and picks the default MOTD color; if you want to skip something, use the corresponding `--no-*` flag (`--no-claude`, `--no-chsh`). `--with-claude` still works for forcing Claude Code in interactive mode without being prompted. Automation scripts that previously used `--non-interactive --with-claude` can drop `--with-claude`; scripts that relied on the old "skip Claude" default need to add `--no-claude`.
- **Post-install now nudges you about the MOTD color when it defaulted.** When the non-interactive path silently falls back to the default Cello banner, the final "Next steps" block explicitly shows `franklin config --color <name>` as step 3 with example names, so users notice they can personalize it instead of silently accepting the default forever.

### Fixed

- **`install.sh` now actually makes zsh the default login shell.** This was a long-standing bug: the installer symlinked `.zshrc` and printed `Restart your shell or run: exec zsh` in the post-install steps but never ran `chsh`, so users logging back in via SSH would land in bash (which doesn't source `.zshrc`) and see none of their Franklin setup. The installer now ensures `zsh` is registered in `/etc/shells`, runs `chsh -s $(command -v zsh)` for the current user (reading the password prompt from `/dev/tty` so it works under `curl | bash` too), and reports whether the change succeeded. Opt out with the new `--no-chsh` flag.
- **`bootstrap.sh` auto-installs missing prerequisites.** Previously, on a fresh machine without `git` (or `curl` / `python3`), the bootstrapper would print `✗ git is required but not found` and bail out, leaving the user to go install the tool by hand before retrying. Bootstrap now detects the platform manager (`brew` on macOS, `apt-get` or `dnf` on Linux) and installs missing prerequisites automatically. On Debian/Ubuntu it also pulls `python3-venv` if the `venv` module isn't importable, so `install.sh` can create its virtual environment later. macOS systems without Homebrew get a clear message with both `xcode-select --install` and the Homebrew URL.

## [2.1.0] - 2026-04-17

### Changed

- **Campfire palette aligned with upstream scales.** The 7 colors in `CAMPFIRE_COLORS` that correspond to Campfire semantic scales (Cello, Terracotta, Black Rock, Sage, Golden Amber, Flamingo, Blue Calx) now pull `dark`/`light` variants directly from Campfire's 11-step scales (`dark` = scale-700, `light` = scale-300, with Blue Calx using scale-100 since the info scale is compressed at the 300-500 end). Replaces hand-rolled HSL shifts, removes six stale "Δ-xx%" comments, and ensures the Franklin MOTD shares its hierarchy with the canonical Campfire design tokens. No user-visible config change is required — `MOTD_COLOR` / `MOTD_COLOR_NAME` keys continue to work.
- **CLI chrome colors moved from Nord to Campfire semantics.** `UI_ERROR_COLOR`, `UI_SUCCESS_COLOR`, `UI_INFO_COLOR`, and `UI_WARNING_COLOR` in `constants.py` — plus their ANSI counterparts in `lib/ui.sh` — now map to Campfire's danger/success/primary/warning 500 values instead of Nord's red/green/blue/yellow. The result is that installer/update log chrome shares the same visual language as the MOTD banner. (Primary-500 is used for info since Campfire's info-500 is too pale to read as chrome on a terminal background.)

### Added

- **Expanded Campfire MOTD palette to 15 colors.** Previously the README advertised 14 Campfire signature names (`clay`, `ember`, `hay`, `moss`, `pine`, `dusk`, `mauve-earth`, `stone`, etc.) but the CLI only accepted 7 — selecting any of the other 8 via `franklin config --color ember` failed. Added `Clay`, `Ember`, `Hay`, `Moss`, `Pine`, `Dusk`, `Mauve Earth`, and `Stone` to `CAMPFIRE_COLORS`, each with `base`/`dark`/`light` variants derived from Campfire's signature palette (base = dark-mode swatch, light = light-mode swatch, dark = base darkened 18% in HSL to match the existing spread). `Black Rock` stays as an alias for `Stone` (same base hex) for backward compatibility.
- **Case-insensitive / kebab-case color names.** `franklin config --color` and `install.sh --color` now accept `ember`, `Ember`, `EMBER`, `mauve-earth`, `Mauve_Earth`, `mauve earth`, etc. — anything that normalizes to a known palette key resolves to the canonical Title Case entry.
- **`eza` as a modern `ls` replacement** (closes #1). Installed via Homebrew (macOS), apt (Ubuntu 24.04+ / Debian 13+), and dnf (Fedora 38+); best-effort on older distros with a warning and graceful fallback. Zshrc aliases `ls`/`ll`/`la`/`lh`/`l` to eza equivalents with Git status + icons when eza is present, and preserves plain-`ls` behaviour when it isn't. New `lt` alias for a two-level tree view.
- **Claude Code install option** in `install.sh` via `--with-claude` / `--no-claude` flags (interactive prompt by default on TTY; skipped in non-interactive mode unless `--with-claude` is passed). Uses Anthropic's native installer (`https://claude.ai/install.sh`) so no Node dependency is required.

### Fixed

- **mise runtime setup on fresh installs:** `install.sh` now ensures `~/.local/bin` is on `PATH` after `curl | sh` so the follow-up `mise install` step is actually invoked on systems where that directory wasn't already exported (common on macOS).
- **mise install failures** are no longer swallowed as non-fatal warnings; they now surface via `ui_error_noexit` and set `INSTALL_FAILED` so the final install summary reflects them.
- **`mise.toml`** now pins `python = "latest"` instead of the invalid `"lts"` alias (Python has no LTS designation; the prior value caused `mise install` to fail to resolve a Python version).

### Documentation

- **README Daily Moves table** now references the real Python subcommands (`franklin doctor`, `franklin update`, `franklin update-all`, `franklin config`, `franklin motd`, `franklin --version`) instead of ghost shell scripts (`update-all.sh`, `update-franklin.sh`) that never existed in this repo.
- **Troubleshooting** uses the correct MOTD env var: `FRANKLIN_SHOW_MOTD` (not the phantom `FRANKLIN_ENABLE_MOTD` / `FRANKLIN_SHOW_MOTD_ON_LOGIN`).
- **Advanced Configuration** documents the new `--with-claude` / `--no-claude` install flags and drops the `update.env` / `FRANKLIN_UPDATE_MODE` section (those env vars aren't wired up in the Python CLI).
- **Development** block references the actual test entry points (`pytest test/test_cli.py`, `test/ui-demo.sh`, `test/sheldon-diagnostic.sh`) instead of scripts that never existed.
- **CLAUDE.md** file tree lists `mise.toml`; testing section shows the current flag surface (`--non-interactive`, `--color`, `--with-claude`, `--no-claude`) with a note on color name normalization; UI Conventions section documents that the Campfire palette is the source of truth for both CLI chrome and MOTD hierarchy.

## [2.0.5] - 2025-02-27

### Fixed

- **macOS / Bash 3:** Installer no longer fails with "declare: -A: invalid option" on systems where Bash is 3.x (e.g. macOS default). Replaced associative array with a portable `case`-based color lookup.

## [2.0.4] - 2025-02-27

### Fixed

- **CRITICAL:** Installer MOTD color step no longer fails with "Cello: unbound variable" when using `set -u`. Resolved by assigning associative array (`COLOR_MAP`) elements individually instead of compound assignment.
- `install.sh --color` and `bootstrap.sh --dir`/`--ref` now validate that a value is provided and exit with a clear error instead of referencing unbound `$2`.
- `test/ui-demo.sh` now correctly sources the shared UI library (`lib/ui.sh`) instead of a non-existent section in `install.sh`.

### Changed

- Removed machine-specific PATH entries (Antigravity, Windsurf) from the zshrc template; user-specific paths should go in `~/.franklin.local.zsh`.
- `/etc/os-release` parsing now uses `${ID:-}` to guard against edge-case distros where `ID` may be unset.
- macOS zshrc now sets `LS_COLORS` (GNU format) alongside `LSCOLORS` so completion coloring works on Darwin.

## [2.0.2] - 2025-12-02

### Changed

- **BREAKING:** Removed NVM lazy loading in favor of traditional eager initialization for reliability in non-interactive shells and agent/CLI tool contexts.

### Fixed

- Node.js and npm now work correctly in non-interactive shells, subprocesses, and when invoked by AI agents or automation tools.
- Commands like `bash -c "npm install"` no longer fail due to undefined wrapper functions.
- **Debian/Ubuntu installation:** Fixed incorrect package name `batcat` → `bat` in apt-get command. The package is named `bat` (executable is `batcat` for conflict avoidance, which the zshrc template already handles via aliases).
- **CRITICAL:** Fixed misleading MOTD services documentation that caused user confusion:
  - Corrected variable name: `MOTD_SERVICES` → `MONITORED_SERVICES` throughout README and CHANGELOG
  - Updated `.franklin.local.zsh` template to clearly explain services MUST be in `~/.config/franklin/config.env`, NOT in the local overrides file
  - Added explicit instructions: `MONITORED_SERVICES="nginx,postgresql,meshtasticd"` (comma-separated) in config.env
  - Clarified that services only appear when running (`systemctl is-active` returns "active")
- Removed outdated Debian/NVM PATH warning from installer (issue was fixed in 2.0.1/2.0.2 with NVM PATH fallback logic and eager loading).

### Technical

This patch prioritizes reliability over the ~200-400ms shell startup time penalty from loading NVM. The lazy loading pattern (introduced in v2.0) was causing failures when:
- Agents spawned non-interactive subshells
- Scripts used absolute paths to node/npm
- Commands were invoked via `bash -c` or similar

Users who need sub-100ms startup can re-enable lazy loading via `~/.franklin.local.zsh`.

## [2.0.1] - 2025-12-02

### Added

- `.franklin.local.zsh` stub now includes commented examples for common options (MOTD flags, update defaults, backup directory, NVM/Node PATH, and custom aliases) so you can customize by uncommenting lines instead of consulting the docs.
- Shared Bash UI library (`franklin/src/lib/ui.sh`) for consistent Campfire styling across shell scripts.
- Comprehensive test suite (`test/test_cli.py`) with 20 pytest smoke tests covering CLI commands, OS detection, UI, constants, and MOTD modules.

### Changed

- Zsh template now respects `FRANKLIN_LOCAL_CONFIG` when loading local overrides, allowing you to relocate the overrides file.
- Installer (`install.sh`) refactored to use shared UI library and added `--non-interactive` and `--color` flags for automation.
- Bootstrap script (`bootstrap.sh`) streamlined with minimal UI functions (full library loads after installation).
- OS family detection now returns `fedora` instead of `rhel` for consistency with install script naming conventions (affects all RHEL-family distros: Fedora, RHEL, CentOS, Rocky, Alma).

### Fixed

- Debian/Linux installs that use NVM no longer drop the active Node version from `PATH` when no `default` alias is configured; Franklin now falls back to the only installed NVM Node version when appropriate.

### Documentation

- Installer prints a Debian/NVM note describing how to restore NVM Node and global `npm` tools on `PATH` if needed.

## [2.0.0] - 2025-11-21

### Added
- First-run color prompt (interactive) with numeric selection; `franklin config --color` supports numbers or hex.
- CI smokes for macOS/Ubuntu with stubbed core tools to validate CLI commands in CI.
- GitHub Actions workflow for CLI smokes; installer now enforces core deps (Sheldon, bat) with exit-on-missing.

### Changed
- Bootstrap invokes `install.sh` with bash for broader Linux (dash/Pi) compatibility; Linux package manager detection now prefers available commands (apt/dnf/yum) for wider distro support.
- Starship prompt: git branch glyph restored (), Node version shows reliably via broader detection.
- Campfire CLI: color controls honor NO_COLOR/`--no-color`; `update`/`update-all` gain dry-run, OS package handlers, and stricter exit codes.
- README updated: correct bootstrap URL, clearer macOS/Linux wording, simplified release workflow for v2 tags.

### Fixed
- Cleaned up color selection to ignore ANSI/arrow key input; prompts remain keyboard-friendly.
- Addressed POSIX/dash failures (`pipefail`) on Raspberry Pi/Bookworm by using bash handoff.

## [1.6.0] - 2025-01-20

### Added

- **UV (Python package installer)** now installed on all platforms (macOS via Homebrew, Linux via official installer)
- **Brewfile-based package management** on macOS for declarative dependency installation
- **TTY detection** for color output - respects `NO_COLOR` environment variable and disables ANSI codes when output is redirected
- **Signal handling** (Ctrl+C) in install/update scripts - properly cleans up temp files and restores terminal state
- **Comprehensive cleanup traps** in spinner UI - prevents corrupted terminal on interrupts
- `FRANKLIN_FORCE_COLORS` and `FRANKLIN_DISABLE_COLORS` environment variables for color override
- Python virtual environment support (`python3-venv`) on Debian/Ubuntu
- Better error messages when installations are interrupted by user

### Changed

- **Core dependencies now required** (not optional) - Antigen, Starship, NVM, and UV must be installed successfully
- **macOS**: Uses `brew bundle` with Brewfile instead of individual package installs
- **Debian/Ubuntu**: Added bat to core packages (was optional), improved Starship fallback installer
- **Fedora/RHEL**: Added bat to core packages, improved Starship fallback installer
- **Exit codes**: Improved consistency - missing files/commands now use exit code 2 (user error) instead of 1
- **Stream handling**: Status messages in `franklin reload` now output to stderr instead of stdout
- Enhanced documentation in `versions.sh` with update instructions and release dates

### Fixed

- **Color codes no longer pollute pipes and redirects** - fixes CI/CD integration and scriptability
- **Terminal state properly restored on Ctrl+C** - no more hidden cursor or corrupted display
- **Temp files cleaned up on interrupt** - prevents orphaned files in `/tmp`
- `franklin reload` now starts a login shell (`exec zsh -l`), preserving login shell status so `logout` command works correctly
- `franklin reload` zsh not found error now uses exit code 2 instead of 1 (correct for user error)

### Documentation

- Added `INSTALL_WORKFLOW_DESIGN.md` - architectural design for v2.0 migration to Sheldon plugin manager
- Added `src/Brewfile` - declarative macOS dependency specification
- Updated `versions.sh` with inline update instructions and version comments

### Technical

This release completes **Phase 0 critical fixes** identified in architectural review, preparing Franklin for v2.0 development:

- CLI now follows Unix Philosophy (stdout for data, stderr for logs)
- Respects [no-color.org](https://no-color.org/) standard for accessibility
- Proper signal handling prevents resource leaks
- Exit codes follow standard conventions
- Scriptability improved: `franklin version | grep "1.5"` now works correctly

## [1.5.7] - 2025-01-15

### Changed

- MOTD banner now uses dual-color design (middle row background uses main background color, creating visual contrast with half-block borders)

## [1.5.6] - 2025-01-15

### Fixed

- UI section banners (install/update) now use consistent color (middle row background matches half-block character color)

## [1.5.5] - 2025-01-15

### Added

- `install` wrapper function for unified package installation across platforms (automatically uses brew/apt/dnf based on OS)
- `franklin reload` command to reload shell configuration (replaces standalone `reload()` function)
- `update-all.sh` now accepts `--franklin-only` to run just the Franklin core update step.
- `franklin update` uses the new flag so it only updates Franklin, while `franklin update-all` retains the full workflow entry point.

### Changed

- Moved `reload` functionality from standalone function to `franklin reload` subcommand, avoiding namespace conflicts with plugin aliases
- MOTD service status indicators now use colored ANSI dots (●) instead of emoji circles for better terminal compatibility

### Fixed

- MOTD service icons now include trailing space for better visual separation from service names
- MOTD memory calculation now uses floating-point arithmetic instead of integer division, fixing "0M" display when RAM usage is less than 1GB
- MOTD services grid now uses correct 1-indexed array access for zsh (was accessing empty cells[0] instead of cells[1])
- MOTD services grid now renders correctly by calculating visible length instead of including ANSI escape codes in length calculations
- MOTD service status icons now render properly (was outputting literal escape sequences instead of colored dots)
- MOTD now displays memory and disk usage in MB when values are less than 1GB (e.g., "512M/3G" instead of "0G/3G")

## [1.4.20] - 2025-01-15

### Fixed

- `.zshrc` now unaliases `reload` before defining the function, preventing "defining function based on alias" parse errors when Antigen plugins define a `reload` alias.
- `update-all.sh` now updates git-based Franklin installs even when the GitHub API is unreachable, falling back to direct `git pull` before checking release tarballs.
- Release status now falls back to the repo `VERSION` file when the GitHub API is unavailable, eliminating spurious "unable to check latest" warnings.
- `_motd_get_services` no longer assigns to zsh's read-only `status` parameter, fixing the "read-only variable: status" warning on Debian-based installs.
- Debian updates now revalidate `sudo` credentials before wrapping apt commands in the spinner, preventing hidden password prompts and apparent hangs.
- Version audit skips git-based Antigen upgrades when local modifications are present, logging a warning instead of failing the entire step.
- Debian installers fall back to the official Starship install script if `snap install starship` fails or snapd is unavailable, ensuring the prompt can be installed non-interactively.
- Antigen installs now clone the full upstream repository (respecting `FRANKLIN_ANTIGEN_VERSION`), ensuring `bin/antigen.zsh` exists and preventing "command not found: antigen" errors.
- `_motd_render_services` uses a non-reserved variable name so zsh no longer warns about `status` when printing services.
- Antigen downloads now use the official single-file endpoint (`https://git.io/antigen`), avoiding broken references to non-existent `bin/` scripts.
- `_motd_service_icon` no longer declares the reserved `status` variable, fixing residual "read-only variable: status" warnings on Debian systems.
- Existing Antigen installs referencing the deprecated `/bin/antigen.zsh` shim are automatically backed up and refreshed to the official single-file script, preventing "command not found: antigen" errors while preserving the legacy copy.
- `_motd_service_icon` now lowercases via `tr`, avoiding the "unrecognized modifier" error seen on older Debian zsh builds.
- `_motd_render_services` truncates long cells using portable arithmetic, eliminating "unrecognized modifier" crashes when drawing the services grid.
- `step_nvm` skips deleting active Node versions when pruning old releases, removing spurious "Failed to remove vXX.Y.Z" warnings on Debian hosts.
- Color helpers now auto-detect terminal capabilities, falling back to 256-color or basic ANSI palettes when truecolor isn't supported so Debian installers render cleanly.
- Truecolor detection now also checks `tput colors` (>= 16777216) so capable Debian terminals get 24-bit badges without needing `COLORTERM=truecolor`.
- UI color bindings now degrade gracefully: if primary Campfire colors aren't available (basic ANSI mode), badges fall back to secondary/neutral palettes instead of purple/gray blocks.
- Fixed a typo in the version audit so `fzf --version` output redirects to `/dev/null` (not `/divnull`), eliminating the Debian warning.
- Version audit now detects uv installs from `~/.local/bin/uv`, so Debian installs see uv as "system" once the official installer runs.
- System packages managed by apt/snap are now labeled as "lagging" instead of "update_available", acknowledging that Debian repos often trail upstream releases.

## [1.4.1] - 2024-11-14

### Fixed

- `update-all.sh` no longer complains about a blank option when run with no arguments (including via `franklin update`); the CLI loop now uses numeric comparison for argument parsing.

## [1.4.0] - 2024-11-14

### Added

- Introduced the `franklin` helper CLI so `franklin -v`, `franklin update`, and `franklin check` work from any shell without spelunking through the install directory.
- `update-all.sh` now self-updates Franklin (git pull or release tarball) so the core files stay in sync before other maintenance steps run.
- Added Python runtime and uv maintenance steps to `update-all.sh` so Homebrew/apt/dnf installs stay current alongside Node/npm.
- `.zshrc` now sources `~/.franklin.local.zsh` (or `FRANKLIN_LOCAL_CONFIG`) so you can keep private aliases outside the repo; the installer creates the stub automatically.
- MOTD automatically shows a Docker/services grid when containers are present or `MONITORED_SERVICES` defines custom daemons to monitor.

### Changed

- **Simplified distribution architecture**: Franklin now ships as a single universal tarball instead of three OS-specific bundles, reducing build complexity while keeping runtime OS detection. The 18KB size difference is negligible compared to eliminated maintenance overhead.
- **Improved project structure**: Source files moved to `src/` directory for cleaner separation between code, tests, documentation, and project metadata. Follows standard conventions for modern projects.
- Completion caching now refreshes once every 24 hours via `FRANKLIN_ZCOMP_CACHE`, speeding up shell startup while keeping completions fresh.
- Spinner frames now reuse the padded badge formatter so the second column stays aligned with other log lines.

### Removed

- OS-specific build bundles (`franklin-macos.tar.gz`, `franklin-debian.tar.gz`, `franklin-fedora.tar.gz`) in favor of single `franklin.tar.gz` containing all platform scripts.
- `scripts/render_os_specific.py` and manifest generation logic—runtime detection handles OS differences cleanly.

## [1.2.3] - 2024-11-13

### Fixed

- Spinner logging now emits ANSI escapes via `%b` so Apple Terminal, Hyper, and other 24-bit terminals render animations correctly instead of printing literal `\033[...]` text.

## [1.2.2] - 2024-11-13

### Added

- Shared `franklin_ui_run_with_spinner` helper provides Campfire-themed animations, stdout-safe logging, and environment overrides for every Bash CLI.

### Changed

- `update-all.sh`, `install.sh`’s version audit, and the release pipeline now consume the centralized spinner helper so long-running steps stay modern without bespoke TTY logic.
- CLI style guide documents the spinner API plus `FRANKLIN_FORCE_SPINNER` / `FRANKLIN_DISABLE_SPINNER` / `FRANKLIN_UI_SPINNER_VERBOSE` for contributors.
- Spinner animation now automatically disables itself when running under CI/dumb terminals/`NO_COLOR`, and `scripts/release.sh` opts out by default so captured logs don’t show raw ANSI control codes.

## [1.2.0] - 2024-11-13

### Added

- Captured the Franklin CLI logging vision in `docs/CLI-UX-Improvement-Plan.md`, keeping the stream separation, badge catalog, and rollout checklist in one place.
- Published a comprehensive UI deep dive plus a CLI style guide so contributors can mirror the Campfire look across every script.

### Changed

- `install.sh`, `update-all.sh`, and all build/release tooling now route diagnostics through `lib/ui.sh`, respect a common `--quiet` flag, and render consistent badges/sections without polluting stdout.
- Release archives now ship the refreshed documentation set (CLI UX plan, UI deep dive, CLI style) so downstream bundles include the latest guidance by default.

## [1.1.5] - 2024-11-13

### Added

- Introduced the Campfire UI palette (Cello/Terracotta/Black Rock + status colors) for installer/update badges, ensuring every non-banner surface shares the same Franklin visual language.
- Franklin signature palettes (Ember/Ash) now power the MOTD banner and installer color picker (use `ember:clay`, `ash:cello`, or any `#hex`).

### Changed

- `.zshrc` reintroduces OS-specific sections (keybindings, `ls` aliases) so Debian/Fedora bundles no longer inherit macOS defaults.
- Section banners in `install.sh` and `update-all.sh` now mirror the Campfire MOTD style exactly: top/bottom glyphs render without background color, and the middle fill uses the lighter Cello shade with base text color for improved contrast.
- `update-all.sh` and `install.sh` now consume the shared Campfire UI helper (`lib/ui.sh`) so badges, section dividers, and colors match the MOTD banner everywhere.
- `scripts/build_release.sh` bundles the new UI helper, skips stray files (e.g., `CHANGELOG.md`), and continues to generate per-OS manifests from a clean staging tree.
- Darkened the Franklin palette via HSL tweaks so prompts and dashboards have better contrast.
- Rebuilt the macOS, Debian, Fedora, and unified release bundles plus manifests to capture the latest assets.
- MOTD banner now uses truecolor sequences when the terminal supports them, falls back to tuned 256-color values otherwise, and expands to the detected terminal width (capped at 80 columns) so headers stay flush edge-to-edge.
- `update-all.sh` and the MOTD now display a 🐢 Franklin release status (current vs. latest) for quick diagnostics.
- MOTD banner regained its Campfire frame and now adds a dedicated "Disk | Memory | Franklin" status row beneath the hostname, with the columns aligned left/center/right as requested.
- Disk usage now derives from the filesystem that backs `$HOME` (configurable via `MOTD_DISK_PATH`) so the numbers match Finder/Disk Utility instead of the tiny system volume slice.
- MOTD version badge falls back to `git describe` when no VERSION file/script exists, so unreleased/dev builds still show a build identifier.
- Status row now uses Nerd Font icons (`` disk, `` memory, turtle for Franklin) and assumes a Nerd Font–patched terminal; document this requirement in README.

### Fixed

- MOTD color picker accepts shorthand/custom hex values (`eee`, `abc`, `123456`) with or without a leading `#`, both when using `--motd-color` and during the interactive installer prompt.
- Spinner logging in `update-all` is now TTY-aware, preventing log flooding when stdout is captured.
- MOTD color prompts now restore `$PATH` correctly and stop clobbering Franklin palette environment variables.
- PATH cleanup during installation removes duplicates without stripping required segments.
- `ls` aliases avoid recursive definitions when Antigen reloads them.
- MOTD helper tests can set `FRANKLIN_TEST_MODE=1` to strip ANSI sequences from bar charts, keeping assertions stable in CI.
- Disk usage readings in the MOTD are now derived from raw `df -k` values, so the used/total numbers match macOS Finder exactly (no more 11 GB when you really have 395 GB on disk).

## [1.1.3] - 2024-11-13

### Changed

- `.zshrc` reintroduces OS-specific sections (keybindings, `ls` aliases) so Debian/Fedora bundles no longer inherit macOS defaults.

### Fixed

- MOTD color picker accepts shorthand/custom hex values (`eee`, `abc`, `123456`) with or without a leading `#`, both when using `--motd-color` and during the interactive installer prompt.

## [1.1.1] - 2024-11-13

### Changed

- Section banners in `install.sh` and `update-all.sh` now mirror the Campfire MOTD style exactly: top/bottom glyphs render without background color, and the middle fill uses the lighter Cello shade with base text color for improved contrast.

## [1.1.0] - 2024-11-13

### Added

- New `scripts/release.sh` automates stamping `VERSION`, building `dist/`, committing, tagging, and uploading GitHub releases (with `--dry-run`/`--no-upload` safety switches).

### Changed

- `update-all.sh` and `install.sh` now consume the shared Campfire UI helper (`lib/ui.sh`) so badges, section dividers, and colors match the MOTD banner everywhere.
- `scripts/build_release.sh` bundles the new UI helper, skips stray files (e.g., `CHANGELOG.md`), and continues to generate per-OS manifests from a clean staging tree.

### Fixed

- `scripts/check_versions.sh` no longer aborts when `npm` isn't on the PATH, so `update-all` completes cleanly even if NPM hasn't been initialized yet.

## [1.0.1] - 2024-11-12

### Added

- Show Franklin palette swatches in the installer to make color selection easier.
- Truecolor detection helper (`franklin_use_truecolor`) plus `FRANKLIN_FORCE_TRUECOLOR` / `FRANKLIN_DISABLE_TRUECOLOR` overrides so shells can force or skip 24-bit colors consistently.
- Automatic environment flagging (e.g., `FRANKLIN_FORCE_TRUECOLOR=1`) ensures the MOTD picks up truecolor palettes just like the installer preview.
- `MOTD_DEBUG_COLORS=1` prints the resolved banner hex, ANSI sequences, and text color so you can see exactly what the MOTD is emitting.
- Added VERSION file generation and helper scripts (`scripts/write_version_file.sh`, `scripts/current_franklin_version.sh`) so releases embed and expose the Franklin build identifier.
- Interactive MOTD color picker now uses a numbered menu (plus custom hex option) so invalid text entries can't accidentally reset the banner color.

### Changed

- Darkened the Franklin palette via HSL tweaks so prompts and dashboards have better contrast.
- Rebuilt the macOS, Debian, Fedora, and unified release bundles plus manifests to capture the latest assets.
- MOTD banner now uses truecolor sequences when the terminal supports them, falls back to tuned 256-color values otherwise, and expands to the detected terminal width (capped at 80 columns) so headers stay flush edge-to-edge.
- `update-all.sh` and the MOTD now display a 🐢 Franklin release status (current vs. latest) for quick diagnostics.
- MOTD banner regained its Campfire frame and now adds a dedicated "Disk | Memory | Franklin" status row beneath the hostname, with the columns aligned left/center/right as requested.
- Disk usage now derives from the filesystem that backs `$HOME` (configurable via `MOTD_DISK_PATH`) so the numbers match Finder/Disk Utility instead of the tiny system volume slice.
- MOTD version badge falls back to `git describe` when no VERSION file/script exists, so unreleased/dev builds still show a build identifier.
- Status row now uses Nerd Font icons (`` disk, `` memory, turtle for Franklin) and assumes a Nerd Font–patched terminal; document this requirement in README.

### Fixed

- Spinner logging in `update-all` is now TTY-aware, preventing log flooding when stdout is captured.
- MOTD color prompts now restore `$PATH` correctly and stop clobbering Franklin palette environment variables.
- PATH cleanup during installation removes duplicates without stripping required segments.
- `ls` aliases avoid recursive definitions when Antigen reloads them.
- MOTD helper tests can set `FRANKLIN_TEST_MODE=1` to strip ANSI sequences from bar charts, keeping assertions stable in CI.
- Disk usage readings in the MOTD are now derived from raw `df -k` values, so the used/total numbers match macOS Finder exactly (no more 11 GB when you really have 395 GB on disk).

## [1.0.0] - 2024-11-12

### Added

- Initial public release of Franklin with macOS, Debian, and Fedora support, bundling Antigen, Starship, NVM, and a signature Campfire MOTD dashboard.
