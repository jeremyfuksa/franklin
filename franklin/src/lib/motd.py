"""
MOTD (Message of the Day) Generator

Implements the Campfire-style MOTD banner with:
- Rich color palette (dark/base/light variants)
- Horizontal rule dividers
- System stats with ASCII progress bars
- Docker containers status (grid layout)
- System services status (grid layout)
"""

import colorsys
import os
import platform
import re
import socket
import subprocess
import time
import shutil
from pathlib import Path
from typing import Optional, List, Dict, Tuple

import psutil
from rich.console import Console
from rich.text import Text

from .constants import (
    CAMPFIRE_COLORS,
    DEFAULT_CAMPFIRE_COLOR,
    MOTD_MAX_WIDTH,
    MOTD_MIN_WIDTH,
    CONFIG_FILE,
    GLYPH_ACTION,
    GLYPH_ERROR,
    UI_ERROR_COLOR,
    UI_WARNING_COLOR,
)


_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _derive_variants(hex_color: str) -> Dict[str, str]:
    """Derive base/dark/light variants from a single hex color via HLS shifts.

    Mirrors the spacing of the curated CAMPFIRE_COLORS entries (dark ~30%
    darker, light ~50% lighter in HLS L space) so a user-supplied custom
    color slots into the existing MOTD layout without looking out of place.
    """
    hex_value = hex_color.lstrip("#")
    r = int(hex_value[0:2], 16) / 255
    g = int(hex_value[2:4], 16) / 255
    b = int(hex_value[4:6], 16) / 255
    h, l, s = colorsys.rgb_to_hls(r, g, b)

    def _to_hex(hh: float, ll: float, ss: float) -> str:
        ll = max(0.0, min(1.0, ll))
        rr, gg, bb = colorsys.hls_to_rgb(hh, ll, ss)
        return "#{:02x}{:02x}{:02x}".format(
            int(round(rr * 255)), int(round(gg * 255)), int(round(bb * 255))
        )

    return {
        "base": _to_hex(h, l, s),
        "dark": _to_hex(h, l * 0.65, s),
        "light": _to_hex(h, l + (1 - l) * 0.5, s),
    }


def get_franklin_version() -> str:
    """Read Franklin version from VERSION file.

    Checks the install root first (works for any install layout), then falls
    back to the repo-relative path (works for editable installs / PYTHONPATH
    invocations where FRANKLIN_ROOT may not exist yet).
    """
    from .constants import FRANKLIN_ROOT

    for version_file in (
        FRANKLIN_ROOT / "VERSION",
        Path(__file__).parent.parent.parent.parent / "VERSION",
    ):
        if version_file.exists():
            return version_file.read_text().strip()
    return "unknown"


UPDATE_CHECK_INTERVAL = 24 * 60 * 60  # seconds between background fetches


