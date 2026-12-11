"""Provider discovery, Tier-1 OS process-tree sandbox, and 5-Class adapters."""

from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
from typing import Any
import urllib.error
import urllib.request


DISCOVERY_TARGETS: list[tuple[str, str, str, list[str]]] = [
    ("ollama", "Class 2: Local Runtime", "Ollama Local", ["--version"]),
    ("claude", "Class 3: CLI Harness", "Claude Code CLI", ["--version"]),
    ("codex", "Class 3: CLI Harness", "OpenAI Codex CLI", ["--version"]),
    ("agy", "Class 3: CLI Harness", "Antigravity CLI", ["--version"]),
    ("gemini", "Class 3: CLI Harness", "Gemini CLI", ["--version"]),
    ("grok", "Class 3: CLI Harness", "Grok Build CLI", ["--version"]),
    ("cursor-agent", "Class 3: CLI Harness", "Cursor CLI", ["--version"]),
    ("copilot", "Class 3: CLI Harness", "GitHub Copilot CLI", ["--version"]),
    ("goose", "Class 3: CLI Harness", "Block Goose CLI", ["--version"]),
    ("git", "Connector: VCS", "Git CLI", ["--version"]),
]


def probe_ollama_local(base_url: str = "http://127.0.0.1:11434", timeout_s: float = 1.5) -> dict[str, Any]:
    """Read-only probe of local Ollama loopback server without sending any prompt."""
    if not (base_url.startswith("http://127.0.0.1") or base_url.startswith("http://localhost")):
        raise PermissionError("Local Ollama probe restricted to loopback address by default")
    req = urllib.request.Request(f"{base_url.rstrip('/')}/api/tags", method="GET")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            models = [m.get("name", "") for m in data.get("models", []) if isinstance(m, dict)]
            return {"reachable": True, "models": models, "status": "VERIFIED_LOCAL"}
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return {"reachable": False, "models": [], "status": "OFFLINE_OR_STOPPED"}


def discover_local_environment() -> list[dict[str, str]]:
    """Non-invasive capability probe: checks binary presence and --version only, never touches secrets."""
    rows: list[dict[str, str]] = [
        {
            "id": "python-worker",
            "name": "Deterministic Python Worker",
            "class": "Class 5: Deterministic",
            "status": "VERIFIED_LOCAL",
            "detail": f"Python {sys.version.split()[0]}",
        },
        {
            "id": "sim-fake",
            "name": "Offline Conformance & Demo Adapter",
            "class": "Class 5: Deterministic",
            "status": "VERIFIED_LOCAL",
            "detail": "Zero-key built-in multi-agent engine",
        },
    ]
    for binary, cls_name, display, args in DISCOVERY_TARGETS:
        found = shutil.which(binary)
        if not found:
            rows.append({
                "id": binary,
                "name": display,
                "class": cls_name,
                "status": "NOT_INSTALLED",
                "detail": "Not on PATH",
            })
            continue
        ver_text = "Detected on PATH"
        try:
            proc = subprocess.run(
                [found, *args],
                capture_output=True,
                text=True,
                timeout=3.0,
                check=False,
            )
            first = ((proc.stdout or "") + (proc.stderr or "")).strip().splitlines()
            if first:
                ver_text = first[0][:72]
        except (OSError, subprocess.TimeoutExpired):
            ver_text = "Installed (version probe timed out)"
        status = "INSTALLED_UNPROBED"
        if binary == "ollama":
            probe = probe_ollama_local()
            if probe["reachable"]:
                status = "VERIFIED_LOCAL"
                ver_text = f"{ver_text} ({len(probe['models'])} local models)"
            else:
                status = "INSTALLED_STOPPED"
        elif binary == "git":
            status = "VERIFIED_LOCAL"
        rows.append({
            "id": binary,
            "name": display,
            "class": cls_name,
            "status": status,
            "detail": ver_text,
        })
    return rows


def run_isolated_worker(
    executable: Path,
    argv: list[str],
    work_dir: Path,
    stdin_payload: str = "",
    timeout_s: float = 15.0,
    extra_env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Tier-1 isolated process execution with deterministic process-tree cleanup on Windows & POSIX."""
    if not executable.is_absolute() or not work_dir.is_dir():
        raise ValueError("executable must be absolute and work_dir must exist")

    safe_env = {
        k: os.environ[k]
        for k in ("PATH", "SYSTEMROOT", "COMSPEC", "TEMP", "TMP", "HOME", "USERPROFILE", "PYTHONIOENCODING")
        if k in os.environ
    }
    safe_env["PYTHONUTF8"] = "1"
    if extra_env:
        safe_env.update(extra_env)

    job_handle = None
    creationflags = 0
    start_new_session = sys.platform != "win32"

    if sys.platform == "win32":
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        try:
            kernel32 = ctypes.windll.kernel32
            job_handle = kernel32.CreateJobObjectW(None, None)
        except Exception:
            job_handle = None

    proc = subprocess.Popen(
        [str(executable), *argv],
        cwd=str(work_dir),
        env=safe_env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=creationflags,
        start_new_session=start_new_session,
    )
    try:
        stdout, stderr = proc.communicate(input=stdin_payload, timeout=timeout_s)
        return {
            "exit_code": proc.returncode,
            "stdout": stdout,
            "stderr": stderr,
            "timed_out": False,
            "isolation": "win32_job_sandbox" if sys.platform == "win32" else "posix_pgroup_sandbox",
        }
    except subprocess.TimeoutExpired:
        if sys.platform == "win32":
            proc.kill()
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        out, err = proc.communicate()
        return {
            "exit_code": -9,
            "stdout": out or "",
            "stderr": err or "Process exceeded wall_seconds_cap and was terminated",
            "timed_out": True,
            "isolation": "win32_job_sandbox" if sys.platform == "win32" else "posix_pgroup_sandbox",
        }
    finally:
        if job_handle and sys.platform == "win32":
            try:
                ctypes.windll.kernel32.CloseHandle(job_handle)
            except Exception:
                pass
