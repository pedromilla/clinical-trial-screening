# ISEC — Clinical Trial Screening Intelligence

Local, explainable pre-screening of **fictitious** clinical notes against the eligibility criteria of
study **EST-01** (type 2 diabetes, ICD-10 E11). For each note it proposes `posible_candidato`, `revisar`
or `no_candidato`, shows the **literal sentence** behind every criterion and notifies the treating
physician. It supports the physician and never decides for them. It never contacts patients.

> All data are synthetic. ISEC is a prototype for a technical challenge. It has **not** been
> clinically validated, and its results on 30 labeled notes do not generalize.

## 1. Introduction and problem

Clinical trials lose eligible patients because nobody has time to read every note against every
protocol. The opposite failure is just as costly: if an automated filter wrongly discards a candidate,
the physician never hears about that patient, and the error cannot be undone. A useful assistant therefore has to:

- find possible candidates;
- prove why, quoting the note;
- say what information is missing;
- abstain when the evidence is not enough.

## 2. Objective

Pre-screen each note against EST-01 and produce a structured assessment:

- seven criteria with states `cumple` / `no_cumple` / `sin_informacion` (and `no_aplica` for pregnancy);
- a literal quote and a reason for each criterion;
- a preliminary outcome;
- a notice of 60 words or fewer for the treating physician, identified only by `PAC-###`.

Every physician action (seen / accepts to evaluate / discards) is recorded in an append-only log. A `no_candidato`
has no notice, but the physician can **object** to it: the engine's outcome stays, and the note is permanently
tagged «objetado por el médico» in the assessment and the worklist (DEC-021).

## 3. End users

| User | Needs | Screens |
|---|---|---|
| Treating physician | Which of my patients may qualify, why, what is missing; record a decision in seconds | Worklist, Assessment |
| Study coordination | Volume, where review effort goes, how safe the assistant is versus a simple rule, privacy status | Executive overview, Model performance, Privacy & audit |

## 4. Architecture

```
data/input (read-only) ─► io: schema + SHA-256 manifest
   └► privacy: PII detection + fixed placeholders      (before any NLP)
       └► text: offset-preserving normalization, sentences, clauses
           └► extractors (one per criterion): negation, uncertainty, irrealis, history, third parties,
              dates as intervals, numeric values with units and plausibility
               └► evidence: quote must be a literal substring of the ORIGINAL note and PII-free
                   └► engine (deterministic, reads thresholds from config/protocols/EST-01.yaml)
                       └► notices (≤ 60 words, PAC-### only) ─► audit (SQLite, append-only)
                           └► data/output/*.json ─► Streamlit app (read-only + physician actions)
```

- The package `src/isec/` has no UI dependencies. The app depends on the package, never the reverse.
- Every clinical threshold, the reference date (2026-12-16) and the lexicon live in the protocol YAML.

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · decisions: [docs/DECISION_LOG.md](docs/DECISION_LOG.md) ·
alternatives, SWOT/TOWS and scenarios: [docs/STRATEGY.md](docs/STRATEGY.md).

## 5. Technologies

Python 3.11, pydantic 2 (output models), PyYAML (protocol), pandas, scikit-learn (metrics only),
SQLite (audit log), Streamlit + Plotly (app), pytest. Exact versions are pinned in `requirements-lock.txt`.

There are no network calls, no external AI services and no model downloads. Streamlit telemetry is disabled.

## 6. NLP strategy

The approach is hybrid and deterministic: rules plus a lexicon that is driven by the protocol, chosen
over supervised models, transformers and LLMs. The weighted comparison is in `docs/STRATEGY.md`
(4.70 out of 5 vs 3.30 for a local LLM).

The main reasons:
- there are only 30 labeled notes;
- every quote must be literal;
- data cannot leave the machine;
- every decision must be explainable.

Key mechanisms:

| Problem | How it is handled |
|---|---|
| Negation | Pre/post triggers within a clause window; scope breakers («con», «asociado a»); double negation → uncertain |
| Uncertainty / plans | «posible», «se evaluará», «iniciará» → `sin_informacion`, never an exclusion |
| History vs current | «previa», «suspendida», «hace N años», dated values → evaluated by date, otherwise `sin_informacion` |
| Third parties | Family mentions («madre con…») are not attributed to the patient |
| Dates | Day, month-year, year and «hace N» become **intervals**; if an interval crosses a threshold, the result is `sin_informacion` |
| Numbers | Units, operators (<, >), targets («meta < 7 %»), implausible values and disagreeing values are handled explicitly |
| Contradictions | Disagreeing definitive findings → `sin_informacion` + both quotes shown |

## 7. Decision engine

