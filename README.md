<p align="center"><img src="assets/logo.png" width="220" alt="Too Many Agents octopus conductor logo"></p>

<h1 align="center">Too Many Agents</h1>

<p align="center"><i>You hired the agents. Now give them a manager.</i></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-287c65" alt="MIT License"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/version-0.1.0-4268b2" alt="Version 0.1.0"></a>
  <a href="#install"><img src="https://img.shields.io/badge/platforms-Claude%20%7C%20Antigravity%20%7C%20ChatGPT%20%2F%20Codex-0ea5a4" alt="Supported Platforms"></a>
  <a href="https://github.com/himanshu5trpth/too-many-agents/actions/workflows/ci.yml"><img src="https://github.com/himanshu5trpth/too-many-agents/actions/workflows/ci.yml/badge.svg" alt="CI Status"></a>
</p>

Too Many Agents (`/tma`, terminal command `tma`) is a vendor-neutral terminal control plane and distributed neurosymbolic world model for orchestrating heterogeneous AI agents. Connect cloud model APIs, local Ollama runtimes, CLI harnesses (Claude Code, Codex, Antigravity, Goose, Cursor), hosted persistent agents (Manus, Grok, A2A v1.0), deterministic Python verifiers, and human approvers into one project team synchronized over a canonical `project.jsonld` state document.

## Why it matters and who benefits

Teams rarely lose control of AI workflows because models write poor prose. Things break when five separate tools hold five contradictory memories, an unverified claim slips into a published launch post, a child agent silently widens its own scope, or a private local dataset leaks into a cloud prompt. Too Many Agents puts deterministic engine authority between agent proposals and real-world side effects.

- **Researchers and labs** route sensitive local datasets strictly to zero-egress local agents (`Ollama`, Python statistical verifiers) while using public research agents for literature retrieval, catching conflicting findings via Jøsang Subjective Logic ($\kappa$) and invalidating stale downstream drafts through de Kleer ATMS belief revision.
- **Software engineers** simulate agent swaps before spending API budget (`Pearl do()` Monte Carlo rollouts), isolate local coding agents inside process-tree sandboxes and Git worktrees, and block merge or push operations behind digest-bound human approvals.
- **Students, founders, and everyday operators** coordinate research, code, social campaigns, and business operations from one offline-ready terminal workbench requiring Python 3.11+ and zero third-party packages out of the box.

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

All core neurosymbolic modules, security primitives, SQLite WAL persistence, MCP 2026 JSON-RPC server, and tests run on Python 3.11 or newer with zero mandatory third-party packages. Optional extras add Textual, `pyoxigraph`, `pyshacl`, `dbos`, and provider SDKs when needed.

## Install

### Terminal CLI

```shell
git clone https://github.com/himanshu5trpth/too-many-agents.git
cd too-many-agents
python -m pip install .
tma --help
```

### Claude

Install as a Claude Code plugin from GitHub:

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

Clone directly as a plugin or install the portable skill into a workspace (uses `/tma`):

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

For environments that load root manifests directly, point to the repository root (`plugin.json`).

### Direct ZIP download

[Download the source ZIP](https://github.com/himanshu5trpth/too-many-agents/archive/refs/heads/main.zip), extract it, and run `python too-many-agents/scripts/tma_cli.py --help` or call `tma.cmd` (Windows) and `sh ./tma` (macOS or Linux).

## Quick start

Run the zero-key `clinical-launch` multi-domain workflow first, inspect local agent readiness, and export verified JSON-LD or HTML control dossiers:

```shell
tma --version
tma doctor
tma demo --verbose
tma demo --dry-run
tma demo --format jsonld --output project.jsonld
tma demo --format html --output control-dossier.html
tma project create lab --objective "Replicate benchmark study" --classification INTERNAL
tma replay clinical-launch
tma mcp --principal claude-plugin
```

## Detailed workflow

![Full component architecture of Too Many Agents showing entry surfaces, authoritative control plane, neurosymbolic world model, isolated execution plane, and legend](assets/architecture.png)

1. **Entry surfaces and host plugins (`cli.py`, `mcp_server.py`)**: Every command—whether typed in the standalone terminal or sent from Claude, Antigravity, Codex, Manus, or Grok over MCP 2026 (`stdio` or Streamable HTTP)—enters one authoritative control plane. Irreversible operations return an MCP URL Mode Elicitation (`SEP-1036`) bound to the exact `ActionIntent` SHA-256 digest.
2. **Cryptographic security and deadlock guards (`security.py`)**: Delegation tokens narrow monotonically per hop via HMAC-SHA256 Macaroons (`AttenuatedToken`). CaMeL dual-lattice Information Flow Control (`Confidentiality`, `Integrity`) prevents `INTERNAL` or `RESTRICTED` data from crossing into `PUBLIC` destinations and blocks `UNTRUSTED_EXTERNAL` inputs from steering control flow. External MCP tool schemas are SHA-256 pinned to quarantine mid-session rug-pulls, and a transactional Runtime Wait-For Graph rejects circular delegations or cross-blocking peer questions.
3. **Neurosymbolic world model (`world_model.py`, `storage.py`)**: SQLite WAL stores append-only events, content-addressed SHA-256 artifacts, bi-temporal claims, and role-typed $n$-ary hyperedges. Jøsang Subjective Logic opinions `(b, d, u, a)` apply model-family correlation discounting so echo-chamber agreement never inflates certainty; high conflict ($\kappa > 0.25$) marks claims `CONTESTED` and triggers a de Kleer ATMS retraction cascade marking dependent drafts `STALE`.
4. **Pre-execution simulation and isolated verification (`adapters.py`, `demo_runner.py`)**: Before dispatching external tasks, a Monte Carlo rollout engine evaluates Pearl `do()` counterfactual swaps using decayed Beta-Binomial agent posteriors. Local deterministic Python workers execute inside Tier-1 Win32 Job Object / POSIX process-group sandboxes, producing verified receipts before `project.<rev>.jsonld` snapshots export with `jcs-sorted-sha256` digests and clearance-filtered `RedactedStub` entries.

## Distributed Neurosymbolic World Model

![Figure 3: Circular roundtable architecture of the Distributed Agent World Model](assets/world-model-roundtable.png)

Editable vector sources for Figure 3 ship alongside the PNG in [world-model-roundtable.svg](assets/world-model-roundtable.svg) and [world-model-roundtable.drawio](assets/world-model-roundtable.drawio).

## License

MIT License. Copyright (c) 2026 Himanshu Tripathi. See [LICENSE](LICENSE).
