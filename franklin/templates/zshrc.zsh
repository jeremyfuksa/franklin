# Franklin .zshrc Template
# ========================
# A modern, cross-platform Zsh configuration

# --- Environment Setup ---
# ~/.zshrc is a symlink to <root>/franklin/templates/zshrc.zsh, so resolve the
# install root from the link target. This keeps custom install locations
# (bootstrap --dir) working; fall back to the default path if the file was
# copied instead of linked.
if [[ -L "${HOME}/.zshrc" ]]; then
    # :A resolves the symlink; three :h strip templates/ franklin/ -> root
    _franklin_zshrc_target="${${:-${HOME}/.zshrc}:A}"
    export FRANKLIN_ROOT="${_franklin_zshrc_target:h:h:h}"
    unset _franklin_zshrc_target
else
    export FRANKLIN_ROOT="${HOME}/.local/share/franklin"
fi
export FRANKLIN_CONFIG="${HOME}/.config/franklin"

# --- TERM Fallback ---
# If the TERM value advertised by the connecting terminal isn't known to this
# host's terminfo database, zsh's line editor mis-computes column widths
# (causing duplicated/garbled characters as you type) and color escapes get
# rendered literally. Most commonly hits Ghostty (TERM=xterm-ghostty) SSH'ing
# into a host where ghostty terminfo isn't installed. Falling back to
# xterm-256color preserves 256-color support and a sane line editor without
# requiring any per-host setup.
#
# When we fall back, also advertise truecolor via COLORTERM (unless the
# client already set one). The TERM fallback only triggers when an unknown —
# almost always modern — terminal is connecting, and every modern terminal
# (Ghostty, Kitty, WezTerm, iTerm2, Alacritty, …) renders 24-bit color
# escapes natively regardless of terminfo. Apps that check COLORTERM
# (Starship, bat, nvim, fzf, delta, …) will then still emit truecolor
# sequences instead of quantising to the 256-color palette implied by TERM.
# (Guard on infocmp existing: without it we can't tell known from unknown
# TERMs, and rewriting a valid TERM would be worse than doing nothing.)
if [[ -n "${TERM:-}" ]] && command -v infocmp >/dev/null 2>&1 \
    && ! infocmp -q "$TERM" >/dev/null 2>&1; then
    export TERM=xterm-256color
    : "${COLORTERM:=truecolor}"
    export COLORTERM
fi

# --- PATH Management ---
# Clean and deduplicate PATH, ensuring all required directories are present

# Function to deduplicate PATH
_franklin_dedupe_path() {
    local input_path="${1:-$PATH}"
    local path_array=("${(s/:/)input_path}")
    local -A seen
    local deduped_path=""
    
    for dir in $path_array; do
        if [[ -z "${seen[$dir]}" && -d "$dir" ]]; then
            seen[$dir]=1
            if [[ -z "$deduped_path" ]]; then
                deduped_path="$dir"
            else
                deduped_path="$deduped_path:$dir"
            fi
        fi
    done
    
    echo "$deduped_path"
}

# Resolve mise-managed shims directory for early PATH setup
_franklin_mise_shims_bin() {
    local shims_dir="${HOME}/.local/share/mise/shims"
    if [[ -d "$shims_dir" ]]; then
        echo "$shims_dir"
    fi
}

