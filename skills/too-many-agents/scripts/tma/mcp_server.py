"""MCP 2026 JSON-RPC 2.0 server (stdio + Streamable HTTP helpers) for Too Many Agents."""

from __future__ import annotations

import json
import sys
from typing import Any

from .security import Confidentiality, action_intent_digest
from .storage import StateStore
from .world_model import AgentPosterior, Opinion, TaskSpec, counterfactual_do_assign

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "tma_whoami",
        "description": "Return authenticated agent principal identity and permitted scopes (never secrets).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "tma_list_projects",
        "description": "List authorized Too Many Agents projects and current JSON-LD revision cursors.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "tma_get_project_snapshot",
        "description": "Fetch a clearance-scoped project.jsonld snapshot with jcs-sorted-sha256 digest.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "clearance": {"type": "string", "enum": ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]},
            },
            "required": ["project_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "tma_delegate_task",
        "description": "Submit a scoped task delegation envelope to another eligible agent through engine authority.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "task_id": {"type": "string"},
                "target_agent": {"type": "string"},
                "title": {"type": "string"},
                "capability": {"type": "string"},
                "depends_on": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["project_id", "task_id", "target_agent", "title", "capability"],
            "additionalProperties": False,
        },
    },
    {
        "name": "tma_request_approval",
        "description": "Create a digest-bound ActionIntent and return an MCP URL Mode Elicitation (SEP-1036) prompt.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "approval_id": {"type": "string"},
                "task_id": {"type": "string"},
                "operation": {"type": "string"},
                "target": {"type": "string"},
                "payload": {"type": "object"},
            },
            "required": ["project_id", "approval_id", "task_id", "operation", "target", "payload"],
            "additionalProperties": False,
        },
    },
    {
        "name": "tma_simulate_swap",
        "description": "Run a pre-execution Pearl do() counterfactual simulation comparing two agent assignments.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "task_id": {"type": "string"},
                "candidate_agent": {"type": "string"},
            },
            "required": ["project_id", "task_id", "candidate_agent"],
            "additionalProperties": False,
        },
    },
    {
        "name": "tma_pin_mcp_tool",
        "description": "Pin or verify an external MCP server tool schema SHA-256 hash to detect mid-session rug-pulls.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "connection_id": {"type": "string"},
                "tool_name": {"type": "string"},
                "description": {"type": "string"},
                "input_schema": {"type": "object"},
            },
            "required": ["connection_id", "tool_name", "description", "input_schema"],
            "additionalProperties": False,
        },
    },
]


class TMAMCPHandler:
    """Stateless JSON-RPC 2.0 MCP request processor backed by StateStore."""

    def __init__(self, store: StateStore, principal_id: str = "local-mcp-agent") -> None:
        self.store = store
        self.principal_id = principal_id

    def handle_request(self, req: dict[str, Any]) -> dict[str, Any]:
        req_id = req.get("id")
        method = req.get("method", "")
        params = req.get("params") or {}

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2026-07-28",
                    "capabilities": {"tools": {"listChanged": False}, "elicitation": {"url": True, "form": True}},
                    "serverInfo": {"name": "too-many-agents", "version": "0.1.0"},
                },
            }
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}
        if method == "tools/call":
            tool_name = params.get("name", "")
            args = params.get("arguments") or {}
            try:
                payload = self._dispatch_tool(tool_name, args)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
                        "structuredContent": payload,
                        "isError": False,
                    },
                }
            except Exception as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"ERROR: {exc}"}],
                        "isError": True,
                    },
                }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def _dispatch_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name == "tma_whoami":
            return {
                "principal": self.principal_id,
                "tenant": self.store.tenant_id,
                "authority": "too-many-agents-control-plane",
                "secretsExposed": False,
            }
        if name == "tma_list_projects":
            return {"projects": self.store.list_projects()}
        if name == "tma_get_project_snapshot":
            clearance = Confidentiality[args.get("clearance", "INTERNAL").upper()]
            return self.store.export_jsonld_snapshot(args["project_id"], viewer_clearance=clearance)
        if name == "tma_delegate_task":
            self.store.upsert_task(
                project_id=args["project_id"],
                task_id=args["task_id"],
                run_id="mcp-run",
                title=args["title"],
                assigned_agent=args["target_agent"],
                requested_by=self.principal_id,
                capability=args["capability"],
                depends_on=list(args.get("depends_on", [])),
                status="PLANNED",
            )
            proj = self.store.get_project(args["project_id"])
            return {
                "accepted": True,
                "status": "PLANNED",
                "task_id": args["task_id"],
                "assigned_agent": args["target_agent"],
                "revision": proj["revision"],
                "event_cursor": proj["event_seq"],
            }
        if name == "tma_request_approval":
            proj = self.store.get_project(args["project_id"])
            digest = action_intent_digest(args["operation"], args["target"], args["payload"], proj["policy_version"])
            self.store.record_approval(
                project_id=args["project_id"],
                approval_id=args["approval_id"],
                task_id=args["task_id"],
                operation=args["operation"],
                target=args["target"],
                intent_digest=digest,
                status="PENDING",
            )
            return {
                "elicitation": {
                    "method": "elicitation/create",
                    "params": {
                        "mode": "url",
                        "elicitationId": f"elicit-{args['approval_id']}",
                        "message": f"Approve {args['operation']} on {args['target']} (digest sha256:{digest[:16]})",
                        "url": f"http://127.0.0.1:8765/v1/approvals/{args['approval_id']}/review?digest={digest[:16]}",
                    },
                },
                "intent_digest": digest,
                "status": "WAITING_APPROVAL",
            }
        if name == "tma_simulate_swap":
            tasks = [
                TaskSpec(
                    task_id=t["task_id"],
                    depends_on=tuple(t["depends_on"]),
                    assigned_agent=t["assigned_agent"],
                    capability=t["capability"],
                    irreversible=t["irreversible"],
                )
                for t in self.store.list_tasks(args["project_id"])
            ]
            posteriors = {
                ("codex", "code.edit"): AgentPosterior(19, 1, 18.0, 3.0, 120_000),
                ("ollama", "code.edit"): AgentPosterior(6, 4, 32.0, 5.0, 0),
                ("claude", "code.review"): AgentPosterior(22, 1, 14.0, 2.0, 80_000),
                ("perplexity", "read_web"): AgentPosterior(18, 2, 11.0, 2.0, 25_000),
                ("py-repro", "verify.pytest"): AgentPosterior(45, 1, 4.0, 0.5, 0),
            }
            base, cf = counterfactual_do_assign(tasks, posteriors, args["task_id"], args["candidate_agent"])
            return {"baseline": base.to_dict(), "counterfactual": cf.to_dict(), "simulated_only": True}
        if name == "tma_pin_mcp_tool":
            status, digest = self.store.pin_or_verify_mcp_tool(
                args["connection_id"], args["tool_name"], args["description"], args["input_schema"]
            )
            return {"tool_name": args["tool_name"], "status": status, "schema_jcs_sha256": digest}
        raise ValueError(f"Unknown MCP tool: {name}")

    def serve_stdio(self) -> None:
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
                resp = self.handle_request(req)
            except Exception as exc:
                resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
