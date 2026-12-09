# -*- coding: utf-8 -*-
# Copyright (c) 2023 Sagi Shnaidman <sshnaidm@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import yaml
from ansible.plugins.callback import CallbackBase
from ansible_metrics.llm import (
    AnalysisPool,
    AnsibleAnalyzer,
    generate_structured_suggestions,
    render_play_markdown,
    render_style_section,
    render_task_markdown,
    save_markdown,
    save_suggestions,
)
from ansible_metrics.style import analyze_style
from ansible_metrics.traces import TraceStore

__metaclass__ = type


def _redact_secret(text: str, secret: str | None) -> str:
    """Replace any occurrence of the configured API key with [REDACTED]."""
    if secret and secret in text:
        return text.replace(secret, "[REDACTED]")
    return text


DOCUMENTATION = """
    name: llm_analyzer
    type: notification
    short_description: Analyzes Ansible tasks and playbooks with various AI models
    description:
      - Analyzes Ansible tasks and playbooks using different AI providers
      - Validates API keys before playbook execution
      - Runs analysis on a bounded background worker pool so the playbook is
        not stalled by an LLM round trip per task (see O(async_workers))
      - Saves analysis to markdown files in llm_analysis directory, and every
        prediction to an append-only trace store for later optimisation
      - Streams explanations to the console only when O(async_workers=0)
      - Automatically disables if API key validation fails
    requirements:
      - enable in configuration - see examples section below for details
      - install required provider libraries (openai, google.generativeai, etc.)

    options:
      provider:
        description: AI provider to use
        choices: ['openai', 'gemini', 'groq', 'openrouter', 'cohere', 'anthropic', 'mistral']
        default: openai
        env:
          - name: AI_PROVIDER
        ini:
          - section: callback_llm_analyzer
            key: provider
      api_key:
        description: |
          API key for the chosen provider. Can be provided directly or via environment variables:
          - For OpenAI: OPENAI_API_KEY
          - For Gemini: GEMINI_API_KEY or GOOGLE_API_KEY
          - For Groq: GROQ_API_KEY
          - For OpenRouter: OPENROUTER_API_KEY
          - For Cohere: COHERE_API_KEY
          - For Anthropic: ANTHROPIC_API_KEY
          - For Mistral: MISTRAL_API_KEY
          The API key must be set either through this option or the corresponding environment variable.
        env:
          - name: OPENAI_API_KEY
          - name: GEMINI_API_KEY
          - name: GROQ_API_KEY
          - name: OPENROUTER_API_KEY
          - name: COHERE_API_KEY
          - name: ANTHROPIC_API_KEY
          - name: MISTRAL_API_KEY
        ini:
          - section: callback_llm_analyzer
            key: api_key
      model:
        description: Model to use for the chosen provider
        default: gpt-4
        env:
          - name: AI_MODEL
        ini:
          - section: callback_llm_analyzer
            key: model
      temperature:
        description: Temperature for AI response
        default: 0.4
        env:
          - name: AI_TEMPERATURE
        ini:
          - section: callback_llm_analyzer
            key: temperature
      max_tokens:
        description:
          - Maximum tokens the model may generate per analysis response.
          - >
            This is an output budget, not a context window. Setting it to the
            model's full context length does not buy longer analyses; it only
            raises the ceiling DSPy quotes back in its truncation warning,
            which reports this configured value rather than the limit an
            individual request actually used.
        type: int
        default: 1000
        env:
          - name: AI_MAX_TOKENS
        ini:
          - section: callback_llm_analyzer
            key: max_tokens
      async_workers:
        description:
          - Number of background threads that perform LLM analysis.
          - >
            Ansible calls C(v2_playbook_on_task_start) on the main thread and
            waits for it to return before dispatching the task, so a synchronous
            analysis adds one full LLM round trip to every task in the playbook.
            With workers the handler only serialises the task and enqueues it.
          - Set to V(0) for the legacy synchronous behaviour, which also streams
            each explanation to the console in playbook order.
        type: int
        default: 4
        env:
          - name: AI_ASYNC_WORKERS
        ini:
          - section: callback_llm_analyzer
            key: async_workers
      queue_maxsize:
        description:
          - Maximum number of pending analyses held in memory.
          - >
            A bound is required: an unbounded queue turns a fast playbook into
            unbounded memory growth and unbounded spend, because tasks are
            enqueued far faster than an LLM can answer them.
        type: int
        default: 64
        env:
          - name: AI_QUEUE_MAXSIZE
        ini:
          - section: callback_llm_analyzer
            key: queue_maxsize
      queue_full_policy:
        description:
          - What to do when the queue is full.
          - V(block) throttles the playbook to the analysis rate, losing nothing.
          - V(drop) never delays the playbook and records a dropped-trace count.
        choices: ['block', 'drop']
        default: block
        env:
          - name: AI_QUEUE_FULL_POLICY
        ini:
          - section: callback_llm_analyzer
            key: queue_full_policy
      drain_timeout:
        description:
          - Seconds to wait at the end of a playbook for pending analyses.
          - Anything still queued when this expires is abandoned and counted.
        type: float
        default: 120.0
        env:
          - name: AI_DRAIN_TIMEOUT
        ini:
          - section: callback_llm_analyzer
            key: drain_timeout

    examples: |
      # Enable the callback plugin in ansible.cfg
      [defaults]
      callbacks_enabled = llm_analyzer

      # Configure the plugin in ansible.cfg
      [callback_llm_analyzer]
      provider = openai
      api_key = sk-xxx  # Or set via OPENAI_API_KEY environment variable
      model = gpt-4
      temperature = 0.4
      max_tokens = 1000

      # Example using environment variables with Gemini
      export AI_PROVIDER=gemini
      export GEMINI_API_KEY=your-key
      export AI_MODEL=gemini-1.5-pro
      ansible-playbook playbook.yml

      # Example using Groq
      [callback_llm_analyzer]
      provider = groq
      api_key = gsk-xxx  # Or set via GROQ_API_KEY environment variable
      model = llama-3.3-70b-versatile

      # Example using Cohere
      [callback_llm_analyzer]
      provider = cohere
      api_key = xxx  # Or set via COHERE_API_KEY environment variable
      model = command-r-plus-08-2024

      # Example using OpenRouter
      [callback_llm_analyzer]
      provider = openrouter
      api_key = sk-xxx  # Or set via OPENROUTER_API_KEY environment variable
      model = anthropic/claude-3-opus

      # Example using Mistral
      [callback_llm_analyzer]
      provider = mistral
      api_key = xxx  # Or set via MISTRAL_API_KEY environment variable
      model = mistral-medium-latest
"""