def _git(*args: str) -> Optional[str]:
    """Run git against the install root; return stdout, or None on any failure."""
    from .constants import FRANKLIN_ROOT

    try:
        result = subprocess.run(
            ["git", "-C", str(FRANKLIN_ROOT), *args],
            capture_output=True,
            text=True,
            timeout=2,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def get_install_version() -> str:
    """Version of the installed checkout, e.g. ``2.2.0+4 (dfb75c9)``.

    Between releases the install sits on merges past the last tag, so the
    bare VERSION file understates it. ``--first-parent`` counts merges on
    main, not the commits inside each PR. Falls back to VERSION when no tag
    is reachable (e.g. a shallow clone that hasn't fetched history yet).
    """
    described = _git("describe", "--tags", "--first-parent", "--long", "--match", "v*")
    match = re.fullmatch(r"v(.+)-(\d+)-g([0-9a-f]+)", described or "")
    if not match:
        return get_franklin_version()
    tag, ahead, sha = match.groups()
    return tag if ahead == "0" else f"{tag}+{ahead} ({sha})"


def get_updates_behind() -> Optional[int]:
    """Merges on the upstream branch that the install doesn't have yet.

    Reads only local refs; the background fetch in ``refresh_update_check``
    keeps them current. None when there is no upstream to compare against.
    """
    count = _git("rev-list", "--count", "--first-parent", "HEAD..@{upstream}")
    return int(count) if count and count.isdigit() else None


def update_check_enabled() -> bool:
    """False when config.env sets ``UPDATE_CHECK="0"``."""
    try:
        for line in CONFIG_FILE.read_text().splitlines():
            if line.startswith("UPDATE_CHECK="):
                return line.split("=", 1)[1].strip().strip('"') != "0"
    except OSError:
        pass
    return True


def refresh_update_check() -> None:
    """Start a detached ``git fetch`` at most once per UPDATE_CHECK_INTERVAL.

    Never blocks shell startup and never prints: the fetch runs in its own
    session with all output discarded. The stamp is touched before the fetch
    starts, so an offline machine retries once a day, not on every shell.
    The default install is a shallow clone; the first fetch unshallows it so
    ``get_install_version`` can reach the release tag.
    """
    from .constants import FRANKLIN_ROOT

    git_dir = FRANKLIN_ROOT / ".git"
    if not git_dir.is_dir() or not update_check_enabled():
        return
    stamp = git_dir / "franklin-update-check"
    try:
        if time.time() - stamp.stat().st_mtime < UPDATE_CHECK_INTERVAL:
            return
    except OSError:
        pass
    try:
        stamp.touch()
        cmd = ["git", "-C", str(FRANKLIN_ROOT), "fetch", "--quiet", "--tags"]
        if (git_dir / "shallow").exists():
            cmd.append("--unshallow")
        subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        )
    except OSError:
        pass


def get_hostname() -> str:
    """Get the system hostname."""
    try:
        return socket.gethostname()
    except (socket.error, OSError):
        return "unknown"


def get_ip_address() -> str:
    """Get the primary non-loopback IPv4 address.

    Uses psutil's local interface table rather than the older trick of
    opening a UDP socket to 8.8.8.8 — that trick references an external
    address every time the MOTD renders (every shell start), which is
    surprising in a tool that's otherwise fully offline.
    """
    try:
        addrs = psutil.net_if_addrs()
        stats = psutil.net_if_stats()
    except (psutil.Error, OSError):
        return "0.0.0.0"

    for iface, addr_list in addrs.items():
        if iface in stats and not stats[iface].isup:
            continue
        for addr in addr_list:
            if (
                addr.family == socket.AF_INET
                and addr.address
                and not addr.address.startswith("127.")
                and addr.address != "0.0.0.0"
            ):
                return addr.address
    return "0.0.0.0"


def get_os_version() -> str:
    """Get OS version string."""
    system = platform.system()

    if system == "Darwin":
        try:
            result = subprocess.run(
                ["sw_vers", "-productVersion"],
                capture_output=True,
                text=True,
                check=True,
                timeout=2,
            )
            return f"macOS {result.stdout.strip()}"
        except (
            FileNotFoundError,
            subprocess.CalledProcessError,
            subprocess.TimeoutExpired,
        ):
            return "macOS"
    elif system == "Linux":
        try:
            with open("/etc/os-release") as f:
                os_release = {}
                for line in f:
                    if "=" in line:
                        key, value = line.strip().split("=", 1)
                        # Handle quoted values with potential escaped quotes
                        if value.startswith('"') and value.endswith('"'):
                            value = value[1:-1].replace('\\"', '"')
                        elif value.startswith("'") and value.endswith("'"):
                            value = value[1:-1].replace("\\'", "'")
                        os_release[key] = value

                distro = os_release.get("NAME", "Linux")
                version = os_release.get("VERSION_ID", "")
                return f"{distro} {version}" if version else distro
        except (FileNotFoundError, IOError, OSError):
            return "Linux"
    else:
        return system


def create_progress_bar(percent: float, width: int = 10) -> str:
    """Create a block progress bar."""
    filled = min(width, round((percent / 100) * width))
    empty = width - filled
    return f"{'█' * filled}{'░' * empty}"


def usage_color(percent: float, normal: str) -> str:
    """Bar color: amber from 80%, red from 90%; these stay put on every SSH theme."""
    if percent >= 90:
        return UI_ERROR_COLOR
    if percent >= 80:
        return UI_WARNING_COLOR
    return normal


