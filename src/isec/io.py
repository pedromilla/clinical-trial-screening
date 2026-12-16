"""Ingestion and schema validation of the input package."""
from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd
from pydantic import BaseModel, Field, ValidationError

NOTES_FILE = "notas_clinicas.csv"
LABELS_FILE = "etiquetas.csv"


class NoteRecord(BaseModel):
    """One clinical note row. `texto` is the original text: keep it in memory only."""

    nota_id: str = Field(pattern=r"^NOTA-\d{3}$")
    paciente_id: str = Field(pattern=r"^PAC-\d{3}$")
    tipo_identificador: int
    sexo_biologico_codigo: int
    medico_id: str = Field(pattern=r"^MED-\d{2}$")
    texto: str = Field(min_length=1, repr=False)


class SchemaError(ValueError):
    """Raised when the input file does not match the expected schema."""


def file_sha256(path: Path) -> str:
    """SHA-256 of a file (for the run manifest; never the content)."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_notes(input_dir: Path) -> tuple[list[NoteRecord], list[str]]:
    """Read and validate notes; return valid records and error messages (IDs only)."""
    path = Path(input_dir) / NOTES_FILE
    if not path.exists():
        raise SchemaError(f"missing input file: {NOTES_FILE}")
    df = pd.read_csv(path, encoding="utf-8", dtype=str, keep_default_na=False)
    expected = set(NoteRecord.model_fields)
    missing = expected - set(df.columns)
    if missing:
        raise SchemaError(f"{NOTES_FILE}: missing columns {sorted(missing)}")
    records, errors = [], []
    for row in df.to_dict(orient="records"):
        try:
            records.append(NoteRecord(**{k: row[k] for k in expected}))
        except ValidationError as exc:
            fields = sorted({str(e["loc"][0]) for e in exc.errors()})
            errors.append(f"{row.get('nota_id', '?')}: invalid fields {fields}")
    ids = [r.nota_id for r in records]
    if len(ids) != len(set(ids)):
        raise SchemaError(f"{NOTES_FILE}: duplicated nota_id")
    return records, errors


def load_labels(input_dir: Path) -> pd.DataFrame | None:
    """Read evaluation labels if present (used only by evaluation, never by prediction)."""
    path = Path(input_dir) / LABELS_FILE
    if not path.exists():
        return None
    df = pd.read_csv(path, encoding="utf-8", dtype=str)
    if "nota_id" not in df.columns or "resultado" not in df.columns:
        raise SchemaError(f"{LABELS_FILE}: expected columns nota_id, resultado")
    return df


def input_manifest(input_dir: Path) -> dict[str, str]:
    """Hash every input file (relative path → SHA-256)."""
    base = Path(input_dir)
    return {p.relative_to(base).as_posix(): file_sha256(p) for p in sorted(base.rglob("*")) if p.is_file()}
