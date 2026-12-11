"""Security, capability attenuation, CaMeL IFC taint tracking, MCP pinning, and deadlock guard."""

from __future__ import annotations

from collections import defaultdict
import copy
from dataclasses import dataclass
from enum import IntEnum
import hashlib
import hmac
import json
from typing import Any


# ---------------------------------------------------------------------------
# 1. CaMeL Dual-Lattice Information Flow Control (Debenedetti et al., 2025)
# ---------------------------------------------------------------------------

class Confidentiality(IntEnum):
    PUBLIC = 0
    INTERNAL = 1
    CONFIDENTIAL = 2
    RESTRICTED = 3


class Integrity(IntEnum):
    UNTRUSTED_EXTERNAL = 0
    INTERNAL_AGENT = 1
    DETERMINISTIC_TOOL = 2
    USER_VERIFIED = 3


@dataclass(frozen=True)
class IFCLabel:
    confidentiality: Confidentiality
    integrity: Integrity

    def to_dict(self) -> dict[str, str]:
        return {
            "confidentiality": self.confidentiality.name,
            "integrity": self.integrity.name,
        }


def propagate_taint(inputs: list[IFCLabel]) -> IFCLabel:
    """CaMeL lattice join: confidentiality rises to max; integrity drops to min."""
    if not inputs:
        return IFCLabel(Confidentiality.PUBLIC, Integrity.USER_VERIFIED)
    return IFCLabel(
        confidentiality=max(x.confidentiality for x in inputs),
        integrity=min(x.integrity for x in inputs),
    )


def check_control_flow_gate(
    label: IFCLabel,
    dest_clearance: Confidentiality,
    min_integrity: Integrity = Integrity.INTERNAL_AGENT,
) -> None:
    if label.confidentiality > dest_clearance:
        raise PermissionError(
            f"DENIED [R02/IFC]: {label.confidentiality.name} data cannot flow to {dest_clearance.name} destination"
        )
    if label.integrity < min_integrity:
        raise PermissionError(
            f"DENIED [IFC-TAINT]: {label.integrity.name} provenance below required {min_integrity.name}"
        )


# ---------------------------------------------------------------------------
# 2. Cryptographically Attenuated Capability Tokens (HMAC Macaroon)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AttenuatedToken:
    """Zero-dependency HMAC-SHA256 chained Macaroon supporting monotonic scope narrowing."""

    token_id: str
    caveats: tuple[str, ...]
    signature_hex: str

    @classmethod
    def mint(cls, root_key: bytes, token_id: str, initial_caveats: list[str]) -> AttenuatedToken:
        sig = hmac.new(root_key, token_id.encode("utf-8"), hashlib.sha256).digest()
        for c in initial_caveats:
            sig = hmac.new(sig, c.encode("utf-8"), hashlib.sha256).digest()
        return cls(token_id=token_id, caveats=tuple(initial_caveats), signature_hex=sig.hex())

    def attenuate(self, extra_caveat: str) -> AttenuatedToken:
        sig = hmac.new(bytes.fromhex(self.signature_hex), extra_caveat.encode("utf-8"), hashlib.sha256).digest()
        return AttenuatedToken(
            token_id=self.token_id,
            caveats=(*self.caveats, extra_caveat),
            signature_hex=sig.hex(),
        )

    def verify(
        self,
        root_key: bytes,
        req_project: str,
        req_scope: str,
        req_depth: int,
        req_cost_microusd: int,
        req_clearance: Confidentiality | None = None,
    ) -> bool:
        sig = hmac.new(root_key, self.token_id.encode("utf-8"), hashlib.sha256).digest()
        for c in self.caveats:
            sig = hmac.new(sig, c.encode("utf-8"), hashlib.sha256).digest()
        if not hmac.compare_digest(sig.hex(), self.signature_hex):
            return False
        for c in self.caveats:
            parts = c.split(" ", 2)
            if len(parts) != 3:
                return False
            key, op, val = parts
            if key == "project" and op == "==" and req_project != val:
                return False
            if key == "scopes" and op == "in" and req_scope not in set(val.split(",")):
                return False
            if key == "max_depth" and op == "<=" and req_depth > int(val):
                return False
            if key == "max_cost" and op == "<=" and req_cost_microusd > int(val):
                return False
            if key == "max_clearance" and op == "<=" and req_clearance is not None:
                if req_clearance > Confidentiality[val]:
                    return False
        return True

    def serialize(self) -> str:
        return json.dumps(
            {"id": self.token_id, "caveats": list(self.caveats), "sig": self.signature_hex},
            separators=(",", ":"),
        )