- `no_candidato` **only** with valid evidence (a literal quote with no contradiction) that an
  inclusion criterion is not met or an exclusion is present.
- `revisar` whenever any criterion is `sin_informacion`, ambiguous or contradictory, with a review
  priority based on the number of pending criteria.
- `posible_candidato` only when every criterion is supported by evidence.

Uncertainty never becomes an exclusion. An invalid quote downgrades its criterion to `sin_informacion`.

## 8. Data protection

- PII (names, RUT/RUN, phones, emails, including obfuscated and lowercase variants) is replaced with
  fixed placeholders **before** any NLP.
- Only validated quotes are persisted. Neither the original nor the protected note text is written to disk.
- A leak scanner checks every output JSON, the audit DB and the log for known PII values and
  email/phone/RUT patterns. A logging filter blocks note text in logs.
- `data/input/` is read-only and git-ignored; only its SHA-256 manifest is recorded.
- Tests guard against network imports and against prediction code reading labels or note IDs.

## 9. Comparison with the baseline

The **baseline** is the simple keyword rule a coordinator might write in an afternoon (`src/isec/baseline.py`):
- An exclusion keyword (insulina, embarazo, diálisis, estudio…) not preceded by a negation in the same
  sentence → `no_candidato`.
- Otherwise, DM2 + HbA1c mentioned → `posible_candidato`.
- Otherwise → `revisar`.

It reads no numbers or dates and runs on the same protected text.

## 10. Metrics

The primary metric is **false discards of labeled candidates**, because a discarded candidate never
reaches the physician. It is paired with **non-discard recall** and balanced by the **review rate**,
since sending everything to review would be safe but useless. Accuracy, per-class F1 and macro-F1 are
reported for comparison. With n = 30, every proportion comes with a Wilson 95 % interval.

## 11. Acceptance criteria

| ID | Requirement | Executable check | Status |
|---|---|---|---|
| CA1 | No labeled candidate → `no_candidato` | `test_ca1_*` (0 of 10) | ✔ |
| CA2 | No PII in any output | `test_ca2_*` + leak scanner (0 leaks, 0 notes persisted) | ✔ |
| CA3 | Every quote is literal | `test_ca3_*` (410/410 text quotes, 60 notes) | ✔ |
| CA4 | Missing HbA1c → `sin_informacion` + `revisar` | `test_ca4_*` | ✔ |
| CA5 | Confirmed insulin use → exclusion + `no_candidato` | `test_ca5_*` | ✔ |
| CA6 | Notice ≤ 60 words, `PAC-###` only | `test_ca6_*` (32 notices, max 39 words) | ✔ |
| CA7 | README reports metrics, baseline and three explained errors | `test_ca7_*` (this file) | ✔ |

The package's `ejemplos_aceptacion.json` swaps CA2 and CA3; this repository follows the challenge statement.

## 12. Results (30 labeled notes)

v1 was frozen in commit `c6bb0ad` **before** the first evaluation. v1.1 (`e4b0842`) gives the same
numbers but is post hoc.

| Metric | ISEC | Keyword baseline |
|---|---:|---:|
| **Candidates wrongly discarded** | **0 / 10** | **5 / 10** |
| Non-discard recall (Wilson 95 %) | 1.00 (0.72–1.00) | 0.50 (0.24–0.76) |
| Accuracy (Wilson 95 %) | 1.00 (0.89–1.00) | 0.43 (0.27–0.61) |
| Macro-F1 | 1.00 | 0.39 |
| Review rate | 0.20 | 0.07 |
| Per-criterion agreement (7 criteria) | 30/30 each | — |

The baseline's lower review rate is not a strength. It reaches that rate by labeling 11 non-eligible
notes as candidates.

*Sensitivity:* adding post-negation («negativo», «descartado») to the same rule lowers its false discards
from 5 to 2 (accuracy 14/30). The two that remain are studies that ended outside the 6-month window.
The gap therefore narrows, but it does not close.

**Why ISEC scores 30/30 here, and why that is not validation:** the evaluation notes share sentence
templates with the development notes. Real errors were found with blind synthetic probes and
independent reviews (section 13). Full report: [docs/VALIDATION_REPORT.md](docs/VALIDATION_REPORT.md).

## 13. Errors and limitations

Each of the three assistant errors below was reproduced by running the frozen v1 code on synthetic
text, then fixed in v1.1 and pinned as a regression test.

**Error 1: missed exclusion from an unknown word (probe O01).** «En insulinoterapia basal desde 2024»
→ v1 said `posible_candidato`.
- *Cause:* «insulinoterapia» was not in the closed lexicon, and the medication list without insulin
  produced an implicit «no insulin».