def format_bytes_pair(used: float, total: float) -> Tuple[str, str]:
    """Format a used/total byte pair with a consistent adaptive unit.

    Sub-1GiB totals render in MiB so low-memory devices (e.g. Pi Zero 2W
    with 512MB RAM) don't collapse to "0G/0G" after integer rounding.
    """
    if total < 1024**3:
        return f"{used / (1024**2):.0f}M", f"{total / (1024**2):.0f}M"
    return f"{used / (1024**3):.1f}G", f"{total / (1024**3):.1f}G"


def get_disk_stats() -> Tuple[str, float, str, str]:
    """Get disk usage statistics."""
    try:
        disk = shutil.disk_usage("/")
        percent = (disk.used / disk.total) * 100
        used, total = format_bytes_pair(disk.used, disk.total)

        bar = create_progress_bar(percent, width=6)
        return bar, percent, used, total
    except (OSError, ZeroDivisionError):
        return "??????", 0, "??", "??"


def get_memory_stats() -> Tuple[str, float, str, str]:
    """Get memory usage statistics; in use is total minus available, so cache isn't counted."""
    try:
        mem = psutil.virtual_memory()
        in_use = mem.total - mem.available
        percent = (in_use / mem.total) * 100
        used, total = format_bytes_pair(in_use, mem.total)
        return create_progress_bar(percent, width=6), percent, used, total
    except (psutil.Error, OSError, ZeroDivisionError):
        return "??????", 0, "??", "??"


def get_uptime_load() -> str:
    """Uptime and 1-minute load, e.g. 'up 12d 4h · load 0.21'; empty if unavailable."""
    try:
        secs = int(time.time() - psutil.boot_time())
        days, hours, mins = secs // 86400, secs % 86400 // 3600, secs % 3600 // 60
        up = f"{days}d {hours}h" if days else f"{hours}h {mins}m"
        return f"up {up} · load {os.getloadavg()[0]:.2f}"
    except (psutil.Error, OSError, AttributeError):
        return ""


def container_problem(state: str, status: str) -> Optional[str]:
    """What is wrong with a container, or None if it is fine.

    Running and healthy is fine; so are clean exits (code 0) and never-started
    containers, which are one-shot jobs rather than failures.
    """
    if state == "running":
        return "unhealthy" if "(unhealthy)" in status else None
    if state == "exited":
        code = re.search(r"Exited \((\d+)\)", status)
        return f"exited {code.group(1)}" if code and code.group(1) != "0" else None
    if state in ("restarting", "dead", "paused"):
        return state
    return None


def get_docker_containers() -> List[Tuple[str, Optional[str]]]:
    """All Docker containers worth listing as (name, problem); empty if Docker is unavailable.

    Includes stopped ones, so a crashed container shows up in red instead of
    vanishing from the list.
    """
    try:
        result = subprocess.run(
            ["docker", "ps", "-a", "--format", "{{.Names}}\t{{.State}}\t{{.Status}}"],
            capture_output=True,
            text=True,
            check=True,
            timeout=2,
        )
        containers = []
        for line in result.stdout.strip().split("\n"):
            name, _, rest = line.strip().partition("\t")
            state, _, status = rest.partition("\t")
            if not name:
                continue
            problem = container_problem(state, status)
            if state == "running" or problem:
                containers.append((name, problem))
        return containers
    except (
        FileNotFoundError,
        subprocess.CalledProcessError,
        subprocess.TimeoutExpired,
    ):
        # Return empty list if Docker isn't available
        return []


def get_monitored_services_list() -> List[str]:
    """
    Get list of services to monitor from config file.

    Users can define services in ~/.config/franklin/config.env:
        MONITORED_SERVICES="service1,service2,service3"
    """
    monitored = []

    try:
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE) as f:
                for line in f:
                    if line.startswith("MONITORED_SERVICES="):
                        services_str = line.split("=", 1)[1].strip().strip('"')
                        monitored = [
                            s.strip() for s in services_str.split(",") if s.strip()
                        ]
                        break
    except (FileNotFoundError, IOError, OSError):
        pass

    return monitored