# ---------------------------------------------------------------------------
# 3. MCP Tool Schema Hash Pinning (Rug-Pull Defense)
# ---------------------------------------------------------------------------

def pin_mcp_tool_schema(name: str, description: str, input_schema: dict[str, Any]) -> str:
    canonical = json.dumps(
        {"name": name, "description": description, "inputSchema": input_schema},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


# ---------------------------------------------------------------------------
# 4. Canonical ActionIntent & jcs-sorted-sha256 JSON-LD Digests
# ---------------------------------------------------------------------------

def action_intent_digest(
    operation: str,
    target: str,
    payload: dict[str, Any],
    policy_version: str,
) -> str:
    canonical = json.dumps(
        {
            "operation": operation,
            "target": target,
            "payload": payload,
            "policyVersion": policy_version,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def canonical_snapshot_digest(snapshot: dict[str, Any]) -> str:
    """Deterministic digest over unsigned JSON-LD snapshot (@id-sorted @graph + JCS key order)."""
    clean = copy.deepcopy(snapshot)
    clean.pop("signature", None)
    clean.pop("digest", None)
    if isinstance(clean.get("@graph"), list):
        clean["@graph"] = sorted(clean["@graph"], key=lambda node: str(node.get("@id", "")))
    payload = json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def project_ego_snapshot(
    snapshot: dict[str, Any],
    viewer_clearance: Confidentiality,
    focus_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Produce a scoped JSON-LD projection redacting nodes above viewer_clearance into opaque stubs."""
    projected = copy.deepcopy(snapshot)
    graph = projected.get("@graph", [])
    out_graph: list[dict[str, Any]] = []
    for node in graph:
        node_id = str(node.get("@id", ""))
        conf_str = str(node.get("confidentiality", "PUBLIC")).upper()
        node_conf = Confidentiality[conf_str] if conf_str in Confidentiality.__members__ else Confidentiality.PUBLIC
        if node_conf > viewer_clearance:
            out_graph.append({
                "@id": node_id,
                "@type": "RedactedStub",
                "reason": f"Requires {node_conf.name} clearance (viewer={viewer_clearance.name})",
            })
            continue
        if focus_ids is not None and node_id not in focus_ids and node.get("@type") not in ("Project", "AgentNode"):
            continue
        out_graph.append(node)
    projected["@graph"] = out_graph
    projected["viewScope"] = f"clearance:{viewer_clearance.name}"
    projected["digest"] = canonical_snapshot_digest(projected)
    return projected


# ---------------------------------------------------------------------------
# 5. Transactional Runtime Wait-For Graph (WFG) Deadlock Detector
# ---------------------------------------------------------------------------

class CycleDetectedError(RuntimeError):
    def __init__(self, cycle_path: list[str]) -> None:
        self.cycle_path = cycle_path
        super().__init__(f"Runtime deadlock cycle detected: {' -> '.join(cycle_path)}")


class WaitForGraph:
    """Detects circular delegation, cross-blocking questions, or resource lock cycles."""

    def __init__(self) -> None:
        self._edges: dict[str, set[str]] = defaultdict(set)

    def add_wait(self, waiter: str, holder: str) -> None:
        if waiter == holder:
            raise CycleDetectedError([waiter, holder])
        path = self._find_path(holder, waiter)
        if path is not None:
            raise CycleDetectedError([waiter, *path])
        self._edges[waiter].add(holder)

    def remove_wait(self, waiter: str, holder: str) -> None:
        self._edges[waiter].discard(holder)

    def edges(self) -> list[tuple[str, str]]:
        return sorted((w, h) for w, hs in self._edges.items() for h in hs)

    def _find_path(self, start: str, goal: str) -> list[str] | None:
        stack: list[tuple[str, list[str]]] = [(start, [start])]
        visited: set[str] = set()
        while stack:
            node, path = stack.pop()
            if node == goal:
                return path
            if node in visited:
                continue
            visited.add(node)
            for nxt in self._edges.get(node, ()):
                stack.append((nxt, [*path, nxt]))
        return None