class CallbackModule(CallbackBase):
    """Analyse each play and task with an LLM, off Ansible's main thread.

    The division of labour is the whole design. ``v2_playbook_on_*`` runs on
    Ansible's thread and does only what needs the live object -- serialise it,
    because Ansible mutates and reuses Task objects as the play advances. Every
    other step (style checking, the LLM round trip, trace + markdown writing)
    is a pure function of that captured text and happens on the pool.
    """

    CALLBACK_VERSION = 1.1
    CALLBACK_TYPE = "aggregate"
    CALLBACK_NAME = "llm_analyzer"
    CALLBACK_NEEDS_WHITELIST = True

    def __init__(self):
        super().__init__()
        self.analyzer = None
        self.disabled = False
        self._api_key: str | None = None
        self.analysis_dir = Path("llm_analysis")
        self.store = None
        try:
            self.analysis_dir.mkdir(exist_ok=True)
            self.store = TraceStore(self.analysis_dir / "traces")
        except Exception as exc:
            self.disabled = True
            print(f"\nLLM Analyzer disabled: TraceStore initialization failed: {exc!s}.")
        self.task_count = 0
        self.play_count = 0
        # Replaced in set_options once the options are readable. A zero-worker
        # pool runs inline, which is also the right behaviour if the plugin is
        # disabled before it ever gets configured.
        self.pool = AnalysisPool(self._process)

    def _init_analyzer(self, provider: str, api_key: str | None) -> bool:
        """Initialise and validate the LLM analyzer; disable callback on failure."""
        try:
            self.analyzer = AnsibleAnalyzer(
                provider=provider,
                api_key=api_key,
                model=self.get_option("model"),
                temperature=float(self.get_option("temperature")),
                max_tokens=self.get_option("max_tokens"),
            )
            self.analyzer.setup()
            reason = self.analyzer.validate()
        except Exception as exc:
            self.disabled = True
            analyzer_key = getattr(self.analyzer, "api_key", None)
            safe_err = _redact_secret(_redact_secret(str(exc), api_key), analyzer_key)
            print(
                f"\nLLM Analyzer disabled: Failed to initialize provider "
                f"'{provider}': {safe_err}. LLM analysis will be skipped."
            )
            return False
        if reason:
            self.disabled = True
            safe_reason = _redact_secret(str(reason), api_key)
            print(
                f"\nLLM Analyzer disabled: {safe_reason}.\n"
                "LLM analysis will be skipped; the playbook continues."
            )
            return False
        return True

    def _configure_pool(self, provider: str) -> None:
        """Read pool options, start the trace run, and construct AnalysisPool."""
        workers, maxsize = 4, 64
        full_policy, drain_timeout = "block", 120.0
        try:
            workers = max(0, int(self.get_option("async_workers")))
            maxsize = max(1, int(self.get_option("queue_maxsize")))
            full_policy = self.get_option("queue_full_policy")
            drain_timeout = float(self.get_option("drain_timeout"))
        except (TypeError, ValueError):
            workers, maxsize = 4, 64

        if self.store is not None:
            self.store.start_run(
                provider=provider,
                model=self.analyzer.model_string,
                temperature=self.analyzer.temperature,
                max_tokens=self.analyzer.max_tokens,
                signature_version=self.analyzer.signature_version,
                async_workers=workers,
            )
        self.pool = AnalysisPool(
            self._process,
            workers=workers,
            maxsize=maxsize,
            full_policy=full_policy,
            drain_timeout=drain_timeout,
        )

    def set_options(self, task_keys=None, var_options=None, direct=None):
        try:
            super().set_options(task_keys=task_keys, var_options=var_options, direct=direct)
        except Exception as exc:
            self.disabled = True
            print(f"\nLLM Analyzer disabled: Failed to read options: {exc!s}.")
            return

        if self.disabled:
            return

        provider = self.get_option("provider") or "openai"
        # Provider-specific environment variable wins over the generic
        # api_key in ansible.cfg.
        api_key = os.getenv(f"{provider.upper()}_API_KEY") or self.get_option("api_key")
        self._api_key = api_key

        if self._init_analyzer(provider, api_key):
            self._configure_pool(provider)

    # -- Ansible's thread: capture and hand off ---------------------------

    def v2_playbook_on_task_start(self, task, is_conditional):
        """Serialise the task and hand it off. Runs on Ansible's main thread."""
        if self.disabled or self.analyzer is None:
            return

        try:
            self.task_count += 1
            self.pool.submit(
                {
                    "kind": "task",
                    "count": self.task_count,
                    "name": task.get_name(),
                    "subject_uuid": str(getattr(task, "_uuid", "") or ""),
                    "source_yaml": self._task_to_yaml(task),
                }
            )
        except Exception as exc:
            self.pool.say(
                f"LLM Analyzer: skipping task capture: {_redact_secret(str(exc), self._api_key)}"
            )

    def v2_playbook_on_play_start(self, play):
        if self.disabled or self.analyzer is None:
            return

        try:
            self.play_count += 1
            self.pool.submit(
                {
                    "kind": "play",
                    "count": self.play_count,
                    "name": play.get_name(),
                    "subject_uuid": str(getattr(play, "_uuid", "") or ""),
                    "source_yaml": self._play_to_yaml(play),
                }
            )
        except Exception as exc:
            self.pool.say(
                f"LLM Analyzer: skipping play capture: {_redact_secret(str(exc), self._api_key)}"
            )

    def v2_playbook_on_stats(self, stats):
        """Drain pending analyses, then close the run record.

        Draining before end_run is what makes the run record trustworthy: it is
        written once, after every analysis it counts has actually landed.
        """
        try:
            self.pool.drain()
            if self.pool.dropped or self.pool.abandoned:
                self.pool.say(
                    f"LLM Analyzer: {self.pool.dropped} analyses dropped (queue full), "
                    f"{self.pool.abandoned} abandoned at drain timeout."
                )
            if self.store is not None and self.store.run_id:
                self.store.end_run(
                    task_analyses=self.task_count,
                    play_analyses=self.play_count,
                    dropped=self.pool.dropped,
                    abandoned=self.pool.abandoned,
                )
        except Exception as exc:
            self.pool.say(
                f"LLM Analyzer: failed during stats drain: {_redact_secret(str(exc), self._api_key)}"
            )

    # -- worker thread: analyse and record --------------------------------

    def _redact_all(self, text: str) -> str:
        """Redact any configured or analyzer API keys from ``text``."""
        for secret in (self._api_key, getattr(self.analyzer, "api_key", None)):
            if isinstance(secret, str) and secret:
                text = _redact_secret(text, secret)
        return text

    def _analyze_subject(
        self, kind: str, source_yaml: str, style_violations: list[dict[str, Any]]
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Run the analyzer for a task or play and redact any error messages."""
        try:
            if kind == "task":
                outputs, meta = self.analyzer.analyze_task(source_yaml, style_violations)
            else:
                outputs, meta = self.analyzer.analyze_play(source_yaml, style_violations)
        except Exception as exc:
            return {}, {"error": self._redact_all(str(exc))}

        if meta.get("error"):
            meta = dict(meta)
            meta["error"] = self._redact_all(str(meta["error"]))
        return outputs, meta

    def _record_analysis(
        self,
        job: dict[str, Any],
        style_violations: list[dict[str, Any]],
        outputs: dict[str, Any],
        meta: dict[str, Any],
    ) -> str:
        """Persist an analysis row when a trace store is configured."""
        if self.store is None:
            return ""
        return self.store.record_analysis(
            kind=job["kind"],
            name=job["name"],
            subject_uuid=job["subject_uuid"],
            source_yaml=job["source_yaml"],
            style_violations=style_violations,
            outputs=outputs,
            **meta,
        )

    def _stream_explanation(self, explanation: str, style_violations: list[dict[str, Any]]) -> None:
        """Print synchronous explanation and style violations to stdout."""
        print(f"Explanation: \n{explanation}")
        if not style_violations:
            return
        print("\n⚠️  Style Guide Violations Found:")
        for violation in style_violations:
            print(f"  • Line {violation['line']}: {violation['message']}")

    def _process(self, job: dict[str, Any], stream: bool) -> None:
        """Analyse one captured subject. Runs on a worker unless async is off."""
        kind = job["kind"]
        source_yaml = job["source_yaml"]
        style_violations = analyze_style(source_yaml)
        outputs, meta = self._analyze_subject(kind, source_yaml, style_violations)
        analysis_id = self._record_analysis(job, style_violations, outputs, meta)

        if meta.get("error"):
            self.pool.say("LLM Analyzer [{}]: {}".format(job["name"], meta["error"]))
            return

        explanation = (
            render_task_markdown(outputs) if kind == "task" else render_play_markdown(outputs)
        )
        # Only the synchronous path streams to the console. Worker output would
        # arrive detached from the task it describes and interleave with
        # Ansible's own, so async runs leave the record to disk.
        if stream:
            self._stream_explanation(explanation, style_violations)

        save_markdown(
            self.analysis_dir,
            explanation + render_style_section(style_violations),
            kind,
            job["name"],
            analysis_id=analysis_id,
            count=job["count"],
        )

    # -- serialisation ----------------------------------------------------

    def _task_to_yaml(self, task) -> str:
        """Serialise a task, falling back to public attributes if get_ds() fails."""
        try:
            return yaml.dump([json.loads(json.dumps(task.get_ds()))])
        except Exception as e:
            print(f"Warning: Could not access task data structure: {e}")
            task_dict = {
                "name": str(getattr(task, "name", "Unknown Task")),
                "action": str(getattr(task, "action", "Unknown Action")),
            }
            try:
                if getattr(task, "args", None):
                    args_data = dict(task.args) if hasattr(task.args, "items") else task.args
                    json.dumps(args_data)
                    task_dict.update(args_data)
            except (TypeError, ValueError, AttributeError):
                task_dict["args"] = "Unable to serialize task arguments"
            return yaml.dump([task_dict])

    def _play_to_yaml(self, play) -> str:
        """Serialise a play, falling back to public attributes if get_ds() fails."""
        try:
            return yaml.dump(json.loads(json.dumps(play.get_ds())))
        except Exception as e:
            print(f"Warning: Could not access play data structure: {e}")
            hosts = getattr(play, "hosts", [])
            return yaml.dump(
                {
                    "name": str(getattr(play, "name", "Unknown Play")),
                    "hosts": list(hosts) if hasattr(hosts, "__iter__") else ["Unknown"],
                    "gather_facts": bool(getattr(play, "gather_facts", True)),
                }
            )

    # -- style pass, exposed for out-of-band callers -----------------------

    def analyze_style(self, yaml_content: str) -> list[dict[str, Any]]:
        """Analyze YAML content for Ansible style guide violations."""
        return analyze_style(yaml_content)

    def generate_structured_suggestions(
        self, yaml_content: str, file_path: str = "ansible_file.yml"
    ) -> str:
        """Generate structured suggestions for LLM processing in DSPy format."""
        return generate_structured_suggestions(yaml_content, file_path)

    def _save_structured_suggestions(
        self, suggestions: str, analysis_type: str, name: str | None = None
    ):
        """Save structured suggestions for LLM processing."""
        count = self.task_count if analysis_type == "task" else self.play_count
        return save_suggestions(self.analysis_dir, suggestions, analysis_type, name, count=count)
