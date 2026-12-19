# Catálogo de datos

> Generado con `make docs` desde la compilación de Dataform y las columnas reales de BigQuery. **No editar a mano**: las descripciones se escriben en los `.sqlx` (stg y marts) o en `warehouse.py` (raw y reference).

## Grafo de dependencias

Cada flecha es un `ref()`: la tabla de la derecha se construye con la de la izquierda. Cilindros: tablas que crea Python (Dataform solo las declara). Azul: vistas. Verde: tablas.

```mermaid
flowchart LR
  subgraph raw["raw — tal como llegó (lo carga Python)"]
    raw__observations[("observations")]:::declaration
  end
  subgraph reference["reference — escrito a mano (lo carga Python)"]
    reference__plausibility_ranges[("plausibility_ranges")]:::declaration
    reference__release_calendar[("release_calendar")]:::declaration
    reference__series[("series")]:::declaration
    reference__validation_kpi[("validation_kpi")]:::declaration
  end
  subgraph stg["stg — limpio y vigente"]
    stg__stg_bcentral__observation_editions["stg_bcentral__observation_editions"]:::view
    stg__stg_bcentral__observations["stg_bcentral__observations"]:::view
    stg__stg_reference__release_calendar["stg_reference__release_calendar"]:::view
  end
  subgraph marts["marts — lo que usa el boletín"]
    marts__dim_series["dim_series"]:::table
    marts__edition_size_status["edition_size_status"]:::view
    marts__fct_observations_monthly["fct_observations_monthly"]:::view
    marts__freshness_status["freshness_status"]:::view
    marts__mart_kpi_edition["mart_kpi_edition"]:::view
    marts__mart_uf_daily["mart_uf_daily"]:::view
    marts__plausibility_status["plausibility_status"]:::view
  end
  reference__series --> marts__dim_series
  raw__observations --> marts__edition_size_status
  marts__dim_series --> marts__fct_observations_monthly
  stg__stg_bcentral__observation_editions --> marts__fct_observations_monthly
  marts__dim_series --> marts__freshness_status
  stg__stg_bcentral__observations --> marts__freshness_status
  stg__stg_reference__release_calendar --> marts__freshness_status
  marts__dim_series --> marts__mart_kpi_edition
  marts__fct_observations_monthly --> marts__mart_kpi_edition
  marts__freshness_status --> marts__mart_kpi_edition
  stg__stg_bcentral__observations --> marts__mart_uf_daily
  stg__stg_reference__release_calendar --> marts__mart_uf_daily
  marts__dim_series --> marts__plausibility_status
  marts__fct_observations_monthly --> marts__plausibility_status
  reference__plausibility_ranges --> marts__plausibility_status
  stg__stg_bcentral__observations --> marts__plausibility_status
  raw__observations --> stg__stg_bcentral__observation_editions
  stg__stg_bcentral__observation_editions --> stg__stg_bcentral__observations
  reference__release_calendar --> stg__stg_reference__release_calendar
  classDef declaration fill:#eeeeee,stroke:#888888
  classDef view fill:#e8f1fb,stroke:#3b78c3
  classDef table fill:#e9f6ec,stroke:#3c9a52
```

## Pendientes de documentar (0)

Nada pendiente.

## raw — tal como llegó (lo carga Python)

### `raw.observations`

*declaration* · `transform/definitions/sources/raw_observations.sqlx`

Observaciones tal como llegaron, todas las ediciones (vintages). La carga warehouse.py (make load).

- **Se construye con:** —
- **La usan:** `marts.edition_size_status`, `stg.stg_bcentral__observation_editions`
- **Reglas (assertions):**
  - `assert_one_edition_per_series_per_day`: Datos rotos (detiene la corrida): dos archivos distintos de una serie con la misma ingest_date harían ambigua la edición vigente (solo se guarda la fecha). Devuelve los casos.

| Columna | Tipo | Descripción |
|---|---|---|
| `source_id` | STRING | Fuente de la que vino la cifra (p. ej. bcentral_imacec); ver sources.yaml. |
| `series_id` | STRING | Serie (p. ej. imacec_total); ver reference.series. |
| `period` | DATE | Período de la cifra: el día (UF) o el primer día del mes (IMACEC). |
| `value` | BIGNUMERIC | Valor exacto, tal como lo publicó la fuente (BIGNUMERIC, sin redondear). |
| `file_sha256` | STRING | Huella del archivo raw de origen: el mismo contenido nunca se guarda dos veces. |
| `raw_path` | STRING | Ruta del archivo raw de origen, relativa a la carpeta raw (trazabilidad). |
| `ingest_date` | DATE | Fecha en que se descargó el archivo (p. ej. 2026-12-07). Una serie puede tener varias descargas: cada una es una edición (vintage). |