# Build clean PATH with required directories
_franklin_setup_path() {
    local new_path=""

    # Priority directories (checked in order).
    # NOTE: the Franklin venv's bin/ is deliberately NOT added here — it
    # contains python3/pip symlinks that would shadow mise-managed and system
    # Python in every shell. install.sh symlinks just the `franklin`
    # entrypoint into ~/.local/bin instead.
    local priority_dirs=(
        "${HOME}/.local/bin"
    )

    local mise_shims_bin="$(_franklin_mise_shims_bin)"
    if [[ -n "$mise_shims_bin" ]]; then
        priority_dirs+=("$mise_shims_bin")
    fi

    # Platform-specific directories
    case "$(uname -s)" in
        Darwin)
            # macOS - add Homebrew paths
            if [ -d "/opt/homebrew/bin" ]; then
                priority_dirs+=("/opt/homebrew/bin" "/opt/homebrew/sbin")
            elif [ -d "/usr/local/bin" ]; then
                priority_dirs+=("/usr/local/bin" "/usr/local/sbin")
            fi
            ;;
    esac
    
    # Add priority directories first
    for dir in "${priority_dirs[@]}"; do
        if [ -d "$dir" ]; then
            if [[ -z "$new_path" ]]; then
                new_path="$dir"
            else
                new_path="$new_path:$dir"
            fi
        fi
    done
    
    # Append existing PATH
    if [[ -n "$PATH" ]]; then
        new_path="$new_path:$PATH"
    fi
    
    # Deduplicate and export
    export PATH="$(_franklin_dedupe_path "$new_path")"
}

# Initialize PATH
_franklin_setup_path

# --- Platform Normalization ---
# Detect OS and set platform-specific variables
case "$(uname -s)" in
    Darwin)
        # macOS (BSD-based)
        export CLICOLOR=1
        export LSCOLORS="ExGxBxDxCxEgEdxbxgxcxd"
        # LS_COLORS for zsh completion (GNU format; ls uses LSCOLORS)
        export LS_COLORS="di=1;34:ln=1;36:so=1;31:pi=1;33:ex=1;32:bd=1;34;46:cd=1;34;43:su=0;41:sg=0;46:tw=0;42:ow=0;43"
        alias ls="ls -G"
        alias grep="grep --color=auto"
        ;;
    Linux)
        # Linux (GNU-based)
        export LS_COLORS="di=1;34:ln=1;36:so=1;31:pi=1;33:ex=1;32:bd=1;34;46:cd=1;34;43:su=0;41:sg=0;46:tw=0;42:ow=0;43"
        alias ls="ls --color=auto"
        alias grep="grep --color=auto"

        # Debian/Ubuntu ships bat as 'batcat'. `cat` itself is left alone:
        # bat doesn't take cat's flags (-v, -A, -e), so aliasing it broke them.
        if command -v batcat >/dev/null 2>&1; then
            alias bat="batcat"
        fi
        ;;
esac

# --- Standard Aliases ---
alias ll="ls -lAh"
alias la="ls -A"
alias lh="ls -lh"
alias l="ls -CF"

# --- eza (enhanced ls) ---
# If eza is installed, override the ls aliases above with eza equivalents.
# Icons render correctly when a Nerd Font is active (Franklin's MOTD already
# requires one); --icons=auto degrades gracefully on non-Nerd-Font terminals.
if command -v eza >/dev/null 2>&1; then
    alias ls="eza --group-directories-first --icons=auto"
    alias ll="eza -l  --group-directories-first --icons=auto --git"
    alias la="eza -la --group-directories-first --icons=auto --git"
    alias lh="eza -lh --group-directories-first --icons=auto"
    alias l="eza -CF  --group-directories-first --icons=auto"
    alias lt="eza --tree --level=2 --icons=auto"
fi

# Navigation shortcuts
alias ..="cd .."
alias ...="cd ../.."
alias ....="cd ../../.."
alias ~="cd ~"

# --- History Configuration ---
HISTFILE="${HOME}/.zsh_history"
HISTSIZE=200000
SAVEHIST=200000

# History options
setopt APPEND_HISTORY          # Append to history file
setopt SHARE_HISTORY           # Share history across sessions
setopt HIST_IGNORE_DUPS        # Don't record duplicate commands
setopt HIST_IGNORE_SPACE       # Don't record commands starting with space
setopt HIST_REDUCE_BLANKS      # Remove superfluous blanks
setopt EXTENDED_HISTORY        # Record timestamp in history

