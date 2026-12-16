"""One extractor per EST-01 criterion: protected text → CriterionResult with a literal quote.

Extract → interpret (negation, temporality, subject) → evaluate against YAML thresholds.
No extractor decides the final outcome; no extractor sees labels or note IDs as logic.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Callable, Optional

from .config import Protocol
from .models import CriterionResult, Status
from .temporal import add_months, compare_to_threshold, find_dates, note_date
from .text import Span, clause_bounds, context, find_terms, has_any, negated, normalize, sentences

DEFINITIVE = (Status.CUMPLE, Status.NO_CUMPLE)
NUM = r"(\d{1,3}(?:[.,]\d{1,2})?)"


@dataclass
class Finding:
    """One piece of evidence for a criterion before resolution."""

    status: Status
    sentence: Span
    reason: str
    value: Any = None
    raw: Optional[str] = None
    unit: Optional[str] = None
    flags: list[str] = field(default_factory=list)
    explicit: bool = True


@dataclass
class NoteContext:
    """Everything an extractor may use: protected text and structured, non-label fields."""

    nota_id: str
    text: str
    sex_code: int
    protocol: Protocol
    sents: list[Span] = field(init=False)
    anchor: date = field(init=False)

    def __post_init__(self) -> None:
        self.sents = sentences(self.text)
        self.anchor = note_date(normalize(self.text)) or self.protocol.reference_date

    @property
    def ref(self) -> date:
        return self.protocol.reference_date

    def lex(self, key: str) -> list[str]:
        return self.protocol.lex(key)


def _to_float(raw: str) -> float:
    return float(raw.replace(",", "."))


def classify(ctx: NoteContext, sent: Span, start: int, end: int) -> str:
    """Mention context: third_party | uncertain | negated | irrealis | historical | affirmed."""
    breakers = ctx.lex("scope_breakers")
    pre, post = context(sent.norm, start, end, breakers)
    head = " ".join(post.split()[:3])
    if has_any(pre, ctx.lex("family")):
        # A relative AND the patient in the same clause cannot be attributed safely.
        return "uncertain" if re.search(r"\bpaciente\b", pre) else "third_party"
    if has_any(pre, ctx.lex("uncertain")) or has_any(head, ctx.lex("uncertain")):
        return "uncertain"
    neg_pre, _ = context(sent.norm, start, end, breakers + ctx.lex("negation_scope_breakers"))
    triggers = {t for *_, t in find_terms(neg_pre, ctx.lex("negation_pre"))} - {"ni", "tampoco"}
    if triggers and (len(triggers) >= 2 or has_any(neg_pre, ctx.lex("historical"))):
        return "uncertain"  # double negation ("no niega") or negated change ("no ha suspendido")
    if negated(neg_pre, post, ctx.lex("negation_pre"), ctx.lex("negation_post")):
        return "negated"
    if has_any(pre, ctx.lex("irrealis")):
        return "irrealis"
    if has_any(pre, ctx.lex("historical")) or has_any(head, ctx.lex("historical")):
        return "historical"
    return "affirmed"


def _outside(spans: list[tuple[int, int, str]], blockers: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    return [h for h in spans if not any(h[0] < b[1] and b[0] < h[1] for b in blockers)]


def resolve(cid: str, ctype: str, ctx: NoteContext, findings: list[Finding], empty_reason: str) -> CriterionResult:
    """Combine findings: explicit beats implicit; disagreeing definitive findings → contradiction."""
    base = dict(criterion_id=cid, criterion_type=ctype, source_note_id=ctx.nota_id)
    if not findings:
        return CriterionResult(status=Status.SIN_INFORMACION, reason=empty_reason, evidence_source="none", **base)
    pool = [f for f in findings if f.explicit] or findings
    definitive = [f for f in pool if f.status in DEFINITIVE]
    soft_flags = sorted({fl for f in pool for fl in f.flags})
    if definitive and len({f.status for f in definitive}) > 1:
        first, others = definitive[0], [f for f in definitive[1:] if f.sentence.text != definitive[0].sentence.text]
        return CriterionResult(
            status=Status.SIN_INFORMACION, evidence=first.sentence.text.strip(),
            evidence_start=first.sentence.start, evidence_end=first.sentence.end,
            additional_evidence=[o.sentence.text.strip() for o in others],
            reason="Evidencia contradictoria en la nota: requiere revisión", flags=sorted(set(soft_flags) | {"contradiction"}),
            **base)
    chosen = definitive[0] if definitive else pool[0]
    flags = soft_flags if definitive else sorted(set(chosen.flags))
    if definitive and len({f.value for f in definitive if f.value is not None}) > 1:
        flags = sorted(set(flags) | {"multiple_values"})
    return CriterionResult(
        status=chosen.status, extracted_value=chosen.raw, normalized_value=chosen.value, unit=chosen.unit,
        evidence=chosen.sentence.text.strip(), evidence_start=chosen.sentence.start, evidence_end=chosen.sentence.end,
        reason=chosen.reason, flags=flags, **base)


# ----------------------------------------------------------------- value scanner
_VALUE = re.compile(r"(?P<op><=|>=|<|>|≤|≥)?\s*(?<![\d.,])(?P<num>\d{1,3}(?:[.,]\d{1,2})?)(?![\d.,]?\d)\s*"
                    r"(?P<unit>%|mmol/mol|ml/min(?:/1[.,]73\s*m2)?|mg/dl|mg/l|g/dl|mmhg|kg|ui|mg|anos?|mes(?:es)?|semanas?|dias?|horas?)?")
_PAST_WORD = re.compile(r"\b(previa|previo|anterior|antes|antigua|antiguo|atras)\b")
_TIME_UNITS = ("ano", "mes", "semana", "dia", "hora")


def _dated_past(ctx: "NoteContext", text: str) -> bool:
    """'hace N' or a year earlier than the reference year (assumption A9)."""
    if re.search(r"\bhace \d+", text):
        return True
    return any(int(y) < ctx.ref.year for y in re.findall(r"\b(?:en|de|del) ((?:19|20)\d{2})\b", text))


@dataclass
class Value:
    """A number found after a lab term, with its local temporal/target context."""

    raw: str
    value: float
    unit: Optional[str]
    op: str
    historical: bool
    target: bool


def scan_values(ctx: NoteContext, norm: str, end: int, allowed_units: set[str]) -> list[Value]:
    """Numbers after a term (until ';' or the next lab term) with allowed or no unit."""
    seg = norm[end:]
    stop = len(seg)
    for i in (seg.find(";"),):
        if i != -1:
            stop = min(stop, i)
    nxt = find_terms(seg, ctx.lex("lab_stop_terms"))
    if nxt:
        stop = min(stop, nxt[0][0])
    seg = seg[:stop]
    out, prev = [], 0
    matches = [m for m in _VALUE.finditer(seg) if m.group("num")]
    is_time = lambda x: (x.group("unit") or "").startswith(_TIME_UNITS)
    for k, m in enumerate(matches):
        unit = m.group("unit")
        if is_time(m) or (unit is not None and not any(unit.startswith(u) for u in allowed_units)):
            prev = m.end()
            continue
        before = seg[prev : m.start()]
        nxt = next((x.start() for x in matches[k + 1 :] if not is_time(x)), len(seg))
        after = seg[m.end() : nxt][:30]
        last = nxt == len(seg)
        hist = bool(_PAST_WORD.search(before)) or _dated_past(ctx, before) or _dated_past(ctx, after) or (
            last and bool(_PAST_WORD.search(after)))
        target = has_any(before, ctx.lex("target_cues"))
        out.append(Value(m.group("num"), _to_float(m.group("num")), unit, (m.group("op") or ""), hist, target))
        prev = m.end()
    return out


# --------------------------------------------------------------------------- age
_AGE_PATTERNS = [
    re.compile(r"\b(?:paciente|hombre|mujer|varon)\b(?P<between>[^.\d]{0,30}?)\bde\s+(?P<n>\d{1,3})\s*(?:anos|a\.)(?P<after>\s+de\s+\w+)?"),
    re.compile(r"\bedad\s*:?\s*(?P<n>\d{1,3})\b"),
    re.compile(r"\b(?P<n>\d{1,3})\s*anos de edad\b"),
]
_AGE_BLOCK = re.compile(r"\b(hace|desde|diagnost\w*|evolucion|con|dx)\b")


def extract_age(ctx: NoteContext) -> CriterionResult:
    """INC_AGE: patient's age in years, anchored to patient/sex/age cues."""
    crit = ctx.protocol.criterion("INC_AGE")
    lo, hi = crit.param("min"), crit.param("max")
    findings: list[Finding] = []
    for s in ctx.sents:
        seen: set[int] = set()
        for pat in _AGE_PATTERNS:
            for m in pat.finditer(s.norm):
                gd = m.groupdict()
                if _AGE_BLOCK.search(gd.get("between") or "") or (gd.get("after") or "").strip().startswith(("de evolucion", "de diagnostico", "de diabetes")):
                    continue
                if m.start("n") in seen:
                    continue
                pre, _ = context(s.norm, m.start(), m.end(), ctx.lex("scope_breakers"))
                if has_any(pre, ctx.lex("family")):
                    continue
                age = int(m.group("n"))
                if not 0 < age < 120:
                    continue
                seen.add(m.start("n"))
                ok = lo <= age <= hi
                findings.append(Finding(Status.CUMPLE if ok else Status.NO_CUMPLE, s,
                                        f"Edad {age} años {'dentro' if ok else 'fuera'} del rango {lo}–{hi}",
                                        value=age, raw=str(age), unit="años"))
    if len({f.value for f in findings}) > 1:
        # Two different ages for the same patient is a contradiction even if both are in range.
        res = resolve("INC_AGE", "inclusion", ctx, findings, "")
        res.status, res.flags = Status.SIN_INFORMACION, sorted(set(res.flags) | {"contradiction"})
        res.reason = "La nota informa edades distintas: requiere revisión"
        return res
    return resolve("INC_AGE", "inclusion", ctx, findings, "La nota no informa la edad")