## reference — escrito a mano (lo carga Python)

### `reference.plausibility_ranges`

*declaration* · `transform/definitions/sources/reference_plausibility_ranges.sqlx`

Rangos de plausibilidad por serie y medida, mantenidos a mano en reference/plausibility_ranges.csv (make load).

- **Se construye con:** —
- **La usan:** `marts.plausibility_status`

| Columna | Tipo | Descripción |
|---|---|---|
| `series_id` | STRING | Serie a la que se aplica el rango. |
| `measure` | STRING | var_12m (respecto del mismo período del año anterior) o var_month (respecto del período anterior). |
| `min_pct` | NUMERIC | Límite inferior del rango, en % (incluido). |
| `max_pct` | NUMERIC | Límite superior del rango, en % (incluido). |
| `notes` | STRING | Cuándo se calibró el rango y en qué crisis habría sonado; escrito a mano, opcional. |

### `reference.release_calendar`

*declaration* · `transform/definitions/sources/reference_release_calendar.sqlx`

Calendario oficial de publicaciones, mantenido a mano en reference/release_calendar.csv (make load).

- **Se construye con:** —
- **La usan:** `stg.stg_reference__release_calendar`

| Columna | Tipo | Descripción |
|---|---|---|
| `source_id` | STRING | Fuente que publica (p. ej. bcentral_imacec); una fila por publicación. |
| `reference_period` | STRING | Mes al que corresponde la publicación, como texto AAAA-MM (staging lo convierte a fecha). |
| `release_date` | DATE | Fecha prevista de publicación según el calendario oficial. |
| `notes` | STRING | Aclaraciones escritas a mano (p. ej. trimestre móvil JAS 2026); opcional. |

### `reference.series`

*declaration* · `transform/definitions/sources/reference_series.sqlx`

Ficha de cada serie, mantenida a mano en reference/series.csv y cargada por make load.

- **Se construye con:** —
- **La usan:** `marts.dim_series`

| Columna | Tipo | Descripción |
|---|---|---|
| `series_id` | STRING | Identificador único de la serie (p. ej. imacec_total). |
| `source_id` | STRING | Fuente de la serie (p. ej. bcentral_imacec); una fuente puede traer varias series. |
| `name` | STRING | Nombre para mostrar (p. ej. IMACEC no minero). |
| `unit` | STRING | Unidad de la cifra (p. ej. pesos o índice 2018=100). |
| `frequency` | STRING | monthly o daily. |
| `seasonally_adjusted` | BOOL | true si la serie está desestacionalizada. |

### `reference.validation_kpi`

*declaration* · `transform/definitions/sources/reference_validation_kpi.sqlx`

Cifras publicadas (V1, notas de prensa) que mart_kpi_edition debe reproducir en su fecha de corte; mantenidas a mano en reference/validation_kpi.csv (make load).

- **Se construye con:** —
- **La usan:** —
- **Reglas (assertions):**
  - `assert_kpi_matches_validation`: Validación cruzada (detiene la corrida): con una fecha de corte que tiene cifras publicadas en reference.validation_kpi, mart_kpi_edition debe reproducirlas. Con otras fechas no hay nada que comparar. Devuelve las diferencias.

| Columna | Tipo | Descripción |
|---|---|---|
| `as_of_date` | DATE | Fecha de corte de la edición publicada (p. ej. 2026-11-20). |
| `series_id` | STRING | Serie (p. ej. imacec_total). |
| `measure` | STRING | var_12m o var_month, como en mart_kpi_edition. |
| `expected_rounded` | NUMERIC | Cifra publicada, en % con 1 decimal (p. ej. 0.2). |
| `source` | STRING | Dónde se publicó la cifra (edición de V1, nota de prensa). |

## stg — limpio y vigente

### `stg.stg_bcentral__observation_editions`

*view* · `transform/definitions/staging/stg_bcentral__observation_editions.sqlx`

Todas las ediciones (descargas) de las cifras del Banco Central: una fila por serie, período y descarga. Base de la versión vigente (stg_bcentral__observations) y de la fecha de corte con vintage en marts (2.7).

