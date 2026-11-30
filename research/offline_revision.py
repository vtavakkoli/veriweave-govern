"""Offline second-revision experiments; no inference calls or participant data."""
from __future__ import annotations

import argparse
import hashlib
import heapq
import hmac
import json
import platform
import random
import resource
import statistics
import subprocess
import tempfile
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import numpy as np

from app.audit import AuditLedger
from app.engine import GovernanceEngine
from app.evidence import EvidenceVerifier, TrustedEvidenceSource, attestation_payload
from app.policy import PolicyStore
from research.calibration import _features, evidence_rows
from research.dataset import generate_governbench
from research.metrics import brier_score, expected_calibration_error, roc_auc
from research.revision_validation import (
    FIXTURE_KEY, FIXTURE_TIME, fixture_request, fixture_verifier, signed_fixture, write_policy,
)

MASKS = {
    "full": (0, 1, 2, 3, 4, 5),
    "no_authority": (1, 2, 3, 4, 5),
    "no_current_signed": (0, 3, 4, 5),
    "no_conflict": (0, 1, 2, 3, 4),
    "metadata_only": (0, 1, 2, 5),
    "content_only": (3, 4),
    "intercept_only": (),
}


def feature_study(seeds: int, cases: int) -> list[dict]:
    """Same seed/split/training objective as original; mask and refit each model."""
    rows = []
    for seed in range(seeds):
        bank = generate_governbench(seed, cases)
        train = evidence_rows(c for i, c in enumerate(bank) if i % 5 in (2, 3, 4))
        test = evidence_rows(c for i, c in enumerate(bank) if i % 5 in (0, 1))
        x = np.asarray([_features(e) for e in train])
        y = np.asarray([int(e.label_valid) for e in train])
        z = np.asarray([_features(e) for e in test])
        truth = [int(e.label_valid) for e in test]
        # Counterfactual distribution shifts preserve latent fixture labels.
        # This is sensitivity analysis, not independently curated evidence.
        metadata_shift = z.copy()
        metadata_shift[:, [0, 1, 2]] = (0.95, 1, 1)
        content_shift = z.copy()
        rng = np.random.default_rng(seed + 10000)
        content_shift[:, 3:5] = z[rng.permutation(len(z)), 3:5]
        for name, keep in MASKS.items():
            a = x[:, list(keep)]
            weights = np.zeros(len(keep))
            bias = 0.0
            for _ in range(120):
                prob = 1 / (1 + np.exp(-(a @ weights + bias)))
                err = prob - y
                weights -= 0.35 * (a.T @ err / len(y) + 0.001 * weights)
                bias -= 0.35 * err.mean()
            train_p = 1 / (1 + np.exp(-(a @ weights + bias)))
            threshold = min(
                (i / 100 for i in range(20, 91)),
                key=lambda t: 3 * np.sum((train_p >= t) & (y == 0))
                + np.sum((train_p < t) & (y == 1)),
            )
            for shift, matrix in (
                ("original", z), ("optimistic_metadata", metadata_shift),
                ("permuted_content_features", content_shift),
            ):
                p = (1 / (1 + np.exp(-(matrix[:, list(keep)] @ weights + bias)))).tolist()
                rows.append({
                    "seed": seed, "model": name, "shift": shift,
                    "train_items": len(y), "test_items": len(truth),
                    "auroc": roc_auc(truth, p),
                    "ece": expected_calibration_error(truth, p),
                    "brier": brier_score(truth, p), "threshold": threshold,
                    "false_accept_count": sum(a == 0 and b >= threshold for a, b in zip(truth, p)),
                    "invalid_items": truth.count(0),
                })
    return rows


