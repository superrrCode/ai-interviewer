# RelayProof — Business-critical software & AI release safety
**A stateful differential release gate for payment, order and inventory workflows.**

A service returning success is not proof that its business outcome is correct. RelayProof runs the same synthetic inputs against a trusted baseline and a candidate version, compares their committed state, checks business invariants and blocks regressions. It also includes an approval-gated execution control plane for simulated AI-proposed operations.

## Release-safety lab

After installing dependencies and running `make serve`, open **http://127.0.0.1:8000/release**. Pick a candidate, set a seed and run a comparison. The dashboard displays the release decision, expected versus committed business state, transport outcomes, failed invariants and native trace inspection. Export the full JSON report. Optional Java audit independently reconstructs state from the effect ledger.

### Six reproducible failure scenarios

| Scenario | Business invariant |
|---|---|
| Timeout after refund commit | Reusing a logical operation key must not create another refund |
| Duplicate fulfillment webhook | Inventory must change only once |
| Out-of-order dispatch before payment | An unpaid order must not ship |
| Unauthorized refund | Read-only principal cannot issue a refund |
| Competing paid orders | Inventory must not fall below zero |
| Refund above original payment | Cumulative refund cannot exceed captured amount |

The simulator separates baseline and candidate in independent SQLite databases. Each delivery commits atomically, and the lost response occurs after the transaction has committed. Fixture expectations are stated independently of candidate logic. The native C/C++ audit checks the effect stream, including duplicate logical keys. Java 21 source-mode reconciliation reconstructs observed quantities, payment balances and authorization checks from that same ledger without using Python policy code. The gate fails closed if a baseline check fails. These are **synthetic exercises**, not a service deployment or a guarantee that arbitrary releases are safe.

```bash
make build
python3 -m relayproof.release --candidate safe --seed 42
# exit 0 (ALLOW)
python3 -m relayproof.release --candidate all-regressions --seed 42
# exit 1 (BLOCK), report contains all six regressions
python3 -m scripts.release_benchmark
```

**Measured evidence:** 20 deterministic seeds × 8 candidate variants × 6 scenarios = 960 comparisons (1,920 isolated version runs). All 20 safe release evaluations passed; each of the six single-defect variants and the combined variant was blocked on all 20 seeds. See [release-benchmark.json](docs/release-benchmark.json) for counts and [VERIFICATION.md](docs/VERIFICATION.md) for exactly what was tested. This is deliberate mutation coverage, not production defect recall.

```mermaid
flowchart LR
    W[TypeScript release dashboard / CLI] --> O[Python release orchestrator]
    O --> A[(Baseline SQLite)]
    O --> B[(Candidate SQLite)]
    A --> I[Explicit fixture and domain invariants]
    B --> I
    A --> N[C checksum / C++ trace audit]
    B --> N
    A --> J[Optional Java ledger reconciler]
    B --> J
    I --> G{Release gate}
    N --> G
    J --> G
    G --> R[ALLOW or BLOCK + JSON evidence]
```

## Approval-gated execution lab

**Durable, approval-gated execution for AI-proposed operations.**

Agent demos are easy to build; side effects are hard to make safe. RelayProof is an original sandbox prototype of a control plane for AI-assisted support operations. It separates proposal generation from deterministic authorization, durable execution, and audit verification. The included simulated store-credit and ticket tools never touch real accounts or payment systems.

## Quick start (Linux)

Requirements: Python 3.12, Node 24+, a C compiler, a C++17 compiler and Make. This local demo binds only to loopback, and requires no model account or API key.
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
make test
make serve
# Release dashboard: http://127.0.0.1:8000/release
# Execution dashboard: http://127.0.0.1:8000/ (API docs: /docs)
```

In the browser choose a preset, submit a request, approve if required, and use **Process one job**. The **Verify** button runs the C++ trace inspector. To exercise parallel background processing, open a second terminal and run `make worker`.

### Demonstration script
1. **Approval:** ask for store credit 300 cents. The worker cannot lease it until you approve; approving queues a simulated effect.
2. **Retry:** escalate an issue with a transient error. The first attempt fails; after one second, retry succeeds.
3. **Crash:** the effect commits, but acknowledgment is intentionally skipped. Wait ten seconds and process another job to reconcile the expired lease. The effect count does not increase twice.
4. **Policy denial:** try the transfer preset. It is denied without reaching the worker.
5. **Trace:** verify and export events. Compare the checks before and after editing an exported line with `build/trace-inspect trace.tsv`. CRC catches accidental modifications, not an adversary who recomputes it.

### Optional Go worker and containers
With an actual Go 1.22+ toolchain:
```bash
cd worker
go test -race ./...
go run . -workers 4
```
Alternatively the included `compose.yaml` and Dockerfiles describe running the API and Go worker as two services: `docker compose up --build`. **Go compilation and Docker execution were not verified in the originating workspace**, which lacks both tools. Run the CI jobs or commands before representing those components as tested. The Python worker is a functional fallback using the same HTTP endpoints.

### Optional LLM adapter
Default planner is deterministic and reproducible, not an LLM. The API also supports `planner: "model"` for an operator-configured, trusted OpenAI-compatible **chat completions** endpoint (e.g. a local model). Set `RELAY_MODEL_URL`, `RELAY_MODEL`, and optionally `RELAY_MODEL_KEY` before starting the server. Do not send sensitive information to third-party endpoints. Example:
```bash
curl -X POST http://127.0.0.1:8000/api/cases -H 'Content-Type: application/json' \
  -d '{"description":"Escalate a delayed shipment","scenario":"normal","planner":"model"}'
