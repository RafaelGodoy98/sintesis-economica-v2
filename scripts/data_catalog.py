"""Catálogo de datos del proyecto Dataform (2.6): equivale a `dbt docs`, como un Markdown que GitHub dibuja.

Lee dos JSON y escribe `docs/catalogo-datos.md`:
- la compilación de Dataform (`dataform compile --json`): tablas, dependencias (`ref()`), descripciones y
  assertions;
- (opcional) las columnas reales de BigQuery (`INFORMATION_SCHEMA.COLUMN_FIELD_PATHS`): nombre, tipo y
  descripción.

Lista lo que falta documentar. Con `--strict` termina con error si falta algo (para la CI, fase 5).
Solo librería estándar: no hace falta instalar nada.
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

LAYER_ORDER = ["raw", "reference", "stg", "marts"]
LAYER_TITLES = {
    "raw": "raw — tal como llegó (lo carga Python)",
    "reference": "reference — escrito a mano (lo carga Python)",
    "stg": "stg — limpio y vigente",
    "marts": "marts — lo que usa el boletín",
}


def key(target: dict) -> str:
    return f"{target['schema']}.{target['name']}"


def node_id(table_key: str) -> str:
    return table_key.replace(".", "__")


def load_catalog(compiled: dict, columns: list[dict] | None) -> dict:
    """Reúne lo que se sabe de cada tabla: capa, tipo, descripción, dependencias, reglas y columnas."""
    tables = {}
    for decl in compiled.get("declarations", []):
        tables[key(decl["target"])] = {
            "type": "declaration",
            "file": decl.get("fileName", ""),
            "description": (decl.get("actionDescriptor") or {}).get("description", ""),
            "depends_on": [],
            "dataform_columns": {},
        }
    for table in compiled.get("tables", []):
        descriptor = table.get("actionDescriptor") or {}
        tables[key(table["target"])] = {
            "type": table.get("type", ""),
            "file": table.get("fileName", ""),
            "description": descriptor.get("description", ""),
            "depends_on": sorted(key(t) for t in table.get("dependencyTargets", [])),
            "dataform_columns": {
                ".".join(c["path"]): c.get("description", "") for c in descriptor.get("columns", [])
            },
        }

    used_by = defaultdict(list)
    for table_key, info in tables.items():
        for dep in info["depends_on"]:
            used_by[dep].append(table_key)

    # Cada regla se asocia a su tabla: la de `config` trae parentAction; una assertion propia vigila sus
    # dependencias.
    rules = defaultdict(list)
    for assertion in compiled.get("assertions", []):
        name = assertion["target"]["name"]
        description = (assertion.get("actionDescriptor") or {}).get("description", "")
        parent = assertion.get("parentAction")
        guarded = [key(parent)] if parent else [key(t) for t in assertion.get("dependencyTargets", [])]
        for table_key in guarded:
            rules[table_key].append((name, description))

    real_columns = defaultdict(list)
    for row in columns or []:
        real_columns[f"{row['table_schema']}.{row['table_name']}"].append(row)

    for table_key, info in tables.items():
        info["used_by"] = sorted(used_by[table_key])
        info["rules"] = sorted(rules[table_key])
        if columns is None:  # sin BigQuery: solo lo que declara Dataform
            info["columns"] = [
                {"name": n, "type": "", "description": d} for n, d in info["dataform_columns"].items()
            ]
        else:
            info["columns"] = [
                {
                    "name": r["column_name"],
                    "type": r.get("data_type", ""),
                    "description": r.get("description") or "",
                }
                for r in real_columns[table_key]
            ]
    return tables


def missing_descriptions(tables: dict) -> list[str]:
    missing = []
    for table_key in sorted(tables):
        info = tables[table_key]
        if not info["description"]:
            missing.append(f"`{table_key}` (tabla)")
        missing.extend(f"`{table_key}.{c['name']}`" for c in info["columns"] if not c["description"])
    return missing


def layers(tables: dict) -> list[str]:
    present = {t.split(".")[0] for t in tables}
    return [layer for layer in LAYER_ORDER if layer in present] + sorted(present - set(LAYER_ORDER))


def mermaid(tables: dict) -> list[str]:
    lines = ["```mermaid", "flowchart LR"]
    for layer in layers(tables):
        lines.append(f'  subgraph {layer}["{LAYER_TITLES.get(layer, layer)}"]')
        for table_key in sorted(t for t in tables if t.split(".")[0] == layer):
            info = tables[table_key]
            name = table_key.split(".")[1]
            shape = f'[("{name}")]' if info["type"] == "declaration" else f'["{name}"]'
            lines.append(f"    {node_id(table_key)}{shape}:::{info['type'] or 'other'}")
        lines.append("  end")
    for table_key in sorted(tables):
        for dep in tables[table_key]["depends_on"]:
            lines.append(f"  {node_id(dep)} --> {node_id(table_key)}")
    lines += [
        "  classDef declaration fill:#eeeeee,stroke:#888888",
        "  classDef view fill:#e8f1fb,stroke:#3b78c3",
        "  classDef table fill:#e9f6ec,stroke:#3c9a52",
        "```",
    ]
    return lines


def cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render(tables: dict) -> str:
    missing = missing_descriptions(tables)
    lines = [
        "# Catálogo de datos",
        "",
        "> Generado con `make docs` desde la compilación de Dataform y las columnas reales de BigQuery. "
        "**No editar a mano**: las descripciones se escriben en los `.sqlx` (stg y marts) o en "
        "`warehouse.py` "
        "(raw y reference).",
        "",
        "## Grafo de dependencias",
        "",
        "Cada flecha es un `ref()`: la tabla de la derecha se construye con la de la izquierda. "
        "Cilindros: tablas que "
        "crea Python (Dataform solo las declara). Azul: vistas. Verde: tablas.",
        "",
        *mermaid(tables),
        "",
        f"## Pendientes de documentar ({len(missing)})",
        "",
    ]
    lines += [f"- {m}" for m in missing] or ["Nada pendiente."]
    for layer in layers(tables):
        lines += ["", f"## {LAYER_TITLES.get(layer, layer)}"]
        for table_key in sorted(t for t in tables if t.split(".")[0] == layer):
            info = tables[table_key]
            lines += ["", f"### `{table_key}`", "", f"*{info['type']}* · `transform/{info['file']}`", ""]
            lines.append(info["description"] or "**Sin descripción.**")
            lines.append("")
            lines.append(
                "- **Se construye con:** " + (", ".join(f"`{d}`" for d in info["depends_on"]) or "—")
            )
            lines.append("- **La usan:** " + (", ".join(f"`{u}`" for u in info["used_by"]) or "—"))
            if info["rules"]:
                lines.append("- **Reglas (assertions):**")
                lines += [f"  - `{n}`" + (f": {cell(d)}" if d else "") for n, d in info["rules"]]
            if info["columns"]:
                lines += ["", "| Columna | Tipo | Descripción |", "|---|---|---|"]
                lines += [
                    f"| `{c['name']}` | {c['type']} | {cell(c['description']) or '**Sin descripción.**'} |"
                    for c in info["columns"]
                ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--compiled", type=Path, required=True, help="salida de dataform compile --json")
    parser.add_argument("--columns", type=Path, help="columnas de BigQuery (JSON de INFORMATION_SCHEMA)")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--strict", action="store_true", help="termina con error si falta alguna descripción")
    args = parser.parse_args(argv)

    compiled = json.loads(args.compiled.read_text(encoding="utf-8"))
    errors = (compiled.get("graphErrors") or {}).get("compilationErrors")
    if errors:
        print(
            f"La compilación de Dataform tiene {len(errors)} error(es): corrige con make transform-compile."
        )
        return 1
    columns = json.loads(args.columns.read_text(encoding="utf-8")) if args.columns else None
    tables = load_catalog(compiled, columns)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render(tables), encoding="utf-8")
    missing = missing_descriptions(tables)
    print(f"Escrito: {args.output} ({len(tables)} tablas, {len(missing)} descripciones pendientes)")
    return 1 if args.strict and missing else 0


if __name__ == "__main__":
    sys.exit(main())