# --------------------------------------------------------------------- diagnosis
_TYPE1 = ("diabetes mellitus tipo 1", "diabetes tipo 1", "dm tipo 1", "dm1", "lada")


def _dx_date(ctx: NoteContext, s: Span, start: int, end: int):
    left, right = clause_bounds(s.norm, end, ctx.lex("scope_breakers"))
    cues = ctx.lex("dx_date_cues")
    after = [iv for iv in find_dates(s.norm[end:right], ctx.anchor) if has_any(s.norm[end : end + iv.end], cues)]
    if after:
        return after[0]
    before = [iv for iv in find_dates(s.norm[left:start], ctx.anchor) if has_any(s.norm[left:start], cues)]
    return before[-1] if before else None


def extract_diagnosis(ctx: NoteContext) -> tuple[CriterionResult, bool]:
    """INC_DX: affirmed DM2 diagnosed ≥ min_years before the reference date. Returns (result, E11)."""
    years = ctx.protocol.criterion("INC_DX").param("min_years")
    threshold = add_months(ctx.ref, -12 * years)
    findings: list[Finding] = []
    dm2_affirmed = False
    type1_affirmed: list[Span] = []
    other_condition: list[Span] = []
    for s in ctx.sents:
        dm2_hits = find_terms(s.norm, ctx.lex("dm2"))
        for a, b, term in find_terms(s.norm, ctx.lex("dm_other")):
            if any(a < e and d < b for d, e, _ in dm2_hits) or classify(ctx, s, a, b) != "affirmed":
                continue
            (type1_affirmed if term in _TYPE1 else other_condition).append(s)
        for a, b, _ in dm2_hits:
            kind = classify(ctx, s, a, b)
            if kind == "third_party":
                continue
            if kind != "affirmed":
                findings.append(Finding(Status.SIN_INFORMACION, s, f"Mención de DM2 no afirmada ({kind})", flags=[f"dm2_{kind}"]))
                continue
            dm2_affirmed = True
            iv = _dx_date(ctx, s, a, b)
            if iv is None:
                findings.append(Finding(Status.SIN_INFORMACION, s, "DM2 mencionada sin fecha de diagnóstico", flags=["dm2_without_date"]))
                continue
            if iv.earliest > ctx.ref:
                findings.append(Finding(Status.SIN_INFORMACION, s, "Fecha de diagnóstico posterior a la fecha de referencia", flags=["future_date"]))
                continue
            rel = compare_to_threshold(iv, threshold)
            span_txt = f"{iv.earliest.isoformat()}–{iv.latest.isoformat()}" if iv.earliest != iv.latest else iv.earliest.isoformat()
            if rel == "before":
                findings.append(Finding(Status.CUMPLE, s, f"DM2 diagnosticada {span_txt}: ≥ {years} año antes de {ctx.ref.isoformat()}",
                                        value=iv.latest.isoformat(), raw=span_txt, unit="fecha", flags=[f"date_{iv.granularity}"]))
            elif rel == "after":
                findings.append(Finding(Status.NO_CUMPLE, s, f"DM2 diagnosticada {span_txt}: < {years} año antes de {ctx.ref.isoformat()}",
                                        value=iv.earliest.isoformat(), raw=span_txt, unit="fecha", flags=[f"date_{iv.granularity}"]))
            else:
                findings.append(Finding(Status.SIN_INFORMACION, s, f"Fecha imprecisa ({span_txt}) cruza el umbral de {years} año",
                                        raw=span_txt, unit="fecha", flags=["imprecise_date"]))
    if dm2_affirmed and type1_affirmed:
        findings.append(Finding(Status.NO_CUMPLE, type1_affirmed[0], "La nota también menciona otro tipo de diabetes", flags=["other_diabetes_type"]))
    elif not dm2_affirmed and type1_affirmed:
        findings.append(Finding(Status.NO_CUMPLE, type1_affirmed[0], "Diabetes distinta de tipo 2 (tipo 1/LADA)", flags=["other_diabetes_type"]))
    elif not dm2_affirmed and other_condition:
        findings.append(Finding(Status.SIN_INFORMACION, other_condition[0], "Condición glicémica distinta de DM2; sin mención de DM2", flags=["other_glycemic_condition"]))
    if not findings:
        for s in ctx.sents:
            if re.search(r"\bdiabetes\b|\bdm\b", s.norm):
                findings.append(Finding(Status.SIN_INFORMACION, s, "Diabetes sin tipo especificado", flags=["diabetes_type_unspecified"]))
                break
    return resolve("INC_DX", "inclusion", ctx, findings, "La nota no menciona diabetes tipo 2"), dm2_affirmed


