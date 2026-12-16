"""Reproducible, aggregate-only profile of the input package (no note text, no PII).

Usage: python scripts/profile_data.py [--out reports/data_profile.json]

Sentence-template analysis is restricted to the UNLABELED notes (development set) so that the
labeled notes stay a clean evaluation set.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import pandas as pd

INPUT = Path("data/input")
MONTHS = "enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre"
PII_PATTERNS = {
    "email": r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+",
    "phone": r"\+?56\s?9\s?\d{4}\s?\d{4}\b|\b9\s?\d{4}\s?\d{4}\b",
    "rut": r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b",
    "contact_segment": r"Datos de contacto:",
}
FAMILIES = {
    "age": r"\b\d{2,3} años\b",
    "dx_date_month_year": rf"tipo \d diagnosticada en (?:{MONTHS}) de \d{{4}}",
    "dx_since_year": r"tipo \d desde \d{4}",
    "dx_no_date": r"tipo \d en control",
    "hba1c": r"HbA1c|hemoglobina glicosilada|glicada",
    "vfg": r"VFG|TFG|filtración glomerular",
    "insulin_negated": r"(?:No usa|Sin) insulina",
    "insulin_in_med_list": r"insulina (?:glargina|NPH|detemir|degludec|aspart|lispro|cristalina)",
    "pregnancy_test_negative": r"[Tt]est de embarazo negativo",
    "pregnancy_current": r"[Cc]ursa embarazo|[Ee]mbarazada",
    "study_none": r"No participa en otros estudios",
    "study_current": r"[Pp]articipa actualmente",
    "study_past_dated": rf"[Pp]articipó en un estudio que terminó en (?:{MONTHS}) de \d{{4}}",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory() -> list[dict]:
    rows = []
    for p in sorted(INPUT.rglob("*")):
        if p.is_dir():
            continue
        raw = p.read_bytes()
        rows.append({
            "file": p.relative_to(INPUT).as_posix(),
            "bytes": len(raw),
            "utf8_bom": raw.startswith(b"\xef\xbb\xbf"),
            "line_ending": "CRLF" if b"\r\n" in raw else "LF",
            "lines": raw.count(b"\n"),
            "sha256": sha256(p),
        })
    return rows


def label_consistency(lab: pd.DataFrame) -> list[str]:
    """IDs whose 'resultado' is not derivable from criteria per criterios_EST-01.md."""
    inc, exc = ["edad", "diagnostico", "hba1c"], ["embarazo", "renal", "insulina", "otro_estudio"]
    bad = []
    for r in lab.itertuples():
        d = r._asdict()
        if any(d[c] == "no_cumple" for c in inc) or any(d[c] == "cumple" for c in exc):
            exp = "no_candidato"
        elif any(d[c] == "sin_info" for c in inc + exc):
            exp = "revisar"
        else:
            exp = "candidato"
        if exp != r.resultado:
            bad.append(r.nota_id)
    return bad


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/data_profile.json")
    args = ap.parse_args()

    notes = pd.read_csv(INPUT / "notas_clinicas.csv", encoding="utf-8")
    lab = pd.read_csv(INPUT / "etiquetas.csv", encoding="utf-8")
    labeled = set(lab.nota_id)
    words = notes.texto.str.split().str.len()
    text_sex = notes.texto.str.extract(r"Paciente (hombre|mujer)", expand=False)
    sex_map = {1: "hombre", 2: "mujer"}

    pii = {k: int(notes.texto.str.contains(v, regex=True).sum()) for k, v in PII_PATTERNS.items()}
    pii_notes = notes.texto.apply(lambda t: any(re.search(v, t) for v in PII_PATTERNS.values()))

    dev = notes[~notes.nota_id.isin(labeled)]
    fam = {k: int(dev.texto.str.contains(v, regex=True).sum()) for k, v in FAMILIES.items()}
    templates = Counter()
    for t in dev.texto:
        t = re.sub(r"Datos de contacto:.*", "Datos de contacto: [REDACTED]", t)
        for s in re.split(r"(?<=\.)\s+", t):
            templates[re.sub(MONTHS, "<MES>", re.sub(r"\d+([.,]\d+)?", "#", s))] += 1

    profile = {
        "inventory": inventory(),
        "notes": {
            "rows": len(notes), "columns": list(notes.columns),
            "dtypes": {c: str(t) for c, t in notes.dtypes.items()},
            "nulls": int(notes.isna().sum().sum()),
            "unique_nota_id": int(notes.nota_id.nunique()),
            "unique_paciente_id": int(notes.paciente_id.nunique()),
            "duplicated_text": int(notes.texto.duplicated().sum()),
            "empty_text": int((notes.texto.str.strip() == "").sum()),
            "words": {k: round(float(v), 1) for k, v in words.describe().items()},
            "notes_outside_80_200_words": int(((words < 80) | (words > 200)).sum()),
            "tipo_identificador": notes.tipo_identificador.value_counts().to_dict(),
            "sexo_biologico_codigo": notes.sexo_biologico_codigo.value_counts().to_dict(),
            "sex_text_mismatch": int((notes.sexo_biologico_codigo.map(sex_map) != text_sex).sum()),
            "medico_id": notes.medico_id.value_counts().to_dict(),
        },
        "pii_notes_by_type": pii,
        "pii_notes_total": int(pii_notes.sum()),
        "pii_notes_labeled": int(pii_notes[notes.nota_id.isin(labeled)].sum()),
        "labels": {
            "rows": len(lab), "columns": list(lab.columns),
            "orphans": sorted(set(lab.nota_id) - set(notes.nota_id)),
            "duplicates": int(lab.nota_id.duplicated().sum()),
            "nulls": int(lab.isna().sum().sum()),
            "resultado": lab.resultado.value_counts().to_dict(),
            "by_criterion": {c: lab[c].value_counts().to_dict() for c in lab.columns[2:]},
            "inconsistent_resultado": label_consistency(lab),
        },
        "dev_set": {"notes": len(dev), "expression_families": fam,
                    "distinct_sentence_templates": len(templates)},
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(profile, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"rows": len(notes), "labels": len(lab), "pii_notes": profile["pii_notes_total"],
                      "inconsistent_labels": len(profile["labels"]["inconsistent_resultado"]),
                      "sex_mismatch": profile["notes"]["sex_text_mismatch"], "out": args.out}))


if __name__ == "__main__":
    main()
