"""`scripts/data_catalog.py` (make docs, 2.6): dibuja el grafo, asigna reglas y avisa lo no documentado."""

import importlib.util
import json
from pathlib import Path

import pytest

from sintesis_ingest import warehouse

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "data_catalog.py"
spec = importlib.util.spec_from_file_location("data_catalog", SCRIPT)
data_catalog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(data_catalog)


def target(schema: str, name: str) -> dict:
    return {"schema": schema, "name": name, "database": "proyecto-prueba"}


COMPILED = {
    "declarations": [
        {"target": target("raw", "observations"), "actionDescriptor": {"description": "Tal como llegó."}},
    ],
    "tables": [
        {
            "type": "view",
            "target": target("stg", "clean"),
            "fileName": "definitions/staging/clean.sqlx",
            "actionDescriptor": {
                "description": "Vigente.",
                "columns": [{"path": ["value"], "description": "Valor."}],
            },
            "dependencyTargets": [target("raw", "observations")],
        },
        {
            "type": "view",
            "target": target("marts", "kpi"),
            "fileName": "definitions/marts/kpi.sqlx",
            "actionDescriptor": {"description": "KPI."},
            "dependencyTargets": [target("stg", "clean")],
        },
    ],
    "assertions": [
        {"target": target("assertions", "clean_uniqueKey"), "parentAction": target("stg", "clean")},
        {
            "target": target("assertions", "assert_custom"),
            "actionDescriptor": {"description": "Datos rotos."},
            "dependencyTargets": [target("marts", "kpi")],
        },
    ],
}

COLUMNS = [
    {
        "table_schema": "stg",
        "table_name": "clean",
        "column_name": "value",
        "data_type": "NUMERIC",
        "description": "Valor.",
    },
    {
        "table_schema": "marts",
        "table_name": "kpi",
        "column_name": "pct",
        "data_type": "NUMERIC",
        "description": None,
    },
]


def test_catalog_draws_each_ref_as_an_arrow_and_assigns_rules() -> None:
    tables = data_catalog.load_catalog(COMPILED, COLUMNS)
    text = data_catalog.render(tables)
    assert "raw__observations --> stg__clean" in text
    assert "stg__clean --> marts__kpi" in text
    assert tables["stg.clean"]["used_by"] == ["marts.kpi"]
    assert [name for name, _ in tables["stg.clean"]["rules"]] == ["clean_uniqueKey"]
    assert [name for name, _ in tables["marts.kpi"]["rules"]] == ["assert_custom"]


def test_catalog_lists_undocumented_columns() -> None:
    tables = data_catalog.load_catalog(COMPILED, COLUMNS)
    assert data_catalog.missing_descriptions(tables) == ["`marts.kpi.pct`"]


def test_strict_mode_fails_when_something_is_undocumented(tmp_path: Path) -> None:
    compiled, columns, output = tmp_path / "c.json", tmp_path / "cols.json", tmp_path / "catalogo.md"
    compiled.write_text(json.dumps(COMPILED), encoding="utf-8")
    columns.write_text(json.dumps(COLUMNS), encoding="utf-8")
    args = ["--compiled", str(compiled), "--columns", str(columns), "--output", str(output)]
    assert data_catalog.main(args) == 0
    assert data_catalog.main([*args, "--strict"]) == 1
    assert "Pendientes de documentar (1)" in output.read_text(encoding="utf-8")


def test_catalog_works_with_relative_paths_like_make_docs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # make docs pasa rutas relativas (./data/catalog); la lección de la 1.4 fue probar también ese caso.
    monkeypatch.chdir(tmp_path)
    Path("compiled.json").write_text(json.dumps(COMPILED))
    Path("columns.json").write_text(json.dumps(COLUMNS))
    args = ["--compiled", "compiled.json", "--columns", "columns.json", "--output", "docs/catalogo.md"]
    assert data_catalog.main(args) == 0
    assert "flowchart" in Path("docs/catalogo.md").read_text()


def test_catalog_refuses_a_broken_compilation(tmp_path: Path) -> None:
    compiled, output = tmp_path / "c.json", tmp_path / "catalogo.md"
    compiled.write_text(json.dumps({**COMPILED, "graphErrors": {"compilationErrors": [{"message": "x"}]}}))
    assert data_catalog.main(["--compiled", str(compiled), "--output", str(output)]) == 1
    assert not output.exists()


@pytest.mark.parametrize(
    "schema",
    [warehouse.OBSERVATIONS_SCHEMA, warehouse.RUNS_SCHEMA, *warehouse.REFERENCE_SCHEMAS.values()],
)
def test_every_bigquery_column_written_by_python_has_a_description(schema: list) -> None:
    # Las tablas que crea Python (raw, ops, reference) se documentan aquí; si falta una, el catálogo la
    # marcaría.
    assert [field.name for field in schema if not field.description] == []