# ------------------------------------------------------------------------- HbA1c
def extract_hba1c(ctx: NoteContext) -> CriterionResult:
    """INC_HBA1C: every value after the term; targets, operators, past values and other units excluded."""
    crit = ctx.protocol.criterion("INC_HBA1C")
    lo, hi = crit.param("min"), crit.param("max")
    plo, phi = crit.param("plausible_range")
    findings: list[Finding] = []
    for s in ctx.sents:
        for a, b, _ in find_terms(s.norm, ctx.lex("hba1c")):
            kind = classify(ctx, s, a, b)
            if kind == "third_party":
                continue
            pre, _ = context(s.norm, a, b, ctx.lex("scope_breakers"), window=3)
            if has_any(pre, ctx.lex("target_cues")):
                findings.append(Finding(Status.SIN_INFORMACION, s, "Valor de HbA1c corresponde a una meta, no a un resultado", flags=["target_value_ignored"], explicit=False))
                continue
            values = scan_values(ctx, s.norm, b, {"%", "mmol/mol"})
            if kind in ("negated", "uncertain", "irrealis") or not values or re.search(r"pendiente|no disponible|solicit", s.norm[b : b + 40]):
                findings.append(Finding(Status.SIN_INFORMACION, s, "HbA1c mencionada sin valor disponible", flags=["hba1c_no_value"], explicit=False))
                continue
            for v in values:
                if v.target:
                    findings.append(Finding(Status.SIN_INFORMACION, s, "Valor de HbA1c corresponde a una meta", flags=["target_value_ignored"], explicit=False))
                elif v.op:
                    findings.append(Finding(Status.SIN_INFORMACION, s, f"HbA1c informada con operador ({v.op}{v.raw})", raw=v.raw, flags=["operator_value"]))
                elif v.unit == "mmol/mol":
                    findings.append(Finding(Status.SIN_INFORMACION, s, "HbA1c en mmol/mol: el protocolo usa %, no se convierte", raw=v.raw, unit=v.unit, flags=["unit_not_supported"]))
                elif v.unit is None and not plo <= v.value <= phi:
                    findings.append(Finding(Status.SIN_INFORMACION, s, f"Valor {v.raw} sin unidad fuera de rango plausible", raw=v.raw, flags=["implausible_value"]))
                elif (kind == "historical" and has_any(pre, ctx.lex("historical"))) or v.historical:
                    findings.append(Finding(Status.SIN_INFORMACION, s, f"HbA1c {v.raw} % descrita como previa o fechada en el pasado", value=v.value, raw=v.raw, unit="%", flags=["historical"], explicit=False))
                else:
                    ok = lo <= v.value <= hi
                    findings.append(Finding(Status.CUMPLE if ok else Status.NO_CUMPLE, s,
                                            f"HbA1c {v.value:g} % {'dentro' if ok else 'fuera'} del rango {lo:g}–{hi:g} %",
                                            value=v.value, raw=v.raw, unit="%", flags=[] if v.unit else ["unit_inferred"]))
    return resolve("INC_HBA1C", "inclusion", ctx, findings, "La nota no informa HbA1c")


