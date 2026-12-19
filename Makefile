.DEFAULT_GOAL := help
.PHONY: simulate help setup test test-docker lint run-local load docker-build docker-run transform-setup transform-compile transform sample docs

help: ## Lista los comandos disponibles
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  make %-18s %s\n", $$1, $$2}'

setup: ## Instala dependencias (uv) y los hooks de pre-commit
	uv sync
	uv run pre-commit install

test: ## Corre los tests
	uv run pytest

test-docker: ## Construye la imagen y la prueba aislada (sin credenciales ni internet)
	uv run pytest -m docker

lint: ## Corre todos los hooks de pre-commit sobre el repo
	uv run pre-commit run --all-files

run-local: ## Corre una fuente en local: make run-local SOURCE=bcentral_uf (datos en ./data)
	@test -n "$(SOURCE)" || (echo "Falta SOURCE. Ej.: make run-local SOURCE=bcentral_uf"; exit 2)
	uv run sintesis-ingest run --source $(SOURCE)

load: ## Carga data/observations y data/ops a BigQuery (raw.observations, ops.runs; requiere SINTESIS_GCP_PROJECT y ADC)
	uv run sintesis-ingest load

docker-build: ## Construye la imagen de ingesta (sintesis-ingest:local)
	docker compose build

DATA_DIR ?= ./data

docker-run: ## Corre una fuente en Docker: make docker-run SOURCE=bcentral_uf [DATA_DIR=./data]
	@test -n "$(SOURCE)" || (echo "Falta SOURCE. Ej.: make docker-run SOURCE=bcentral_uf"; exit 2)
	@mkdir -p $(DATA_DIR)  # si no existe, Docker la crearía a nombre de root
	UID=$$(id -u) GID=$$(id -g) DATA_DIR=$(DATA_DIR) docker compose run --rm ingest run --source $(SOURCE)

# --- Dataform (transform/) ---
# La CLI es herramienta de desarrollo y CI: en producción corre el servicio administrado de Dataform (ADR-0001).
# Node (versión en .nvmrc) se instala con nvm; si npx no está en el PATH (make, shells no interactivos), se carga nvm.
transform-setup transform-compile transform simulate docs: SHELL := /bin/bash  # nvm.sh requiere bash (sh es dash en Ubuntu)
NVM_SH = $${NVM_DIR:-$$HOME/.nvm}/nvm.sh
NODE_ENV = if ! command -v npx >/dev/null 2>&1; then . "$(NVM_SH)" && nvm use --silent >/dev/null; fi;

transform-setup: ## Instala la CLI de Dataform fijada en package-lock.json
	@$(NODE_ENV) npm ci

transform-compile: ## Compila el proyecto Dataform (no toca BigQuery)
	@$(NODE_ENV) npx dataform compile transform

transform: ## Ejecuta Dataform contra BigQuery (requiere ADC y transform/.df-credentials.json)
	@$(NODE_ENV) npx dataform run transform

simulate: ## Corre Dataform con otra fecha de corte, muestra los KPI y restaura hoy: make simulate AS_OF=2026-11-20
	@test -n "$(AS_OF)" || { echo "Falta AS_OF=AAAA-MM-DD"; exit 2; }
	@$(NODE_ENV) status=0; \
	npx dataform run transform --vars=as_of_date=$(AS_OF) || status=$$?; \
	bq -q query --use_legacy_sql=false --format=pretty \
		"SELECT as_of_date, label, period, value_rounded, data_status FROM marts.mart_kpi_edition ORDER BY kpi_order"; \
	echo "Restaurando la fecha de corte de hoy..."; \
	npx dataform run transform >/dev/null || { echo "La restauración falló: correr make transform"; exit 1; }; \
	if [ $$status -ne 0 ]; then echo "La corrida con AS_OF=$(AS_OF) falló (ver arriba)"; fi; \
	exit $$status

sample: ## Baja una muestra a CSV para Excel: make sample TABLE=marts.dim_series [LIMIT=100] o SQL=consulta.sql
	@TABLE="$(TABLE)" SQL="$(SQL)" LIMIT="$(LIMIT)" DATA_DIR="$(DATA_DIR)" scripts/sample.sh

# Columnas reales (nombre, tipo, descripción) de las capas que ve Dataform; cada consulta a INFORMATION_SCHEMA
# cobra el mínimo de 10 MiB (gratis dentro de 1 TiB al mes).
CATALOG_DIR = $(DATA_DIR)/catalog
CATALOG_COLUMNS_SELECT = SELECT table_schema, table_name, column_name, data_type, description FROM
CATALOG_COLUMNS_SQL = $(CATALOG_COLUMNS_SELECT) raw.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS \
	UNION ALL $(CATALOG_COLUMNS_SELECT) reference.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS \
	UNION ALL $(CATALOG_COLUMNS_SELECT) stg.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS \
	UNION ALL $(CATALOG_COLUMNS_SELECT) marts.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS

docs: ## Genera docs/catalogo-datos.md (grafo + ficha de cada tabla); correr después de make transform
	@mkdir -p $(CATALOG_DIR)
	@$(NODE_ENV) npx dataform compile transform --json > $(CATALOG_DIR)/compiled.json
	@bq -q query --use_legacy_sql=false --format=json --max_rows=100000 "$(CATALOG_COLUMNS_SQL)" > $(CATALOG_DIR)/columns.json
	@uv run python scripts/data_catalog.py --compiled $(CATALOG_DIR)/compiled.json --columns $(CATALOG_DIR)/columns.json --output docs/catalogo-datos.md
