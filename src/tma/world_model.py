"""Formal neurosymbolic world-model primitives.

Implements:
- Josang Subjective Logic opinions with model-family correlation discounting & conflict detection.
- de Kleer Assumption-Based Truth Maintenance System (ATMS) for O(|delta|) belief revision.
- Pre-execution Monte Carlo DAG simulator and Pearl do() counterfactual routing evaluator.
- Allen's 13 temporal interval relations for causal precedence and schedule non-overlap.
- Decayed Beta-Binomial online capability reliability posteriors.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from graphlib import CycleError, TopologicalSorter
import math
import random


# ---------------------------------------------------------------------------
# 1. Subjective Logic (Josang 2016) + Correlated-Source Discounting
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Opinion:
    """Subjective Logic binomial opinion (b + d + u == 1)."""

    belief: float
    disbelief: float
    uncertainty: float
    base_rate: float = 0.5
    source_family: str = "independent"

    def __post_init__(self) -> None:
        total = self.belief + self.disbelief + self.uncertainty
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"Opinion mass must sum to 1.0, got {total:.6f}")
        for name, val in (
            ("belief", self.belief),
            ("disbelief", self.disbelief),
            ("uncertainty", self.uncertainty),
            ("base_rate", self.base_rate),
        ):
            if not (0.0 <= val <= 1.0):
                raise ValueError(f"{name} out of [0, 1]: {val}")

    @classmethod
    def vacuous(cls, base_rate: float = 0.5) -> Opinion:
        return cls(0.0, 0.0, 1.0, base_rate=base_rate, source_family="independent")

    @classmethod
    def from_evidence(
        cls,
        positive: float,
        negative: float,
        prior_weight: float = 2.0,
        base_rate: float = 0.5,
        source_family: str = "independent",
    ) -> Opinion:
        if positive < 0 or negative < 0 or prior_weight <= 0:
            raise ValueError("Evidence counts must be non-negative and prior_weight > 0")
        denom = positive + negative + prior_weight
        return cls(
            belief=positive / denom,
            disbelief=negative / denom,
            uncertainty=prior_weight / denom,
            base_rate=base_rate,
            source_family=source_family,
        )

    @property
    def projected_probability(self) -> float:
        return self.belief + self.base_rate * self.uncertainty

    def to_dict(self) -> dict[str, float | str]:
        return {
            "belief": round(self.belief, 6),
            "disbelief": round(self.disbelief, 6),
            "uncertainty": round(self.uncertainty, 6),
            "baseRate": round(self.base_rate, 6),
            "projectedProbability": round(self.projected_probability, 6),
            "sourceFamily": self.source_family,
        }


def conflict_degree(a: Opinion, b: Opinion) -> float:
    """Pairwise epistemic conflict mass kappa in [0, 1]."""
    return a.belief * b.disbelief + a.disbelief * b.belief


def fuse_opinions(a: Opinion, b: Opinion, same_family_discount: float = 0.5) -> Opinion:
    """Cumulative fusion for independent sources; discounted averaging for correlated model families."""
    if a.source_family == b.source_family and a.source_family != "independent":
        w_a = 1.0
        w_b = max(0.0, min(1.0, same_family_discount))
        w_sum = w_a + w_b
        return Opinion(
            belief=(w_a * a.belief + w_b * b.belief) / w_sum,
            disbelief=(w_a * a.disbelief + w_b * b.disbelief) / w_sum,
            uncertainty=(w_a * a.uncertainty + w_b * b.uncertainty) / w_sum,
            base_rate=(a.base_rate + b.base_rate) / 2.0,
            source_family=a.source_family,
        )

    kappa = a.uncertainty + b.uncertainty - a.uncertainty * b.uncertainty
    if kappa <= 1e-9:
        return Opinion(
            belief=(a.belief + b.belief) / 2.0,
            disbelief=(a.disbelief + b.disbelief) / 2.0,
            uncertainty=0.0,
            base_rate=(a.base_rate + b.base_rate) / 2.0,
            source_family="fused",
        )
    return Opinion(
        belief=(a.belief * b.uncertainty + b.belief * a.uncertainty) / kappa,
        disbelief=(a.disbelief * b.uncertainty + b.disbelief * a.uncertainty) / kappa,
        uncertainty=(a.uncertainty * b.uncertainty) / kappa,
        base_rate=(a.base_rate + b.base_rate) / 2.0,
        source_family="fused",
    )


def value_of_information(opinion: Opinion, blocked_task_weights: list[float]) -> float:
    """Rank high-uncertainty knowledge gaps by operational blocking weight."""
    return round(opinion.uncertainty * sum(blocked_task_weights), 6)


# ---------------------------------------------------------------------------
# 2. de Kleer ATMS (1986) Deterministic Belief Revision
# ---------------------------------------------------------------------------

class ATMS:
    """Assumption-Based Truth Maintenance System for deterministic retraction cascades."""

    def __init__(self) -> None:
        self.labels: dict[str, set[frozenset[str]]] = defaultdict(set)
        self.justifications: dict[str, list[frozenset[str]]] = defaultdict(list)
        self.dependents: dict[str, set[str]] = defaultdict(set)
        self.nogoods: set[frozenset[str]] = set()

    def add_assumption(self, assumption_id: str) -> None:
        env = frozenset({assumption_id})
        if not self._is_nogood(env):
            self.labels[assumption_id].add(env)

    def add_justification(self, consequent: str, antecedents: set[str]) -> set[str]:
        ant = frozenset(antecedents)
        self.justifications[consequent].append(ant)
        for a in ant:
            self.dependents[a].add(consequent)
        return self._propagate({consequent})

    def mark_nogood(self, conflicting_assumptions: set[str]) -> set[str]:
        ng = frozenset(conflicting_assumptions)
        self.nogoods.add(ng)
        invalidated: set[str] = set()
        for node, envs in list(self.labels.items()):
            surviving = {e for e in envs if not ng.issubset(e)}
            if len(surviving) != len(envs):
                self.labels[node] = surviving
                if not surviving:
                    invalidated.add(node)
        queue = set(invalidated)
        while queue:
            curr = queue.pop()
            for dep in self.dependents.get(curr, set()):
                before_valid = bool(self.labels.get(dep))
                self._recompute_node(dep)
                if before_valid and not self.labels.get(dep):
                    invalidated.add(dep)
                    queue.add(dep)
        return invalidated

    def is_supported(self, node_id: str) -> bool:
        return bool(self.labels.get(node_id))

    def snapshot_labels(self) -> dict[str, list[list[str]]]:
        return {
            node: [sorted(env) for env in sorted(envs, key=lambda e: sorted(e))]
            for node, envs in sorted(self.labels.items())
        }

    def _is_nogood(self, env: frozenset[str]) -> bool:
        return any(ng.issubset(env) for ng in self.nogoods)

    def _recompute_node(self, node_id: str) -> bool:
        new_envs: set[frozenset[str]] = set()
        for ant in self.justifications.get(node_id, []):
            combined: list[frozenset[str]] = [frozenset()]
            for a in ant:
                a_envs = self.labels.get(a, set())
                if not a_envs:
                    combined = []
                    break
                combined = [c | e for c in combined for e in a_envs]
            for env in combined:
                if not self._is_nogood(env):
                    new_envs.add(env)
        minimal = {e for e in new_envs if not any(o < e for o in new_envs)}
        changed = minimal != self.labels.get(node_id, set())
        self.labels[node_id] = minimal
        return changed

    def _propagate(self, seeds: set[str]) -> set[str]:
        touched: set[str] = set()
        queue = set(seeds)
        while queue:
            node = queue.pop()
            if self._recompute_node(node):
                touched.add(node)
                queue.update(self.dependents.get(node, set()))
        return touched


# ---------------------------------------------------------------------------
# 3. Allen's 13 Temporal Interval Relations (Allen 1983)
# ---------------------------------------------------------------------------

class AllenRelation(StrEnum):
    BEFORE = "BEFORE"
    AFTER = "AFTER"
    MEETS = "MEETS"
    MET_BY = "MET_BY"
    OVERLAPS = "OVERLAPS"
    OVERLAPPED_BY = "OVERLAPPED_BY"
    STARTS = "STARTS"
    STARTED_BY = "STARTED_BY"
    DURING = "DURING"
    CONTAINS = "CONTAINS"
    FINISHES = "FINISHES"
    FINISHED_BY = "FINISHED_BY"
    EQUALS = "EQUALS"


def allen_relation(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> AllenRelation:
    """Classify the exact qualitative temporal relation between intervals [a_start, a_end] and [b_start, b_end]."""
    if a_end < a_start or b_end < b_start:
        raise ValueError("Interval end cannot precede interval start")
    if a_start == b_start and a_end == b_end:
        return AllenRelation.EQUALS
    if a_end < b_start:
        return AllenRelation.BEFORE
    if b_end < a_start:
        return AllenRelation.AFTER
    if a_end == b_start:
        return AllenRelation.MEETS
    if b_end == a_start:
        return AllenRelation.MET_BY
    if a_start == b_start:
        return AllenRelation.STARTS if a_end < b_end else AllenRelation.STARTED_BY
    if a_end == b_end:
        return AllenRelation.FINISHES if a_start > b_start else AllenRelation.FINISHED_BY
    if a_start > b_start and a_end < b_end:
        return AllenRelation.DURING
    if b_start > a_start and b_end < a_end:
        return AllenRelation.CONTAINS
    if a_start < b_start < a_end < b_end:
        return AllenRelation.OVERLAPS
    return AllenRelation.OVERLAPPED_BY


# ---------------------------------------------------------------------------
# 4. Decayed Beta-Binomial Capability Model & Monte Carlo / do() Simulator
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AgentPosterior:
    alpha: float
    beta: float
    mean_seconds: float
    std_seconds: float
    mean_microusd: int

    @property
    def expected_pass_rate(self) -> float:
        return self.alpha / (self.alpha + self.beta)

    def update(self, passed: bool, elapsed_seconds: float, observed_microusd: int, decay: float = 0.98) -> AgentPosterior:
        new_alpha = max(0.5, self.alpha * decay) + (1.0 if passed else 0.0)
        new_beta = max(0.5, self.beta * decay) + (0.0 if passed else 1.0)
        n_eff = max(2.0, new_alpha + new_beta)
        new_mean_s = ((n_eff - 1.0) * self.mean_seconds + elapsed_seconds) / n_eff
        new_std_s = max(0.5, math.sqrt(((n_eff - 1.0) * (self.std_seconds ** 2) + (elapsed_seconds - new_mean_s) ** 2) / n_eff))
        new_cost = int(round(((n_eff - 1.0) * self.mean_microusd + observed_microusd) / n_eff))
        return AgentPosterior(
            alpha=round(new_alpha, 4),
            beta=round(new_beta, 4),
            mean_seconds=round(new_mean_s, 2),
            std_seconds=round(new_std_s, 2),
            mean_microusd=max(0, new_cost),
        )


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    depends_on: tuple[str, ...]
    assigned_agent: str
    capability: str
    irreversible: bool = False


@dataclass(frozen=True)
class SimulationReport:
    success_probability: float
    p50_seconds: float
    p95_seconds: float
    p95_microusd: int
    bottleneck_task: str
    irreversible_exposure: float
    simulated_only: bool = True

    def to_dict(self) -> dict[str, object]:
        return {
            "success_probability": round(self.success_probability, 4),
            "p50_seconds": self.p50_seconds,
            "p95_seconds": self.p95_seconds,
            "p95_microusd": self.p95_microusd,
            "bottleneck_task": self.bottleneck_task,
            "irreversible_exposure": round(self.irreversible_exposure, 4),
            "simulated_only": self.simulated_only,
        }


def validate_dag(tasks: list[TaskSpec]) -> tuple[str, ...]:
    ids = [t.task_id for t in tasks]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate task_id in workflow DAG")
    known = set(ids)
    deps = {t.task_id: set(t.depends_on) for t in tasks}
    for tid, dep_set in deps.items():
        missing = dep_set - known
        if missing:
            raise ValueError(f"Task '{tid}' depends on unknown tasks: {sorted(missing)}")
    try:
        return tuple(TopologicalSorter(deps).static_order())
    except CycleError as exc:
        raise ValueError("Workflow DAG contains a cycle") from exc


def simulate_plan(
    tasks: list[TaskSpec],
    posteriors: dict[tuple[str, str], AgentPosterior],
    trials: int = 64,
    seed: int = 42,
) -> SimulationReport:
    """Fast pre-execution symbolic-probabilistic rollout over a validated DAG."""
    if not tasks:
        raise ValueError("Cannot simulate an empty task list")
    order = validate_dag(tasks)
    by_id = {t.task_id: t for t in tasks}
    rng = random.Random(seed)

    successes = 0
    makespans: list[float] = []
    costs: list[int] = []
    fail_counts = {t.task_id: 0 for t in tasks}
    irrev_hits = 0
    default_post = AgentPosterior(alpha=2.0, beta=1.0, mean_seconds=15.0, std_seconds=4.0, mean_microusd=25_000)

    for _ in range(trials):
        finish_time: dict[str, float] = {}
        failed: set[str] = set()
        total_cost = 0
        irrev_run = False

        for tid in order:
            t = by_id[tid]
            if any(dep in failed for dep in t.depends_on):
                failed.add(tid)
                continue
            post = posteriors.get((t.assigned_agent, t.capability), default_post)
            p_pass = rng.betavariate(post.alpha, post.beta)
            dur = max(1.0, rng.gauss(post.mean_seconds, post.std_seconds))
            start = max((finish_time[d] for d in t.depends_on), default=0.0)
            finish_time[tid] = start + dur
            total_cost += post.mean_microusd
            if t.irreversible:
                irrev_run = True
            if rng.random() > p_pass:
                failed.add(tid)
                fail_counts[tid] += 1

        if not failed:
            successes += 1
        elif irrev_run:
            irrev_hits += 1
        makespans.append(max(finish_time.values(), default=0.0))
        costs.append(total_cost)

    makespans.sort()
    costs.sort()
    p50_idx = int(0.50 * (trials - 1))
    p95_idx = int(0.95 * (trials - 1))
    bottleneck = max(fail_counts, key=lambda k: fail_counts[k])
    return SimulationReport(
        success_probability=successes / trials,
        p50_seconds=round(makespans[p50_idx], 2),
        p95_seconds=round(makespans[p95_idx], 2),
        p95_microusd=costs[p95_idx],
        bottleneck_task=bottleneck,
        irreversible_exposure=irrev_hits / trials,
    )


def counterfactual_do_assign(
    tasks: list[TaskSpec],
    posteriors: dict[tuple[str, str], AgentPosterior],
    target_task_id: str,
    new_agent: str,
    trials: int = 64,
    seed: int = 42,
) -> tuple[SimulationReport, SimulationReport]:
    """Evaluate baseline vs. do(assign(target_task_id) = new_agent) under paired random numbers."""
    baseline = simulate_plan(tasks, posteriors, trials=trials, seed=seed)
    intervened = [
        replace(t, assigned_agent=new_agent) if t.task_id == target_task_id else t
        for t in tasks
    ]
    counterfactual = simulate_plan(intervened, posteriors, trials=trials, seed=seed)
    return baseline, counterfactual