# --------------------------------------------------------------------- pregnancy
_SEX_TEXT = re.compile(r"\b(?:paciente|sexo)\s*:?\s*(hombre|mujer|masculino|femenino|varon)\b")


def extract_pregnancy(ctx: NoteContext, age: CriterionResult) -> CriterionResult:
    """EXC_PREG: no_aplica for men or age > limit; otherwise current pregnancy evidence."""
    crit = ctx.protocol.criterion("EXC_PREG")
    rule = crit.param("not_applicable_if")
    base = dict(criterion_id="EXC_PREG", criterion_type="exclusion", source_note_id=ctx.nota_id)
    struct_sex = {1: "hombre", 2: "mujer"}.get(ctx.sex_code)
    text_sex, sex_sent = None, None
    for s in ctx.sents:
        m = _SEX_TEXT.search(s.norm)
        if m:
            text_sex = "hombre" if m.group(1) in ctx.lex("sex_male") else "mujer"
            sex_sent = s
            break
    flags: list[str] = []
    if struct_sex and text_sex and struct_sex != text_sex:
        flags.append("sex_conflict")
        sex = None
    else:
        sex = text_sex or struct_sex
    age_val = age.normalized_value if age.status in DEFINITIVE and "contradiction" not in age.flags else None

    if sex == rule["sex"]:
        if sex_sent is not None and "[" not in sex_sent.text:  # quote must be PII-free
            return CriterionResult(status=Status.NO_APLICA, evidence=sex_sent.text.strip(), evidence_start=sex_sent.start,
                                   evidence_end=sex_sent.end, reason="No aplica: hombre (protocolo)", flags=flags, **base)
        return CriterionResult(status=Status.NO_APLICA, evidence=f"sexo_biologico_codigo = {ctx.sex_code} (Hombre, N°231)",
                               evidence_source="structured_field", reason="No aplica: hombre según campo estructurado", flags=flags, **base)
    if age_val is not None and age_val > rule["age_over"]:
        return CriterionResult(status=Status.NO_APLICA, evidence=age.evidence, evidence_start=age.evidence_start,
                               evidence_end=age.evidence_end, reason=f"No aplica: edad {age_val} > {rule['age_over']} años (protocolo)",
                               flags=flags, **base)

    findings: list[Finding] = []
    for s in ctx.sents:
        blockers = find_terms(s.norm, ctx.lex("pregnancy_false_friends"))
        hits = _outside(find_terms(s.norm, ctx.lex("pregnancy_test") + ctx.lex("pregnancy")), blockers)
        for a, b, term in hits:
            kind = classify(ctx, s, a, b)
            post = s.norm[b : b + 25]
            if kind == "affirmed" and re.match(r"^\s*hace\s+\d", post):
                kind = "historical"
            if kind == "third_party":
                continue
            if kind == "uncertain":
                findings.append(Finding(Status.SIN_INFORMACION, s, "Embarazo no descartado / sospecha", flags=["uncertain"]))
            elif kind == "negated":
                findings.append(Finding(Status.NO_CUMPLE, s, "Embarazo descartado explícitamente"))
            elif term in ctx.lex("pregnancy_test"):
                if re.match(r"^\s*(:\s*)?(positivo|positiva|\(\+\))", post):
                    findings.append(Finding(Status.CUMPLE, s, "Test de embarazo positivo"))
                else:
                    findings.append(Finding(Status.SIN_INFORMACION, s, "Test de embarazo sin resultado informado", flags=["pending_test"]))
            elif kind in ("irrealis", "historical"):
                findings.append(Finding(Status.SIN_INFORMACION, s, f"Mención de embarazo no actual ({kind})", flags=[kind], explicit=False))
            else:
                findings.append(Finding(Status.CUMPLE, s, "Embarazo actual informado"))
    res = resolve("EXC_PREG", "exclusion", ctx, findings, "Mujer ≤ 50 años (o edad desconocida) sin información de embarazo")
    res.flags = sorted(set(res.flags) | set(flags))
    if "sex_conflict" in res.flags and res.status in DEFINITIVE:
        res.status, res.reason = Status.SIN_INFORMACION, "Sexo estructurado y texto no concuerdan: no se puede aplicar el criterio"
    if res.status == Status.CUMPLE and age_val is None:
        res.status = Status.SIN_INFORMACION
        res.flags = sorted(set(res.flags) | {"age_unknown_applicability"})
        res.reason = "Embarazo informado, pero sin edad no se puede confirmar si la exclusión aplica"
    return res


