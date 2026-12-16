#!/usr/bin/env bash
# Franklin Installer (Stage 2)
#
# Purpose: Configure the Franklin environment after bootstrap
#
# This script:
# 1. Detects the platform (macOS/Debian/RHEL) and architecture
# 2. Backs up existing Zsh configuration files
# 3. Prompts for Campfire color selection (interactive mode)
# 4. Installs dependencies via the appropriate package manager
# 5. Sets up Sheldon, Starship, and mise
# 6. Symlinks ~/.zshrc to the Franklin template
# 7. Installs the Franklin CLI via Python
#
# Flags:
#   --non-interactive   Skip interactive prompts (install everything by default,
#                       use the default MOTD color). Opt out of specific steps
#                       with the --no-* flags below.
#   --color NAME        Pre-select MOTD color (e.g., Cello, Terracotta)
#   --with-claude       Install Claude Code even in interactive mode (no prompt)
#   --no-claude         Skip Claude Code installation
#   --no-chsh           Don't change the user's default login shell to zsh

set -euo pipefail

# --- Configuration ---
# FRANKLIN_ROOT is the Python package dir (<install root>/franklin);
# FRANKLIN_INSTALL_ROOT is the repo clone itself. Backups and the venv live
# under the install root so custom locations (bootstrap --dir) stay
# self-contained and `franklin uninstall` can find them via $FRANKLIN_ROOT.
FRANKLIN_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/.." && pwd)"
FRANKLIN_INSTALL_ROOT="$(cd "${FRANKLIN_ROOT}/.." && pwd)"
BACKUP_DIR="${FRANKLIN_INSTALL_ROOT}/backups/$(date +%Y-%m-%d_%H%M%S)"
CONFIG_DIR="${HOME}/.config/franklin"
CONFIG_FILE="${CONFIG_DIR}/config.env"
VENV_DIR="${FRANKLIN_INSTALL_ROOT}/venv"

# --- Parse Arguments ---
NON_INTERACTIVE=false
PRESET_COLOR=""
CLAUDE_CHOICE=""  # "", "yes", or "no"
CHSH_ENABLED=true

while [ $# -gt 0 ]; do
    case "$1" in
        --non-interactive|-y)
            NON_INTERACTIVE=true
            shift
            ;;
        --color)
            if [ $# -lt 2 ]; then
                echo "ERROR: --color requires an argument" >&2
                exit 1
            fi
            PRESET_COLOR="$2"
            shift 2
            ;;
        --with-claude)
            CLAUDE_CHOICE="yes"
            shift
            ;;
        --no-claude)
            CLAUDE_CHOICE="no"
            shift
            ;;
        --no-chsh)
            CHSH_ENABLED=false
            shift
            ;;
        *)
            echo "ERROR: Unknown argument: $1" >&2
            echo "Usage: install.sh [--non-interactive] [--color NAME] [--with-claude|--no-claude] [--no-chsh]" >&2
            exit 1
            ;;
    esac
done

# --- Source shared UI library ---
source "${FRANKLIN_ROOT}/src/lib/ui.sh"

# --- Platform Detection ---
ui_header "Detecting platform"

OS_FAMILY=""
OS_DISTRO=""
OS_ARCH="$(uname -m)"

case "$(uname -s)" in
    Darwin)
        OS_FAMILY="macos"
        OS_DISTRO="macos"
        ;;
    Linux)
        # Parse /etc/os-release
        if [ -f /etc/os-release ]; then
            . /etc/os-release
            case "${ID:-}" in
                debian|ubuntu|pop|elementary|linuxmint|neon|kali|raspbian)
                    OS_FAMILY="debian"
                    OS_DISTRO="$ID"
                    ;;
                fedora|rhel|centos|rocky|almalinux|amzn)
                    OS_FAMILY="fedora"
                    OS_DISTRO="$ID"
                    ;;
                *)
                    ui_error "Unsupported Linux distribution: ${ID:-unknown}"
                    ;;
            esac
        else
            ui_error "Cannot determine Linux distribution (/etc/os-release not found)"
        fi
        ;;
    *)
        ui_error "Unsupported operating system: $(uname -s)"
        ;;
esac

ui_success "Platform: $OS_FAMILY ($OS_DISTRO) on $OS_ARCH"
ui_section_end

# --- Backup Existing Configuration ---
ui_header "Creating backup of existing configuration"

mkdir -p "$BACKUP_DIR"

