import pathlib
"""
Franklin CLI Tests

Basic smoke tests for the Franklin CLI commands.
Run with: pytest test/test_cli.py -v
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

# Ensure we can import from the Franklin source
FRANKLIN_ROOT = Path(__file__).parent.parent / "franklin"
sys.path.insert(0, str(FRANKLIN_ROOT / "src"))


class TestCLISmoke:
    """Smoke tests that verify CLI commands execute without crashing."""

    def test_version_flag(self):
        """Test that --version returns version string."""
        result = subprocess.run(
            [sys.executable, "-m", "lib.main", "--version"],
            cwd=FRANKLIN_ROOT / "src",
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "Franklin" in result.stdout or "franklin" in result.stdout.lower()

    def test_help_flag(self):
        """Test that --help shows usage information."""
        result = subprocess.run(
            [sys.executable, "-m", "lib.main", "--help"],
            cwd=FRANKLIN_ROOT / "src",
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "Usage" in result.stdout or "usage" in result.stdout.lower()

    def test_doctor_command(self):
        """Test that doctor command runs (may fail checks but shouldn't crash)."""
        result = subprocess.run(
            [sys.executable, "-m", "lib.main", "doctor"],
            cwd=FRANKLIN_ROOT / "src",
            capture_output=True,
            text=True,
        )
        # Doctor may return non-zero if deps are missing, but shouldn't crash
        assert result.returncode in (0, 1)
        # Should output something (either checks passed or failed)
        assert result.stderr or result.stdout

    def test_doctor_json_output(self):
        """Test that doctor --json returns valid JSON."""
        import json
        
        result = subprocess.run(
            [sys.executable, "-m", "lib.main", "doctor", "--json"],
            cwd=FRANKLIN_ROOT / "src",
            capture_output=True,
            text=True,
        )
        # Should be parseable as JSON
        try:
            data = json.loads(result.stdout)
            assert isinstance(data, dict)
        except json.JSONDecodeError:
            pytest.fail(f"doctor --json did not return valid JSON: {result.stdout}")

    def test_motd_command(self):
        """Test that motd command runs without crashing."""
        result = subprocess.run(
            [sys.executable, "-m", "lib.main", "motd"],
            cwd=FRANKLIN_ROOT / "src",
            capture_output=True,
            text=True,
        )
        # MOTD should always succeed
        assert result.returncode == 0

    def test_config_help(self):
        """Test that config --help shows options."""
        result = subprocess.run(
            [sys.executable, "-m", "lib.main", "config", "--help"],
            cwd=FRANKLIN_ROOT / "src",
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        # Rich forces color under GitHub Actions and styles "-" and "-color"
        # separately, so match on the text with ANSI codes stripped.
        assert "--color" in re.sub(r"\x1b\[[0-9;]*m", "", result.stdout)

    def test_update_dry_run(self):
        """Test that update --dry-run doesn't make changes."""
        result = subprocess.run(
            [sys.executable, "-m", "lib.main", "update", "--dry-run"],
            cwd=FRANKLIN_ROOT / "src",
            capture_output=True,
            text=True,
        )
        # Dry run should succeed or warn about not being in git repo
        assert result.returncode in (0, 1)
        assert "DRY RUN" in result.stderr or "not a git repository" in result.stderr.lower()

    def test_update_all_dry_run(self):
        """Test that update-all --dry-run doesn't make changes."""
        result = subprocess.run(
            [sys.executable, "-m", "lib.main", "update-all", "--dry-run"],
            cwd=FRANKLIN_ROOT / "src",
            capture_output=True,
            text=True,
        )
        # Should show dry run output
        assert "DRY RUN" in result.stderr or result.returncode in (0, 1)


class TestOSDetection:
    """Tests for OS family detection logic."""

    def test_detect_os_family_returns_valid_value(self):
        """Test that _detect_os_family returns a known value."""
        from lib.main import _detect_os_family
        
        result = _detect_os_family()
        assert result in ("macos", "debian", "fedora", "unknown")

    def test_detect_os_family_macos_on_darwin(self, monkeypatch):
        """Test macOS detection."""
        import platform
        monkeypatch.setattr(platform, "system", lambda: "Darwin")
        
        from lib.main import _detect_os_family
        assert _detect_os_family() == "macos"


class TestUIModule:
    """Tests for the UI module."""

    def test_campfire_ui_instantiates(self):
        """Test that CampfireUI can be instantiated."""
        from lib.ui import CampfireUI
        
        ui = CampfireUI(no_color=True)
        assert ui is not None
        assert ui.no_color is True

    def test_ui_set_color(self):
        """Test that set_color toggles color mode."""
        from lib.ui import CampfireUI
        
        ui = CampfireUI(no_color=True)
        assert ui.no_color is True
        
        ui.set_color(True)
        assert ui.no_color is False


class TestConstants:
    """Tests for constants module."""

    def test_campfire_colors_has_expected_colors(self):
        """Test that CAMPFIRE_COLORS contains expected entries."""
        from lib.constants import CAMPFIRE_COLORS, DEFAULT_CAMPFIRE_COLOR

        assert "Cello" in CAMPFIRE_COLORS
        assert "Terracotta" in CAMPFIRE_COLORS
        assert DEFAULT_CAMPFIRE_COLOR in CAMPFIRE_COLORS

    def test_campfire_colors_includes_full_signature_palette(self):
        """Every name advertised in the README must resolve in CAMPFIRE_COLORS."""
        from lib.constants import CAMPFIRE_COLORS

        signature_names = [
            "Clay", "Flamingo", "Terracotta", "Ember", "Golden Amber", "Hay",
            "Sage", "Moss", "Pine", "Cello", "Blue Calx", "Dusk",
            "Mauve Earth", "Stone",
        ]
        for name in signature_names:
            assert name in CAMPFIRE_COLORS, f"{name} missing from CAMPFIRE_COLORS"

    def test_campfire_colors_have_variants(self):
        """Test that each color has base/dark/light variants."""
        from lib.constants import CAMPFIRE_COLORS

        for name, colors in CAMPFIRE_COLORS.items():
            assert "base" in colors, f"{name} missing 'base'"
            assert "dark" in colors, f"{name} missing 'dark'"
            assert "light" in colors, f"{name} missing 'light'"

    def test_campfire_color_variants_are_valid_hex(self):
        """Every base/dark/light value should be a 7-char #rrggbb string."""
        import re
        from lib.constants import CAMPFIRE_COLORS

        hex_re = re.compile(r"^#[0-9a-fA-F]{6}$")
        for name, colors in CAMPFIRE_COLORS.items():
            for variant in ("base", "dark", "light"):
                value = colors[variant]
                assert hex_re.match(value), f"{name}.{variant}={value!r} is not valid hex"

    def test_glyphs_are_defined(self):
        """Test that all glyphs are defined."""
        from lib.constants import (
            GLYPH_ACTION,
            GLYPH_BRANCH,
            GLYPH_SUCCESS,
            GLYPH_ERROR,
            GLYPH_WARNING,
        )
        
        assert GLYPH_ACTION
        assert GLYPH_BRANCH
        assert GLYPH_SUCCESS
        assert GLYPH_ERROR
        assert GLYPH_WARNING


class TestMOTD:
    """Tests for MOTD module."""

    def test_get_franklin_version(self):
        """Test that version is readable."""
        from lib.motd import get_franklin_version
        
        version = get_franklin_version()
        # Should be a version string like "2.0.0" or "unknown"
        assert version
        assert isinstance(version, str)

    def test_get_hostname(self):
        """Test that hostname is retrievable."""
        from lib.motd import get_hostname
        
        hostname = get_hostname()
        assert hostname
        assert isinstance(hostname, str)

    def test_get_disk_stats_returns_tuple(self):
        """Test that disk stats returns expected format."""
        from lib.motd import get_disk_stats

        bar, percent, used, total = get_disk_stats()
        assert isinstance(bar, str)
        assert isinstance(percent, (int, float))
        assert isinstance(used, str)
        assert isinstance(total, str)

    def test_format_bytes_pair_sub_gigabyte_uses_megabytes(self):
        """Sub-1GiB totals must render in M, not collapse to '0G/0G'.

        Regression test for the Pi Zero 2W (512MB RAM) case: integer-formatted
        gigabytes rounded both used and total to 0G, making the MOTD show
        "RAM 0G/0G".
        """
        from lib.motd import format_bytes_pair

        # Pi Zero 2W: ~200MiB used out of 512MiB total
        used, total = format_bytes_pair(200 * 1024**2, 512 * 1024**2)
        assert used.endswith("M") and total.endswith("M")
        assert used != "0M" and total != "0M"

    def test_format_bytes_pair_gigabyte_range_uses_gigabytes(self):
        """Multi-GiB totals keep the existing G-suffixed format."""
        from lib.motd import format_bytes_pair

        used, total = format_bytes_pair(8 * 1024**3, 16 * 1024**3)
        assert used == "8.0G"
        assert total == "16.0G"

    def test_format_bytes_pair_keeps_a_decimal(self):
        """Under 1G in use on a multi-GiB box must not round to 0G (mt showed 'RAM 0G/4G')."""
        from lib.motd import format_bytes_pair

        assert format_bytes_pair(0.4 * 1024**3, 3.8 * 1024**3) == ("0.4G", "3.8G")

    def test_create_progress_bar(self):
        """Test progress bar generation."""
        from lib.motd import create_progress_bar
        
        assert create_progress_bar(50, width=10) == "█████░░░░░"

    def test_usage_color_thresholds(self):
        from lib.motd import usage_color
        from lib.constants import UI_ERROR_COLOR, UI_WARNING_COLOR

        assert usage_color(79, "#aaaaaa") == "#aaaaaa"
        assert usage_color(80, "#aaaaaa") == UI_WARNING_COLOR
        assert usage_color(90, "#aaaaaa") == UI_ERROR_COLOR

    def test_container_problem(self):
        from lib.motd import container_problem

        assert container_problem("running", "Up 3 days (healthy)") is None
        assert container_problem("running", "Up 3 days (unhealthy)") == "unhealthy"
        assert container_problem("exited", "Exited (137) 2 hours ago") == "exited 137"
        assert container_problem("exited", "Exited (0) 5 days ago") is None
        assert container_problem("restarting", "Restarting (1) 4 seconds ago") == "restarting"
        assert container_problem("created", "Created") is None

    def test_motd_lines_fit_width(self, capsys, monkeypatch):
        """No MOTD line may be wider than the terminal (the bottom border was width+1 and wrapped)."""
        import lib.motd as motd

        monkeypatch.setenv("COLUMNS", "80")
        monkeypatch.setattr(motd, "get_updates_behind", lambda: None)
        monkeypatch.setattr(motd, "refresh_update_check", lambda: None)
        motd.render_motd(width=80)
        out = re.sub(r"\x1b\[[0-9;]*m", "", capsys.readouterr().out)
        lines = out.splitlines()
        assert lines, "MOTD printed nothing"
        assert all(len(line) <= 80 for line in lines), [l for l in lines if len(l) > 80]
        assert "─" not in [line.strip() for line in lines]

    def test_load_motd_color_returns_defaults(self):
        """Test that load_motd_color returns valid defaults."""
        from lib.motd import load_motd_color
        from lib.constants import CAMPFIRE_COLORS

        name, colors = load_motd_color()
        assert name in CAMPFIRE_COLORS or name == "custom"
        assert "base" in colors
        assert "dark" in colors
        assert "light" in colors

    def test_load_motd_color_custom_hex_roundtrip(self, tmp_path, monkeypatch):
        """Custom hex colors must actually render — not silently fall back to default.

        Regression test for the bug where save_color('custom', '#abcdef') wrote
        MOTD_COLOR_NAME='custom' but load_motd_color only ever read the name,
        so the MOTD always rendered in Cello regardless of the saved hex.
        """
        import lib.constants as const
        import lib.motd as motd

        cfg = tmp_path / "config.env"
        cfg.write_text('MOTD_COLOR_NAME="custom"\nMOTD_COLOR="#aabbcc"\n')
        monkeypatch.setattr(const, "CONFIG_FILE", cfg)
        monkeypatch.setattr(motd, "CONFIG_FILE", cfg)

        name, colors = motd.load_motd_color()
        assert name == "custom"
        assert colors["base"].lower() == "#aabbcc"
        # dark/light variants should be derived hex, not the default palette
        assert colors["dark"].lower() != "#3e4f66"  # Cello's dark
        assert colors["light"].lower() != "#acbbcc"  # Cello's light

    def test_load_motd_color_follows_host_accent(self, tmp_path, monkeypatch):
        """Over ssh the banner takes the server's accent, over config.env's color."""
        import lib.constants as const
        import lib.motd as motd

        cfg = tmp_path / "config.env"
        cfg.write_text('MOTD_COLOR_NAME="Dusk"\nMOTD_COLOR="#8b7a9f"\n')
        monkeypatch.setattr(const, "CONFIG_FILE", cfg)
        monkeypatch.setattr(motd, "CONFIG_FILE", cfg)

        monkeypatch.setenv("FRANKLIN_HOST_ACCENT", "#e75351")
        assert motd.load_motd_color() == ("Flamingo", const.CAMPFIRE_COLORS["Flamingo"])
        monkeypatch.setenv("FRANKLIN_HOST_ACCENT", "#75acaf")
        name, colors = motd.load_motd_color()
        assert name == "custom" and colors["base"] == "#75acaf"
        monkeypatch.setenv("FRANKLIN_HOST_ACCENT", "garbage")
        assert motd.load_motd_color()[0] == "Dusk"

    def test_load_motd_color_unknown_name_falls_back(self, tmp_path, monkeypatch):
        """Unknown color names without a valid hex must fall back to the default."""
        import lib.constants as const
        import lib.motd as motd
        from lib.constants import DEFAULT_CAMPFIRE_COLOR

        cfg = tmp_path / "config.env"
        cfg.write_text('MOTD_COLOR_NAME="NonsenseName"\n')
        monkeypatch.setattr(const, "CONFIG_FILE", cfg)
        monkeypatch.setattr(motd, "CONFIG_FILE", cfg)

        name, _ = motd.load_motd_color()
        assert name == DEFAULT_CAMPFIRE_COLOR


def _git(cwd, *args):
    subprocess.run(
        ["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t",
         "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
        check=True, capture_output=True,
    )


def _merge_pr(repo, name):
    """Land one PR on main as a merge commit with a commit inside it."""
    _git(repo, "switch", "-q", "-c", name)
    _git(repo, "commit", "-q", "--allow-empty", "-m", f"{name} work")
    _git(repo, "switch", "-q", "main")
    _git(repo, "merge", "-q", "--no-ff", "-m", f"merge {name}", name)


class TestUpdateCheck:
    """Install version and pending-update detection (issue #36)."""

    @pytest.fixture
    def install(self, tmp_path, monkeypatch):
        """An upstream with tag v1.0.0 plus 2 merged PRs, and an install clone of it."""
        import lib.constants as const
        import lib.motd as motd

        upstream = tmp_path / "upstream"
        _git(tmp_path, "init", "-q", "-b", "main", str(upstream))
        (upstream / "VERSION").write_text("1.0.0\n")
        _git(upstream, "add", "VERSION")
        _git(upstream, "commit", "-q", "-m", "release")
        _git(upstream, "tag", "-a", "v1.0.0", "-m", "v1.0.0")
        _merge_pr(upstream, "pr1")
        _merge_pr(upstream, "pr2")

        clone = tmp_path / "install"
        _git(tmp_path, "clone", "-q", str(upstream), str(clone))
        monkeypatch.setattr(const, "FRANKLIN_ROOT", clone)
        cfg = tmp_path / "config.env"
        monkeypatch.setattr(motd, "CONFIG_FILE", cfg)
        return upstream, clone, cfg

    def test_install_version_counts_merges_since_tag(self, install):
        from lib.motd import get_install_version

        _, clone, _ = install
        sha = subprocess.run(
            ["git", "-C", str(clone), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        # 2 merges, not 4 commits: --first-parent counts PRs.
        assert get_install_version() == f"1.0.0+2 ({sha})"

    def test_install_version_on_release_is_bare(self, install):
        from lib.motd import get_install_version

        _, clone, _ = install
        _git(clone, "checkout", "-q", "v1.0.0")
        assert get_install_version() == "1.0.0"

    def test_install_version_falls_back_to_version_file(self, tmp_path, monkeypatch):
        import lib.constants as const
        from lib.motd import get_install_version

        root = tmp_path / "not-a-repo"
        root.mkdir()
        (root / "VERSION").write_text("9.9.9\n")
        monkeypatch.setattr(const, "FRANKLIN_ROOT", root)
        assert get_install_version() == "9.9.9"

    def test_updates_behind(self, install):
        from lib.motd import get_updates_behind

        upstream, clone, _ = install
        assert get_updates_behind() == 0
        _merge_pr(upstream, "pr3")
        _merge_pr(upstream, "pr4")
        _git(clone, "fetch", "-q")
        assert get_updates_behind() == 2

    def test_updates_behind_without_upstream(self, install):
        from lib.motd import get_updates_behind

        _, clone, _ = install
        _git(clone, "checkout", "-q", "--detach")
        assert get_updates_behind() is None

    def test_refresh_fetches_once_per_interval(self, install, monkeypatch):
        import lib.motd as motd

        _, clone, _ = install
        calls = []
        monkeypatch.setattr(motd.subprocess, "Popen", lambda cmd, **kw: calls.append(cmd))
        motd.refresh_update_check()
        motd.refresh_update_check()
        assert len(calls) == 1
        assert calls[0][-3:] == ["fetch", "--quiet", "--tags"]
        assert (clone / ".git" / "franklin-update-check").exists()

    def test_refresh_unshallows_shallow_clone(self, install, monkeypatch):
        import lib.motd as motd

        _, clone, _ = install
        (clone / ".git" / "shallow").write_text("")
        calls = []
        monkeypatch.setattr(motd.subprocess, "Popen", lambda cmd, **kw: calls.append(cmd))
        motd.refresh_update_check()
        assert "--unshallow" in calls[0]

    def test_update_check_opt_out(self, install, monkeypatch):
        import lib.motd as motd

        _, _, cfg = install
        cfg.write_text('UPDATE_CHECK="0"\n')
        calls = []
        monkeypatch.setattr(motd.subprocess, "Popen", lambda cmd, **kw: calls.append(cmd))
        assert motd.update_check_enabled() is False
        motd.refresh_update_check()
        assert calls == []


class TestConstantsEmitter:
    """Tests for the constants.py shell-readable emitter (used by install.sh)."""

    def test_constants_emit_format(self):
        """Running constants.py as a script must emit NAME|BASE|DARK|LIGHT per line."""
        from pathlib import Path
        import subprocess
        import sys
        import re

        constants_path = (
            Path(__file__).parent.parent / "franklin" / "src" / "lib" / "constants.py"
        )
        result = subprocess.run(
            [sys.executable, str(constants_path)],
            capture_output=True,
            text=True,
            check=True,
        )
        lines = [ln for ln in result.stdout.splitlines() if ln.strip()]
        assert lines, "constants.py emitter produced no output"

        from lib.constants import CAMPFIRE_COLORS

        # Every color in CAMPFIRE_COLORS must appear once in the emitter output —
        # this is the drift guard between install.sh's parser and the Python source.
        emitted_names = set()
        hex_re = re.compile(r"^#[0-9a-fA-F]{6}$")
        for line in lines:
            parts = line.split("|")
            assert len(parts) == 4, f"expected 4 fields, got {parts!r}"
            name, base, dark, light = parts
            emitted_names.add(name)
            assert hex_re.match(base), f"{name} base {base!r} not valid hex"
            assert hex_re.match(dark), f"{name} dark {dark!r} not valid hex"
            assert hex_re.match(light), f"{name} light {light!r} not valid hex"

        assert emitted_names == set(CAMPFIRE_COLORS.keys()), (
            f"emitter/CAMPFIRE_COLORS drift: "
            f"emitter-only={emitted_names - set(CAMPFIRE_COLORS.keys())}, "
            f"colors-only={set(CAMPFIRE_COLORS.keys()) - emitted_names}"
        )


class TestSelectionParser:
    """Tests for _parse_numeric_selection (the first-run color picker parser)."""

    def test_empty_input_returns_default_and_valid(self):
        from lib.main import _parse_numeric_selection

        idx, valid = _parse_numeric_selection("", default_idx=3, max_idx=10)
        assert (idx, valid) == (3, True)

    def test_in_range_number_is_valid(self):
        from lib.main import _parse_numeric_selection

        idx, valid = _parse_numeric_selection("7", default_idx=3, max_idx=10)
        assert (idx, valid) == (7, True)

    def test_out_of_range_is_invalid(self):
        from lib.main import _parse_numeric_selection

        idx, valid = _parse_numeric_selection("99", default_idx=3, max_idx=10)
        assert (idx, valid) == (3, False)

    def test_garbage_with_default_digit_no_false_positive(self):
        """'1abc' must NOT be silently accepted as '1'.

        Previously _parse_numeric_selection stripped non-digits, so '1abc'
        returned 1 — coincidentally the default. The caller's "invalid choice"
        heuristic then mis-fired for '1' as well, producing inconsistent UX.
        """
        from lib.main import _parse_numeric_selection

        idx, valid = _parse_numeric_selection("1abc", default_idx=1, max_idx=10)
        assert valid is False
        assert idx == 1  # falls back to default


    def test_bracketed_paste_marker_is_stripped(self):
        from lib.main import _parse_numeric_selection

        idx, valid = _parse_numeric_selection("\x1b[200~5", default_idx=1, max_idx=14)
        assert valid is True
        assert idx == 5


class TestConfigPersistence:
    """Tests for in-place config.env editing."""

    def test_save_config_keys_preserves_unknown_lines(self, tmp_path, monkeypatch):
        import lib.main as main_mod

        cfg = tmp_path / "config.env"
        cfg.write_text(
            "# Franklin Configuration\n"
            'MOTD_COLOR_NAME="Cello"\n'
            'MOTD_COLOR="#607a97"\n'
            'SOME_FUTURE_KEY="keep-me"\n'
            'MONITORED_SERVICES="nginx"\n'
        )
        monkeypatch.setattr(main_mod, "CONFIG_DIR", tmp_path)
        monkeypatch.setattr(main_mod, "CONFIG_FILE", cfg)

        main_mod._save_config_keys(
            {"MOTD_COLOR_NAME": "Ember", "MOTD_COLOR": "#d97706"}
        )
        content = cfg.read_text()
        assert 'MOTD_COLOR_NAME="Ember"' in content
        assert 'MOTD_COLOR="#d97706"' in content
        assert 'SOME_FUTURE_KEY="keep-me"' in content
        assert 'MONITORED_SERVICES="nginx"' in content

    def test_save_config_keys_uncomments_placeholder(self, tmp_path, monkeypatch):
        import lib.main as main_mod

        cfg = tmp_path / "config.env"
        cfg.write_text('# MONITORED_SERVICES=""\n')
        monkeypatch.setattr(main_mod, "CONFIG_DIR", tmp_path)
        monkeypatch.setattr(main_mod, "CONFIG_FILE", cfg)

        main_mod._save_config_keys({"MONITORED_SERVICES": "nginx,redis"})
        assert cfg.read_text() == 'MONITORED_SERVICES="nginx,redis"\n'

    def test_save_config_keys_appends_missing_key(self, tmp_path, monkeypatch):
        import lib.main as main_mod

        cfg = tmp_path / "config.env"
        cfg.write_text('MOTD_COLOR_NAME="Cello"\n')
        monkeypatch.setattr(main_mod, "CONFIG_DIR", tmp_path)
        monkeypatch.setattr(main_mod, "CONFIG_FILE", cfg)

        main_mod._save_config_keys({"MONITORED_SERVICES": "sshd"})
        content = cfg.read_text()
        assert 'MOTD_COLOR_NAME="Cello"' in content
        assert content.endswith('MONITORED_SERVICES="sshd"\n')


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


class TestSSHTint:
    """Per-host terminal tint over ssh (issue #35)."""

    FAKE_SSH = """#!/bin/sh
if [ "$1" = "-G" ]; then shift; for a; do last=$a; done
  echo "hostname ${last#*@}"; exit 0; fi
echo "[ssh $*]"; exit 7
"""

    def _run(self, tmp_path, tints, *hosts):
        """Source the template's SSH tint section in an interactive zsh with a fake ssh."""
        if not shutil.which("zsh"):
            pytest.skip("zsh not installed")
        template = (FRANKLIN_ROOT / "templates" / "zshrc.zsh").read_text()
        start = template.index("# --- SSH Window Tint ---")
        section = template[start:template.index("# --- Local Overrides ---", start)]
        (tmp_path / "section.zsh").write_text(section)
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        (bin_dir / "ssh").write_text(self.FAKE_SSH)
        (bin_dir / "ssh").chmod(0o755)
        cfg = tmp_path / "cfg"
        cfg.mkdir()
        (cfg / "config.env").write_text(f'MOTD_COLOR="#607a97"\n{tints}\n')
        script = 'source section.zsh; whence -w ssh; for h in "$@"; do ssh $h; echo " rc=$?"; done'
        result = subprocess.run(
            ["zsh", "-f", "-i", "-c", script, "zsh", *hosts],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            env={**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}",
                 "FRANKLIN_CONFIG": str(cfg), "FRANKLIN_ROOT": str(FRANKLIN_ROOT.parent)},
        )
        return result.stdout

    def test_tints_by_host_label_and_default(self, tmp_path):
        out = self._run(
            tmp_path,
            'SSH_TINTS="campfire=#22262d, kiosk=#10222b,kiosk-old=#2b2410,bad=red,*=#1f1a2b"',
            "campfire.local", "me@kiosk", "kiosk-old", "elsewhere",
        )
        assert "ssh: function" in out
        assert "\x1b]11;#22262d\x07[ssh campfire.local]\n\x1b]111\x07 rc=7" in out
        assert "\x1b]11;#10222b\x07[ssh me@kiosk]" in out
        assert "\x1b]11;#2b2410\x07[ssh kiosk-old]" in out
        assert "\x1b]11;#1f1a2b\x07[ssh elsewhere]" in out
        assert "red" not in out

    def test_unlisted_host_untinted_without_default(self, tmp_path):
        out = self._run(tmp_path, 'SSH_TINTS="campfire=#22262d"', "elsewhere")
        assert "[ssh elsewhere]\n rc=7" in out
        assert "\x1b]11" not in out

    def test_no_wrapper_without_ssh_tints(self, tmp_path):
        out = self._run(tmp_path, "", "campfire")
        assert "ssh: command" in out
        assert "\x1b]11" not in out

    def test_accents_and_aliases_keep_tints(self, tmp_path):
        out = self._run(
            tmp_path,
            'SSH_TINTS="kcmesh|161.35.226.162=#4a1212:#e75351,*=#2a2140:#8b7a9f"',
            "admin@161.35.226.162", "kcmesh", "elsewhere",
        )
        assert "\x1b]11;#4a1212\x07[ssh admin@161.35.226.162]" in out
        assert "\x1b]11;#4a1212\x07[ssh kcmesh]" in out
        assert "\x1b]11;#2a2140\x07[ssh elsewhere]" in out

    def test_theme_entry_sends_palette_and_resets_it(self, tmp_path):
        out = self._run(tmp_path, 'SSH_TINTS="kcmesh|161.35.226.162=flamingo,kiosk=nope"',
                        "admin@161.35.226.162", "kiosk")
        theme = (FRANKLIN_ROOT / "config" / "ssh-themes" / "flamingo").read_text()
        bg = next(l.split(" = ")[1] for l in theme.splitlines() if l.startswith("background = "))
        assert f"\x1b]11;{bg}\x07" in out
        assert "\x1b]4;8;" in out and "\x1b]10;" in out
        assert "[ssh admin@161.35.226.162]\n\x1b]111\x07\x1b]110\x07\x1b]104\x07 rc=7" in out
        assert "[ssh kiosk]\n rc=7" in out  # unknown theme: entry skipped, untinted

    def test_remote_pill_takes_theme_accent(self, tmp_path):
        _, text = self._remote_prompt_config(tmp_path, 'SSH_TINTS="kcmesh=pine"', "kcmesh")
        assert 'host_accent = "#75acaf"' in text

    def _remote_prompt_config(self, tmp_path, tints, host, ssh_connection="1.2.3.4 5 6.7.8.9 22"):
        """Source the tint section as an ssh login shell on `host`; return the starship config it picks."""
        if not shutil.which("zsh"):
            pytest.skip("zsh not installed")
        template = (FRANKLIN_ROOT / "templates" / "zshrc.zsh").read_text()
        start = template.index("# --- SSH Window Tint ---")
        section = template[start:template.index("# --- Local Overrides ---", start)]
        (tmp_path / "section.zsh").write_text(section)
        cfg = tmp_path / "cfg"
        cfg.mkdir()
        (cfg / "config.env").write_text(f"{tints}\n")
        base = (FRANKLIN_ROOT / "config" / "starship.toml")
        env = {**os.environ, "FRANKLIN_CONFIG": str(cfg), "FRANKLIN_ROOT": str(FRANKLIN_ROOT.parent),
               "STARSHIP_CONFIG": str(base),
               "XDG_CACHE_HOME": str(tmp_path / "cache"), "SSH_CONNECTION": ssh_connection}
        # Twice: the second shell is nested and inherits the first one's STARSHIP_CONFIG
        script = f'HOST={host}; source section.zsh; zsh -f -i -c "HOST={host}; source section.zsh; print -r -- \\$STARSHIP_CONFIG"'
        result = subprocess.run(["zsh", "-f", "-i", "-c", script], cwd=tmp_path,
                                capture_output=True, text=True, env=env)
        path = pathlib.Path(result.stdout.strip())
        return path, path.read_text()

    def test_remote_pill_takes_host_accent(self, tmp_path):
        path, text = self._remote_prompt_config(
            tmp_path, 'SSH_TINTS="kcmesh|161.35.226.162=#4a1212:#e75351,*=#2a2140:#8b7a9f"', "kcmesh")
        assert path == tmp_path / "cache" / "franklin" / "starship-e75351-.toml"
        assert 'host_accent = "#e75351"' in text
        assert "[hostname]" in text  # nested shell did not truncate its own source

    def test_remote_pill_falls_back_to_default_accent(self, tmp_path):
        _, text = self._remote_prompt_config(
            tmp_path, 'SSH_TINTS="campfire=#2b303b:#8a93a6,*=#2a2140:#c46aa0"', "mt.example.net")
        assert 'host_accent = "#c46aa0"' in text

    def test_local_shell_keeps_base_prompt(self, tmp_path):
        path, _ = self._remote_prompt_config(
            tmp_path, 'SSH_TINTS="*=#2a2140:#8b7a9f"', "laptop", ssh_connection="")
        assert path == FRANKLIN_ROOT / "config" / "starship.toml"

    def test_project_pill_follows_cd(self, tmp_path):
        """The repo pill takes PROJECT_COLORS by repo folder name, and changes on cd."""
        if not shutil.which("zsh") or not shutil.which("git"):
            pytest.skip("zsh or git not installed")
        template = (FRANKLIN_ROOT / "templates" / "zshrc.zsh").read_text()
        start = template.index("# --- SSH Window Tint ---")
        (tmp_path / "section.zsh").write_text(
            template[start:template.index("# --- Local Overrides ---", start)])
        cfg = tmp_path / "cfg"
        cfg.mkdir()
        (cfg / "config.env").write_text('PROJECT_COLORS="mine=#f9c574"\n')
        for repo in ("mine", "other"):
            subprocess.run(["git", "init", "-q", str(tmp_path / repo)], check=True)
        (tmp_path / "mine" / "src").mkdir()
        env = {**os.environ, "FRANKLIN_CONFIG": str(cfg), "FRANKLIN_ROOT": str(FRANKLIN_ROOT.parent),
               "STARSHIP_CONFIG": str(FRANKLIN_ROOT / "config" / "starship.toml"),
               "XDG_CACHE_HOME": str(tmp_path / "cache"), "SSH_CONNECTION": ""}
        script = ('source section.zsh; print -r -- $STARSHIP_CONFIG; cd mine/src; '
                  'print -r -- $STARSHIP_CONFIG; cd ../../other; print -r -- $STARSHIP_CONFIG')
        out = subprocess.run(["zsh", "-f", "-i", "-c", script], cwd=tmp_path,
                             capture_output=True, text=True, env=env).stdout.split()
        base = str(FRANKLIN_ROOT / "config" / "starship.toml")
        mine = tmp_path / "cache" / "franklin" / "starship--f9c574.toml"
        assert out == [base, str(mine), base]
        assert 'project_accent = "#f9c574"' in mine.read_text()

    def _doctor(self, local_config):
        import json

        result = subprocess.run(
            [sys.executable, "-m", "lib.main", "doctor", "--json"],
            cwd=FRANKLIN_ROOT / "src",
            capture_output=True,
            text=True,
            env={**os.environ, "FRANKLIN_LOCAL_CONFIG": str(local_config)},
        )
        return json.loads(result.stdout)

    def test_doctor_flags_local_ssh_override(self, tmp_path):
        local = tmp_path / "local.zsh"
        local.write_text("alias ll='ls -l'\nssh() {\n  command ssh \"$@\"\n}\n")
        assert "ssh override" in self._doctor(local)

    def test_doctor_quiet_without_override(self, tmp_path):
        local = tmp_path / "local.zsh"
        local.write_text("alias ll='ls -l'\n# ssh() lives in Franklin now\n")
        assert "ssh override" not in self._doctor(local)


class TestUpdateMise:
    """update-all --system runs mise (issue #33)."""

    def _commands(self, monkeypatch, mise_path):
        import lib.main as main

        calls = []
        monkeypatch.setattr(main.shutil, "which", lambda name: mise_path if name == "mise" else None)
        monkeypatch.setattr(main, "_run_logged", lambda cmd, **kw: (calls.append(cmd), (True, []))[1])
        return main._update_mise(dry_run=False), calls

    def test_homebrew_mise_skips_self_update(self, tmp_path, monkeypatch):
        binary = tmp_path / "Cellar" / "mise" / "1.0" / "bin" / "mise"
        binary.parent.mkdir(parents=True)
        binary.touch()
        ok, calls = self._commands(monkeypatch, str(binary))
        assert ok
        assert calls == [["mise", "upgrade"], ["mise", "reshim"]]

    def test_standalone_mise_self_updates_first(self, tmp_path, monkeypatch):
        binary = tmp_path / ".local" / "bin" / "mise"
        binary.parent.mkdir(parents=True)
        binary.touch()
        ok, calls = self._commands(monkeypatch, str(binary))
        assert ok
        assert calls == [["mise", "self-update", "--yes"], ["mise", "upgrade"], ["mise", "reshim"]]

    def test_missing_mise_fails(self, monkeypatch):
        ok, calls = self._commands(monkeypatch, None)
        assert not ok and calls == []

    def test_update_all_system_dry_run_lists_mise(self, tmp_path):
        fake = tmp_path / "mise"  # CI runners don't ship mise
        fake.write_text("#!/bin/sh\nexit 0\n")
        fake.chmod(0o755)
        result = subprocess.run(
            [sys.executable, "-m", "lib.main", "update-all", "--dry-run", "--system", "--yes"],
            cwd=FRANKLIN_ROOT / "src",
            capture_output=True,
            text=True,
            env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"},
        )
        output = re.sub(r"\x1b\[[0-9;]*m", "", result.stdout + result.stderr)
        assert "DRY RUN: mise upgrade" in output
        assert "DRY RUN: mise reshim" in output