def get_system_services() -> List[str]:
    """Get list of running system services configured by user."""
    monitored_services = get_monitored_services_list()

    if not monitored_services:
        return []

    running_services = []
    system = platform.system()

    if system == "Darwin":
        try:
            # macOS: Check for specific services via launchctl
            result = subprocess.run(
                ["launchctl", "list"],
                capture_output=True,
                text=True,
                check=True,
                timeout=2,
            )
        except (
            FileNotFoundError,
            subprocess.CalledProcessError,
            subprocess.TimeoutExpired,
            OSError,
        ):
            return running_services
        # Check which monitored services are running using word boundary matching
        for service in monitored_services:
            for line in result.stdout.split("\n"):
                if re.search(
                    r"\b" + re.escape(service) + r"\b", line, re.IGNORECASE
                ):
                    running_services.append(service)
                    break

    elif system == "Linux":
        # Linux: Use systemctl to check each monitored service
        for service in monitored_services:
            try:
                result = subprocess.run(
                    ["systemctl", "is-active", service],
                    capture_output=True,
                    text=True,
                    timeout=1,
                )
            except (
                FileNotFoundError,
                subprocess.TimeoutExpired,
                OSError,
            ):
                continue
            if result.stdout.strip() == "active":
                running_services.append(service)

    return running_services


def format_grid(
    items: List[str], width: int, color: str, max_item_width: int = 22,
    problems: Optional[Dict[str, str]] = None,
) -> List[Text]:
    """Format items in a grid layout with color; items in `problems` show red with their trouble."""
    if not items:
        return []
    problems = problems or {}
    labels = {item: f"{item} ({problems[item]})" if item in problems else item for item in items}
    # Widen the columns to the longest label so a flagged item can't push its row out of line
    max_item_width = max(max_item_width, max(len(label) for label in labels.values()) + 4)

    items_per_line = max(1, (width - 1) // max_item_width)

    lines = []
    for i in range(0, len(items), items_per_line):
        chunk = items[i : i + items_per_line]
        line = Text()
        for item in chunk:
            if item in problems:
                line.append(f" {GLYPH_ERROR} ", style=UI_ERROR_COLOR)
                line.append(f"{labels[item]:<{max_item_width - 4}} ", style=UI_ERROR_COLOR)
            else:
                line.append(f" {GLYPH_ACTION} ", style=color)
                line.append(f"{item:<{max_item_width - 4}} ", style=color)
        lines.append(line)

    return lines


def load_motd_color() -> Tuple[str, Dict[str, str]]:
    """
    Load the user's MOTD color preference from config.

    Returns:
        Tuple of (color_name, color_dict) with dark/base/light variants.

    Custom hex colors (MOTD_COLOR_NAME="custom") have dark/light variants
    synthesized via HLS shifts so the MOTD layout still has visual hierarchy.
    Unknown names fall back to DEFAULT_CAMPFIRE_COLOR.
    """
    # Over ssh, the zshrc exports this server's accent from SSH_TINTS (the
    # prompt pill's color), so the banner matches the window and the pill. A
    # named Campfire color keeps its curated variants.
    accent = os.environ.get("FRANKLIN_HOST_ACCENT", "")
    if _HEX_COLOR_RE.match(accent):
        for name, variants in CAMPFIRE_COLORS.items():
            if variants["base"].lower() == accent.lower():
                return name, variants
        return "custom", _derive_variants(accent)

    color_name = DEFAULT_CAMPFIRE_COLOR
    color_hex: Optional[str] = None

    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE) as f:
                for line in f:
                    if line.startswith("MOTD_COLOR_NAME="):
                        color_name = line.split("=", 1)[1].strip().strip('"')
                    elif line.startswith("MOTD_COLOR="):
                        color_hex = line.split("=", 1)[1].strip().strip('"')
        except (FileNotFoundError, IOError, OSError):
            pass

    if color_name in CAMPFIRE_COLORS:
        return color_name, CAMPFIRE_COLORS[color_name]

    # Custom color path: synthesize variants from the saved hex. Anything that
    # doesn't validate as a hex code falls back to the default palette so the
    # MOTD still renders.
    if color_hex and _HEX_COLOR_RE.match(color_hex):
        return "custom", _derive_variants(color_hex)

    return DEFAULT_CAMPFIRE_COLOR, CAMPFIRE_COLORS[DEFAULT_CAMPFIRE_COLOR]