- **Se construye con:** `raw.observations`
- **La usan:** `marts.fct_observations_monthly`, `stg.stg_bcentral__observations`
- **Reglas (assertions):**
  - `stg_stg_bcentral__observation_editions_assertions_rowConditions`
  - `stg_stg_bcentral__observation_editions_assertions_uniqueKey_0`

| Columna | Tipo | Descripción |
|---|---|---|
| `source_id` | STRING | Fuente de la cifra (p. ej. bcentral_imacec); ver sources.yaml. |
| `series_id` | STRING | Serie (ver marts.dim_series). |
| `period` | DATE | Período de la cifra: el día (UF) o el primer día del mes (IMACEC). |
| `value` | BIGNUMERIC | Valor exacto, tal como lo publicó el Banco Central en esa descarga (BIGNUMERIC). |
| `ingest_date` | DATE | Edición: fecha en que se descargó el archivo. |
| `file_sha256` | STRING | Huella del archivo raw de origen (trazabilidad). |

### `stg.stg_bcentral__observations`

*view* · `transform/definitions/staging/stg_bcentral__observations.sqlx`

Una cifra vigente por serie y período del Banco Central: las filas del archivo más reciente de cada serie (decisión 1 de la 2.3).

- **Se construye con:** `stg.stg_bcentral__observation_editions`
- **La usan:** `marts.freshness_status`, `marts.mart_uf_daily`, `marts.plausibility_status`
- **Reglas (assertions):**
  - `assert_series_have_dim`: Datos rotos (detiene la corrida): una serie con datos en staging pero sin ficha en dim_series. Devuelve las series huérfanas.
  - `stg_stg_bcentral__observations_assertions_rowConditions`
  - `stg_stg_bcentral__observations_assertions_uniqueKey_0`

| Columna | Tipo | Descripción |
|---|---|---|
| `source_id` | STRING | Fuente de la cifra (p. ej. bcentral_imacec); ver sources.yaml. |
| `series_id` | STRING | Serie (ver marts.dim_series). |
| `period` | DATE | Período de la cifra: el día (UF) o el primer día del mes (IMACEC). |
| `value` | BIGNUMERIC | Valor exacto, tal como lo publicó el Banco Central (BIGNUMERIC). |
| `ingest_date` | DATE | Edición de la que viene la cifra: fecha del primer guardado del archivo raw. |
| `file_sha256` | STRING | Huella del archivo raw de origen (trazabilidad). |

### `stg.stg_reference__release_calendar`

*view* · `transform/definitions/staging/stg_reference__release_calendar.sqlx`

Calendario oficial con reference_period convertido a fecha (primer día del mes).

- **Se construye con:** `reference.release_calendar`
- **La usan:** `marts.freshness_status`, `marts.mart_uf_daily`
- **Reglas (assertions):**
  - `stg_stg_reference__release_calendar_assertions_rowConditions`
  - `stg_stg_reference__release_calendar_assertions_uniqueKey_0`

| Columna | Tipo | Descripción |
|---|---|---|
| `source_id` | STRING | Identificador de la fuente de descarga, ej: bcentral_imacec |
| `reference_period` | DATE | Período para el que se informa la serie, en formato fecha |
| `release_date` | DATE | Fecha en la que se prevé la publicación de la serie |
| `notes` | STRING | Comentarios de la serie, escritos a mano por el usuario. |

## marts — lo que usa el boletín

### `marts.dim_series`

*table* · `transform/definitions/marts/dim_series.sqlx`

Ficha de cada serie: nombre, unidad, frecuencia y si está desestacionalizada (el desfase lo da el calendario, 2.4). Origen: reference/series.csv.

- **Se construye con:** `reference.series`
- **La usan:** `marts.fct_observations_monthly`, `marts.freshness_status`, `marts.mart_kpi_edition`, `marts.plausibility_status`
- **Reglas (assertions):**
  - `assert_series_have_dim`: Datos rotos (detiene la corrida): una serie con datos en staging pero sin ficha en dim_series. Devuelve las series huérfanas.
  - `marts_dim_series_assertions_rowConditions`
  - `marts_dim_series_assertions_uniqueKey_0`

