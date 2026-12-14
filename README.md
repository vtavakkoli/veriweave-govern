<div align="center">

# VeriWeave Govern

**Deterministic authorization with typed evidence admission, human-review routing, historical replay and authenticated audit records.**

[![DOI](https://zenodo.org/badge/github/1318720591.svg)](https://doi.org/10.5281/zenodo.25188841)
[![CI](https://github.com/vtavakkoli/veriweave-govern/actions/workflows/ci.yml/badge.svg)](https://github.com/vtavakkoli/veriweave-govern/actions/workflows/ci.yml)
[![Python 3.13](https://img.shields.io/badge/python-3.13-blue.svg)](https://www.python.org/)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-green.svg)](LICENSE)
[![Research](https://img.shields.io/badge/GovernBench-30%20seeds-purple.svg)](RESEARCH.md)
[![Publication](https://img.shields.io/badge/validation-EU%20%2B%20Austria-5a46d6.svg)](research/validation/README.md)

[Quick start](#quick-start) · [Research](RESEARCH.md) · [Publication validation](#publication-validation) · [Architecture](docs/ARCHITECTURE.md) · [Security](SECURITY.md)

</div>

> [!NOTE]
> VeriWeave Govern is open-source research and engineering software. It can
> support governance, evidence generation, testing and readiness assessments,
> but it is **not legal advice, regulatory certification, or a complete
> production authorization boundary**.

## What it does

VeriWeave Govern sits in the execution path of an AI agent, workflow, API
gateway or tool router. It evaluates a proposed action against versioned
organizational policies, validates required evidence, applies deterministic
precedence, routes accountable human review and records a tamper-evident audit
envelope.

The trusted tool router submits an agent's proposed action and executes it only
after a live allow. Review goes to an accountable workflow queue; deny blocks
execution. See the [integration contract](docs/INTEGRATION.md).

The final authorization path does **not require an LLM**. LLMs may assist with
policy drafting, candidate evidence retrieval, document classification or
explanation, but deterministic policy/evidence controls remain responsible for
the final runtime decision.

## Core capabilities

| Area | Capability |
|---|---|
| Policy | Versioned YAML bundles, owners, lifecycle metadata, explicit predicates |
| Evaluation | Safe predicate DSL without Python `eval`; deterministic `deny > review > allow` |
| Fail-safe | Unknown/unmatched actions route to review rather than implicit allow |
| Evidence | Required-evidence gates, authority/freshness/signature checks, learned research calibration |
| Human oversight | Explicit accountable review queues and high-impact escalation |
| Integrity | Policy hashes, append-only SHA-256 audit chaining, optional HMAC signatures |
| Explainability | Matched rules, missing evidence, reasons, legal-source provenance and counterfactuals |
| Research | GovernBench, 30-seed evaluation, 95% CIs, GASR, calibration, ablations and temporal replay |
| Publication | 150 EU/Austria regulation-grounded cases, blind annotation, OPA, Cedar and real local Ollama baseline |
| Legal reproducibility | Primary-law source registry, snapshot date, application dates and automated temporal audit |
| Performance | Real Docker API load matrix across multiple concurrency levels |
| Consulting | Evidence-backed readiness workflow and VeriWeave Governance Readiness Index (VGRI) |

## Quick start

```bash
cp .env.example .env
# Replace all development secrets before any real deployment.
docker compose up --build -d govern
```

Open the dashboard at `http://localhost:8080`, OpenAPI at
`http://localhost:8080/docs`, and health at `http://localhost:8080/health`.

Local development and package installation require **Python 3.13**.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
make lint
make test
```

## Runtime API

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Service and policy health |
| `GET` | `/v1/policies` | Active policy metadata and hashes |
| `POST` | `/v1/policies/reload` | Reload active bundles |
| `POST` | `/v1/evaluate` | Evaluate an agent action |
| `POST` | `/v1/replay` | Reproduce a historical decision; never authorizes execution |
| `GET` | `/v1/audit` | Read recent audit records |
| `GET` | `/v1/audit/verify` | Verify the audit chain |

## Evaluation layers

### 1. End-to-end service benchmark

The engineering benchmark starts the real service container, submits manually
authored governance scenarios through the public API, verifies
decision/evidence/audit behavior, and measures latency/throughput.

```bash
make benchmark
```

Outputs include `results/benchmark-report.html` and
`results/benchmark-results.json`.

### 2. GovernBench scientific evaluation

The synthetic layer tests specification conformance and fault injection using
generated realizations, learned evidence scores, adversarial inputs, temporal policy evolution,
baselines, ablations, confidence intervals and counterfactual certificates.

```bash
make research
```

Default configuration is **30 seeds × 2,000 generated cases/seed** across
public administration, healthcare, financial services, software-engineering
agents and enterprise-office agents. The deterministic 60/40 split gives
**36,000 training cases and 24,000 held-out evaluated cases**. The oracle shares
the governor's intended semantics; this is an implementation-conformance test.
The RBAC/ABAC gap is structurally favorable because those baselines omit controls
deliberately exercised by the cases.

The historical committed synthetic reference run in
[`results/research-v1/reference-metrics.json`](results/research-v1/reference-metrics.json)
reports VeriWeave accuracy `0.9888` with 95% CI `[0.9876, 0.9899]`,
macro-F1 `0.9836`, and evidence AUROC `0.9836`. It is intentionally retained
as a distinct earlier synthetic reference run.

The aggregate values reported in the IEEE Access submission are frozen
separately in
[`results/paper-2026/paper-results.json`](results/paper-2026/paper-results.json).
For the paper's held-out evidence profile these are AUROC `0.9840`, AUPRC
`0.9896`, Brier score `0.1226`, ECE `0.2253`, and selected threshold
`0.7600`. The paper snapshot and the historical `research-v1` run must not be
treated as the same experiment.

These are **synthetic/oracle-labelled results**, not evidence of real-world
compliance effectiveness.

The [November reviewer revision](docs/REVISION_2026_11.md) supplies raw held-out
predictions, conditional unsafe-allow rates with exact uncertainty bounds,
11 audit/checkpoint checks, 7 actual historical-replay checks, 17 authenticated
evidence fixtures, concurrent reload validation and larger rule/evidence tests.
Run `make revision-validation` and `python -m research.service_validation`.

### 3. Publication validation

The publication layer is deliberately separate from GovernBench. It contains
**150 regulation-grounded, realistic candidate cases**:

- 50 public-administration actions;
- 50 enterprise IT / DevOps actions;
- 50 data-handling / AI-governance actions.

The source registry is snapshot-versioned and links every case to official
EU or Austrian primary-law sources. The set includes current-law cases and
separately marked future-effective temporal cases. The six 25-case CSV
partitions are intentionally small enough for manual legal/domain review.

> [!IMPORTANT]
> The **2026 Digital Omnibus amendment matters for the paper**. Regulation (EU)
> 2026/1744 amended the AI Act application schedule. In this benchmark,
> Article 6(2)/Annex III high-risk Chapter III Sections 1–3 cases use an
> evaluation date after **2 December 2027** and are marked
> `enacted_future_effective_at_snapshot`; they are not represented as already
> applicable on the 2026-08-17 source snapshot. The source registry also uses
> the amended Article 4 AI-literacy wording.

Before any model comparison, the publication container runs
`research.legal_audit`. The audit checks case counts, balanced provisional
labels, unique IDs, official-source hosts, source verification dates, source
application dates and temporal consistency. A failing legal-source audit stops
the publication run.

The first publication run generates two blind annotation worksheets under
`results/publication/`; they omit provisional labels, provisional rationales,
prohibition metadata and system predictions. The report computes Cohen's kappa
when both independent worksheets are complete and switches to human-adjudicated
ground truth only after all 150 adjudications are present.

The external publication comparators are:

| Method | Publication implementation |
|---|---|
| RBAC | deterministic reference baseline |
| ABAC | deterministic reference baseline |
| OPA/Rego | real OPA 1.17.0 engine |
| Cedar | real `cedar-policy-cli` 4.12.0 |
| Local LLM | real Ollama structured-output call, default `gemma4:31b-cloud` |
| VeriWeave | deterministic governor with separately trained evidence calibrator |

Prepare the local edge model:

```bash
ollama list
ollama run gemma4:31b-cloud
```

Then run the publication profile:

```bash
docker compose --profile publication up --build \
  --abort-on-container-exit --exit-code-from publication publication
```

The Docker runner reaches host Ollama through
`http://host.docker.internal:11434`. Override `OLLAMA_BASE_URL` or
`OLLAMA_MODEL` if needed.

For the complete paper artifact, run the synthetic study plus the full Docker
publication suite:

```bash
make research
make publication-suite
```

`publication-suite` runs the end-to-end benchmark, the OPA/Cedar/Ollama
regulation-grounded comparison, and a real API load matrix. The load matrix
defaults to at least 10,000 requests at each concurrency level `1,4,16,32`
(at least 40,000 requests total). For an approximately 100,000-request run:

```bash
LOAD_MATRIX_REQUESTS_PER_LEVEL=25000 make publication-load
```

Publication results are written to:

```text
results/publication/
├── legal-audit.json
├── report.html
├── report.json
├── calibration-reliability.svg
├── predictions.csv
├── external-details.jsonl
├── annotator-a.csv
├── annotator-b.csv
└── adjudication.csv

results/
├── benchmark-report.html
├── benchmark-results.json
├── load-matrix.html
└── load-matrix.json
```

Fresh publication runs remain visibly marked **DRAFT — HUMAN VALIDATION
REQUIRED** until their two annotation sheets and any required adjudication are
complete. The completed aggregate results reported in the IEEE Access submission
are recorded separately in
[`results/paper-2026/paper-results.json`](results/paper-2026/paper-results.json).
The repository does not invent human-study results or silently substitute
researcher labels for independent human ground truth.

The supplied aggregate human-bank results give identical 0.8000 accuracy for
VeriWeave, OPA and Cedar, compared with 0.9733 for the Gemma advisory comparator.
This supports a safety-utility discussion and an architectural contribution,
not superior decision quality over OPA/Cedar. Raw completed study workbooks and
original frozen predictions still require author verification. The annotators
were qualified domain experts and remain anonymous as Annotator A and Annotator B;
see the revision document for reporting corrections and the confidentiality policy.

See [`research/validation/README.md`](research/validation/README.md) and
[`research/policy_baselines/README.md`](research/policy_baselines/README.md).

## Baselines and ablations

GovernBench includes RBAC, ABAC, a deterministic language-style proxy and
VeriWeave. The proxy is explicitly **not** labelled as an actual LLM
experiment. The publication profile adds actual OPA, Cedar and Ollama execution.

Ablations remove the evidence gate, contradiction detection, human-review gate,
OOD fail-safe, deny precedence and temporal replay to quantify which controls
contribute to safety.

## Evidence calibration

The evidence model exposes a trust score used by a thresholded acceptance gate.
Research reports Brier score, Expected Calibration Error, AUROC/AUPRC,
reliability bins and a generated SVG reliability diagram. The reported synthetic
profile has **ECE 0.2253**. The score is not a calibrated real-world probability
and does not establish production document reliability.

The HTTP service uses a separate heuristic demonstration adapter by default.
Set `GOVERN_EVIDENCE_TRUST_CONFIG` to use source/type/version checks, scoped
HMAC attestations and validity windows. A caller's `signed=true` is insufficient
in that mode. See [evidence admission](docs/EVIDENCE_ADMISSION.md) for the trust
boundary, historical configuration requirements and test-fixture limitations.

## Counterfactual governance certificates

Research certificates contain the observed decision, accepted/minimal evidence,
missing evidence, policy version, reasons, legal-source provenance and
decision-changing counterfactuals. Production deployments should bind
certificates to the real audit-chain record/hash rather than treat a research
certificate as a standalone security token.

## Human validation

[`docs/HUMAN_EVALUATION.md`](docs/HUMAN_EVALUATION.md) defines the independent
annotation and adjudication protocol. Human results are reported only after
actual annotations are supplied.

## Standards and legal-source boundary

[`standards/`](standards/) contains technical crosswalks for selected public
concepts from the EU AI Act, NIST AI RMF and high-level ISO/IEC 42001
objectives. `research/validation/regulatory_sources.json` adds a publication
snapshot of official EU/Austrian primary sources used by the 150-case validation
set, including Regulation (EU) 2026/1744 and Austrian current/future NISG rules.

These mappings support research, evidence navigation and assessment work; they
do not create automatic legal conformity or certification.

## Consulting use

[`docs/CONSULTING.md`](docs/CONSULTING.md) defines a reusable assessment model:
AI/agent inventory, tool/action inventory, risk/data classification, policy
digitization, client-case testing, governance red-teaming, evidence-gap
analysis, runtime pilot, reviewer operating model and remediation roadmap.

```bash
python -m consulting.readiness consulting/assessment-template.json
```

## Repository structure

```text
app/                         production FastAPI service and governance engine
benchmark/                   end-to-end service and load-matrix benchmarks
research/                    GovernBench and publication research code
research/validation/         EU/Austria cases and official-source registry
research/policy_baselines/   OPA and Cedar publication policies
consulting/                  assessment/readiness utilities
standards/                   technical governance crosswalks
config/policies/             example runtime policies
docs/                        architecture, science, human study and consulting
tests/                       runtime, research and publication-contract tests
results/research-v1/         versioned synthetic reference results
```

## Production boundary

Before production use, add or validate identity/workload authentication,
authorization for administrative endpoints, durable persistence, tenant
isolation, secret management, rate limiting, observability/SIEM integration,
backups, key rotation, signed policy approval workflows, operational runbooks
and independent security review. See [`SECURITY.md`](SECURITY.md) and
[`ROADMAP.md`](ROADMAP.md).

## Project status

**v0.4.0 is the publication-validation edition.** It is suitable for research,
demonstrations, controlled pilots, benchmark development, consulting
assessments and integration work. The IEEE Access paper snapshot records a
completed two-annotator validation of the 150 constructed regulation-grounded
cases, but this does not establish real-world regulatory effectiveness.
Organization-specific validation and broader external replication remain
necessary.

## Maintainer

Dr. Vahid Tavakkoli serves as Senior Enterprise Architect at Wien Digital
(Municipal Department 01, MA 01), City of Vienna, Austria, and is affiliated
with the University of Klagenfurt. His work includes enterprise architecture
and AI governance.

## Citation and license

The archived publication artifact is available at [Zenodo DOI 10.5281/zenodo.25188842](https://doi.org/10.5281/zenodo.25188842).

Citation metadata is provided in [`CITATION.cff`](CITATION.cff). Licensed under
the **Apache License 2.0**; see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE).