def render_motd(width: Optional[int] = None) -> None:
    """
    Render the Campfire MOTD banner.

    Displays:
    - Hostname and IP address
    - Uptime and load, system stats (disk, RAM, OS version)
    - Docker containers, with stopped or unhealthy ones in red
    - Monitored services (configured in ~/.config/franklin/config.env)

    To monitor custom services, add to your config file:
        MONITORED_SERVICES="service1,service2,service3"
    """
    console = Console()

    # Determine terminal width
    if width is None:
        width = console.width

    # Constrain to MOTD min/max
    width = max(MOTD_MIN_WIDTH, min(width, MOTD_MAX_WIDTH))

    # Load user's color preference (get name and variants)
    color_name, colors = load_motd_color()
    dark = colors["dark"]
    base = colors["base"]
    light = colors["light"]

    # Gather all stats
    hostname = get_hostname()
    ip = get_ip_address()
    version = get_install_version()
    behind = get_updates_behind() if update_check_enabled() else None
    refresh_update_check()
    os_version = get_os_version()

    disk_bar, disk_pct, disk_used, disk_total = get_disk_stats()
    mem_bar, mem_pct, mem_used, mem_total = get_memory_stats()
    uptime_load = get_uptime_load()

    containers = get_docker_containers()
    services = get_system_services()

    # Build output
    hr = "─" * width

    # Top border (dark)
    console.print(hr, style=dark)

    # Header line: white ">" then light color for hostname/IP
    header_line = Text()
    header_line.append(" > ", style="white")
    header_line.append(f"{hostname} ({ip})", style=light)

    # Uptime and load ride in the header when they fit; the version is
    # right-aligned (+1 for the emoji's double width).
    version_text = f"🐢 {version}"
    current_len = len(f" > {hostname} ({ip})")
    extra = f"  {uptime_load}" if uptime_load else ""
    if current_len + len(extra) + 1 + len(version_text) + 1 > width:
        extra = ""
    header_line.append(extra, style=base)
    padding = max(1, width - current_len - len(extra) - len(version_text) - 1)
    header_line.append(" " * padding)
    header_line.append(version_text, style=base)

    console.print(header_line)

    # Middle border (dark)
    console.print(hr, style=dark)

    # Stats line: labeled Disk and RAM bars (amber from 80%, red from 90%),
    # OS right-aligned when it fits.
    stats_line = Text()
    stats_len = 0
    for label, bar, pct, used, total, gap in (
        ("Disk", disk_bar, disk_pct, disk_used, disk_total, ""),
        ("RAM", mem_bar, mem_pct, mem_used, mem_total, "   "),
    ):
        stats_line.append(f"{gap}  {label} " if not gap else f"{gap}{label} ", style=light)
        stats_line.append(bar, style=usage_color(pct, light))
        figures = f" {pct:3.0f}% {used}/{total}"
        stats_line.append(figures, style=base)
        stats_len += len(f"{gap}  {label} " if not gap else f"{gap}{label} ") + len(bar) + len(figures)
    if stats_len + 1 + len(os_version) <= width:
        stats_line.append(" " * (width - stats_len - len(os_version)))
        stats_line.append(os_version, style=light)

    console.print(stats_line)

    # Bottom border (dark)
    console.print(" " + hr[1:], style=dark)  # indented, still exactly width

    if behind:
        plural = "update" if behind == 1 else "updates"
        notice = Text()
        notice.append(f" {GLYPH_ACTION} ", style=light)
        notice.append(f"Franklin is {behind} {plural} behind. Run ", style=base)
        notice.append("franklin update", style=light)
        console.print(notice)

    # Docker containers section (if any)
    if containers:
        console.print()
        console.print(" Docker Containers:", style=base)
        names = [name for name, _ in containers]
        problems = {name: problem for name, problem in containers if problem}
        for line in format_grid(names, width, light, problems=problems):
            console.print(line)

    # Services section (if any)
    if services:
        console.print()
        console.print(" Services:", style=base)
        for line in format_grid(services, width, light):
            console.print(line)

    # Final spacing
    if containers or services:
        console.print()


if __name__ == "__main__":
    render_motd()