| Columna | Tipo | Descripción |
|---|---|---|
| `series_id` | STRING | Identificador único de la serie (una fila por serie). Ej: imacec_mineria. |
| `source_id` | STRING | Identifica la descarga de la que viene la serie; varias series pueden compartirla. Ej: bcentral_imacec trae las 10 series del IMACEC. |
| `name` | STRING | Identifica en texto descriptivo el nombre de la serie. Ej: IMACEC desestacionalizado. |
| `unit` | STRING | Describe la unidad de la serie. Ej: pesos \| índice 2018=100. |
| `frequency` | STRING | Frecuencia de los datos de la serie: daily (diaria) o monthly (mensual). |
| `seasonally_adjusted` | BOOL | Adopta valor true si la serie se ajusta estacionalmente, como 'imacec_total_desest'. |

### `marts.edition_size_status`

*view* · `transform/definitions/marts/edition_size_status.sqlx`

Aviso por serie: compara las filas de la descarga más reciente con las de la anterior. Informa, no detiene la corrida.

- **Se construye con:** `raw.observations`
- **La usan:** —

| Columna | Tipo | Descripción |
|---|---|---|
| `series_id` | STRING | Serie (ver marts.dim_series). |
| `ingest_date` | DATE | Fecha en que se descargó el archivo más reciente de la serie (su edición vigente, la que usa stg). |
| `row_count` | INT64 | Filas de la descarga más reciente. |
| `previous_row_count` | INT64 | Filas de la descarga anterior. NULL si es la primera. |
| `status` | STRING | OK: igual o más filas que la anterior. ENCOGIDA: menos filas (revisar la fuente). PRIMERA_DESCARGA: no hay anterior con qué comparar. |

### `marts.fct_observations_monthly`

*view* · `transform/definitions/marts/fct_observations_monthly.sqlx`

Series mensuales con su variación mensual y en 12 meses, calculadas desde el índice (V1 las copiaba ya publicadas). Cifras tal como se conocían a la fecha de corte: por serie, la última descarga hasta esa fecha (vintage, 2.7); hoy, la vigente. Sin redondear: el redondeo va solo donde se muestra (mart_kpi_edition).

- **Se construye con:** `marts.dim_series`, `stg.stg_bcentral__observation_editions`
- **La usan:** `marts.mart_kpi_edition`, `marts.plausibility_status`
- **Reglas (assertions):**
  - `marts_fct_observations_monthly_assertions_rowConditions`
  - `marts_fct_observations_monthly_assertions_uniqueKey_0`

| Columna | Tipo | Descripción |
|---|---|---|
| `series_id` | STRING | Serie (ver marts.dim_series). |
| `period` | DATE | Primer día del mes. |
| `value` | BIGNUMERIC | Índice tal como lo publicó la fuente (BIGNUMERIC). |
| `ingest_date` | DATE | Edición usada: la última descarga de la serie hasta la fecha de corte. |
| `var_month_pct` | BIGNUMERIC | Variación respecto del mes anterior, en %. NULL si falta el mes anterior. |
| `var_12m_pct` | BIGNUMERIC | Variación respecto del mismo mes del año anterior, en %. NULL si falta ese mes. |

### `marts.freshness_status`

*view* · `transform/definitions/marts/freshness_status.sqlx`

Estado de actualización por fuente (como verificar.py de V1): informa, no detiene. data_status: ¿llegó el dato que el calendario anunciaba? calendar_status: ¿el calendario cubre el año en curso?

- **Se construye con:** `marts.dim_series`, `stg.stg_bcentral__observations`, `stg.stg_reference__release_calendar`
- **La usan:** `marts.mart_kpi_edition`

| Columna | Tipo | Descripción |
|---|---|---|
| `source_id` | STRING | Fuente vigilada (p. ej. bcentral_imacec): una fila por fuente con ficha en dim_series. |
| `as_of_date` | DATE | Fecha de referencia: hoy en Santiago, o la variable as_of_date para simular otra fecha. |
| `expected_period` | DATE | Período que ya debería estar: el de la última publicación con release_date + 1 día <= as_of_date. |
| `last_period` | DATE | Último período disponible en staging. |
| `calendar_until` | DATE | Última fecha de publicación que trae el calendario para la fuente. |
| `data_status` | STRING | OK o ATRASADO. |
| `calendar_status` | STRING | VIGENTE o VENCIDO (año en curso sin calendario). |

### `marts.mart_kpi_edition`

*view* · `transform/definitions/marts/mart_kpi_edition.sqlx`

KPI de la edición del boletín a la fecha de corte (los de V1 para el IMACEC). El período de cada fuente es el último que el calendario ya había publicado a esa fecha y que está en los datos: así una fecha de corte pasada no usa cifras publicadas después.

