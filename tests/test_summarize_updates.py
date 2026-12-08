"""Tests for scripts/summarize_updates.py."""

import json
import os

# Add scripts directory to path
import sys
import tempfile
from unittest import mock

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from summarize_updates import (  # noqa: E402
    build_agy_command,
    build_codex_command,
    build_opencode_command,
    build_vibe_command,
    format_prompt,
    get_runner_command,
    invoke_runner,
    load_payload,
    runner_is_available,
)


class TestCommandBuilders:
    """Test runner command construction."""

    def test_build_opencode_command(self):
        """Test opencode command construction."""
        prompt = "test prompt"
        expected = [
            "opencode",
            "run",
            "--agent",
            "update-summarizer",
            "--format",
            "default",
            prompt,
        ]
        assert build_opencode_command(prompt) == expected

    def test_build_codex_command(self):
        """Test codex command construction."""
        prompt = "test prompt"
        expected = [
            "codex",
            "exec",
            "--ephemeral",
            "--sandbox",
            "read-only",
            "-c",
            "approval_policy='never'",
            "-p",
            "update_summarizer",
            "-o",
            "-",
            "-",
        ]
        assert build_codex_command(prompt) == expected

    def test_build_vibe_command(self):
        """Test vibe command construction."""
        prompt = "test prompt"
        expected = [
            "vibe",
            "-p",
            prompt,
            "--agent",
            "update-summarizer",
            "--output",
            "text",
            "--max-turns",
            "1",
        ]
        assert build_vibe_command(prompt) == expected

    def test_build_agy_command(self):
        """Test agy command construction."""
        prompt = "test prompt"
        expected = [
            "agy",
            "-p",
            prompt,
            "--agent",
            "update-summarizer",
            "--mode",
            "plan",
            "--output-format",
            "text",
            "--sandbox",
        ]
        assert build_agy_command(prompt) == expected

    def test_get_runner_command_opencode(self):
        """Test getting opencode command via get_runner_command."""
        result = get_runner_command("opencode", "test")
        assert result[0] == "opencode"
        assert "--agent" in result
        assert "update-summarizer" in result

    def test_get_runner_command_codex(self):
        """Test getting codex command via get_runner_command."""
        result = get_runner_command("codex", "test")
        assert result[0] == "codex"
        assert "--ephemeral" in result
        assert "--sandbox" in result
        assert "read-only" in result

    def test_get_runner_command_vibe(self):
        """Test getting vibe command via get_runner_command."""
        result = get_runner_command("vibe", "test")
        assert result[0] == "vibe"
        assert "--agent" in result
        assert "update-summarizer" in result
        assert "--max-turns" in result
        assert "1" in result

    def test_get_runner_command_agy(self):
        """Test getting agy command via get_runner_command."""
        result = get_runner_command("agy", "test")
        assert result[0] == "agy"
        assert "--mode" in result
        assert "plan" in result
        assert "--output-format" in result
        assert "text" in result

    def test_get_runner_command_unknown(self):
        """Test that unknown runner raises ValueError."""
        with pytest.raises(ValueError, match="Unknown runner"):
            get_runner_command("unknown_runner", "test")