# ------------------------------------------------------------------------- renal
def _vfg_finding(s: Span, v: Value, below: float, plo: float, phi: float, historical: bool) -> list[Finding]:
    raw, op, val = v.raw, v.op, v.value
    flags = [] if v.unit else ["unit_inferred"]
    if not plo <= val <= phi:
        return [Finding(Status.SIN_INFORMACION, s, f"VFG {raw} fuera de rango plausible", raw=raw, flags=["implausible_value"])]
    if historical or v.historical:
        return [Finding(Status.SIN_INFORMACION, s, f"VFG {raw} descrita como previa o fechada en el pasado", value=val, raw=raw, unit="mL/min", flags=["historical"], explicit=False)]
    if op in ("", "="):
        status = Status.CUMPLE if val < below else Status.NO_CUMPLE
    elif op in (">", ">=", "≥"):
        status = Status.NO_CUMPLE if val >= below else Status.SIN_INFORMACION
    else:
        status = Status.CUMPLE if val <= below and not (op in ("<=", "≤") and val == below) else Status.SIN_INFORMACION
    if op:
        flags.append("operator_value")
    reason = (f"VFG {op}{val:g} mL/min {'<' if status == Status.CUMPLE else '≥'} {below}" if status in DEFINITIVE
              else f"VFG {op}{raw}: no permite decidir el umbral {below}")
    return [Finding(status, s, reason, value=val, raw=f"{op}{raw}", unit="mL/min", flags=flags)]


