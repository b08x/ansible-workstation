#!/usr/bin/env python3
"""Summarize update_preview JSON payloads via configurable agent runners.

This script reads an update_preview JSON payload from stdin or a file,
invokes a configurable agent runner (opencode, codex, vibe, agy) to generate
a plain-English summary, and falls back to the payload's deterministic
"summary" field if the runner is unavailable.

Usage:
    python scripts/summarize_updates.py [--runner RUNNER] [file.json]
    cat payload.json | python scripts/summarize_updates.py --runner vibe
"""

import argparse
import json
import logging
import shutil
import subprocess
import sys
from typing import Any, Dict, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)


def build_opencode_command(prompt: str) -> list:
    """Build opencode runner command."""
    return [
        "opencode",
        "run",
        "--agent",
        "update-summarizer",
        "--format",
        "default",
        prompt,
    ]


def build_codex_command(prompt: str) -> list:
    """Build codex runner command."""
    return [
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


def build_vibe_command(prompt: str) -> list:
    """Build vibe runner command."""
    return [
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


def build_agy_command(prompt: str) -> list:
    """Build agy runner command."""
    return [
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


def get_runner_command(runner: str, prompt: str) -> list:
    """Get the command for the specified runner.

    Args:
        runner: One of 'opencode', 'codex', 'vibe', 'agy'
        prompt: The prompt string to pass to the runner

    Returns:
        List of command arguments

    Raises:
        ValueError: If runner is not recognized
    """
    runner_builders = {
        "opencode": build_opencode_command,
        "codex": build_codex_command,
        "vibe": build_vibe_command,
        "agy": build_agy_command,
    }

    if runner not in runner_builders:
        raise ValueError(
            f"Unknown runner: {runner}. "
            f"Supported runners: {', '.join(sorted(runner_builders.keys()))}"
        )

    return runner_builders[runner](prompt)


def runner_is_available(runner: str) -> bool:
    """Check if the runner binary is available on the system."""
    return shutil.which(runner) is not None


def invoke_runner(runner: str, prompt: str) -> Optional[str]:
    """Invoke the specified runner and return its output.

    Args:
        runner: The runner name
        prompt: The prompt to pass to the runner

    Returns:
        The runner's stdout output, or None if invocation failed
    """
    if not runner_is_available(runner):
        logger.debug("Runner '%s' not found in PATH", runner)
        return None

    command = get_runner_command(runner, prompt)

    try:
        # For codex, we need to pipe the prompt via stdin
        if runner == "codex":
            result = subprocess.run(
                command,
                input=prompt,
                text=True,
                capture_output=True,
                timeout=60,
            )
        else:
            result = subprocess.run(
                command,
                text=True,
                capture_output=True,
                timeout=60,
            )

        if result.returncode != 0:
            logger.debug(
                "Runner '%s' exited with code %d: %s",
                runner,
                result.returncode,
                result.stderr.strip(),
            )
            return None

        return result.stdout.strip()

    except subprocess.TimeoutExpired:
        logger.warning("Runner '%s' timed out after 60 seconds", runner)
        return None

    except FileNotFoundError:
        logger.debug("Runner '%s' binary not found", runner)
        return None

    except Exception as e:
        logger.warning("Error invoking runner '%s': %s", runner, str(e))
        return None


def load_payload(source: Optional[str]) -> Dict[str, Any]:
    """Load JSON payload from stdin or file.

    Args:
        source: Optional file path. If None, read from stdin.

    Returns:
        Parsed JSON dict

    Raises:
        ValueError: If JSON parsing fails
    """
    if source is None or source == "-":
        # Read from stdin
        try:
            payload_str = sys.stdin.read()
            if not payload_str.strip():
                raise ValueError("No input provided via stdin")
            return json.loads(payload_str)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON from stdin: {e}")
    else:
        # Read from file
        try:
            with open(source, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            raise ValueError(f"File not found: {source}")
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in {source}: {e}")


def format_prompt(payload: Dict[str, Any]) -> str:
    """Format the payload as a prompt string for the runner.

    Args:
        payload: The update_preview JSON payload

    Returns:
        Formatted prompt string
    """
    # The payload is already JSON, just convert to string
    return json.dumps(payload, indent=2)


def main() -> int:
    """Main entry point.

    Returns:
        Exit code (0 for success, 1 for error)
    """
    parser = argparse.ArgumentParser(
        description="Summarize update_preview JSON payloads via agent runners"
    )
    parser.add_argument(
        "--runner",
        type=str,
        default="opencode",
        choices=["opencode", "codex", "vibe", "agy"],
        help="Agent runner to use (default: opencode)",
    )
    parser.add_argument(
        "file",
        type=str,
        nargs="?",
        default="-",
        help="JSON file to read (default: stdin)",
    )

    args = parser.parse_args()

    # Load payload
    try:
        payload = load_payload(args.file)
    except ValueError as e:
        logger.error("Failed to load payload: %s", str(e))
        return 1

    # Validate payload structure
    if not isinstance(payload, dict):
        logger.error("Payload must be a JSON object")
        return 1

    # Extract the deterministic fallback summary
    fallback_summary = payload.get("summary", "")

    # Format prompt
    prompt = format_prompt(payload)

    # Try to invoke the runner
    runner_output = invoke_runner(args.runner, prompt)

    if runner_output and runner_output.strip():
        # Runner succeeded, print its output
        print(runner_output)
    else:
        # Fall back to the payload's summary field
        if fallback_summary:
            print(fallback_summary)
        else:
            # Last resort: generic message
            logger.warning(
                "Runner '%s' failed or unavailable, and no fallback summary provided",
                args.runner,
            )
            print("System update status: unable to generate summary")

    return 0


if __name__ == "__main__":
    sys.exit(main())