# --- Plugin Loading (Sheldon) ---
# Sheldon is a fast, modern plugin manager. Loaded BEFORE compinit so that
# plugins which extend fpath (zsh-completions) are picked up by the
# completion system.
#
# Plugins that register completions (e.g. oh-my-zsh's git plugin) call
# `compdef` at source time, but compdef only exists once compinit has run.
# Queue those calls in a stub and replay them right after compinit defines
# the real compdef.
# oh-my-zsh plugins (loaded individually, without oh-my-zsh.sh) cache into
# $ZSH_CACHE_DIR; oh-my-zsh.sh normally sets it, so set it here (#34).
export ZSH_CACHE_DIR="${ZSH_CACHE_DIR:-${XDG_CACHE_HOME:-$HOME/.cache}/zsh}"
[[ -d "$ZSH_CACHE_DIR" ]] || mkdir -p "$ZSH_CACHE_DIR"

typeset -ga _franklin_compdef_queue=()
compdef() { _franklin_compdef_queue+=("${(j: :)${(@q)@}}"); }

if command -v sheldon >/dev/null 2>&1; then
    eval "$(sheldon source)"
fi

# --- Completion System ---
autoload -Uz compinit
compinit  # (re)defines the real compdef, replacing the queue stub above

# Replay compdef calls queued during plugin loading
for _franklin_compdef_args in "${_franklin_compdef_queue[@]}"; do
    eval "compdef ${_franklin_compdef_args}"
done
unset _franklin_compdef_args _franklin_compdef_queue

# Case-insensitive completion
zstyle ':completion:*' matcher-list 'm:{a-zA-Z}={A-Za-z}'

# Colored completion (different colors for dirs/files/etc)
zstyle ':completion:*' list-colors "${(s.:.)LS_COLORS}"

# --- Keybindings ---
# Use Emacs-style keybindings
bindkey -e

# Bind Up/Down to history substring search. The plugin defines the widgets
# but does not bind keys itself; fall back to prefix search if it's absent.
if [[ -n "${widgets[history-substring-search-up]:-}" ]]; then
    bindkey '^[[A' history-substring-search-up
    bindkey '^[[B' history-substring-search-down
else
    bindkey '^[[A' up-line-or-search
    bindkey '^[[B' down-line-or-search
fi

# Home/End keys
bindkey '^[[H' beginning-of-line
bindkey '^[[F' end-of-line

# Ctrl+Left/Right: Jump by word
bindkey '^[[1;5C' forward-word
bindkey '^[[1;5D' backward-word

# Delete key
bindkey '^[[3~' delete-char

# --- Prompt (Starship) ---
# Starship is a cross-shell prompt
if command -v starship >/dev/null 2>&1; then
    eval "$(starship init zsh)"
fi

# --- mise (Runtime Manager) ---
# Activate mise for Node.js and Python version management
if command -v mise >/dev/null 2>&1; then
    eval "$(mise activate zsh)"
fi

# --- UV (Python Package Manager) ---
# Ensure uv is on PATH if installed
if [ -f "${HOME}/.local/bin/uv" ]; then
    export PATH="${HOME}/.local/bin:${PATH}"
fi