class TestPayloadLoading:
    """Test payload loading functionality."""

    def test_load_payload_from_file(self):
        """Test loading payload from a file."""
        payload = {
            "updates": {"dnf": {"security": ["kernel-1.0"]}},
            "reboot_required_packages": ["kernel-1.0"],
            "skipped_managers": [],
            "summary": "1 update",
        }

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(payload, f)
            f.flush()

            try:
                result = load_payload(f.name)
                assert result == payload
            finally:
                os.unlink(f.name)

    def test_load_payload_from_stdin(self):
        """Test loading payload from stdin."""
        payload = {
            "updates": {},
            "reboot_required_packages": [],
            "skipped_managers": [],
            "summary": "System is up to date",
        }

        # Temporarily replace stdin
        old_stdin = sys.stdin
        try:
            sys.stdin = mock.Mock()
            sys.stdin.read.return_value = json.dumps(payload)
            result = load_payload("-")
            assert result == payload
        finally:
            sys.stdin = old_stdin

    def test_load_payload_invalid_json(self):
        """Test that invalid JSON raises ValueError."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            f.write("{invalid json}")
            f.flush()

            try:
                with pytest.raises(ValueError, match="Invalid JSON"):
                    load_payload(f.name)
            finally:
                os.unlink(f.name)

    def test_load_payload_file_not_found(self):
        """Test that missing file raises ValueError."""
        with pytest.raises(ValueError, match="File not found"):
            load_payload("/nonexistent/file.json")


class TestPromptFormatting:
    """Test prompt formatting."""

    def test_format_prompt(self):
        """Test that payload is formatted as JSON string."""
        payload = {"updates": {}, "summary": "test"}
        result = format_prompt(payload)
        assert result == json.dumps(payload, indent=2)


class TestRunnerAvailability:
    """Test runner availability checking."""

    def test_runner_is_available_missing(self):
        """Test that missing runner returns False."""
        assert not runner_is_available("nonexistent_runner_xyz_123")

    @mock.patch("summarize_updates.shutil.which")
    def test_runner_is_available_present(self, mock_which):
        """Test that present runner returns True."""
        mock_which.return_value = "/usr/bin/opencode"
        assert runner_is_available("opencode")

    @mock.patch("summarize_updates.shutil.which")
    def test_runner_is_available_not_in_path(self, mock_which):
        """Test that runner not in PATH returns False."""
        mock_which.return_value = None
        assert not runner_is_available("opencode")


class TestRunnerInvocation:
    """Test runner invocation - verifies EXACT CLI command construction."""

    @mock.patch("summarize_updates.subprocess.run")
    @mock.patch("summarize_updates.shutil.which", return_value="/usr/bin/opencode")
    def test_invoke_runner_opencode_exact_command(self, mock_which, mock_run):
        """Verify EXACT CLI command construction for opencode."""
        mock_run.return_value = mock.Mock(
            returncode=0,
            stdout="Test output",
            stderr="",
        )

        result = invoke_runner("opencode", '{"test": "data"}')
        assert result == "Test output"

        # Verify the exact command was built
        call_args = mock_run.call_args[0][0]
        assert call_args == [
            "opencode",
            "run",
            "--agent",
            "update-summarizer",
            "--format",
            "default",
            '{"test": "data"}',
        ]

    @mock.patch("summarize_updates.subprocess.run")
    @mock.patch("summarize_updates.shutil.which", return_value="/usr/bin/codex")
    def test_invoke_runner_codex_exact_command(self, mock_which, mock_run):
        """Verify EXACT CLI command construction for codex."""
        mock_run.return_value = mock.Mock(
            returncode=0,
            stdout="Test output",
            stderr="",
        )

        result = invoke_runner("codex", '{"test": "data"}')
        assert result == "Test output"

        # Verify the exact command was built
        call_args = mock_run.call_args[0][0]
        assert call_args == [
            "codex",
            "exec",
            "--ephemeral",
            "--sandbox",
            "read-only",
            "-c",
            "approval_policy='never'",
            "-p",
            "update_summarizer",
            "-o",
            "-",
            "-",
        ]

    @mock.patch("summarize_updates.subprocess.run")
    @mock.patch("summarize_updates.shutil.which", return_value="/usr/bin/vibe")
    def test_invoke_runner_vibe_exact_command(self, mock_which, mock_run):
        """Verify EXACT CLI command construction for vibe."""
        mock_run.return_value = mock.Mock(
            returncode=0,
            stdout="Test output",
            stderr="",
        )

        result = invoke_runner("vibe", '{"test": "data"}')
        assert result == "Test output"

        # Verify the exact command was built
        call_args = mock_run.call_args[0][0]
        assert call_args == [
            "vibe",
            "-p",
            '{"test": "data"}',
            "--agent",
            "update-summarizer",
            "--output",
            "text",
            "--max-turns",
            "1",
        ]

    @mock.patch("summarize_updates.subprocess.run")
    @mock.patch("summarize_updates.shutil.which", return_value="/usr/bin/agy")
    def test_invoke_runner_agy_exact_command(self, mock_which, mock_run):
        """Verify EXACT CLI command construction for agy."""
        mock_run.return_value = mock.Mock(
            returncode=0,
            stdout="Test output",
            stderr="",
        )

        result = invoke_runner("agy", '{"test": "data"}')
        assert result == "Test output"

        # Verify the exact command was built
        call_args = mock_run.call_args[0][0]
        assert call_args == [
            "agy",
            "-p",
            '{"test": "data"}',
            "--agent",
            "update-summarizer",
            "--mode",
            "plan",
            "--output-format",
            "text",
            "--sandbox",
        ]

    @mock.patch("summarize_updates.subprocess.run")
    @mock.patch("summarize_updates.shutil.which", return_value="/usr/bin/opencode")
    def test_invoke_runner_failure(self, mock_which, mock_run):
        """Test runner invocation failure."""
        mock_run.return_value = mock.Mock(
            returncode=1,
            stdout="",
            stderr="Error message",
        )

        result = invoke_runner("opencode", "test prompt")
        assert result is None

    @mock.patch("summarize_updates.shutil.which", return_value=None)
    def test_invoke_runner_not_available(self, mock_which):
        """Test runner not available - graceful fallback."""
        result = invoke_runner("nonexistent", "test prompt")
        assert result is None

    @mock.patch("summarize_updates.subprocess.run")
    @mock.patch("summarize_updates.shutil.which", return_value="/usr/bin/codex")
    def test_invoke_codex_pipes_stdin(self, mock_which, mock_run):
        """Test that codex runner pipes prompt via stdin."""
        mock_run.return_value = mock.Mock(
            returncode=0,
            stdout="Test output",
            stderr="",
        )

        invoke_runner("codex", "test prompt")

        # Verify subprocess.run was called with input parameter
        call_args = mock_run.call_args
        assert "input" in call_args.kwargs
        assert call_args.kwargs["input"] == "test prompt"


class TestCLIIntegration:
    """Test CLI integration."""

    def get_script_path(self):
        """Get the absolute path to the script."""
        return os.path.join(os.path.dirname(__file__), "..", "scripts", "summarize_updates.py")

    def test_cli_help(self):
        """Test that CLI help works."""
        import subprocess

        script_path = self.get_script_path()
        result = subprocess.run(
            ["python", script_path, "--help"],
            capture_output=True,
            text=True,
        )

        assert result.returncode == 0
        assert "--runner" in result.stdout
        assert "opencode" in result.stdout

    def test_cli_with_stdin(self):
        """Test CLI with stdin input - graceful fallback when runners unavailable."""
        import subprocess

        payload = json.dumps(
            {
                "updates": {},
                "reboot_required_packages": [],
                "skipped_managers": [],
                "summary": "System is up to date",
            }
        )

        script_path = self.get_script_path()
        result = subprocess.run(
            ["python", script_path],
            input=payload,
            capture_output=True,
            text=True,
        )

        # Should succeed (runner may be available or fall back to summary)
        assert result.returncode == 0
        # Output should contain some form of summary text
        assert len(result.stdout.strip()) > 0

    def test_cli_with_file(self):
        """Test CLI with file input."""
        import subprocess

        payload = {
            "updates": {},
            "reboot_required_packages": [],
            "skipped_managers": [],
            "summary": "Test summary",
        }

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(payload, f)
            f.flush()

            try:
                script_path = self.get_script_path()
                result = subprocess.run(
                    ["python", script_path, f.name],
                    capture_output=True,
                    text=True,
                )

                assert result.returncode == 0
                # Output should be non-empty
                assert len(result.stdout.strip()) > 0
            finally:
                os.unlink(f.name)
