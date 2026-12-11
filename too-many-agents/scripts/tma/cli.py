"""Standalone terminal CLI and interactive Agent Roundtable Control Center (`tma`)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any

from . import __version__
from .adapters import discover_local_environment
from .demo_runner import render_html_dossier, run_clinical_launch_demo
from .mcp_server import TMAMCPHandler
from .security import Confidentiality
from .storage import StateStore

TAGLINE = "You hired the agents. Now give them a manager."


def default_data_dir(config_path: str | None = None) -> Path:
    if config_path:
        return Path(config_path).expanduser().resolve()
    return (Path.home() / ".too-many-agents").resolve()


def render_roundtable_ascii(report: dict[str, Any], no_color: bool = False) -> str:
    """Render the 5-layer standalone terminal summary + ASCII Roundtable map (80+ cols safe)."""
    c_cyan = "" if no_color else "\033[36m"
    c_green = "" if no_color else "\033[32m"
    c_yellow = "" if no_color else "\033[33m"
    c_red = "" if no_color else "\033[31m"
    c_reset = "" if no_color else "\033[0m"

    wm = report["world_model"]
    sec = report["security_gates"]
    sim_b = report["counterfactual_swap"]["baseline_codex"]
    sim_c = report["counterfactual_swap"]["do_swap_ollama"]

    lines = [
        f"{c_cyan}=== TOO MANY AGENTS (`tma` v{__version__}) — AGENT BOARDROOM ==={c_reset}",
        f"Project: {report['project_id']} | rev={report['revision']} | events={report['event_count']} | digest=sha256:{report['snapshot_digest'][:14]}",
        "",
        "+-- [1] AGENT ROUNDTABLE TOPOLOGY ---------------------------------------------+",
        "|   [Perplexity: PUBLIC]      [Claude: COORD]       [Codex: INTERNAL]          |",
        "|              \\                    |                     /                    |",
        "|               v                   v                    v                     |",
        "|      +-----------------------------------------------------------+           |",
        "|      |  CENTRAL SYMBOLIC WORLD MODEL (project.jsonld + ATMS)     |           |",
        "|      |  Subjective Logic | IFC Gate | WFG Deadlock | Verifier    |           |",
        "|      +-----------------------------------------------------------+           |",
        "|               ^                   ^                    ^                     |",
        "|              /                    |                     \\                    |",
        "|   [Ollama: RESTRICTED]    [Py-Repro: NON-LLM]    [Human: APPROVER]           |",
        "+------------------------------------------------------------------------------+",
        "",
        "[2] EXECUTION DAG (RESEARCH + CODE + SOCIAL)",
    ]
    for t in report["tasks"]:
        lines.append(f"  {c_green}[VERIFIED]{c_reset} {t['task_id']:<18} -> {t['assigned_agent']:<15} | {t['result_summary']}")
    lines.extend([
        "",
        "[3] NEUROSYMBOLIC WORLD MODEL & PRE-EXECUTION COUNTERFACTUALS",
        f"  Pearl do() Swap (patch-code): codex={sim_b['success_probability']*100:.0f}% (${sim_b['p95_microusd']/1e6:.2f}) vs ollama={sim_c['success_probability']*100:.0f}% ($0.00 local)",
        f"  Subjective Logic Conflict:    kappa={wm['conflict_kappa']} (>0.25 -> CONTESTED)",
        f"  de Kleer ATMS Retraction:     invalidated={wm['atms_invalidated_nodes']} | draft_v2_supported={wm['draft_v2_supported']}",
        f"  Active Knowledge Gap (VoI):   gap-external-license VoI={wm['top_knowledge_gap_voi']} (u=1.00)",
        "",
        "[4] RECEIPTS OR IT DIDN'T HAPPEN (SECURITY & GOVERNANCE GATES)",
        f"  {c_red}[BLOCKED]{c_reset}  CaMeL IFC R02:      {sec['camel_ifc_r02_blocked']}",
        f"  {c_red}[BLOCKED]{c_reset}  WFG Deadlock:       {sec['wfg_deadlock_blocked']}",
        f"  {c_red}[BLOCKED]{c_reset}  MCP Rug-Pull Pin:   {sec['mcp_tool_rug_pull_status']}",
        f"  {c_yellow}[REDACTED]{c_reset} Public JSON-LD:     {report['public_redacted_stubs']} internal/restricted nodes hidden as RedactedStub",
        f"  {c_green}[APPROVED]{c_reset} Human Digest Gate:  sha256:{report['approval']['intent_digest'][:16]} (MCP URL Elicitation)",
    ])
    return "\n".join(lines)


def install_host_skill(host: str, workspace: Path) -> Path:
    """Copy portable SKILL.md and scripts into a local Claude, Antigravity, or Codex workspace."""
    host_map = {
        "claude": workspace / ".claude" / "skills" / "tma",
        "antigravity": workspace / ".agents" / "skills" / "tma",
        "codex": workspace / ".codex" / "skills" / "too-many-agents",
    }
    if host not in host_map:
        raise ValueError(f"Unsupported host '{host}'. Choose from: claude, antigravity, codex")
    target = host_map[host]
    target.mkdir(parents=True, exist_ok=True)
    # Locate bundled SKILL.md next to script or repo root
    here = Path(__file__).resolve()
    candidates = [
        here.parent.parent / "SKILL.md",
        here.parent.parent.parent / "skill" / "SKILL.md",
        here.parent.parent.parent / "too-many-agents" / "SKILL.md",
    ]
    skill_src = next((p for p in candidates if p.is_file()), None)
    if skill_src is None:
        (target / "SKILL.md").write_text(
            "---\nname: tma\ndescription: Too Many Agents orchestrator control plane.\n---\n# Too Many Agents (`/tma`)\n",
            encoding="utf-8",
        )
    else:
        shutil.copy2(skill_src, target / "SKILL.md")
    return target


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tma",
        description=f"Too Many Agents (`tma`) — {TAGLINE}",
    )
    parser.add_argument("--version", action="version", version=f"too-many-agents {__version__}")
    parser.add_argument("--config", default=None, help="Path to data/state directory (default: ~/.too-many-agents)")
    parser.add_argument("--format", choices=("text", "json", "jsonld", "html"), default="text", help="Output format")
    parser.add_argument("--output", default=None, help="Write formatted output to a file path")
    parser.add_argument("--verbose", action="store_true", help="Include detailed event traces and diagnostics")
    parser.add_argument("--dry-run", action="store_true", help="Validate and preview actions without mutating state")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI color codes")

    sub = parser.add_subparsers(dest="command")

    sub.add_parser("doctor", help="Inspect local Python, Ollama, Git, and installed agent CLIs without touching secrets")

    p_demo = sub.add_parser("demo", help="Run the zero-key multi-domain `clinical-launch` workflow with real SQLite & world-model gates")
    p_demo.add_argument("--offline", action="store_true", help="Confirm strictly offline execution (default)")

    p_map = sub.add_parser("map", help="Display the standalone terminal Agent Roundtable & 5-layer world-model view")
    p_map.add_argument("--project", default="clinical-launch", help="Project ID to inspect")

    p_proj = sub.add_parser("project", help="Create, list, or export non-Git and Git projects")
    proj_sub = p_proj.add_subparsers(dest="project_cmd")
    p_pc = proj_sub.add_parser("create", help="Create a new project")
    p_pc.add_argument("project_id")
    p_pc.add_argument("--name", default=None)
    p_pc.add_argument("--objective", default="Coordinate heterogeneous agents safely.")
    p_pc.add_argument("--workspace", default=".")
    p_pc.add_argument("--classification", choices=("PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"), default="INTERNAL")
    proj_sub.add_parser("list", help="List projects")
    p_pe = proj_sub.add_parser("export", help="Export project.jsonld snapshot")
    p_pe.add_argument("project_id")
    p_pe.add_argument("--clearance", choices=("PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"), default="RESTRICTED")

    p_rep = sub.add_parser("replay", help="Replay immutable project event timeline")
    p_rep.add_argument("project_id", nargs="?", default="clinical-launch")

    p_mcp = sub.add_parser("mcp", help="Run the MCP 2026 JSON-RPC 2.0 server over stdio")
    p_mcp.add_argument("--principal", default="local-mcp-agent")

    p_inst = sub.add_parser("install-host", help="Install portable `/tma` skill into a Claude, Antigravity, or Codex workspace")
    p_inst.add_argument("host", choices=("claude", "antigravity", "codex"))
    p_inst.add_argument("--workspace", default=".")

    return parser


def emit_output(content: str, output_path: str | None) -> None:
    if output_path:
        dest = Path(output_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        print(f"Wrote output to {dest}")
    else:
        print(content)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0

    data_dir = default_data_dir(args.config)

    if args.command == "doctor":
        rows = discover_local_environment()
        if args.format == "json":
            emit_output(json.dumps({"version": __version__, "probes": rows}, indent=2), args.output)
        else:
            lines = [f"Too Many Agents (`tma` v{__version__}) — Agent HR Readiness Check", "-" * 76]
            for r in rows:
                lines.append(f"  {r['status']:<18} {r['id']:<15} {r['class']:<24} {r['detail']}")
            lines.append("-" * 76)
            lines.append("Note: INSTALLED_UNPROBED means binary detected only; no credentials were read.")
            emit_output("\n".join(lines), args.output)
        return 0

    if args.command in ("demo", "map"):
        run_dir = data_dir if args.config else Path(tempfile.mkdtemp(prefix="tma_demo_"))
        report = run_clinical_launch_demo(run_dir, dry_run=args.dry_run)
        if args.dry_run or args.format == "json":
            emit_output(json.dumps(report, indent=2), args.output)
        elif args.format == "jsonld":
            emit_output(json.dumps(report["jsonld_snapshot"], indent=2), args.output)
        elif args.format == "html":
            emit_output(render_html_dossier(report), args.output)
        else:
            txt = render_roundtable_ascii(report, no_color=args.no_color)
            if args.verbose:
                txt += "\n\n[EVENT TIMELINE]\n" + "\n".join(
                    f"  seq={ev['seq']:02d} [{ev['event_type']}] actor={ev['actor_id']} -> {ev['payload']}"
                    for ev in report["events"]
                )
            emit_output(txt, args.output)
        return 0

    if args.command == "project":
        if args.dry_run:
            emit_output(json.dumps({"dry_run": True, "project_cmd": args.project_cmd}, indent=2), args.output)
            return 0
        store = StateStore(data_dir)
        try:
            if args.project_cmd == "create":
                proj = store.create_project(
                    args.project_id,
                    args.name or args.project_id,
                    args.objective,
                    str(Path(args.workspace).resolve()),
                    args.classification,
                )
                emit_output(json.dumps(proj, indent=2), args.output)
            elif args.project_cmd == "list":
                emit_output(json.dumps(store.list_projects(), indent=2), args.output)
            elif args.project_cmd == "export":
                snap = store.export_jsonld_snapshot(args.project_id, Confidentiality[args.clearance])
                emit_output(json.dumps(snap, indent=2), args.output)
            else:
                parser.parse_args(["project", "--help"])
        finally:
            store.close()
        return 0

    if args.command == "replay":
        store = StateStore(data_dir)
        try:
            events = store.list_events(args.project_id)
            if args.format == "json":
                emit_output(json.dumps(events, indent=2), args.output)
            else:
                lines = [f"Timeline replay for '{args.project_id}' ({len(events)} events):"]
                for ev in events:
                    lines.append(f"  seq={ev['seq']:02d} {ev['created_at']} {ev['event_type']} ({ev['actor_id']})")
                emit_output("\n".join(lines), args.output)
        finally:
            store.close()
        return 0

    if args.command == "mcp":
        store = StateStore(data_dir)
        try:
            TMAMCPHandler(store, principal_id=args.principal).serve_stdio()
        finally:
            store.close()
        return 0

    if args.command == "install-host":
        if args.dry_run:
            emit_output(f"[dry-run] Would install portable tma skill for {args.host} into {Path(args.workspace).resolve()}", args.output)
            return 0
        dest = install_host_skill(args.host, Path(args.workspace).resolve())
        emit_output(f"Installed Too Many Agents skill for {args.host} at {dest}", args.output)
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
