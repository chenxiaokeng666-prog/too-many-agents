<p align="center"><img src="assets/logo.png" width="220" alt="Too Many Agents octopus conductor logo"></p>

<h1 align="center">Too Many Agents</h1>

<p align="center"><i>You hired the agents. Now give them a manager.</i></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-287c65" alt="MIT License"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/version-0.1.0-4268b2" alt="Version 0.1.0"></a>
  <a href="#install"><img src="https://img.shields.io/badge/platforms-Claude%20%7C%20Antigravity%20%7C%20ChatGPT%20%2F%20Codex-0ea5a4" alt="Supported Platforms"></a>
  <a href="https://github.com/himanshu5trpth/too-many-agents/actions/workflows/ci.yml"><img src="https://github.com/himanshu5trpth/too-many-agents/actions/workflows/ci.yml/badge.svg" alt="CI Status"></a>
</p>

Too Many Agents (`/tma`, terminal command `tma`) is a vendor-neutral terminal control plane for orchestrating heterogeneous AI agents with a shared neurosymbolic world model. Connect cloud model APIs, local Ollama runtimes, CLI harnesses (Claude Code, Codex, Antigravity, Goose, Cursor), hosted persistent agents (Manus, Grok, A2A v1.0), deterministic Python verifiers, and human approvers into one project team.

## Why it matters and who benefits

Teams rarely lose control of AI workflows because models write weak prose. Work breaks when five separate tools hold five contradictory memories, an unverified claim enters a published launch post, a child agent widens its own delegation scope, or a private local dataset leaks into a cloud prompt. Too Many Agents puts deterministic engine authority between agent proposals and real-world side effects.

- **Researchers and laboratories** keep `RESTRICTED` local datasets strictly inside zero-egress local agents (`Ollama`, Python statistical verifiers) while routing public literature checks to web-capable agents. Conflicting findings trigger Jøsang Subjective Logic ($\kappa$) alerts and de Kleer ATMS belief revision, invalidating stale downstream drafts automatically.
- **Software engineers** compare agent assignments before spending API budget via `Pearl do()` Monte Carlo rollouts, run local agents inside Tier-1 process-tree sandboxes and Git worktrees, and block merges or pushes behind digest-bound human approvals.
- **Business, content, and social operators** coordinate research, drafting, compliance checks, and scheduled publishing without giving any model unrestricted write access to live accounts.
- **Students and everyday users** learn and run real multi-agent workflows offline on Python 3.11+ with zero mandatory third-party packages and zero required API keys.

## How it works

![Quick overview of Too Many Agents workflow](assets/overview.png)

## See it run

![Too Many Agents terminal walkthrough and HTML Agent Roundtable Control Dossier](assets/demo.gif)

[Read the full recorded command transcript](assets/demo-transcript.txt)

## Platform packages

| Platform | Skill location | Invocation |
| --- | --- | --- |
| Claude | `skills/tma/SKILL.md` with `.claude-plugin/plugin.json` | `/too-many-agents:tma` where plugin skills are supported |
| Antigravity | `skills/tma/SKILL.md` with `plugin.json` | `/tma` where skill slash commands are supported |
| ChatGPT / Codex | `skills/too-many-agents/SKILL.md` with `plugin.json` | Mention `Too Many Agents` or `$tma` with the target goal or command |
| GitHub / CLI | `too-many-agents/SKILL.md` with runtime, launchers, and tests | Run `tma --help` locally or load the skill in any compatible host |

All core neurosymbolic modules, security primitives, SQLite WAL persistence, MCP 2026 JSON-RPC server, and tests run on Python 3.11 or newer with zero mandatory third-party packages. Optional extras add Textual, `pyoxigraph`, `pyshacl`, `dbos`, and provider SDKs when you want them.

## Install

### Terminal CLI

```shell
git clone https://github.com/himanshu5trpth/too-many-agents.git
cd too-many-agents
python -m pip install .
tma --help
```

### Claude

Install as a Claude Code plugin directly from GitHub:

```text
/plugin marketplace add himanshu5trpth/too-many-agents
/plugin install too-many-agents@too-many-agents-marketplace
/too-many-agents:tma
```

Or copy the portable skill into a local workspace:

```shell
python too-many-agents/scripts/tma_cli.py install-host claude --workspace /path/to/your/project
```

### Antigravity

Clone directly as a plugin or install the portable skill into a project workspace (uses `/tma`):

```shell
# Windows PowerShell plugin install
git clone https://github.com/himanshu5trpth/too-many-agents.git "$HOME\.gemini\config\plugins\too-many-agents"

# macOS / Linux plugin install
git clone https://github.com/himanshu5trpth/too-many-agents.git ~/.gemini/config/plugins/too-many-agents

# Or copy portable skill into a project workspace
python too-many-agents/scripts/tma_cli.py install-host antigravity --workspace /path/to/your/project
```