for file in .zshrc .zprofile .zshenv; do
    filepath="${HOME}/${file}"
    if [ -L "$filepath" ]; then
        # Symlinks (e.g. into a dotfiles repo) can't be meaningfully moved,
        # but record the target so the wiring can be restored by hand.
        ui_branch "Found $file symlink, recording its target in $BACKUP_DIR"
        readlink "$filepath" > "$BACKUP_DIR/${file}.symlink-target"
    elif [ -f "$filepath" ]; then
        ui_branch "Found $file, backing up to $BACKUP_DIR"
        mv "$filepath" "$BACKUP_DIR/"
    fi
done

ui_success "Backup complete"
ui_section_end

# --- Campfire Color Selection ---
ui_header "Configuring MOTD color"

# Default color
MOTD_COLOR="#607a97"  # Cello
MOTD_COLOR_NAME="Cello"
# Tracks whether the user actively chose the color (via --color or the
# interactive picker) vs. silently got the default in non-interactive mode.
# The post-install summary uses this to nudge non-interactive users toward
# `franklin config --color <name>` so they don't miss that they're on default.
COLOR_WAS_DEFAULTED=false

# Pull the canonical color table from constants.py so the shell installer
# and the Python CLI agree on the set of valid names. Stdlib-only emitter,
# so this works even before the Franklin venv is set up.
_CONSTANTS_PY="${FRANKLIN_ROOT}/src/lib/constants.py"
_COLOR_TABLE=""
if [ -f "$_CONSTANTS_PY" ] && command -v python3 >/dev/null 2>&1; then
    _COLOR_TABLE="$(python3 "$_CONSTANTS_PY" 2>/dev/null || true)"
fi

