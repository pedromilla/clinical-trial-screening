"""PII detection, redaction and leak scanning. Values never leave this module except in memory."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Iterable

PLACEHOLDER = {"EMAIL": "[CORREO]", "PHONE": "[TELEFONO]", "RUT": "[RUT]", "NAME": "[NOMBRE]"}

_CAP = r"[A-ZÁÉÍÓÚÑ][a-záéíóúñü'\-]+"
_PARTICLE = r"(?:de|del|la|las|los|y|van|von)"
_NAME_SEQ = rf"{_CAP}(?:\s+(?:{_PARTICLE}\s+)?{_CAP}){{0,4}}"

PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "EMAIL": [
        re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+"),
        re.compile(r"(?i:[\w.+\-]+\s*(?:\(arroba\)|\[arroba\]|\sarroba\s)\s*[\w\-]+(?:\s*(?:\.|\(punto\)|\spunto\s)\s*[\w\-]+)+)"),
    ],
    "RUT": [
        re.compile(r"\b\d{1,2}\.\d{3}\.\d{3}\s?-\s?[\dkK]\b"),
        re.compile(r"\b\d{7,8}\s?-\s?[\dkK]\b"),
        re.compile(r"\b\d{1,2}[ .]\d{3}[ .]\d{3}\s*-\s*[\dkK]\b"),
        re.compile(r"(?i:\bru[tn]\b)\s*:?\s*(\d[\d.]{5,10}\s?-?\s?[\dkK])\b"),
    ],
    "PHONE": [
        re.compile(r"\+\s?56[\s.\-]?(?:\(?\d{1,2}\)?[\s.\-]?)?\d{3,4}[\s.\-]?\d{4}\b"),
        re.compile(r"(?<![\d.,])\b9[\s.\-]?\d{4}[\s.\-]?\d{4}\b"),
        re.compile(r"(?i:\b(?:tel[eé]fono|fono|celular|cel|tel)\b\.?)\s*:?\s*(\(?\d[\d\s().\-]{6,}\d)"),
    ],
    "NAME": [
        # Trigger-based: the token sequence after a contact/name cue.
        # Explicit cue + colon: capture the following words even in lowercase.
        re.compile(r"\b(?i:datos de contacto|contacto|nombre(?: completo)?)\s*:\s*([^\W\d_]+(?:\s+[^\W\d_]+){1,4})(?=\s*[,.;]|\s*$)"),
        re.compile(rf"\b(?i:datos de contacto|contacto|nombre|paciente|sr\.|sra\.|srta\.|dr\.|dra\.|doctor|doctora|don|doña"
                   rf"|acompañad[oa] (?:por|de)(?: su \w+)?)\s*:?\s*({_NAME_SEQ})"),
    ],
}

# Capitalized words that are clinical/administrative vocabulary, not names.
CAPITALIZED_ALLOWLIST = {
    w.lower() for w in """
    Paciente Control Antecedentes Diabetes Mellitus Exámenes Examen Función Medicamentos Medicación Presión Peso
    Pies Sin Se No Test Prueba Cursa Participó Participa Datos Hipertensión Refiere Niega En El La Los Las Un Una Al
    Del De Con Por Para Hombre Mujer Norma Técnica Ministerio Salud Hemoglobina Glicemia Creatinina Colesterol
    Tratamiento Plan Indicaciones Diagnóstico Evolución Motivo Consulta Fármacos Insulina Metformina Lantus Levemir
    Tresiba Toujeo Humalog Novorapid Apidra Enero Febrero Marzo Abril Mayo Junio Julio Agosto Septiembre Octubre
    Noviembre Diciembre CIE Estudio Ensayo Ha Es Está Hay Usa Toma Tiene Acude Asiste Mantiene Presenta Destaca
    Actualmente Previamente Además También Pendiente Solicita Solicitan Conversa Refuerza Refuerzan Educación Dieta
    Ejercicio Última Último Próximo Buena Mala Función Renal Correo Teléfono Contacto Dr Dra Sr Sra Doña Don Nombre
    Ecografía Fondo Ojo Laboratorio Examen Físico Sistema Atención Primaria Cesfam Hospital Clínica Policlínico
    Endocrinología Medicina Interna Nefrología Diabetología Nutrición Enfermería Programa Cardiovascular
    Mixtard Basaglar Abasaglar Fiasp Ryzodeg Insulatard Actrapid Humulin Glargina Detemir Degludec Lispro Aspart
    Jardiance Januvia Trayenta Forxiga Ozempic Victoza Trulicity Glucophage Galvus Xigduo Synjardy Usa Usuario
    """.split()
}


@dataclass(frozen=True)
class PiiSpan:
    """Location and type of a detected PII span (value is read from the text, never stored)."""

    kind: str
    start: int
    end: int


@dataclass
class RedactionResult:
    """Protected text plus aggregate counts; `secrets` lives only in memory for leak checks."""

    protected_text: str
    spans: list[PiiSpan]
    counts: dict[str, int]
    secrets: set[str] = field(default_factory=set, repr=False)


def _generic_name_spans(text: str) -> list[PiiSpan]:
    """Capitalized-word sequences that look like person names (outside the allowlist)."""
    spans = []
    for m in re.finditer(rf"\b{_NAME_SEQ}\b", text):
        tokens = [t for t in re.findall(_CAP, m.group(0))]
        unknown = [t for t in tokens if t.lower() not in CAPITALIZED_ALLOWLIST]
        if not unknown:
            continue
        before = text[: m.start()].rstrip()
        sentence_initial = before == "" or before[-1] in ".:;!?\n"
        # Trim leading allowlisted tokens ("Paciente Juan Pérez" -> "Juan Pérez").
        offset = m.start()
        seq = m.group(0)
        while tokens and tokens[0].lower() in CAPITALIZED_ALLOWLIST:
            idx = seq.index(tokens[0]) + len(tokens[0])
            offset += idx + (len(seq[idx:]) - len(seq[idx:].lstrip()))
            seq = seq[idx:].lstrip()
            tokens = tokens[1:]
            sentence_initial = False
        if not tokens:
            continue
        if len(tokens) >= 2 or not sentence_initial:
            spans.append(PiiSpan("NAME", offset, offset + len(seq.rstrip())))
    return spans


def detect_pii(text: str) -> list[PiiSpan]:
    """Detect PII spans; overlapping spans are merged keeping the widest."""
    spans: list[PiiSpan] = []
    for kind, pats in PATTERNS.items():
        for pat in pats:
            for m in pat.finditer(text):
                g = 1 if pat.groups else 0
                spans.append(PiiSpan(kind, m.start(g), m.end(g)))
    spans.extend(_generic_name_spans(text))
    spans.sort(key=lambda s: (s.start, -(s.end - s.start)))
    merged: list[PiiSpan] = []
    for s in spans:
        if merged and s.start < merged[-1].end:
            last = merged[-1]
            if s.end > last.end:
                merged[-1] = PiiSpan(last.kind, last.start, s.end)
            continue
        merged.append(s)
    return merged


def redact(text: str) -> RedactionResult:
    """Replace PII with fixed placeholders; return aggregate counts and in-memory secrets."""
    spans = detect_pii(text)
    out, cursor, counts, secrets = [], 0, {}, set()
    for s in spans:
        out.append(text[cursor : s.start])
        out.append(PLACEHOLDER[s.kind])
        secrets.add(text[s.start : s.end])
        counts[s.kind] = counts.get(s.kind, 0) + 1
        cursor = s.end
    out.append(text[cursor:])
    return RedactionResult("".join(out), spans, counts, secrets)


def contains_pii(text: str) -> bool:
    """True if the text contains a PII pattern or a placeholder (used to reject quotes)."""
    if any(p in text for p in PLACEHOLDER.values()):
        return True
    return bool(detect_pii(text))


def pattern_hits(text: str) -> dict[str, int]:
    """Count email/phone/RUT pattern hits (names excluded: they need context)."""
    return {k: sum(len(p.findall(text)) for p in PATTERNS[k]) for k in ("EMAIL", "PHONE", "RUT")}


def scan_for_leaks(blobs: Iterable[tuple[str, str]], secrets: set[str]) -> dict[str, dict[str, int]]:
    """Scan (name, content) blobs for known secret values and PII patterns. Returns counts only."""
    report = {}
    for name, content in blobs:
        hits = pattern_hits(content)
        hits["KNOWN_VALUES"] = sum(1 for s in secrets if s and s in content)
        report[name] = hits
    return report


class PiiLogFilter(logging.Filter):
    """Defense in depth: redact PII patterns from any log record before it is written."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        if detect_pii(msg):
            record.msg = redact(msg).protected_text
            record.args = ()
        return True