### ChatGPT / Codex

Install the portable skill into a Codex workspace (uses `$tma`):

```shell
python too-many-agents/scripts/tma_cli.py install-host codex --workspace /path/to/your/project
```

For environments that load plugin manifests from a repository root, point directly to `plugin.json`.

### Direct ZIP download

[Download the source ZIP](https://github.com/himanshu5trpth/too-many-agents/archive/refs/heads/main.zip), extract it, and run `python too-many-agents/scripts/tma_cli.py --help` or call `tma.cmd` (Windows) and `sh ./tma` (macOS or Linux).

## Quick start

Run the zero-key `clinical-launch` multi-domain workflow first, probe local tools safely without touching credentials, and export verified JSON-LD or HTML control dossiers:

```shell
tma --version
tma doctor
tma demo --verbose
tma demo --dry-run
tma demo --format jsonld --output project.jsonld
tma demo --format html --output control-dossier.html
tma project create lab --objective "Replicate benchmark study" --classification INTERNAL
tma project list
tma project export lab --clearance PUBLIC --output lab-public.jsonld
tma replay clinical-launch
tma mcp --principal claude-plugin
```

### CLI command and flag reference

| Command / Flag | Purpose |
| --- | --- |
| `tma doctor` | Probe local Python, Git, loopback Ollama (`/api/tags`), and installed agent CLIs (`--version` only, never reads secret files) |
| `tma demo` | Execute the real offline `clinical-launch` workflow (Research + Software + Social) through SQLite WAL, ATMS, Subjective Logic, and security gates |
| `tma map` | Render the standalone terminal Agent Roundtable topology, execution DAG, world-model conflict summary, and gate receipts |
| `tma project create / list / export` | Create non-Git or Git projects, list projects, and export clearance-filtered `project.jsonld` snapshots |
| `tma replay <project_id>` | Replay the append-only event timeline (`seq 1..N`) with actor IDs and UTC timestamps |
| `tma mcp --principal <id>` | Start the MCP 2026 JSON-RPC 2.0 server over `stdio` for host plugin integration |
| `tma install-host <host>` | Install the portable skill into `claude`, `antigravity`, or `codex` project folders |
| `--config DIR` | Select the state and content-addressed artifact vault directory (default: `~/.too-many-agents`) |
| `--format text\|json\|jsonld\|html` | Switch output between terminal views, machine-readable JSON, canonical JSON-LD, or a single-file HTML Control Dossier |
| `--output FILE` | Write formatted output directly to disk |
| `--verbose` | Append full event traces and diagnostics |
| `--dry-run` | Preview actions and planned mutations without writing state |
| `--no-color` | Disable ANSI escape codes for accessible or redirected terminal output |

## Five-class agent taxonomy and capability matrix

Too Many Agents refuses to pretend a stateless model API, a local CLI harness, a hosted persistent agent, and a consumer web subscription share the same capabilities or billing model.

| Class | Examples | State & Billing Boundary | Current Status in v0.1.0 |
| --- | --- | --- | --- |
| **Class 1: Stateless Model APIs** | OpenAI Responses, Anthropic Messages, Gemini GenAI, xAI, Perplexity, OpenRouter | Engine owns full state and tool mediation; metered API keys | Contract defined; optional SDK extras |
| **Class 2: Local Model Runtimes** | Ollama (`127.0.0.1:11434`), `llama-server`, LM Studio (`lms`), Docker Model Runner, `mlx_lm.server` | Zero external egress on loopback; unmetered local compute | Ollama local probe verified; loopback enforcement active |
| **Class 3: CLI & Local Harnesses** | Claude Code, OpenAI Codex, Antigravity (`agy`), Gemini CLI, Cursor CLI, Copilot CLI, Block Goose, OpenHands | Harness owns turn loop; engine owns Tier-1 process-tree sandbox and worktrees | Non-invasive `--version` discovery + Win32/POSIX runner tested |
| **Class 4: Hosted Persistent & Async Agents** | Manus API v2, Grok Agent (Routine Webhook + MCP callback), Devin API, Linear Agent API, A2A v1.0 | Provider holds remote session; acceptance is `WAITING_EXTERNAL`, never automatic success | Protocol schemas and MCP callback contracts ready; live adapters tracked in open issues |
| **Class 5: Deterministic, Inbound MCP & Human Agents** | Local Python/DuckDB workers, offline conformance simulator, Claude/Antigravity/Codex MCP clients, Human Approvers | Zero-LLM deterministic verification and signed human approval gates | **Verified and tested end-to-end in CI** |

## Multi-domain generalization

Core tables (`projects`, `agents`, `tasks`, `artifacts`, `claims`, `hyperedges`, `approvals`, `resource_envelopes`) contain zero software-only assumptions.

| Domain | Heterogeneous Team Pattern | Deterministic Verifier | Human Approval Gate |
| --- | --- | --- | --- |
| **Scientific Research** | Web search agent + local Ollama extractor + Python stats worker + reviewer | Crossref/DOI span check, reproducible seed metrics | Public preprint or dataset release |
| **Software Engineering** | Coding CLI harness + independent review agent + local test runner | `unittest`/`pytest`, static checks, diff hash | `git push`, PR merge, production deploy |
| **Social Media & Brand Ops** | Trend research agent + copywriter + policy gate + human operator | Link/length/brand rules, claim-to-receipt provenance | Live publication to social accounts |
| **Business & Data Analysis** | Read-only SQL/DuckDB worker + analyst agent + executive approver | Deterministic metric recomputation, schema checks | External client emails, CRM bulk writes |
| **Education & Personal Ops** | Research agent + local private calendar/email triage + rubric solver | Allen interval conflict check, budget bounds | Sending messages, bookings, publishing grades |

## Detailed workflow

![Full component architecture of Too Many Agents showing entry surfaces, authoritative control plane, neurosymbolic world model, isolated execution plane, and legend](assets/architecture.png)

1. **Entry surfaces and host plugins (`src/tma/cli.py`, `src/tma/mcp_server.py`)**: Commands from the terminal or from external host plugins (`Claude`, `Antigravity`, `Codex`, `Manus`, `Grok`) enter one authoritative control plane. Every irreversible action returns an MCP URL Mode Elicitation (`SEP-1036`) bound to the exact `ActionIntent` SHA-256 digest.
2. **Cryptographic capability attenuation and deadlock guards (`src/tma/security.py`)**: `AttenuatedToken` implements HMAC-SHA256 chained Macaroons so delegated child agents can only narrow project scope, capability set, depth, and cost—never widen them. A transactional `WaitForGraph` detects circular peer delegations or cross-blocking `task.question` waits (`CycleDetectedError`) before committing state.
3. **CaMeL Information Flow Control and MCP rug-pull firewall (`src/tma/security.py`, `src/tma/storage.py`)**: Every artifact and claim carries a dual-lattice `IFCLabel(Confidentiality, Integrity)`. Derived outputs inherit `max(Confidentiality)` and `min(Integrity)`, blocking `INTERNAL`/`RESTRICTED` egress into `PUBLIC` channels (`R02`) and blocking `UNTRUSTED_EXTERNAL` inputs from steering control flow. `pin_mcp_tool_schema()` pins SHA-256 hashes of external MCP tool definitions and quarantines any server that mutates descriptions mid-session (`QUARANTINED_RUG_PULL`).
4. **Neurosymbolic world model and belief revision (`src/tma/world_model.py`, `src/tma/storage.py`)**: SQLite WAL stores append-only events, content-addressed SHA-256 artifact blobs (`objects/sha256/`), bi-temporal claims, and role-typed $n$-ary hyperedges. Jøsang Subjective Logic opinions `(b, d, u, a)` apply model-family correlation discounting so two profiles on the same base LLM never double-count evidence. Conflict mass $\kappa > 0.25$ marks a claim `CONTESTED`, and de Kleer `ATMS` propagates `STALE` status to every downstream draft grounded in the retracted assumption.
5. **Pre-execution simulation and isolated execution (`src/tma/world_model.py`, `src/tma/adapters.py`)**: Before spending API budget, `counterfactual_do_assign()` runs paired-seed Monte Carlo rollouts ($N = 64$) over decayed Beta-Binomial agent posteriors to compare pass probability, p95 latency, and cost across candidate agents. Local workers execute inside Tier-1 Win32 Job Objects / POSIX process-group sandboxes (`run_isolated_worker`), and `export_jsonld_snapshot()` emits deterministic `jcs-sorted-sha256` snapshots with `RedactedStub` entries for nodes above the caller's clearance.

## Shared Neurosymbolic World Model

> [!NOTE]
> Agent execution can be distributed across local machines and cloud services, but coordination and project state are centralized. Agents do their work in their own environments and report results back to Too Many Agents. The engine checks those results and records accepted updates in SQLite, the source of truth for the shared world model. `project.jsonld` is an exported snapshot of that state, not a file that agents update directly. In short, the work can be distributed, but the world model is shared and centrally maintained.

![Figure 3: Agents and verifiers around a shared world model](assets/world-model-roundtable.png)

At logical revision $t$, the engine maintains the 7-tuple state $\mathcal{M}_t = \langle \mathcal{G}_t, \mathcal{H}_t, \mathcal{B}_t, \mathcal{T}_t, \mathcal{C}, \Pi_t, \mathcal{E}_t \rangle$: bi-temporal knowledge graph, role-typed hypergraph, Subjective Logic beliefs, ATMS justification environments, 3-valued symbolic constraints, Beta-Binomial agent capability posteriors, and content-addressed evidence vault. Neural agents propose plans and candidate claims; only verified events advance $\mathcal{M}_t$ via the deterministic reducer.

Six safety circles anchor the roundtable ring:
- **1 — Taint Tagging:** Every external receipt receives CaMeL `(Confidentiality, Integrity)` labels before entering the graph.
- **2 — Conflict Halt:** Pairwise conflict $\kappa > 0.25$ halts dependent publishes and triggers adjudication.
- **3 — Receipt Proof:** Independent deterministic verifiers validate exit codes, hashes, and source spans before promoting outputs.
- **4 — No Fake State:** Pre-execution Monte Carlo and Pearl `do()` rollouts run inside an isolated simulated zone (`simulated_only = True`) and are never relabelled as observed facts.
- **5 — Deadlock Guard:** Runtime Wait-For Graph DFS rejects circular peer delegations and cross-blocking questions atomically.
- **6 — Deny-by-Default:** Attenuated capability tokens and multi-dimensional resource envelopes enforce least privilege on every hop.

Editable vector sources for Figure 3 ship alongside the PNG in [assets/world-model-roundtable.svg](assets/world-model-roundtable.svg) and [assets/world-model-roundtable.drawio](assets/world-model-roundtable.drawio).

## MCP 2026 tools and shared `project.jsonld`

Run `tma mcp --principal <node-id>` to expose the control plane over JSON-RPC 2.0 (`protocolVersion: 2026-07-28`):

| MCP Tool | Purpose |
| --- | --- |
| `tma_whoami` | Returns authenticated principal, tenant, and control-plane identity (never exposes credentials) |
| `tma_list_projects` | Lists projects and current `project.jsonld` revision cursors |
| `tma_get_project_snapshot` | Returns a clearance-filtered `project.jsonld` snapshot with `jcs-sorted-sha256` digest and `RedactedStub` entries |
| `tma_delegate_task` | Creates a validated task assignment inside the project DAG |
| `tma_request_approval` | Records a digest-bound `ActionIntent` and returns an MCP URL Mode Elicitation (`SEP-1036`) payload |
| `tma_simulate_swap` | Runs a paired-seed Pearl `do()` counterfactual simulation comparing baseline vs. candidate agent |
| `tma_pin_mcp_tool` | Pins or verifies an external MCP server tool schema hash, quarantining mid-session mutations |

## Security and privacy guarantees

| Threat | Implemented Defense in `too-many-agents` |
| --- | --- |
| Confused-deputy privilege widening | Monotonic HMAC-SHA256 `AttenuatedToken` caveats checked on project, scope, depth, and cost |
| Indirect prompt injection steering control flow | CaMeL dual-lattice `IFCLabel` taint propagation (`propagate_taint`, `check_control_flow_gate`) |
| Sensitive local data leaking to cloud agents | Clearance-filtered `project.jsonld` (`RedactedStub`) + `R02` egress block |
| MCP tool poisoning / mid-session rug-pull | Canonical SHA-256 `pin_mcp_tool_schema` + automatic `QUARANTINED_RUG_PULL` quarantine |
| Circular multi-agent peer deadlock | Transactional `WaitForGraph` DFS cycle detection (`CycleDetectedError`) |
| Silent mutation after human approval | Single-use `action_intent_digest` binding operation, target, normalized payload, and policy version |
| Orphaned CLI grandchild processes | Tier-1 Win32 Job Object / POSIX `setsid` + `killpg` timeout cleanup |

## Development and testing

Run the full test suite on Python 3.11, 3.12, or 3.13 with zero extra dependencies:

```shell
python -m unittest discover -s tests -v
```

Optional extras in `pyproject.toml` support future extensions:

```shell
python -m pip install -e ".[tui,world-model,server,protocols,dev]"
```

Contributions are welcome. Check the open issues for self-contained starter tasks (local model adapters, deterministic research verifiers, Textual TUI layers, and remote MCP Streamable HTTP OAuth 2.1 transport).

## License

MIT License. Copyright (c) 2026 Himanshu Tripathi. See [LICENSE](LICENSE).