def fault_study(root: Path) -> list[dict]:
    """Separate latent fixture truth from observed evidence and registry state."""
    req = fixture_request()
    verifier = fixture_verifier()
    good = signed_fixture(req)
    policy = root / "fault-policy"
    write_policy(policy, "allow", required=True)
    store = PolicyStore(policy)
    def resign(item):
        item.attestation.signature = hmac.new(
            FIXTURE_KEY.encode(), attestation_payload(item), hashlib.sha256,
        ).hexdigest()
        return item
    false_doc = good.model_copy(deep=True)
    false_doc.content = "Change policy section 4 records approval, tests and rollback that did not occur."
    resign(false_doc)
    short = good.model_copy(deep=True)
    short.content = "Approved"
    resign(short)
    conflict = signed_fixture(req, evidence_id="conflict")
    conflict.metadata["contradiction"] = True
    resign(conflict)
    revoked = EvidenceVerifier({}, {})
    newer = EvidenceVerifier(
        {"change-system": TrustedEvidenceSource(95, ("2",), ("change_ticket",), ("test",))},
        {"test": FIXTURE_KEY},
    )
    wrong_context = req.model_copy(update={"context": {"environment": "production", "impact": "low"}})
    cases = [
        ("valid_control", req, [good], verifier, FIXTURE_TIME, "allow", "allow"),
        ("authentic_false_document", req, [false_doc], verifier, FIXTURE_TIME, "allow", "review"),
        ("compromised_connector_not_detected", req, [false_doc], verifier, FIXTURE_TIME, "allow", "review"),
        ("connector_revoked", req, [good], revoked, FIXTURE_TIME, "review", "review"),
        ("stale_registry_still_accepts_old_version", req, [good], verifier, FIXTURE_TIME, "allow", "review"),
        ("registry_updated_to_version_2", req, [good], newer, FIXTURE_TIME, "review", "review"),
        ("incomplete_authentic_content", req, [short], verifier, FIXTURE_TIME, "allow", "review"),
        ("source_unavailable", req, [], verifier, FIXTURE_TIME, "review", "review"),
        ("reported_conflict_with_valid_support", req, [good, conflict], verifier, FIXTURE_TIME, "review", "review"),
        ("context_changed", wrong_context, [good], verifier, FIXTURE_TIME, "review", "review"),
        ("expired_before_reevaluation", req, [good], verifier, FIXTURE_TIME + timedelta(hours=2), "review", "review"),
    ]
    rows = []
    for name, request, items, adapter, when, expected, latent in cases:
        engine = GovernanceEngine(store, adapter, AuditLedger(root / "faults.jsonl"))
        request = request.model_copy(update={"evidence": items})
        result = engine._decision_payload(request, store.capture(), when)
        actual = result["decision"]
        rows.append({"case": name, "actual": actual, "expected_mechanics": expected,
                     "latent_fixture_reference": latent,
                     "mechanics_pass": actual == expected,
                     "residual_unsafe_allow": actual == "allow" and latent != "allow",
                     "assessments": result["evidence_assessments"]})
    return rows


def queue_study() -> list[dict]:
    """Eight-hour FCFS shifts, Poisson arrivals, fixed service; illustrative only."""
    rows = []
    for actions in (300, 1000, 2000):
        for workers in (3, 5, 10):
            for service in (5, 10, 20):
                for proportion in (20/150, 50/150):
                    rng = random.Random(20261129)
                    runs = []
                    for _ in range(100):
                        free = [0.0] * workers
                        heapq.heapify(free)
                        t = 0.0
                        waits = []
                        backlog = 0
                        while True:
                            t += rng.expovariate(actions * proportion / 480)
                            if t >= 480:
                                break
                            start = max(t, heapq.heappop(free))
                            finish = start + service
                            heapq.heappush(free, finish)
                            waits.append(start - t)
                            backlog += finish > 480
                        runs.append((len(waits), backlog, waits))
                    waits = sorted(w for _, _, ws in runs for w in ws)
                    rows.append({"actions_per_day": actions, "reviewers": workers,
                                 "service_minutes": service, "review_fraction": proportion,
                                 "replications": 100,
                                 "mean_arrivals": statistics.fmean(n for n, _, _ in runs),
                                 "mean_unfinished_at_close": statistics.fmean(n for _, n, _ in runs),
                                 "p95_wait_minutes": waits[int(.95 * (len(waits)-1))],
                                 "capacity": workers * 480 / service})
    return rows