- *Fix:* any unrecognized `insulin*` token now blocks the implicit inference → `sin_informacion` → `revisar`.
- *Remaining gap:* the outcome is safe but not exact (it should be `no_candidato`).

**Error 2: false discard from a historical value (regression R10/R11).** «HbA1c: 11,2 % (ene), 8,4 % (jun)»
or «HbA1c 11,2 % en 2019» → v1 took the first value and returned `no_candidato`, discarding a possible candidate.
- *Cause:* the value extractor stopped at the first number and ignored dates or later values.
- *Fix:* all values are scanned; dated or «previa» values are historical, and disagreeing current values
  are a contradiction → `revisar`.

**Error 3: personal data persisted (probe O14).** A lowercase name after «contacto:» was not detected,
and v1 also stored the full protected text in `assessments.json`.
- *Cause:* the name detector required capital letters, and the data-minimization principle had not
  been applied to the output.
- *Fix:* a lowercase name pattern after cue words, and protected text excluded from every output. A
  quote containing a placeholder is rejected as non-literal.

Baseline errors on the real package (17 of 30):

| Type | n | Root cause | Pattern |
|---|---:|---|---|
| Candidate wrongly discarded | 3 | Post-negation not handled | «Test de embarazo negativo» |
| Candidate wrongly discarded | 2 | No time window | «Participó en un estudio que terminó en enero de 2025» |
| Non-eligible accepted | 6 | Ignores numbers and dates | HbA1c, VFG, age, diagnosis < 1 year |
| Needs review, accepted | 5 | Cannot tell that data is missing | — |
| Other | 1 | Diagnosis keyword missing | — |

**Limitations:**
- low external validity (templated synthetic notes);
- n = 30;
- closed lexicon: out-of-vocabulary wording falls back to `revisar`, which is safe but adds workload
  (5 of 16 probes still fail, all in the safe direction);
- the heuristic PII detector misses lowercase names without a cue word;
- a single annotator;
- no protocol-defined recency window for lab values.

## 14. Installation (Windows 11, Python 3.11)

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-lock.txt
```

Copy the challenge package into `data/input/`. It is read-only and git-ignored.

## 15. Running locally

```powershell
$env:PYTHONPATH = "src"
.venv\Scripts\python -m isec run                         # 60 notes → data/output/ (~1 s)
.venv\Scripts\python -m pytest -q                        # unit, adversarial, acceptance
.venv\Scripts\python -m streamlit run app/Home.py        # http://localhost:8501
```

Optional: `scripts/snapshot_metrics.py` (metrics snapshot), `scripts/run_probes.py` (OOD probes),
`scripts/profile_data.py` (aggregate data profile).

## 16. Repository structure

```
config/protocols/EST-01.yaml   criteria, thresholds, lexicon, assumptions A1–A9
src/isec/                      io, privacy, text, temporal, extractors, evidence, engine, notices,
                               audit, baseline, evaluation, pipeline, CLI
app/                           Streamlit: Home + 5 screens (views/)
tests/                         unit, adversarial (82 synthetic cases), acceptance CA1–CA7
tests/fixtures/                synthetic cases and OOD probes (never mixed with the original package)
docs/                          data audit, strategy, architecture, decisions, validation, model card,
                               review log, demo script, project state
reports/                       aggregate-only metrics, probe results and data profile
.claude/                       project agents, skills and rules used during development
```

## 17. AI-assisted development and validation

This project was built with **Claude Code** as a coding assistant, under the direction of the
repository owner, who is responsible for every commit. How it was used:
- **Scope:** code, tests and documents were drafted with the assistant. Domain decisions are recorded
  in `docs/DECISION_LOG.md`.
- **Independent reviews:** read-only AI reviewer agents (`.claude/agents/`) ran four reviews (data,
  clinical NLP, privacy, evaluation, UX). Their findings and dispositions are in
  `docs/REVIEW_LOG.md`.
- **No clinical data sent to AI services by the product:** the product makes no AI or network calls
  at runtime. The notes are fictitious.
- **Every claim checked:** each metric comes from executed code and every claim is checked by a test or
  a script. AI output was not accepted as evidence.

## 18. Possible improvements

1. Supervised pilot on real, de-identified notes with double annotation of a sample (≥ 200 notes, *target*).
2. Grow the lexicon from pilot misses (e.g. «glicada», «Pcte. masculino», «ensayos»), each with a regression test.
3. Optional local NER for PII as a second detector (kept local, measured against the regex detector).
4. One YAML per protocol with a shared engine; a protocol linter and per-protocol acceptance tests.
5. Integration with the clinical record system through a de-identified, read-only feed; SSO and roles in the app.
