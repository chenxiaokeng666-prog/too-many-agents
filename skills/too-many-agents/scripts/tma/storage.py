"""Durable SQLite WAL storage, Content-Addressed Artifact Vault, and JSON-LD snapshots."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Any

from .security import (
    Confidentiality,
    Integrity,
    canonical_snapshot_digest,
    pin_mcp_tool_schema,
    project_ego_snapshot,
)
from .world_model import Opinion

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA busy_timeout = 5000;

CREATE TABLE IF NOT EXISTS projects (
    tenant_id       TEXT NOT NULL,
    project_id      TEXT NOT NULL,
    name            TEXT NOT NULL,
    objective       TEXT NOT NULL,
    workspace_path  TEXT NOT NULL,
    classification  TEXT NOT NULL CHECK (classification IN ('PUBLIC','INTERNAL','CONFIDENTIAL','RESTRICTED')),
    coordinator_id  TEXT,
    policy_version  TEXT NOT NULL DEFAULT 'p1',
    revision        INTEGER NOT NULL DEFAULT 1,
    event_seq       INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT NOT NULL,
    PRIMARY KEY (tenant_id, project_id)
);

CREATE TABLE IF NOT EXISTS agents (
    tenant_id       TEXT NOT NULL,
    project_id      TEXT NOT NULL,
    agent_id        TEXT NOT NULL,
    display_name    TEXT NOT NULL,
    agent_class     TEXT NOT NULL,
    provider        TEXT NOT NULL,
    source_family   TEXT NOT NULL,
    clearance       TEXT NOT NULL CHECK (clearance IN ('PUBLIC','INTERNAL','CONFIDENTIAL','RESTRICTED')),
    capabilities_json TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'IDLE',
    endpoint_or_cmd TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (tenant_id, project_id, agent_id),
    FOREIGN KEY (tenant_id, project_id) REFERENCES projects(tenant_id, project_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tasks (
    tenant_id           TEXT NOT NULL,
    project_id          TEXT NOT NULL,
    task_id             TEXT NOT NULL,
    run_id              TEXT NOT NULL,
    title               TEXT NOT NULL,
    assigned_agent      TEXT NOT NULL,
    requested_by        TEXT NOT NULL,
    capability          TEXT NOT NULL,
    depends_on_json     TEXT NOT NULL DEFAULT '[]',
    status              TEXT NOT NULL,
    irreversible        INTEGER NOT NULL DEFAULT 0,
    version             INTEGER NOT NULL DEFAULT 1,
    result_summary      TEXT NOT NULL DEFAULT '',
    updated_at          TEXT NOT NULL,
    PRIMARY KEY (tenant_id, project_id, task_id),
    FOREIGN KEY (tenant_id, project_id) REFERENCES projects(tenant_id, project_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS events (
    tenant_id       TEXT NOT NULL,
    project_id      TEXT NOT NULL,
    seq             INTEGER NOT NULL,
    event_type      TEXT NOT NULL,
    actor_id        TEXT NOT NULL,
    correlation_id  TEXT NOT NULL,
    payload_json    TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    PRIMARY KEY (tenant_id, project_id, seq),
    FOREIGN KEY (tenant_id, project_id) REFERENCES projects(tenant_id, project_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS artifacts (
    tenant_id       TEXT NOT NULL,
    project_id      TEXT NOT NULL,
    artifact_id     TEXT NOT NULL,
    sha256          TEXT NOT NULL,
    media_type      TEXT NOT NULL,
    size_bytes      INTEGER NOT NULL,
    confidentiality TEXT NOT NULL CHECK (confidentiality IN ('PUBLIC','INTERNAL','CONFIDENTIAL','RESTRICTED')),
    integrity       TEXT NOT NULL CHECK (integrity IN ('USER_VERIFIED','DETERMINISTIC_TOOL','INTERNAL_AGENT','UNTRUSTED_EXTERNAL')),
    producer_id     TEXT NOT NULL,
    verification    TEXT NOT NULL DEFAULT 'UNVERIFIED',
    created_at      TEXT NOT NULL,
    PRIMARY KEY (tenant_id, project_id, artifact_id),
    FOREIGN KEY (tenant_id, project_id) REFERENCES projects(tenant_id, project_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS claims (
    tenant_id           TEXT NOT NULL,
    project_id          TEXT NOT NULL,
    claim_id            TEXT NOT NULL,
    proposition         TEXT NOT NULL,
    scope_json          TEXT NOT NULL,
    status              TEXT NOT NULL CHECK (status IN ('PROPOSED','OBSERVED','VERIFIED','CONTESTED','STALE','RETRACTED','SUPERSEDED','UNKNOWN')),
    confidentiality     TEXT NOT NULL CHECK (confidentiality IN ('PUBLIC','INTERNAL','CONFIDENTIAL','RESTRICTED')),
    integrity           TEXT NOT NULL CHECK (integrity IN ('USER_VERIFIED','DETERMINISTIC_TOOL','INTERNAL_AGENT','UNTRUSTED_EXTERNAL')),
    belief_b            REAL NOT NULL CHECK (belief_b >= 0.0 AND belief_b <= 1.0),
    disbelief_d         REAL NOT NULL CHECK (disbelief_d >= 0.0 AND disbelief_d <= 1.0),
    uncertainty_u       REAL NOT NULL CHECK (uncertainty_u >= 0.0 AND uncertainty_u <= 1.0),
    base_rate_a         REAL NOT NULL DEFAULT 0.5 CHECK (base_rate_a >= 0.0 AND base_rate_a <= 1.0),
    valid_from          TEXT NOT NULL,
    valid_until         TEXT,
    recorded_at         TEXT NOT NULL,
    invalidated_at      TEXT,
    source_event_id     TEXT NOT NULL,
    CHECK (ABS((belief_b + disbelief_d + uncertainty_u) - 1.0) < 1e-6),
    PRIMARY KEY (tenant_id, project_id, claim_id),
    FOREIGN KEY (tenant_id, project_id) REFERENCES projects(tenant_id, project_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS hyperedges (
    tenant_id           TEXT NOT NULL,
    project_id          TEXT NOT NULL,
    hyperedge_id        TEXT NOT NULL,
    relation_type       TEXT NOT NULL,
    status              TEXT NOT NULL,
    confidentiality     TEXT NOT NULL CHECK (confidentiality IN ('PUBLIC','INTERNAL','CONFIDENTIAL','RESTRICTED')),
    valid_from          TEXT NOT NULL,
    recorded_at         TEXT NOT NULL,
    source_event_id     TEXT NOT NULL,
    PRIMARY KEY (tenant_id, project_id, hyperedge_id),
    FOREIGN KEY (tenant_id, project_id) REFERENCES projects(tenant_id, project_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS hyperedge_participations (
    tenant_id       TEXT NOT NULL,
    project_id      TEXT NOT NULL,
    hyperedge_id    TEXT NOT NULL,
    role            TEXT NOT NULL,
    entity_iri      TEXT NOT NULL,
    ordinal         INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, project_id, hyperedge_id, role, entity_iri, ordinal),
    FOREIGN KEY (tenant_id, project_id, hyperedge_id) REFERENCES hyperedges(tenant_id, project_id, hyperedge_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS approvals (
    tenant_id       TEXT NOT NULL,
    project_id      TEXT NOT NULL,
    approval_id     TEXT NOT NULL,
    task_id         TEXT NOT NULL,
    operation       TEXT NOT NULL,
    target          TEXT NOT NULL,
    intent_digest   TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('PENDING','APPROVED','DENIED','CONSUMED','EXPIRED')),
    decided_by      TEXT,
    decided_at      TEXT,
    PRIMARY KEY (tenant_id, project_id, approval_id),
    FOREIGN KEY (tenant_id, project_id) REFERENCES projects(tenant_id, project_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS resource_envelopes (
    tenant_id           TEXT NOT NULL,
    project_id          TEXT NOT NULL,
    reservation_id      TEXT NOT NULL,
    task_id             TEXT NOT NULL,
    microusd_reserved   INTEGER NOT NULL DEFAULT 0 CHECK (microusd_reserved >= 0),
    microusd_observed   INTEGER,
    tokens_reserved     INTEGER NOT NULL DEFAULT 0 CHECK (tokens_reserved >= 0),
    tokens_observed     INTEGER,
    wall_seconds_cap    INTEGER NOT NULL CHECK (wall_seconds_cap > 0),
    max_turns           INTEGER NOT NULL CHECK (max_turns > 0),
    status              TEXT NOT NULL CHECK (status IN ('RESERVED','ACTIVE','RECONCILED','RELEASED','EXCEEDED')),
    updated_at          TEXT NOT NULL,
    PRIMARY KEY (tenant_id, project_id, reservation_id),
    FOREIGN KEY (tenant_id, project_id) REFERENCES projects(tenant_id, project_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS mcp_tool_pins (
    tenant_id           TEXT NOT NULL,
    connection_id       TEXT NOT NULL,
    tool_name           TEXT NOT NULL,
    schema_jcs_sha256   TEXT NOT NULL,
    approved_by         TEXT NOT NULL,
    approved_at         TEXT NOT NULL,
    status              TEXT NOT NULL CHECK (status IN ('PINNED','QUARANTINED_RUG_PULL','REVOKED')),
    PRIMARY KEY (tenant_id, connection_id, tool_name)
);

CREATE TABLE IF NOT EXISTS command_dedupe (
    tenant_id       TEXT NOT NULL,
    principal_id    TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_digest  TEXT NOT NULL,
    response_json   TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    PRIMARY KEY (tenant_id, principal_id, idempotency_key)
);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class StateStore:
    """Single-authority SQLite WAL store + Content-Addressed Artifact Vault."""

    def __init__(self, root_dir: Path, tenant_id: str = "local") -> None:
        self.root_dir = root_dir.resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.objects_dir = self.root_dir / "objects" / "sha256"
        self.objects_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.root_dir / "state.sqlite3"
        self.tenant_id = tenant_id
        self.conn = sqlite3.connect(str(self.db_path), isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA_SQL)

    def close(self) -> None:
        self.conn.close()

    def create_project(
        self,
        project_id: str,
        name: str,
        objective: str,
        workspace_path: str,
        classification: str = "INTERNAL",
        coordinator_id: str | None = None,
    ) -> dict[str, Any]:
        now = utc_now()
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            self.conn.execute(
                """INSERT INTO projects
                   (tenant_id, project_id, name, objective, workspace_path, classification, coordinator_id, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (self.tenant_id, project_id, name, objective, workspace_path, classification, coordinator_id, now),
            )
            self._append_event_tx(project_id, "ProjectCreated", "operator", project_id, {"name": name, "classification": classification})
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise
        return self.get_project(project_id)

    def get_project(self, project_id: str) -> dict[str, Any]:
        row = self.conn.execute(
            "SELECT * FROM projects WHERE tenant_id = ? AND project_id = ?",
            (self.tenant_id, project_id),
        ).fetchone()
        if row is None:
            raise KeyError(f"Unknown project '{project_id}'")
        return dict(row)

    def list_projects(self) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM projects WHERE tenant_id = ? ORDER BY created_at DESC",
            (self.tenant_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def set_coordinator(self, project_id: str, agent_id: str) -> dict[str, Any]:
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            self.conn.execute(
                "UPDATE projects SET coordinator_id = ?, revision = revision + 1 WHERE tenant_id = ? AND project_id = ?",
                (agent_id, self.tenant_id, project_id),
            )
            self._append_event_tx(project_id, "CoordinatorChanged", "operator", project_id, {"coordinator_id": agent_id})
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise
        return self.get_project(project_id)

    def register_agent(
        self,
        project_id: str,
        agent_id: str,
        display_name: str,
        agent_class: str,
        provider: str,
        source_family: str,
        clearance: str,
        capabilities: list[str],
        endpoint_or_cmd: str = "",
    ) -> dict[str, Any]:
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            self.conn.execute(
                """INSERT OR REPLACE INTO agents
                   (tenant_id, project_id, agent_id, display_name, agent_class, provider, source_family, clearance, capabilities_json, status, endpoint_or_cmd)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'IDLE', ?)""",
                (
                    self.tenant_id, project_id, agent_id, display_name, agent_class,
                    provider, source_family, clearance, json.dumps(capabilities), endpoint_or_cmd,
                ),
            )
            self._append_event_tx(project_id, "AgentRegistered", "operator", agent_id, {"provider": provider, "clearance": clearance})
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise
        return {"agent_id": agent_id, "display_name": display_name, "provider": provider, "clearance": clearance, "capabilities": capabilities}

    def list_agents(self, project_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM agents WHERE tenant_id = ? AND project_id = ? ORDER BY agent_id",
            (self.tenant_id, project_id),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["capabilities"] = json.loads(d.pop("capabilities_json"))
            out.append(d)
        return out

    def upsert_task(
        self,
        project_id: str,
        task_id: str,
        run_id: str,
        title: str,
        assigned_agent: str,
        requested_by: str,
        capability: str,
        depends_on: list[str],
        status: str,
        irreversible: bool = False,
        result_summary: str = "",
    ) -> None:
        now = utc_now()
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            existing = self.conn.execute(
                "SELECT version FROM tasks WHERE tenant_id = ? AND project_id = ? AND task_id = ?",
                (self.tenant_id, project_id, task_id),
            ).fetchone()
            ver = (existing["version"] + 1) if existing else 1
            self.conn.execute(
                """INSERT OR REPLACE INTO tasks
                   (tenant_id, project_id, task_id, run_id, title, assigned_agent, requested_by, capability,
                    depends_on_json, status, irreversible, version, result_summary, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    self.tenant_id, project_id, task_id, run_id, title, assigned_agent, requested_by,
                    capability, json.dumps(depends_on), status, 1 if irreversible else 0, ver, result_summary, now,
                ),
            )
            self.conn.execute(
                "UPDATE projects SET revision = revision + 1 WHERE tenant_id = ? AND project_id = ?",
                (self.tenant_id, project_id),
            )
            self._append_event_tx(
                project_id,
                f"Task{status.title().replace('_', '')}",
                requested_by,
                run_id,
                {"task_id": task_id, "assigned_agent": assigned_agent, "status": status, "summary": result_summary},
            )
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise

    def list_tasks(self, project_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM tasks WHERE tenant_id = ? AND project_id = ? ORDER BY updated_at, task_id",
            (self.tenant_id, project_id),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["depends_on"] = json.loads(d.pop("depends_on_json"))
            d["irreversible"] = bool(d["irreversible"])
            out.append(d)
        return out

    def store_artifact(
        self,
        project_id: str,
        artifact_id: str,
        content: bytes,
        media_type: str,
        confidentiality: Confidentiality,
        integrity: Integrity,
        producer_id: str,
        verification: str = "VERIFIED",
    ) -> dict[str, Any]:
        digest = hashlib.sha256(content).hexdigest()
        blob_path = self.objects_dir / digest
        if not blob_path.exists():
            tmp = self.objects_dir / f".tmp-{digest}"
            tmp.write_bytes(content)
            tmp.replace(blob_path)
        now = utc_now()
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            self.conn.execute(
                """INSERT OR REPLACE INTO artifacts
                   (tenant_id, project_id, artifact_id, sha256, media_type, size_bytes,
                    confidentiality, integrity, producer_id, verification, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    self.tenant_id, project_id, artifact_id, digest, media_type, len(content),
                    confidentiality.name, integrity.name, producer_id, verification, now,
                ),
            )
            self._append_event_tx(
                project_id,
                "ArtifactRecorded",
                producer_id,
                artifact_id,
                {"artifact_id": artifact_id, "sha256": digest, "confidentiality": confidentiality.name},
            )
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise
        return {"artifact_id": artifact_id, "sha256": digest, "size_bytes": len(content), "confidentiality": confidentiality.name}

    def record_claim(
        self,
        project_id: str,
        claim_id: str,
        proposition: str,
        opinion: Opinion,
        status: str,
        confidentiality: Confidentiality,
        integrity: Integrity,
        source_event_id: str,
        scope: dict[str, Any] | None = None,
    ) -> None:
        now = utc_now()
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            self.conn.execute(
                """INSERT OR REPLACE INTO claims
                   (tenant_id, project_id, claim_id, proposition, scope_json, status, confidentiality, integrity,
                    belief_b, disbelief_d, uncertainty_u, base_rate_a, valid_from, recorded_at, source_event_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    self.tenant_id, project_id, claim_id, proposition, json.dumps(scope or {}),
                    status, confidentiality.name, integrity.name,
                    opinion.belief, opinion.disbelief, opinion.uncertainty, opinion.base_rate,
                    now, now, source_event_id,
                ),
            )
            self._append_event_tx(
                project_id,
                "ClaimUpdated",
                "world-model",
                claim_id,
                {"claim_id": claim_id, "status": status, "opinion": opinion.to_dict()},
            )
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise

    def record_hyperedge(
        self,
        project_id: str,
        hyperedge_id: str,
        relation_type: str,
        status: str,
        confidentiality: Confidentiality,
        participants: list[tuple[str, str]],
        source_event_id: str,
    ) -> None:
        now = utc_now()
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            self.conn.execute(
                """INSERT OR REPLACE INTO hyperedges
                   (tenant_id, project_id, hyperedge_id, relation_type, status, confidentiality, valid_from, recorded_at, source_event_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (self.tenant_id, project_id, hyperedge_id, relation_type, status, confidentiality.name, now, now, source_event_id),
            )
            self.conn.execute(
                "DELETE FROM hyperedge_participations WHERE tenant_id = ? AND project_id = ? AND hyperedge_id = ?",
                (self.tenant_id, project_id, hyperedge_id),
            )
            for idx, (role, entity_iri) in enumerate(participants):
                self.conn.execute(
                    """INSERT INTO hyperedge_participations
                       (tenant_id, project_id, hyperedge_id, role, entity_iri, ordinal)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (self.tenant_id, project_id, hyperedge_id, role, entity_iri, idx),
                )
            self._append_event_tx(
                project_id,
                "HyperedgeRecorded",
                "world-model",
                hyperedge_id,
                {"relation_type": relation_type, "participants": len(participants)},
            )
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise

    def record_resource_envelope(
        self,
        project_id: str,
        reservation_id: str,
        task_id: str,
        microusd_reserved: int,
        microusd_observed: int | None,
        tokens_reserved: int,
        tokens_observed: int | None,
        wall_seconds_cap: int,
        max_turns: int,
        status: str,
    ) -> None:
        now = utc_now()
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            self.conn.execute(
                """INSERT OR REPLACE INTO resource_envelopes
                   (tenant_id, project_id, reservation_id, task_id, microusd_reserved, microusd_observed,
                    tokens_reserved, tokens_observed, wall_seconds_cap, max_turns, status, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    self.tenant_id, project_id, reservation_id, task_id, microusd_reserved, microusd_observed,
                    tokens_reserved, tokens_observed, wall_seconds_cap, max_turns, status, now,
                ),
            )
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise

    def record_approval(
        self,
        project_id: str,
        approval_id: str,
        task_id: str,
        operation: str,
        target: str,
        intent_digest: str,
        status: str = "PENDING",
        decided_by: str | None = None,
    ) -> None:
        now = utc_now() if decided_by else None
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            self.conn.execute(
                """INSERT OR REPLACE INTO approvals
                   (tenant_id, project_id, approval_id, task_id, operation, target, intent_digest, status, decided_by, decided_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (self.tenant_id, project_id, approval_id, task_id, operation, target, intent_digest, status, decided_by, now),
            )
            self._append_event_tx(
                project_id,
                f"Approval{status.title()}",
                decided_by or "engine",
                approval_id,
                {"task_id": task_id, "operation": operation, "intent_digest": intent_digest[:16]},
            )
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise

    def pin_or_verify_mcp_tool(
        self,
        connection_id: str,
        tool_name: str,
        description: str,
        input_schema: dict[str, Any],
        approved_by: str = "operator",
    ) -> tuple[str, str]:
        """Pin tool schema on first sight; quarantine immediately if description/schema mutates (rug-pull)."""
        digest = pin_mcp_tool_schema(tool_name, description, input_schema)
        row = self.conn.execute(
            "SELECT schema_jcs_sha256, status FROM mcp_tool_pins WHERE tenant_id = ? AND connection_id = ? AND tool_name = ?",
            (self.tenant_id, connection_id, tool_name),
        ).fetchone()
        now = utc_now()
        if row is None:
            self.conn.execute(
                """INSERT INTO mcp_tool_pins
                   (tenant_id, connection_id, tool_name, schema_jcs_sha256, approved_by, approved_at, status)
                   VALUES (?, ?, ?, ?, ?, ?, 'PINNED')""",
                (self.tenant_id, connection_id, tool_name, digest, approved_by, now),
            )
            return "PINNED", digest
        if row["schema_jcs_sha256"] != digest:
            self.conn.execute(
                "UPDATE mcp_tool_pins SET status = 'QUARANTINED_RUG_PULL' WHERE tenant_id = ? AND connection_id = ? AND tool_name = ?",
                (self.tenant_id, connection_id, tool_name),
            )
            return "QUARANTINED_RUG_PULL", digest
        return str(row["status"]), digest

    def list_events(self, project_id: str, after_seq: int = 0) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM events WHERE tenant_id = ? AND project_id = ? AND seq > ? ORDER BY seq ASC",
            (self.tenant_id, project_id, after_seq),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["payload"] = json.loads(d.pop("payload_json"))
            out.append(d)
        return out

    def list_claims(self, project_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM claims WHERE tenant_id = ? AND project_id = ? ORDER BY uncertainty_u DESC, claim_id",
            (self.tenant_id, project_id),
        ).fetchall()
        return [dict(r) for r in rows]

    def list_hyperedges(self, project_id: str) -> list[dict[str, Any]]:
        edges = self.conn.execute(
            "SELECT * FROM hyperedges WHERE tenant_id = ? AND project_id = ? ORDER BY hyperedge_id",
            (self.tenant_id, project_id),
        ).fetchall()
        result: list[dict[str, Any]] = []
        for e in edges:
            d = dict(e)
            parts = self.conn.execute(
                """SELECT role, entity_iri FROM hyperedge_participations
                   WHERE tenant_id = ? AND project_id = ? AND hyperedge_id = ? ORDER BY ordinal""",
                (self.tenant_id, project_id, d["hyperedge_id"]),
            ).fetchall()
            d["participants"] = [{"role": p["role"], "entity": p["entity_iri"]} for p in parts]
            result.append(d)
        return result

    def export_jsonld_snapshot(
        self,
        project_id: str,
        viewer_clearance: Confidentiality = Confidentiality.RESTRICTED,
    ) -> dict[str, Any]:
        proj = self.get_project(project_id)
        agents = self.list_agents(project_id)
        tasks = self.list_tasks(project_id)
        claims = self.list_claims(project_id)
        hyperedges = self.list_hyperedges(project_id)
        artifacts = [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM artifacts WHERE tenant_id = ? AND project_id = ? ORDER BY artifact_id",
                (self.tenant_id, project_id),
            ).fetchall()
        ]

        graph: list[dict[str, Any]] = [
            {
                "@id": f"urn:tma:project:{project_id}",
                "@type": "Project",
                "title": proj["name"],
                "objective": proj["objective"],
                "coordinator": f"urn:tma:agent:{proj['coordinator_id']}" if proj["coordinator_id"] else None,
                "confidentiality": proj["classification"],
                "member": [f"urn:tma:agent:{a['agent_id']}" for a in agents],
            }
        ]
        for a in agents:
            graph.append({
                "@id": f"urn:tma:agent:{a['agent_id']}",
                "@type": ["AgentNode", "prov:SoftwareAgent"],
                "provider": a["provider"],
                "agentClass": a["agent_class"],
                "clearance": a["clearance"],
                "status": a["status"],
                "capability": a["capabilities"],
                "confidentiality": "PUBLIC",
            })
        for t in tasks:
            graph.append({
                "@id": f"urn:tma:task:{t['task_id']}",
                "@type": ["Task", "prov:Activity"],
                "project": f"urn:tma:project:{project_id}",
                "title": t["title"],
                "assignedTo": f"urn:tma:agent:{t['assigned_agent']}",
                "requestedBy": f"urn:tma:agent:{t['requested_by']}",
                "status": t["status"],
                "dependsOn": [f"urn:tma:task:{d}" for d in t["depends_on"]],
                "version": t["version"],
                "confidentiality": "INTERNAL",
            })
        for art in artifacts:
            graph.append({
                "@id": f"urn:tma:artifact:{art['artifact_id']}",
                "@type": ["Artifact", "prov:Entity"],
                "sha256": art["sha256"],
                "mediaType": art["media_type"],
                "confidentiality": art["confidentiality"],
                "integrity": art["integrity"],
                "verificationStatus": art["verification"],
            })
        for cl in claims:
            graph.append({
                "@id": f"urn:tma:claim:{cl['claim_id']}",
                "@type": ["Claim", "prov:Entity"],
                "proposition": cl["proposition"],
                "status": cl["status"],
                "confidentiality": cl["confidentiality"],
                "integrity": cl["integrity"],
                "belief": cl["belief_b"],
                "disbelief": cl["disbelief_d"],
                "uncertainty": cl["uncertainty_u"],
                "baseRate": cl["base_rate_a"],
                "validFrom": cl["valid_from"],
                "recordedAt": cl["recorded_at"],
            })
        for he in hyperedges:
            graph.append({
                "@id": f"urn:tma:hyperedge:{he['hyperedge_id']}",
                "@type": he["relation_type"],
                "status": he["status"],
                "confidentiality": he["confidentiality"],
                "participants": [
                    {"@type": "Participation", "role": p["role"], "entity": p["entity"]}
                    for p in he["participants"]
                ],
            })

        raw_snapshot = {
            "@context": {
                "@vocab": "https://too-many-agents.dev/ns/v1.1#",
                "prov": "http://www.w3.org/ns/prov#",
                "xsd": "http://www.w3.org/2001/XMLSchema#",
                "project": {"@type": "@id"},
                "coordinator": {"@type": "@id"},
                "member": {"@type": "@id", "@container": "@set"},
                "assignedTo": {"@type": "@id"},
                "requestedBy": {"@type": "@id"},
                "dependsOn": {"@type": "@id", "@container": "@set"},
                "entity": {"@type": "@id"},
            },
            "@id": f"urn:tma:snapshot:{project_id}:{proj['revision']}",
            "@type": "ProjectSnapshot",
            "project": f"urn:tma:project:{project_id}",
            "schemaVersion": "1.1.0",
            "ontologyVersion": "1.1.0",
            "digestAlgorithm": "jcs-sorted-sha256",
            "policyVersion": proj["policy_version"],
            "revision": proj["revision"],
            "eventCursor": proj["event_seq"],
            "generatedAt": utc_now(),
            "@graph": graph,
        }
        raw_snapshot["digest"] = canonical_snapshot_digest(raw_snapshot)
        return project_ego_snapshot(raw_snapshot, viewer_clearance=viewer_clearance)

    def _append_event_tx(
        self,
        project_id: str,
        event_type: str,
        actor_id: str,
        correlation_id: str,
        payload: dict[str, Any],
    ) -> int:
        row = self.conn.execute(
            "SELECT event_seq FROM projects WHERE tenant_id = ? AND project_id = ?",
            (self.tenant_id, project_id),
        ).fetchone()
        next_seq = (row["event_seq"] + 1) if row else 1
        self.conn.execute(
            "UPDATE projects SET event_seq = ? WHERE tenant_id = ? AND project_id = ?",
            (next_seq, self.tenant_id, project_id),
        )
        self.conn.execute(
            """INSERT INTO events
               (tenant_id, project_id, seq, event_type, actor_id, correlation_id, payload_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (self.tenant_id, project_id, next_seq, event_type, actor_id, correlation_id, json.dumps(payload), utc_now()),
        )
        return next_seq