# Handle preset color from --color flag. Accepts Title Case ("Mauve Earth"),
# lowercase ("mauve earth"), and kebab-case ("mauve-earth") forms for any
# Campfire color name. Hex codes (#rrggbb) pass through as custom.
if [ -n "$PRESET_COLOR" ]; then
    # Normalize: lowercase, turn -/_ into spaces, collapse whitespace.
    # Note: put '-' at the end of the tr set so it isn't parsed as a flag.
    PRESET_COLOR_NORM="$(printf '%s' "$PRESET_COLOR" | tr '[:upper:]' '[:lower:]' | tr '_-' '  ' | xargs)"
    PRESET_MATCHED=false
    while IFS='|' read -r _name _base _dark _light; do
        [ -z "$_name" ] && continue
        _key="$(printf '%s' "$_name" | tr '[:upper:]' '[:lower:]')"
        if [ "$_key" = "$PRESET_COLOR_NORM" ]; then
            MOTD_COLOR="$_base"
            MOTD_COLOR_NAME="$_name"
            PRESET_MATCHED=true
            break
        fi
    done <<< "$_COLOR_TABLE"

    if [ "$PRESET_MATCHED" = true ]; then
        ui_success "Using preset color: $MOTD_COLOR_NAME ($MOTD_COLOR)"
    elif [[ "$PRESET_COLOR" =~ ^#[0-9A-Fa-f]{6}$ ]]; then
        MOTD_COLOR="$PRESET_COLOR"
        MOTD_COLOR_NAME="custom"
        ui_success "Using custom color: $MOTD_COLOR"
    else
        ui_warning "Invalid color '$PRESET_COLOR', using default (Cello)"
    fi
# Interactive mode if TTY and not --non-interactive
elif [ -t 0 ] && [ "$NON_INTERACTIVE" = false ]; then
    # Build the picker from the canonical table (all 14 signature colors).
    # "Black Rock" is skipped: it's the legacy alias for Stone and would show
    # as a duplicate swatch. Falls back to the core 7 if the emitter failed.
    MENU_NAMES=()
    MENU_HEXES=()
    if [ -n "$_COLOR_TABLE" ]; then
        while IFS='|' read -r _name _base _dark _light; do
            [ -z "$_name" ] && continue
            [ "$_name" = "Black Rock" ] && continue
            MENU_NAMES+=("$_name")
            MENU_HEXES+=("$_base")
        done <<< "$_COLOR_TABLE"
    else
        MENU_NAMES=("Cello" "Terracotta" "Stone" "Sage" "Golden Amber" "Flamingo" "Blue Calx")
        MENU_HEXES=("#607a97" "#b87b6a" "#747b8a" "#8fb14b" "#f9c574" "#e75351" "#b8c5d9")
    fi

    echo "" >&2
    echo "Select your Campfire color for the MOTD banner:" >&2
    echo "" >&2
    for i in "${!MENU_NAMES[@]}"; do
        show_color "$((i + 1))) ${MENU_NAMES[$i]}" "${MENU_HEXES[$i]}"
    done
    CUSTOM_IDX=$(( ${#MENU_NAMES[@]} + 1 ))
    echo "  ${CUSTOM_IDX}) Custom (enter hex code)" >&2
    echo "" >&2

    read -r -p "Enter choice [1-${CUSTOM_IDX}, default: 1]: " color_choice
    color_choice="${color_choice:-1}"

    if [ "$color_choice" = "$CUSTOM_IDX" ]; then
        read -r -p "Enter hex code (#rrggbb): " custom_color
        # Basic validation
        if [[ "$custom_color" =~ ^#[0-9A-Fa-f]{6}$ ]]; then
            MOTD_COLOR="$custom_color"
            MOTD_COLOR_NAME="custom"
        else
            ui_warning "Invalid hex code, using default (Cello)"
        fi
    elif [[ "$color_choice" =~ ^[0-9]+$ ]] \
        && [ "$color_choice" -ge 1 ] && [ "$color_choice" -le "${#MENU_NAMES[@]}" ]; then
        MOTD_COLOR="${MENU_HEXES[$((color_choice - 1))]}"
        MOTD_COLOR_NAME="${MENU_NAMES[$((color_choice - 1))]}"
    else
        ui_warning "Invalid choice, using default (Cello)"
    fi
else
    ui_branch "Non-interactive mode, using default color (Cello)"
    COLOR_WAS_DEFAULTED=true
fi

# Save color to config
mkdir -p "$CONFIG_DIR"
{
    echo "# Franklin Configuration"
    echo "# Generated: $(date)"
    echo ""
    echo "# MOTD Color (Campfire palette)"
    echo "MOTD_COLOR_NAME=\"${MOTD_COLOR_NAME}\""
    echo "MOTD_COLOR=\"${MOTD_COLOR}\""
    echo ""
    echo "# Monitored Services (comma-separated list)"
    echo "# Example: MONITORED_SERVICES=\"nginx,postgresql,redis\""
    echo "# MONITORED_SERVICES=\"\""
} > "$CONFIG_FILE"
ui_success "MOTD color set to $MOTD_COLOR_NAME ($MOTD_COLOR)"
ui_section_end

# --- Install Dependencies ---
ui_header "Installing dependencies"

INSTALL_FAILED=false

# Detection helper. Appends $2 (package name) to MISSING if $1 (binary) isn't
# on PATH. Keeps each per-platform block readable and lets us skip the package
# manager entirely on a re-run when everything's already installed.
_pkg_need() {
    if ! command -v "$1" >/dev/null 2>&1; then
        MISSING+=("$2")
    fi
}

case "$OS_FAMILY" in
    macos)
        # Check for Homebrew and add to PATH if needed
        if ! command -v brew >/dev/null 2>&1; then
            # Check common Homebrew locations
            if [ -x "/opt/homebrew/bin/brew" ]; then
                # Apple Silicon
                export PATH="/opt/homebrew/bin:$PATH"
                ui_branch "Found Homebrew at /opt/homebrew/bin"
            elif [ -x "/usr/local/bin/brew" ]; then
                # Intel Mac
                export PATH="/usr/local/bin:$PATH"
                ui_branch "Found Homebrew at /usr/local/bin"
            else
                ui_error "Homebrew is required on macOS but not found. Please install it first: https://brew.sh"
            fi
        fi

        MISSING=()
        _pkg_need curl     curl
        _pkg_need git      git
        _pkg_need zsh      zsh
        _pkg_need python3  python3
        _pkg_need bat      bat
        _pkg_need eza      eza
        _pkg_need sheldon  sheldon
        _pkg_need starship starship

        if [ ${#MISSING[@]} -eq 0 ]; then
            ui_branch "All Homebrew packages already installed, skipping brew install"
        else
            ui_branch "Installing via Homebrew: ${MISSING[*]}"
            if ! brew install "${MISSING[@]}" 2>&1 | sed 's/^/      /' >&2; then
                ui_error_noexit "Some Homebrew packages failed to install"
                INSTALL_FAILED=true
            fi
        fi
        ;;

    debian)
        MISSING=()
        _pkg_need curl    curl
        _pkg_need git     git
        _pkg_need zsh     zsh
        _pkg_need python3 python3
        # python3-venv ships as a module, no binary of its own
        if ! python3 -c "import venv" >/dev/null 2>&1; then
            MISSING+=(python3-venv)
        fi
        # python3-pip provides `pip3` and/or `python3 -m pip`
        if ! command -v pip3 >/dev/null 2>&1 && ! python3 -m pip --version >/dev/null 2>&1; then
            MISSING+=(python3-pip)
        fi
        # Debian's `bat` package installs the binary as `batcat` to avoid
        # conflicting with another tool; the zshrc aliases accordingly.
        if ! command -v bat >/dev/null 2>&1 && ! command -v batcat >/dev/null 2>&1; then
            MISSING+=(bat)
        fi

        APT_UPDATED=false
        if [ ${#MISSING[@]} -eq 0 ]; then
            ui_branch "All apt packages already installed, skipping apt-get update"
        else
            ui_branch "Installing via apt: ${MISSING[*]}"
            if sudo apt-get update -qq 2>&1 | sed 's/^/      /' >&2; then
                APT_UPDATED=true
            else
                ui_error_noexit "apt-get update failed"
                INSTALL_FAILED=true
            fi
            if ! sudo apt-get install -y -qq "${MISSING[@]}" 2>&1 | sed 's/^/      /' >&2; then
                ui_error_noexit "Some apt packages failed to install"
                INSTALL_FAILED=true
            fi
        fi

        # Install Sheldon (not in apt)
        if ! command -v sheldon >/dev/null 2>&1; then
            ui_branch "Installing Sheldon..."
            if ! curl --proto '=https' -fLsS https://rossmacarthur.github.io/install/crate.sh | bash -s -- --repo rossmacarthur/sheldon --to ~/.local/bin 2>&1 | sed 's/^/      /' >&2; then
                ui_error_noexit "Sheldon installation failed"
                INSTALL_FAILED=true
            fi
        fi

        # Install Starship (not in apt)
        if ! command -v starship >/dev/null 2>&1; then
            ui_branch "Installing Starship..."
            if ! curl -fsSL https://starship.rs/install.sh | sh -s -- --yes 2>&1 | sed 's/^/      /' >&2; then
                ui_error_noexit "Starship installation failed"
                INSTALL_FAILED=true
            fi
        fi

        # Install eza (best-effort; only in apt on Ubuntu 24.04+ / Debian 13+)
        if ! command -v eza >/dev/null 2>&1; then
            ui_branch "Installing eza..."
            # Refresh the package index if the main install skipped it —
            # otherwise a stale cache fails this for the wrong reason.
            if [ "$APT_UPDATED" = false ]; then
                sudo apt-get update -qq 2>&1 | sed 's/^/      /' >&2 || true
            fi
            if sudo apt-get install -y -qq eza 2>&1 | sed 's/^/      /' >&2; then
                :
            else
                ui_warning "eza not available via apt on this release; ls aliases will fall back to plain ls (install manually from https://github.com/eza-community/eza to enable)"
            fi
        fi
        ;;

    fedora)
        MISSING=()
        _pkg_need curl    curl
        _pkg_need git     git
        _pkg_need zsh     zsh
        _pkg_need python3 python3
        if ! command -v pip3 >/dev/null 2>&1 && ! python3 -m pip --version >/dev/null 2>&1; then
            MISSING+=(python3-pip)
        fi
        _pkg_need bat bat

        if [ ${#MISSING[@]} -eq 0 ]; then
            ui_branch "All dnf packages already installed, skipping dnf install"
        else
            ui_branch "Installing via dnf: ${MISSING[*]}"
            if ! sudo dnf install -y "${MISSING[@]}" 2>&1 | sed 's/^/      /' >&2; then
                ui_error_noexit "Some dnf packages failed to install"
                INSTALL_FAILED=true
            fi
        fi

        # Install Sheldon (not in dnf)
        if ! command -v sheldon >/dev/null 2>&1; then
            ui_branch "Installing Sheldon..."
            if ! curl --proto '=https' -fLsS https://rossmacarthur.github.io/install/crate.sh | bash -s -- --repo rossmacarthur/sheldon --to ~/.local/bin 2>&1 | sed 's/^/      /' >&2; then
                ui_error_noexit "Sheldon installation failed"
                INSTALL_FAILED=true
            fi
        fi

        # Install Starship (not in dnf)
        if ! command -v starship >/dev/null 2>&1; then
            ui_branch "Installing Starship..."
            if ! curl -fsSL https://starship.rs/install.sh | sh -s -- --yes 2>&1 | sed 's/^/      /' >&2; then
                ui_error_noexit "Starship installation failed"
                INSTALL_FAILED=true
            fi
        fi

        # Install eza (best-effort; in dnf on Fedora 38+, may be absent on older RHEL-likes)
        if ! command -v eza >/dev/null 2>&1; then
            ui_branch "Installing eza..."
            if sudo dnf install -y -q eza 2>&1 | sed 's/^/      /' >&2; then
                :
            else
                ui_warning "eza not available via dnf on this release; ls aliases will fall back to plain ls (install manually from https://github.com/eza-community/eza to enable)"
            fi
        fi
        ;;
esac

if [ "$INSTALL_FAILED" = true ]; then
    ui_warning "Some dependencies failed to install. Continuing with available tools..."
fi

ui_success "Dependencies installed"
ui_section_end

# --- Install mise ---
ui_header "Setting up mise"

# https://mise.run installs the binary at ~/.local/bin/mise by default.
# Ensure ~/.local/bin is on PATH for the remainder of this installer so
# subsequent `mise` invocations resolve even on shells that didn't already
# include it (common on macOS).
case ":${PATH}:" in
    *":${HOME}/.local/bin:"*) ;;
    *) export PATH="${HOME}/.local/bin:${PATH}" ;;
esac

if ! command -v mise >/dev/null 2>&1; then
    ui_branch "Installing mise..."
    if ! curl -fsSL https://mise.run | sh 2>&1 | sed 's/^/  /' >&2; then
        ui_error_noexit "mise installer failed"
        INSTALL_FAILED=true
    fi
else
    ui_branch "mise already installed"
fi

# Resolve mise binary path (works even if PATH cache is stale)
MISE_BIN=""
if command -v mise >/dev/null 2>&1; then
    MISE_BIN="$(command -v mise)"
elif [ -x "${HOME}/.local/bin/mise" ]; then
    MISE_BIN="${HOME}/.local/bin/mise"
fi

# Link mise config
MISE_CONFIG_SRC="${FRANKLIN_ROOT}/config/mise.toml"
MISE_CONFIG_LINK="${HOME}/.config/mise/config.toml"
mkdir -p "$(dirname "$MISE_CONFIG_LINK")"
if [ -f "$MISE_CONFIG_SRC" ]; then
    ln -sf "$MISE_CONFIG_SRC" "$MISE_CONFIG_LINK"
    ui_branch "Linked mise config"
fi

# Seed the place for global CLIs. npm globals live inside one Node version,
# so `node = "lts"` moving strands them; mise tools in conf.d don't (#32).
MISE_GLOBAL_CLI="${HOME}/.config/mise/conf.d/global-cli.toml"
if [ ! -e "$MISE_GLOBAL_CLI" ]; then
    mkdir -p "$(dirname "$MISE_GLOBAL_CLI")"
    cat > "$MISE_GLOBAL_CLI" <<'TOML'
# Global CLIs, managed by mise (yours; Franklin never overwrites this file).
#
# Use this instead of `npm install -g`. Franklin pins `node = "lts"`, and
# when the LTS moves, npm globals stay behind in the old Node version and
# their commands stop working. Tools listed here survive Node upgrades.
# After editing, run: mise install && mise reshim

[tools]
# "npm:pnpm" = "latest"
TOML
    ui_branch "Created $MISE_GLOBAL_CLI for global CLIs"
fi

# Install managed runtimes (Node LTS + Python latest)
if [ -n "$MISE_BIN" ]; then
    ui_branch "Installing runtimes via mise (Node LTS, Python latest)..."
    if ! "$MISE_BIN" install 2>&1 | sed 's/^/  /' >&2; then
        ui_error_noexit "mise failed to install one or more runtimes (see output above)"
        INSTALL_FAILED=true
    fi
else
    ui_error_noexit "mise binary not found after install; skipping runtime setup"
    INSTALL_FAILED=true
fi

ui_success "mise ready"
ui_section_end

# --- Install Claude Code ---
ui_header "Claude Code"

# Decision order:
#   1. Already installed -> skip.
#   2. --no-claude -> skip.
#   3. --with-claude -> install without prompting.
#   4. Interactive TTY -> prompt (default: yes).
#   5. Non-interactive (no flag) -> install by default. Non-interactive means
#      "install everything"; use --no-claude to opt out.
if command -v claude >/dev/null 2>&1; then
    ui_branch "Claude Code already installed, skipping"
    CLAUDE_INSTALL=false
elif [ "$CLAUDE_CHOICE" = "no" ]; then
    ui_branch "Skipping Claude Code install (--no-claude)"
    CLAUDE_INSTALL=false
elif [ "$CLAUDE_CHOICE" = "yes" ]; then
    CLAUDE_INSTALL=true
elif [ -t 0 ] && [ "$NON_INTERACTIVE" = false ]; then
    echo "" >&2
    echo "Claude Code is Anthropic's official CLI for Claude." >&2
    echo "It installs to ~/.local/bin/claude and is kept up to date automatically." >&2
    echo "" >&2
    read -r -p "Install Claude Code now? [Y/n]: " claude_reply
    case "${claude_reply:-Y}" in
        n|N|no|NO) CLAUDE_INSTALL=false ;;
        *)         CLAUDE_INSTALL=true ;;
    esac
else
    ui_branch "Non-interactive mode: installing Claude Code by default (use --no-claude to skip)"
    CLAUDE_INSTALL=true
fi

if [ "${CLAUDE_INSTALL:-false}" = true ]; then
    ui_branch "Installing Claude Code via native installer..."
    if ! curl -fsSL https://claude.ai/install.sh | bash 2>&1 | sed 's/^/  /' >&2; then
        ui_error_noexit "Claude Code installer failed (non-fatal, rerun install.sh later)"
    else
        ui_success "Claude Code installed"
    fi
fi

ui_section_end

# --- Set up Python Virtual Environment ---
ui_header "Setting up Python virtual environment"

if [ ! -d "$VENV_DIR" ]; then
    python3 -m venv "$VENV_DIR"
    ui_success "Virtual environment created at $VENV_DIR"
else
    ui_branch "Virtual environment already exists"
fi

# --- Install Franklin CLI ---
ui_header "Installing Franklin CLI"

"$VENV_DIR/bin/pip" install --quiet -e "$FRANKLIN_ROOT" 2>&1 | sed 's/^/  /' >&2 || \
    ui_warning "Failed to install Franklin CLI (non-fatal)"

# Expose only the `franklin` entrypoint on PATH. The venv's bin/ is
# deliberately NOT added to PATH by the zshrc (its python3/pip would shadow
# mise-managed and system Python), so link the one binary users need.
mkdir -p "${HOME}/.local/bin"
if [ -x "$VENV_DIR/bin/franklin" ]; then
    ln -sf "$VENV_DIR/bin/franklin" "${HOME}/.local/bin/franklin"
    ui_branch "Linked franklin CLI into ~/.local/bin"
else
    ui_warning "franklin entrypoint not found in venv; CLI will not be on PATH"
fi

ui_success "Franklin CLI installed"
ui_section_end

# --- Symlink Configuration Files ---
ui_header "Linking configuration files"

# Link .zshrc
ZSHRC_TARGET="${FRANKLIN_ROOT}/templates/zshrc.zsh"
ZSHRC_LINK="${HOME}/.zshrc"

if [ -L "$ZSHRC_LINK" ]; then
    ui_branch "Removing existing .zshrc symlink"
    rm "$ZSHRC_LINK"
fi

ln -sf "$ZSHRC_TARGET" "$ZSHRC_LINK"
ui_success ".zshrc linked to Franklin template"

# Create local overrides stub if it does not exist
LOCAL_CONFIG_PATH="${FRANKLIN_LOCAL_CONFIG:-${HOME}/.franklin.local.zsh}"
if [ ! -f "$LOCAL_CONFIG_PATH" ]; then
    ui_branch "Creating local overrides config at $LOCAL_CONFIG_PATH"
    cat > "$LOCAL_CONFIG_PATH" <<'EOF'
# Franklin local overrides
# ------------------------
# This file is sourced at the end of Franklin's .zshrc to let you customize
# your shell without touching the managed template.

# PATH / Node / npm
# -----------------
# mise manages Node and Python versions globally via ~/.config/mise/config.toml
# (a symlink to Franklin's copy; don't edit it). To pin a project-local
# version, create a .mise.toml in the project directory.
#
# Global CLIs (pnpm, codex, ...): don't use `npm install -g`. Franklin's
# `node = "lts"` floats, and npm globals stay behind in the old Node when the
# LTS moves. List them in ~/.config/mise/conf.d/global-cli.toml instead,
# e.g. "npm:pnpm" = "latest", then run `mise install`.

# MOTD (Message of the Day)
# -------------------------
# Enable/disable the Franklin MOTD banner on login:
# export FRANKLIN_SHOW_MOTD=1   # Set to 0 to disable

# To track services in the MOTD (e.g., nginx, postgresql, meshtasticd):
# Services MUST be added to ~/.config/franklin/config.env, NOT here.
# Edit ~/.config/franklin/config.env and add (comma-separated):
#   MONITORED_SERVICES="nginx,postgresql,meshtasticd"
# Services will only appear if they are running (systemctl is-active)

# Custom aliases and functions
# ----------------------------
# Put any aliases or functions you want to keep private below.
# Example:
# alias gs="git status -sb"
EOF
else
    ui_branch "Local overrides config already exists at $LOCAL_CONFIG_PATH"
fi

# Link Sheldon config
SHELDON_CONFIG_DIR="${HOME}/.config/sheldon"
mkdir -p "$SHELDON_CONFIG_DIR"
ln -sf "${FRANKLIN_ROOT}/config/plugins.toml" "${SHELDON_CONFIG_DIR}/plugins.toml"
ui_success "Sheldon config linked"

# Download Sheldon plugins
if command -v sheldon >/dev/null 2>&1; then
    ui_branch "Downloading Sheldon plugins..."
    sheldon lock --update 2>&1 | sed 's/^/      /' >&2 || ui_warning "Failed to download some plugins"
    ui_success "Sheldon plugins downloaded"
else
    ui_warning "Sheldon not found, skipping plugin download"
fi

# Link Starship config
STARSHIP_CONFIG="${HOME}/.config/starship.toml"
ln -sf "${FRANKLIN_ROOT}/config/starship.toml" "$STARSHIP_CONFIG"
ui_success "Starship config linked"
ui_section_end

# --- Modern terminal terminfo entries ---
# When users SSH in from a modern terminal like Ghostty
# (TERM=xterm-ghostty) and the host's terminfo doesn't know that entry,
# zsh's line editor mis-computes column widths (-> duplicated characters
# while typing) and color escapes get emitted literally.
#
# Ghostty's official terminfo install method is to push from the LOCAL
# machine: `infocmp -x xterm-ghostty | ssh host -- tic -x -` (see
# https://ghostty.org/docs/help/terminfo). That can't run during this
# install — we're on the target host, not the source. We fall back to
# fetching the upstream terminfo source and compiling it into
# ~/.terminfo (no sudo). If the fetch fails, we point the user at the
# official command. Either way, the zshrc TERM fallback (set TERM to
# xterm-256color when unknown) keeps things working in the meantime.
ui_header "Installing modern terminal terminfo entries"

GHOSTTY_TERMINFO_URL="https://raw.githubusercontent.com/ghostty-org/ghostty/main/src/terminfo/ghostty.terminfo"
GHOSTTY_OFFICIAL_HINT="For canonical install, run from your local machine: infocmp -x xterm-ghostty | ssh ${USER}@<this-host> -- tic -x -"

if ! command -v tic >/dev/null 2>&1; then
    ui_warning "tic not found (ncurses-bin missing); skipping Ghostty terminfo install"
    ui_branch "$GHOSTTY_OFFICIAL_HINT"
elif infocmp xterm-ghostty >/dev/null 2>&1; then
    ui_branch "Ghostty terminfo already present, skipping"
else
    ui_branch "Installing Ghostty terminfo into ~/.terminfo (best-effort fetch from upstream)..."
    if curl -fsSL "$GHOSTTY_TERMINFO_URL" | tic -x -o "${HOME}/.terminfo" - 2>&1 | sed 's/^/      /' >&2 \
       && infocmp xterm-ghostty >/dev/null 2>&1; then
        ui_success "Ghostty terminfo installed (xterm-ghostty)"
    else
        ui_warning "Ghostty terminfo install failed; zshrc TERM fallback will apply"
        ui_branch "$GHOSTTY_OFFICIAL_HINT"
    fi
fi

ui_section_end

# --- Set zsh as the default login shell ---
# Without this, SSH sessions and new terminals will still land in whatever
# shell was the default (bash on most Linux distros), meaning the Franklin
# .zshrc never gets sourced. Opt out with --no-chsh.
ui_header "Setting zsh as the default login shell"

CHSH_CHANGED=false
CHSH_SKIPPED_REASON=""

_install_ensure_zsh_in_shells() {
    local zsh_path="$1"
    # /etc/shells exists on every supported OS; if the path is already there
    # we don't need sudo (and this is the usual case — apt/dnf/brew register
    # zsh automatically during install).
    if [ -f /etc/shells ] && grep -Fxq "$zsh_path" /etc/shells; then
        return 0
    fi
    # Only reaches here if zsh was installed in some unusual way that left it
    # out of /etc/shells. Don't swallow stderr so the user can see any sudo
    # password prompt.
    ui_branch "Registering $zsh_path in /etc/shells (sudo required)..."
    if echo "$zsh_path" | sudo tee -a /etc/shells >/dev/null; then
        return 0
    fi
    return 1
}

if [ "$CHSH_ENABLED" != true ]; then
    CHSH_SKIPPED_REASON="--no-chsh flag was passed"
elif ! command -v zsh >/dev/null 2>&1; then
    CHSH_SKIPPED_REASON="zsh is not on PATH (dependency install may have failed)"
elif ! command -v chsh >/dev/null 2>&1; then
    CHSH_SKIPPED_REASON="chsh is not available on this system"
else
    ZSH_PATH="$(command -v zsh)"
    CURRENT_SHELL="${SHELL:-}"

    if [ "$CURRENT_SHELL" = "$ZSH_PATH" ]; then
        ui_branch "zsh is already the default shell ($ZSH_PATH)"
    else
        if _install_ensure_zsh_in_shells "$ZSH_PATH"; then
            # chsh prompts for the user's password via PAM. Two pitfalls to
            # dodge here:
            #   1. When install.sh is launched via `curl | bash`, stdin is
            #      the pipe so the prompt can't read. Redirect from /dev/tty
            #      so the prompt reads from the user's actual terminal.
            #   2. The "Password:" prompt is printed WITHOUT a trailing
            #      newline. If we pipe chsh's stderr through `sed`, sed's
            #      line-buffering swallows the prompt until a newline shows
            #      up — the user sees nothing, hits Enter thinking it hung,
            #      and PAM rejects the empty password. So we do NOT pipe
            #      chsh output at all: it inherits stderr directly and the
            #      prompt appears instantly.
            if [ ! -c /dev/tty ]; then
                CHSH_SKIPPED_REASON="no controlling TTY for chsh password prompt"
            else
                ui_branch "Changing default shell to $ZSH_PATH"
                ui_branch "chsh will prompt for your login password below:"
                echo "" >&2
                # Redirect stdin AND stderr explicitly to /dev/tty so the PAM
                # prompt is guaranteed visible and readable regardless of how
                # install.sh's own fds were wired up by the caller.
                if chsh -s "$ZSH_PATH" </dev/tty 2>/dev/tty; then
                    echo "" >&2
                    CHSH_CHANGED=true
                else
                    echo "" >&2
                    ui_warning "chsh failed. You can finish the change manually: chsh -s $ZSH_PATH"
                    CHSH_SKIPPED_REASON="chsh invocation failed"
                fi
            fi
        else
            ui_warning "Could not register $ZSH_PATH in /etc/shells (sudo prompt may have been declined)"
            CHSH_SKIPPED_REASON="zsh is not in /etc/shells"
        fi
    fi
fi

if [ "$CHSH_CHANGED" = true ]; then
    ui_success "Default shell set to zsh (log out and back in for it to take effect)"
elif [ -n "$CHSH_SKIPPED_REASON" ]; then
    ui_warning "Did not change default shell: $CHSH_SKIPPED_REASON"
fi
ui_section_end

# --- Post-Install Instructions ---
ui_final_success "Franklin installation complete!"
echo "" >&2
echo "Next steps:" >&2
if [ "$CHSH_CHANGED" = true ]; then
    echo "  1. Log out and back in (or open a new terminal) so zsh becomes your login shell." >&2
    echo "     For this session, run: exec zsh" >&2
else
    echo "  1. Restart your shell or run: exec zsh" >&2
    echo "     To also make zsh your default shell: chsh -s \"$(command -v zsh 2>/dev/null || echo /usr/bin/zsh)\"" >&2
fi
echo "" >&2
echo "  2. Verify installation with: franklin doctor" >&2
echo "" >&2

# MOTD color nudge: if the non-interactive path silently defaulted to Cello,
# tell the user loudly so they don't miss that they can personalize it.
if [ "$COLOR_WAS_DEFAULTED" = true ]; then
    echo "  3. Your MOTD banner color is set to the default (Cello). Pick your own:" >&2
    echo "     franklin config --color <name>   # clay, ember, sage, flamingo, mauve-earth, ..." >&2
    echo "     (14 Campfire colors available; see README or run 'franklin config' for the picker)" >&2
    echo "" >&2
fi