def extract_renal(ctx: NoteContext) -> CriterionResult:
    """EXC_RENAL: VFG < threshold. No eGFR estimation from creatinine; text without VFG → review."""
    crit = ctx.protocol.criterion("EXC_RENAL")
    below = crit.param("below")
    plo, phi = crit.param("plausible_range")
    findings: list[Finding] = []
    severe_text = False
    creatinine_sent: Optional[Span] = None
    for s in ctx.sents:
        for a, b, _ in find_terms(s.norm, ctx.lex("vfg")):
            kind = classify(ctx, s, a, b)
            if kind == "third_party":
                continue
            values = scan_values(ctx, s.norm, b, {"ml/min"})
            if kind in ("negated", "uncertain", "irrealis") or not values:
                findings.append(Finding(Status.SIN_INFORMACION, s, "VFG mencionada sin valor disponible", flags=["vfg_no_value"], explicit=False))
                continue
            for v in values:
                pre_v, _ = context(s.norm, a, b, ctx.lex("scope_breakers"), window=3)
                findings.extend(_vfg_finding(s, v, below, plo, phi, historical=kind == "historical" and has_any(pre_v, ctx.lex("historical"))))
        for a, b, _ in find_terms(s.norm, ctx.lex("renal_severe_text")):
            kind = classify(ctx, s, a, b)
            if kind == "affirmed":
                severe_text = True
                findings.append(Finding(Status.SIN_INFORMACION, s, "Insuficiencia renal grave/diálisis descrita sin VFG", flags=["renal_text_without_vfg"], explicit=False))
        if creatinine_sent is None and has_any(s.norm, ["creatinina", "clearance de creatinina", "clcr"]):
            creatinine_sent = s
    numeric = [f for f in findings if f.status in DEFINITIVE]
    if numeric:
        res = resolve("EXC_RENAL", "exclusion", ctx, numeric, "")
        if severe_text and res.status == Status.NO_CUMPLE:
            res.status, res.reason = Status.SIN_INFORMACION, "VFG ≥ umbral, pero el texto describe insuficiencia renal grave/diálisis"
            res.flags = sorted(set(res.flags) | {"contradiction"})
        return res
    if not findings and creatinine_sent is not None:
        findings.append(Finding(Status.SIN_INFORMACION, creatinine_sent, "Solo creatinina: el protocolo exige VFG (no se estima)", flags=["creatinine_only"]))
    return resolve("EXC_RENAL", "exclusion", ctx, findings, "La nota no informa VFG")