- **Se construye con:** `marts.dim_series`, `marts.fct_observations_monthly`, `marts.freshness_status`
- **La usan:** —
- **Reglas (assertions):**
  - `assert_kpi_matches_validation`: Validación cruzada (detiene la corrida): con una fecha de corte que tiene cifras publicadas en reference.validation_kpi, mart_kpi_edition debe reproducirlas. Con otras fechas no hay nada que comparar. Devuelve las diferencias.
  - `marts_mart_kpi_edition_assertions_rowConditions`
  - `marts_mart_kpi_edition_assertions_uniqueKey_0`

| Columna | Tipo | Descripción |
|---|---|---|
| `as_of_date` | DATE | Fecha de corte de la edición: hoy en Santiago, o la variable as_of_date. |
| `kpi_order` | INT64 | Orden en que se muestran. |
| `label` | STRING | Etiqueta para el boletín (valor de dominio, en español). |
| `series_id` | STRING | Serie (ver marts.dim_series). |
| `measure` | STRING | var_12m (respecto del mismo mes del año anterior) o var_month (respecto del mes anterior). |
| `period` | DATE | Mes de la cifra. |
| `value_pct` | BIGNUMERIC | Variación en %, sin redondear. |
| `value_rounded` | BIGNUMERIC | Variación redondeada a 1 decimal, alejándose del cero en los empates (igual que r1 de V1). |
| `data_status` | STRING | De marts.freshness_status: OK, o ATRASADO si la cifra que el calendario anunciaba aún no está. |

### `marts.mart_uf_daily`

*view* · `transform/definitions/marts/mart_uf_daily.sqlx`

UF diaria para el boletín: desde la fecha de corte (incluida) hasta el último día ya publicado a esa fecha. El Banco Central publica el día 9 la UF hasta el 9 del mes siguiente (reference/release_calendar.csv). Si falta un día que debería estar, lo avisa marts.freshness_status.

- **Se construye con:** `stg.stg_bcentral__observations`, `stg.stg_reference__release_calendar`
- **La usan:** —
- **Reglas (assertions):**
  - `assert_uf_daily_has_no_gaps`: Datos rotos (detiene la corrida): días faltantes en medio de la tabla de la UF del boletín. Si falta el final (dato atrasado) no es esta assertion: lo informa marts.freshness_status. Devuelve una fila si hay huecos.
  - `marts_mart_uf_daily_assertions_rowConditions`
  - `marts_mart_uf_daily_assertions_uniqueKey_0`

| Columna | Tipo | Descripción |
|---|---|---|
| `as_of_date` | DATE | Fecha de corte de la edición: hoy en Santiago, o la variable as_of_date. |
| `date` | DATE | Día de la UF. |
| `value` | BIGNUMERIC | UF en pesos, tal como la publicó el Banco Central. |
| `published_until` | DATE | Último día publicado a la fecha de corte, según el calendario. |

### `marts.plausibility_status`

*view* · `transform/definitions/marts/plausibility_status.sqlx`

Rangos de plausibilidad (2.5): para cada rango de reference/plausibility_ranges.csv, la cifra más reciente a la fecha de corte y si queda dentro. Informa, no detiene (como freshness_status): fuera de rango puede ser una crisis real o un error de formato que cambió la magnitud.

- **Se construye con:** `marts.dim_series`, `marts.fct_observations_monthly`, `reference.plausibility_ranges`, `stg.stg_bcentral__observations`
- **La usan:** —
- **Reglas (assertions):**
  - `marts_plausibility_status_assertions_rowConditions`
  - `marts_plausibility_status_assertions_uniqueKey_0`

| Columna | Tipo | Descripción |
|---|---|---|
| `as_of_date` | DATE | Fecha de corte: hoy en Santiago, o la variable as_of_date. |
| `series_id` | STRING | Serie (ver marts.dim_series). |
| `measure` | STRING | var_12m o var_month. |
| `period` | DATE | Período evaluado: el más reciente de la serie hasta la fecha de corte. |
| `value_pct` | BIGNUMERIC | Variación en %, sin redondear. |
| `min_pct` | NUMERIC | Límite inferior del rango (incluido). |
| `max_pct` | NUMERIC | Límite superior del rango (incluido). |
| `plausibility_status` | STRING | OK, FUERA DE RANGO, o SIN DATO si no hay período con que comparar. |