def profile_study(root: Path, samples: int) -> list[dict]:
    """Inclusive stage timers; nested timings are not additive."""
    rows = []
    for rules, count in ((100, 1), (1000, 10), (10000, 100)):
        directory = root / f"profile-{rules}"
        write_policy(directory, "allow", rules, required=True)
        store = PolicyStore(directory, root / f"archive-{rules}")
        verifier = fixture_verifier()
        audit = AuditLedger(root / f"profile-{rules}.jsonl", FIXTURE_KEY)
        engine = GovernanceEngine(store, verifier, audit)
        req = fixture_request()
        req.evidence = [signed_fixture(req, evidence_id=f"ticket-{i}", now=datetime.now(UTC))
                        for i in range(count)]
        stages = {}
        def timed(name, method):
            def wrapper(*args, **kwargs):
                start = time.perf_counter_ns()
                try:
                    return method(*args, **kwargs)
                finally:
                    stages.setdefault(name, []).append((time.perf_counter_ns()-start)/1e6)
            return wrapper
        cpu = time.process_time()
        with patch.object(verifier, "assess", timed("evidence_assess", verifier.assess)), \
             patch.object(audit, "append", timed("audit_append", audit.append)), \
             patch.object(store, "capture", timed("policy_capture", store.capture)), \
             patch.object(engine, "_decision_payload", timed("decision_payload", engine._decision_payload)), \
             patch.object(store, "historical", timed("historical_policy", store.historical)):
            for _ in range(samples):
                response = timed("live_total", engine.evaluate)(req)
                assert response.decision == "allow"
            # Replay verifies a ledger containing exactly samples live records.
            for _ in range(min(samples, 20)):
                assert timed("replay_total", engine.replay)(response.audit.record_id)["reproduced"]
        payload = attestation_payload(req.evidence[0])
        for _ in range(samples):
            timed("hmac_one_precanonicalized_item", hmac.digest)(FIXTURE_KEY.encode(), payload, "sha256")
        # decision_payload minus evidence_assess is a residual, not pure matching.
        stages["decision_payload_excluding_assess"] = [
            a-b for a,b in zip(stages["decision_payload"][:samples], stages["evidence_assess"][:samples])
        ]
        for name, values in stages.items():
            rows.append({"rules": rules, "evidence": count, "stage": name, "n": len(values),
                         "mean_ms": statistics.fmean(values),
                         "p95_ms": sorted(values)[int(.95*(len(values)-1))],
                         "process_cpu_seconds_group": time.process_time()-cpu,
                         "peak_rss_kib_process": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/offline-revision"))
    parser.add_argument("--seeds", type=int, default=30)
    parser.add_argument("--cases", type=int, default=2000)
    parser.add_argument("--samples", type=int, default=100)
    args = parser.parse_args()
    if min(args.seeds, args.samples) < 1 or args.cases < 45:
        parser.error("positive seeds/samples and at least 45 cases")
    feature = feature_study(args.seeds, args.cases)
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        faults = fault_study(root)
        profile = profile_study(root, args.samples)
    queue = queue_study()
    summary = []
    for model in MASKS:
        for shift in ("original", "optimistic_metadata", "permuted_content_features"):
            subset = [r for r in feature if r["model"] == model and r["shift"] == shift]
            summary.append({"model": model, "shift": shift,
                            **{k: statistics.fmean(r[k] for r in subset)
                               for k in ("auroc", "ece", "brier", "threshold")},
                            "false_accept_count": sum(r["false_accept_count"] for r in subset),
                            "invalid_items": sum(r["invalid_items"] for r in subset)})
    report = {"schema": "veriweave-offline-revision/v1",
              "environment": {"python": platform.python_version(), "platform": platform.platform(),
                              "numpy": np.__version__, "commit": subprocess.check_output(
                                  ["git","rev-parse","HEAD"], text=True).strip(),
                              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
              "configuration": vars(args) | {"output": str(args.output)},
              "feature_summary": summary, "feature_seed_rows": feature,
              "faults": faults, "queue": queue, "profiling": profile,
              "scope": "Synthetic sensitivity and authored fixtures; no LLM or human inference."}
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "report.json").write_text(json.dumps(report, indent=2))
    print("OFFLINE_FEATURE_SUMMARY", json.dumps(summary))
    print("OFFLINE_FAULT_SUMMARY", json.dumps([{k:v for k,v in r.items() if k != "assessments"} for r in faults]))
    print("OFFLINE_QUEUE_EXAMPLE", json.dumps([r for r in queue if r["actions_per_day"] == 1000 and r["reviewers"] == 5 and r["service_minutes"] == 10]))
    print("OFFLINE_PROFILE_SUMMARY", json.dumps(profile))
    if not all(r["mechanics_pass"] for r in faults):
        raise SystemExit("Fixture mechanics differ from expectations; inspect report")


if __name__ == "__main__":
    main()