# ----------------------------------------------------------------------- insulin
def extract_insulin(ctx: NoteContext) -> CriterionResult:
    """EXC_INSULIN: current insulin use; negation, history, plans and false friends handled."""
    headers = ctx.lex("med_list_headers")
    findings: list[Finding] = []
    for s in ctx.sents:
        blockers = find_terms(s.norm, ctx.lex("insulin_false_friends"))
        hits = _outside(find_terms(s.norm, ctx.lex("insulin")), blockers)
        is_med_list = bool(re.match(r"^\s*(?:" + "|".join(map(re.escape, headers)) + r")\s*:", s.norm))
        for a, b, _ in hits:
            kind = classify(ctx, s, a, b)
            if kind == "third_party":
                continue
            if kind == "negated":
                findings.append(Finding(Status.NO_CUMPLE, s, "Uso de insulina negado explícitamente"))
            elif kind == "affirmed":
                findings.append(Finding(Status.CUMPLE, s, "Insulina en uso" + (" (lista de medicamentos)" if is_med_list else "")))
            else:
                findings.append(Finding(Status.SIN_INFORMACION, s, f"Mención de insulina no actual ({kind})", flags=[f"insulin_{kind}"]))
        known = [(h[0], h[1]) for h in hits] + [(b[0], b[1]) for b in blockers]
        for m in re.finditer(r"\binsulin\w*", s.norm):
            if not any(m.start() < e and st < m.end() for st, e in known):
                findings.append(Finding(Status.SIN_INFORMACION, s, "Término relacionado con insulina no reconocido", flags=["insulin_unrecognized"]))
        if not hits and re.search(r"\b\d+\s*ui\b", s.norm) and "vitamina" not in s.norm:
            findings.append(Finding(Status.SIN_INFORMACION, s, "Dosis en UI sin fármaco reconocido (posible insulina)", flags=["insulin_unrecognized"]))
        if is_med_list and not hits and not blockers:
            open_list = has_any(s.norm, ctx.lex("med_list_open"))
            if open_list:
                findings.append(Finding(Status.SIN_INFORMACION, s, "Lista de medicamentos abierta («otros/etc.»)", flags=["open_med_list"], explicit=False))
            else:
                findings.append(Finding(Status.NO_CUMPLE, s, "Lista de medicamentos vigente sin insulina", flags=["implicit_med_list"], explicit=False))
    return resolve("EXC_INSULIN", "exclusion", ctx, findings, "La nota no informa uso de insulina ni lista de medicamentos")


# ------------------------------------------------------------------------- study
_START_CUE = re.compile(r"(desde|inicio|inicia|ingreso|ingresa|comenzo|empezo|a partir de)\s*(el|en|de|del)?\s*$")