```
The adapter sends policy passages ranked by lexical overlap and parses a JSON proposal. The server independently enforces allowed actions and amounts. The adapter has a mock HTTP integration test; no real model endpoint was exercised. It is not embedding-based RAG and has not been evaluated for model quality.

## System design

```mermaid
flowchart TD
    UI[TypeScript review console] --> API[Python / FastAPI]
    API --> P[Proposal planner + lexical policy retrieval]
    P --> G[Deterministic action policy]
    G -->|credit under cap| H[Human approval]
    G -->|escalation| Q[(SQLite durable queue)]
    G -->|unlisted or over cap| D[Denied]
    H -->|approved| Q
    H -->|rejected| D
    W[Go worker source / Python reference worker] -->|HTTP lease and execute| API
    Q --> L[Transactional effect ledger]
    L --> E[Event history]
    E --> C[C CRC-32 codec]
    C --> CPP[C++ streaming trace inspector]
    CPP --> UI
```

| Technology | Actual responsibility |
|---|---|
| Python / FastAPI / Pydantic | Proposal adapter, policy checks, HTTP API, persistence and reference worker |
| TypeScript / HTML / CSS | Release comparison and execution consoles, typed API contracts and trace controls |
| Java 21 | Independent effect ledger reconciliation; verified via source-file launch (JDK, no Spring Boot) |
| SQL / SQLite WAL | Lease transaction, unique per-case effect, workflow state and durable trace |
| C | Native IEEE CRC-32 library invoked with Python ctypes |
| C++17 | Streaming trace inspector: sequence checks, CRC and duplicate effect detection |
| Go | Concurrent HTTP worker implementation (source and unit-test included; not locally compiled) |
| Node.js | TypeScript syntax stripping, browser asset build and JS syntax check |
| Docker / Compose / GitHub Actions | Container and CI configuration; execution not verified here |

## Why these design choices
- **Proposal is not permission.** The model can propose anything, but independent policy bounds its simulated actions.
- **Leases instead of an in-memory queue.** Pending jobs survive a server restart. A token validates the current lease; expired leases are recovered.
- **Idempotency via database constraint.** One effect per case ID. The effect and audit event commit in one transaction. A crash between effect and acknowledgment is reconciled without a second effect.
- **Bounded retries.** The worker retries only simulated failures with backoff and transitions exhausted work to dead.
- **Native trace checks.** C supplies deterministic checksum computation and C++ checks the stream without loading all event rows at once (effect IDs are retained to detect repeats).
- **Offline reproducibility.** No model key or real customer records are needed to reproduce the synthetic failure tests.

## Verification and evidence
```bash
make test
python3 -m scripts.benchmark
python3 -m scripts.release_benchmark
python3 -m scripts.http_smoke
# Optional, with a real installed Chromium or CHROMIUM_PATH:
pip install playwright
python3 -m scripts.browser_smoke
# Optional real TS static checker:
npm install --ignore-scripts
npm run typecheck
```
See `docs/benchmark.json` and `docs/VERIFICATION.md`. Both benchmarks are synthetic; the execution benchmark advances a simulated clock in discrete steps. Neither is a production latency or throughput measurement. Java reconciliation requires JDK 21+; choose the optional checkbox on the release dashboard.

## Limitations and next steps
- Single-host SQLite, not a distributed database and not a production HA system. Concurrent writes serialize. No guarantee of exactly-once effects against a real third-party provider; use provider idempotency keys and reconciliation.
- Per-case idempotency does not deduplicate two independently submitted cases.
- Local demonstration lacks login, RBAC, tenant isolation, TLS and CSRF defenses. Scripts and worker endpoints are trusted locally. Never expose this prototype publicly as-is.
- Trace CRC is not a cryptographic signature; truncation of the tail may be undetected. For real audit integrity use signed checkpoints and external append-only storage.
- No real customer, refund, transfer, support ticket, model quality benchmark or live cloud deployment. Release testing uses a synthetic simulator, not externally deployed versions. Stock competition is ordered delivery, not a distributed concurrency test. Policy retrieval is lexical, and the real model adapter remains untested.
- Go, Docker, actual Chromium UI testing, and static TypeScript typechecking require additional tooling. React, Spring Boot, PostgreSQL, Kafka, Redis, Kubernetes and cloud hosting are not included; do not list them as implemented skills.
- Next: integrate a sandbox tool provider, test its idempotency contract, authenticate reviewers, migrate persistence if justified, and validate with a small real-user pilot.

## Provenance
Original AI-assisted portfolio prototype; the candidate should run the walkthrough personally, review and change the code, and explain tradeoffs in their own words before presenting it as their work. No customer or employment data is bundled. Synthetic scenario data only.