# --- SSH Window Tint ---
# Opt-in via config.env:
#   SSH_TINTS="campfire=#2b303b:#8a93a6,kcmesh|161.35.226.162=#4a1212:#e75351,*=#2a2140:#8b7a9f"
# Each entry is names=#tint[:#accent] or names=<theme>; `|` separates names
# for one host. A theme is a file in franklin/config/ssh-themes (Campfire with
# its neutrals hued toward the server: flamingo, pine, amber, sage, cello,
# dusk): the whole palette follows the host, and the file supplies the tint
# and the accent.
# While ssh is connected, the terminal background (OSC 11) takes the tint of
# the destination; it is reset (OSC 111) on disconnect. A name also matches
# its first label, so `campfire` covers campfire.local; `*` covers every other
# host (omit it to leave them untinted). Hex colors only: keep tints dark.
# The accent is the bright partner of the tint: on a host reached over ssh,
# the prompt's hostname pill takes it, so the same config.env on every
# machine keeps the window and the prompt in one color.
if [[ -o interactive && -r "${FRANKLIN_CONFIG}/config.env" ]]; then
    typeset -gA _franklin_ssh_tints _franklin_ssh_accents _franklin_ssh_themes
    () {
        local line pair name tint accent theme
        for line in "${(@f)$(<"${FRANKLIN_CONFIG}/config.env")}"; do
            [[ $line == SSH_TINTS=* ]] || continue
            line=${${line#SSH_TINTS=}//[\"[:space:]]/}
            for pair in ${(s:,:)line}; do
                theme=
                if [[ $pair =~ '^([^=]+)=(#[0-9a-fA-F]{6})(:(#[0-9a-fA-F]{6}))?$' ]]; then
                    tint=$match[2] accent=$match[4]
                elif [[ $pair =~ '^([^=]+)=([a-z0-9-]+)$' ]]; then
                    theme="${FRANKLIN_ROOT}/franklin/config/ssh-themes/${match[2]}"
                    [[ -r $theme ]] || continue
                    tint=${${(M)${(f)"$(<$theme)"}:#background = *}#background = }
                    accent=${${(M)${(f)"$(<$theme)"}:#\# pill-accent = *}#\# pill-accent = }
                else
                    continue
                fi
                for name in ${(s:|:)match[1]}; do
                    # `*` as a subscript means every element, so store it as .default
                    [[ $name == '*' ]] && name=.default
                    _franklin_ssh_tints[$name]=$tint
                    [[ -n $accent ]] && _franklin_ssh_accents[$name]=$accent
                    [[ -n $theme ]] && _franklin_ssh_themes[$name]=$theme
                done
            done
        done
    }
    # On a host reached over ssh, this host's accent colors the prompt's
    # hostname pill (see Prompt Colors below) and the MOTD banner.
    if [[ -n $SSH_CONNECTION ]]; then
        () {
            local accent=${_franklin_ssh_accents[$HOST]:-${_franklin_ssh_accents[${HOST%%.*}]:-${_franklin_ssh_accents[.default]}}}
            [[ -n $accent ]] && export FRANKLIN_HOST_ACCENT=$accent
        }
    fi
    if (( ${#_franklin_ssh_tints} )); then
        ssh() {
            local host bg theme line key
            # `ssh -G` resolves the destination through ~/.ssh/config without
            # connecting, so flags, user@host and remote commands all work.
            host=$(command ssh -G "$@" 2>/dev/null | awk '$1 == "hostname" { print $2; exit }')
            if [[ -n $host ]]; then
                for key in $host ${host%%.*} .default; do
                    bg=${_franklin_ssh_tints[$key]}
                    [[ -n $bg ]] && { theme=${_franklin_ssh_themes[$key]}; break }
                done
            fi
            [[ -n $bg ]] || { command ssh "$@"; return }
            printf '\e]11;%s\a' "$bg"
            # A theme also sends the text color and the 16 palette colors
            # (OSC 10 / OSC 4); OSC 110 / 104 put Campfire back
            if [[ -n $theme ]]; then
                for line in "${(@f)$(<$theme)}"; do
                    case $line in
                        foreground\ =\ *) printf '\e]10;%s\a' "${line#foreground = }" ;;
                        palette\ =\ *) line=${line#palette = }; printf '\e]4;%s;%s\a' "${line%%=*}" "${line#*=}" ;;
                    esac
                done
            fi
            { command ssh "$@" } always {
                printf '\e]111\a'
                [[ -n $theme ]] && printf '\e]110\a\e]104\a'
            }
        }
    fi
    unset _franklin_ssh_accents
fi

# --- Prompt Colors ---
# Two pills take their color from the environment: the hostname over ssh
# (FRANKLIN_HOST_ACCENT, above) and the git repo's name, from PROJECT_COLORS
# in config.env, keyed by the repo folder's name:
#   PROJECT_COLORS="jeremyfuksa.com=#f9c574,bearpaw=#8fb14b"
# Other repos keep the config's default (Stone). Starship can't read colors
# from the environment, so each color pair gets a copy of its config with the
# palette filled in, cached and reused; the repo is looked up on cd, not on
# every prompt.
if [[ -o interactive ]]; then
    typeset -gA _franklin_project_colors
    typeset -g _franklin_starship_cache="${XDG_CACHE_HOME:-${HOME}/.cache}/franklin"
    typeset -g _franklin_starship_base="${STARSHIP_CONFIG:-${HOME}/.config/starship.toml}"
    # A nested shell inherits STARSHIP_CONFIG pointing into the cache
    [[ $_franklin_starship_base == $_franklin_starship_cache/* ]] &&
        _franklin_starship_base="${HOME}/.config/starship.toml"
    if [[ -r "${FRANKLIN_CONFIG}/config.env" ]]; then
        () {
            local line pair
            for line in "${(@f)$(<"${FRANKLIN_CONFIG}/config.env")}"; do
                [[ $line == PROJECT_COLORS=* ]] || continue
                line=${${line#PROJECT_COLORS=}//[\"[:space:]]/}
                for pair in ${(s:,:)line}; do
                    [[ $pair =~ '^([^=]+)=(#[0-9a-fA-F]{6})$' ]] &&
                        _franklin_project_colors[$match[1]]=$match[2]
                done
            done
        }
    fi
    _franklin_prompt_colors() {
        local host=$FRANKLIN_HOST_ACCENT project= top out
        local -a edits
        if (( ${#_franklin_project_colors} )) && top=$(git rev-parse --show-toplevel 2>/dev/null); then
            project=${_franklin_project_colors[${top:t}]}
        fi
        if [[ -z $host && -z $project ]]; then
            [[ $STARSHIP_CONFIG == $_franklin_starship_cache/* ]] && export STARSHIP_CONFIG=$_franklin_starship_base
            return
        fi
        out="$_franklin_starship_cache/starship-${host#\#}-${project#\#}.toml"
        if [[ ! $out -nt $_franklin_starship_base ]]; then
            [[ -r $_franklin_starship_base ]] || return
            [[ -n $host ]] && edits+=(-e "s/^host_accent = .*/host_accent = \"${host}\"/")
            [[ -n $project ]] && edits+=(-e "s/^project_accent = .*/project_accent = \"${project}\"/")
            # Write aside and rename, so a shell starting alongside never reads half a file
            mkdir -p "$_franklin_starship_cache" &&
                sed "${edits[@]}" "$_franklin_starship_base" >| "$out.$$" &&
                mv -f "$out.$$" "$out" || return
        fi
        export STARSHIP_CONFIG=$out
    }
    autoload -Uz add-zsh-hook
    add-zsh-hook chpwd _franklin_prompt_colors
    _franklin_prompt_colors
fi

# --- Local Overrides ---
# Load user's local customizations (if present)
: "${FRANKLIN_LOCAL_CONFIG:=${HOME}/.franklin.local.zsh}"
[ -f "$FRANKLIN_LOCAL_CONFIG" ] && source "$FRANKLIN_LOCAL_CONFIG"

# --- MOTD (Message of the Day) ---
# Display the Campfire banner on new shells (interactive only)
# Set FRANKLIN_SHOW_MOTD=0 to disable, or FRANKLIN_SHOW_MOTD=1 to force enable
if [[ -o interactive ]] && [[ "${FRANKLIN_SHOW_MOTD:-1}" != "0" ]]; then
    if command -v franklin >/dev/null 2>&1; then
        franklin motd
    fi
fi
