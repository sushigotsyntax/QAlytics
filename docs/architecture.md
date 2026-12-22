# Architecture

A small, layered CLI. Each layer depends only on the ones below it, and
the metric/gate core is pure functions over dataclasses, which is what
makes the definitions directly unit-testable.

```mermaid
flowchart LR
    subgraph inputs [Evidence files]
        J[JUnit XML runs]
        D[Defects CSV]
        T[Traceability CSV]
        C[Gate config JSON]
    end
    subgraph ingest [Ingestion]
        IJ[ingest_junit]
        IC[ingest_csv]
        CFG[config]
    end
    M[models<br/>Evidence, Run, TestResult,<br/>Defect, TraceMapping]
    MET[metrics<br/>pure functions]
    GATE[gate<br/>explainable rules]
    subgraph outputs [Outputs]
        JSON[JSON summary]
        HTML[Standalone HTML]
        CLI[CLI summary + exit code]
    end
    J --> IJ --> M
    D --> IC --> M
    T --> IC
    C --> CFG --> GATE
    M --> MET --> GATE
    MET --> JSON
    GATE --> JSON
    JSON --> HTML
    GATE --> CLI
```

## Components

| Module | Responsibility | Notes |
|---|---|---|
| `models.py` | Domain dataclasses and vocabularies (statuses, severities). | No I/O. `None` vs empty list distinguishes "not supplied" from "supplied, none" for defects/traceability. |
| `ingest_junit.py` | Parse one JUnit file into one `Run`. | Rejects DOCTYPE/ENTITY before parsing; 10 MiB limit; element-level problems collected. |
| `ingest_csv.py` | Parse defects and traceability CSVs. | Header problems fatal; row problems collected; 5 MiB limit; UTF-8 (BOM tolerated). |
| `config.py` | Gate thresholds: defaults, strict validation. | Unknown keys rejected so a typo cannot silently use a default. |
| `metrics.py` | All metric definitions as pure functions. | The single source of truth for definitions; README mirrors it. |
| `history.py` | File-based run-history snapshots, regression classification, trend/gate-history comparison (ADR-0004). | Pure comparison functions; load validates strictly and malformed history is fatal. |
| `gate.py` | Rule evaluation and verdict. | Every rule returns observed value, threshold, outcome and reason (ADR-0002). |
| `report_html.py` | Standalone HTML rendering. | Escapes everything; inline CSS; no JavaScript or external assets. |
| `cli.py` | Argument parsing, orchestration, exit codes, atomic output writes. | Exit 0 ok, 1 gate failure when requested, 2 usage/IO/input error. |
| `logging_setup.py` | Structured JSON logging to stderr behind `--verbose`. | Off (null handler) by default. |
| `errors.py` | Fatal input error type + collected `InputProblem`. | The fatal-vs-collected split is a deliberate design decision: structural problems stop the analysis, row problems are reported and weighed by gate rule G8. |

## Data flow

1. CLI parses arguments and loads/validates the gate config.
2. Ingestion builds one `Evidence` object: runs in CLI order, optional
   defects, optional traceability, and every collected input problem.
3. `compute_metrics` derives per-run, latest-run, flaky, cluster, defect
   and traceability metrics. Nothing is re-read from disk after step 2.
4. `evaluate_gate` applies the eight rules to the metrics and config.
5. With `--history`, the current analysis is snapshotted and compared
   with the previous stored entry (deltas, regressions, gate history);
   `--append-history` writes the snapshot back atomically.
6. The report dict (`schema_version`, inputs, metrics, gate, history,
   input_errors) is serialised to JSON with sorted keys, rendered to
   HTML, and summarised on stdout. Outputs are written atomically
   (temp file + rename in the target directory).

## Design choices worth noting

- **Run order is CLI order, not timestamp order.** Timestamps in JUnit
  files are inconsistent across runners; the person assembling the
  evidence knows the chronology. The latest run is therefore explicit,
  and the report shows timestamps so a wrong order is visible.
- **Run label is the file stem.** Suite names repeat across runs (every
  pytest file is suite `pytest`), so they are kept as metadata instead.
- **Missing evidence is not zero.** No defects file means "unknown",
  which caps the verdict at CONDITIONAL by default — the opposite of a
  dashboard quietly showing a green zero.
- **Determinism.** No generated-at timestamp in outputs; identical
  inputs produce byte-identical JSON, so reports can be diffed in CI.