def _study_finding(ctx: NoteContext, s: Span, a: int, b: int, window_start: date, months: int) -> list[Finding]:
    """Classify one participation verb using only its own clause."""
    kind = classify(ctx, s, a, b)
    left, right = clause_bounds(s.norm, a, ctx.lex("scope_breakers"))
    clause = s.norm[left:right]
    if kind == "third_party":
        return []
    if kind == "uncertain":
        return [Finding(Status.SIN_INFORMACION, s, "Participación en estudio incierta", flags=["uncertain"])]
    if kind == "negated":
        if has_any(clause, ["actualmente", "en este momento", "hoy"]):
            return [Finding(Status.SIN_INFORMACION, s, "Solo niega participación actual; no cubre los últimos meses", flags=["current_only_negation"])]
        return [Finding(Status.NO_CUMPLE, s, "Participación en otros estudios negada explícitamente")]
    if kind == "irrealis":
        return [Finding(Status.SIN_INFORMACION, s, "Participación futura o propuesta, no actual", flags=["study_irrealis"], explicit=False)]
    if not (has_any(clause, ctx.lex("study_past")) or kind == "historical"):
        return [Finding(Status.CUMPLE, s, "Participación actual en otro estudio")]
    ends = [iv for iv in find_dates(clause, ctx.anchor) if not _START_CUE.search(clause[: iv.start])]
    if not ends:
        return [Finding(Status.SIN_INFORMACION, s, "Participación previa sin fecha de término", flags=["past_without_date"])]
    iv = ends[-1]
    span_txt = f"{iv.earliest.isoformat()}–{iv.latest.isoformat()}" if iv.earliest != iv.latest else iv.earliest.isoformat()
    if iv.earliest > ctx.ref:
        return [Finding(Status.CUMPLE, s, f"Estudio con término posterior a la referencia ({span_txt})", raw=span_txt, unit="fecha")]
    rel = compare_to_threshold(iv, window_start - timedelta(days=1))
    if rel == "before":
        return [Finding(Status.NO_CUMPLE, s, f"Estudio terminado {span_txt}, antes de la ventana desde {window_start.isoformat()}",
                        raw=span_txt, unit="fecha", flags=[f"date_{iv.granularity}"])]
    if rel == "after":
        return [Finding(Status.CUMPLE, s, f"Estudio terminado {span_txt}, dentro de los últimos {months} meses",
                        raw=span_txt, unit="fecha", flags=[f"date_{iv.granularity}"])]
    return [Finding(Status.SIN_INFORMACION, s, f"Fecha de término imprecisa ({span_txt}) cruza la ventana de {months} meses",
                    raw=span_txt, unit="fecha", flags=["imprecise_date"])]


def extract_study(ctx: NoteContext) -> CriterionResult:
    """EXC_STUDY: participation in another clinical study ending within the last N months."""
    months = ctx.protocol.criterion("EXC_STUDY").param("window_months")
    window_start = add_months(ctx.ref, -months)
    findings: list[Finding] = []
    for s in ctx.sents:
        blockers = find_terms(s.norm, ctx.lex("study_false_friends"))
        terms = _outside(find_terms(s.norm, ctx.lex("study_terms")), blockers)
        verbs = find_terms(s.norm, ctx.lex("study_verbs"))
        if not terms or not verbs:
            continue
        for a, b, _ in verbs:
            findings.extend(_study_finding(ctx, s, a, b, window_start, months))
    return resolve("EXC_STUDY", "exclusion", ctx, findings, "La nota no informa participación en otros estudios")


def extract_all(ctx: NoteContext) -> tuple[list[CriterionResult], bool]:
    """Run every extractor in protocol order. Returns (results, dm2_affirmed for E11)."""
    age = extract_age(ctx)
    dx, dm2 = extract_diagnosis(ctx)
    results = {
        "INC_AGE": age,
        "INC_DX": dx,
        "INC_HBA1C": extract_hba1c(ctx),
        "EXC_PREG": extract_pregnancy(ctx, age),
        "EXC_RENAL": extract_renal(ctx),
        "EXC_INSULIN": extract_insulin(ctx),
        "EXC_STUDY": extract_study(ctx),
    }
    return [results[c.id] for c in ctx.protocol.criteria], dm2


EXTRACTORS: dict[str, Callable[..., Any]] = {
    "INC_AGE": extract_age, "INC_DX": extract_diagnosis, "INC_HBA1C": extract_hba1c, "EXC_PREG": extract_pregnancy,
    "EXC_RENAL": extract_renal, "EXC_INSULIN": extract_insulin, "EXC_STUDY": extract_study,
}
