# Introducción a Terraform (antes de la fase 3)

Guía de estudio: qué es Terraform, cómo opera, qué se construye en este proyecto y en qué orden. Se complementa con
el registro de cada tarea (`3.x-*.md`).

## 1. La idea: infraestructura como código

**Analogía:** los planos de una casa. En vez de construir haciendo clics en la consola de GCP (y olvidar qué se
hizo), se escribe en archivos qué debe existir. Terraform lee los planos, mira lo que ya está construido y hace solo
la diferencia.

Lo que se gana:
- **Reproducible:** `terraform destroy && terraform apply` reconstruye todo (es el "listo cuando" de la fase 3).
- **Revisable:** un cambio de infraestructura es un diff en un PR, igual que el código (ahí entra `revisor-iam`).
- **Declarativo:** se describe el *resultado* ("un bucket con versionado"), no los pasos ("crear, luego activar
  versionado"). Terraform decide el orden.

## 2. El lenguaje: HCL (no JSON ni YAML)

Terraform usa **HCL** (*HashiCorp Configuration Language*), en archivos `.tf`. Se parece a JSON, pero admite comentarios,
variables y referencias entre recursos. (Terraform también acepta JSON, pero casi nadie lo escribe a mano: se usa para
archivos generados por programas.)

```hcl
resource "google_storage_bucket" "raw" {          # tipo de recurso + nombre interno
  name     = "${var.project_id}-raw"              # una variable
  location = var.region
  versioning { enabled = true }
}

resource "google_storage_bucket_iam_member" "ingest_writes_raw" {
  bucket = google_storage_bucket.raw.name         # referencia: Terraform crea primero el bucket
  role   = "roles/storage.objectCreator"
  member = "serviceAccount:${google_service_account.ingest.email}"
}
```

La referencia `google_storage_bucket.raw.name` es la que le dice a Terraform el orden: no puede dar un permiso sobre un
bucket que todavía no existe.

## 3. Las piezas

| Pieza | Analogía | Qué es |
|---|---|---|
| **Provider** | El contratista que sabe trabajar con un proveedor | Plugin que traduce HCL a llamadas a la API de Google (`hashicorp/google`) |
| **Resource** | Un elemento del plano (una pared, una puerta) | Algo que Terraform crea y administra: bucket, dataset, cuenta de servicio |
| **Data source** | Consultar algo que ya existe sin construirlo | Leer, p. ej., el número del proyecto |
| **Variable** | Las medidas que cambian de una casa a otra | `var.project_id`, `var.region`; valores en `*.tfvars` (nunca secretos) |
| **Output** | La ficha que se entrega al terminar | Valores que otros usan (p. ej. el nombre del bucket) |
| **Module** | Un plano tipo reutilizable ("baño estándar") | Carpeta con recursos que se usa varias veces (p. ej. un job por fuente, fase 4) |
| **State** (estado) | El registro de obra: qué se construyó y con qué id | Archivo `terraform.tfstate`: Terraform compara el plano contra él |
| **Backend** | Dónde se guarda el registro de obra | Aquí, un bucket de GCS con versionado (tarea 3.1) |

## 4. El ciclo de trabajo

| Comando | Qué hace | ¿Cambia algo en GCP? |
|---|---|---|
| `terraform init` | Descarga el provider y conecta con el backend | No |
| `terraform fmt` / `validate` | Formato y sintaxis | No |
| `terraform plan` | Compara plano vs. estado vs. realidad y muestra la diferencia | No |
| `terraform apply` | Ejecuta el plan, previa confirmación | **Sí** (lo corre el autor) |
| `terraform destroy` | Borra todo lo administrado | **Sí** (lo corre el autor) |

Cómo leer un `plan`: `+` crear · `~` modificar en el lugar · `-` destruir · `-/+` **destruir y recrear** (la señal de
peligro: en un bucket o un dataset significa perder los datos). La frase `forces replacement` indica cuál atributo lo
provoca. Regla práctica: **ningún `apply` sin leer el `plan` completo.**

## 5. El estado, en detalle (por qué es delicado)

- Es la memoria de Terraform. Si se pierde, Terraform cree que nada existe e intenta crear todo de nuevo (choca con lo
  que ya está). Por eso va en un bucket con **versionado** (se puede volver a una versión anterior).
- **Bloqueo** (*locking*): el backend de GCS impide que dos `apply` corran a la vez sobre el mismo estado.
- **Puede contener secretos:** guarda los atributos de cada recurso. Por eso el valor del secreto de la API BDE no pasa
  por Terraform (se carga con `gcloud`) y no se crean llaves JSON (también quedarían en el estado).
- **El problema del huevo y la gallina:** el bucket del estado no puede guardarse en sí mismo antes de existir. Por eso
  `infra/bootstrap` se aplica primero con estado local y después se migra (tarea 3.1).
- **Drift** (deriva): alguien cambia algo a mano en la consola; el siguiente `plan` lo muestra como diferencia. La regla
  es no tocar a mano lo que administra Terraform.
- **Importar:** lo que ya existe (datasets creados en la fase 2, el presupuesto de la 2.2a) se trae al estado con un
  bloque `import`, sin recrearlo. Se decide recurso por recurso en la 3.1 y la 3.2.

## 6. Qué se construye y en qué orden

Terraform es incremental: cada fase agrega recursos al mismo código y el `plan` muestra solo lo nuevo.

| Tarea | Recursos (tipo de Terraform) | Para qué |
|---|---|---|
| 3.1 bootstrap | `google_storage_bucket` (estado) · `google_project_service` (APIs) · `google_billing_budget` (importado) | La base: dónde vive el estado, qué servicios de Google están activos, alerta de gasto |
| 3.2 datos | `google_storage_bucket` (raw, con *lifecycle*) · `google_bigquery_dataset` (`raw`, `stg`, `marts`, `ops`, `reference`) | Donde aterrizan y se transforman los datos |
| 3.3 piezas | `google_artifact_registry_repository` · `google_secret_manager_secret` (sin valor) | Dónde se guardan las imágenes Docker y el contenedor del secreto |
| 3.4 identidades | `google_service_account` (`sa-ingest`, `sa-dataform`) · `*_iam_member` | Quién puede hacer qué (bindings escritos a mano) |
| 3.5 prueba | — | `destroy` + `apply` en un entorno desechable |
| Fase 4 | `google_cloud_run_v2_job` · `google_workflows_workflow` · `google_cloud_scheduler_job` · política de alerta · `sa-workflows`, `sa-scheduler` | El pipeline corriendo solo |
| Fase 5 | `google_iam_workload_identity_pool` + proveedor · `sa-ci` | GitHub Actions entra a GCP sin llaves |

Estructura prevista (se confirma en la 3.1 y la 3.2; D3: un solo proyecto con datasets por entorno):

```
infra/
├── bootstrap/        # estado, APIs, presupuesto (se aplica una vez)
├── modules/          # planos tipo (aparecen cuando algo se repite)
└── envs/dev/         # el entorno: llama a los módulos con sus variables
```

## 7. Políticas como código (lo que mencionaste)

Sí existe y es lo que hacen las empresas para que las reglas de alto nivel se cumplan al pasar de dev a prod:
`terraform plan` puede exportarse como **JSON** (`terraform show -json plan.out`), y un motor de políticas lo evalúa antes
del `apply`. Si una regla falla (p. ej. "ningún bucket público", "nada de `roles/editor`"), el PR no avanza.

| Herramienta | Qué es |
|---|---|
| **Sentinel** | De HashiCorp, integrado en su versión de pago (HCP Terraform / Enterprise) |
| **OPA / Conftest** | Abierto; las reglas se escriben en un lenguaje propio (Rego) y evalúan el JSON del plan |
| **Checkov, Trivy** | Escáneres con cientos de reglas de seguridad ya escritas; leen los `.tf` o el plan |

Relación con este proyecto: `revisor-iam` hace una revisión **con criterio** contra la tabla IAM propia (entiende el
porqué, pero puede equivocarse). Un escáner hace una revisión **determinista** (siempre igual, pero no conoce el
proyecto). Se complementan: el escáner entra en la CI de la fase 5.

## 8. Qué hace cada uno

- **Claude Code:** propone y escribe la mayor parte del HCL, corre `fmt`, `validate` y `plan`, y explica el plan.
- **El autor:** escribe los bindings IAM, lee cada `plan` y corre `apply` y `destroy`.
- **`revisor-iam`:** revisa los permisos antes de cada PR que toque `infra/`.

## 9. Qué no se puede (o no se debe) hacer

- Editar el estado a mano, o borrarlo.
- Poner secretos en `.tf`, `.tfvars` o variables con `default`.
- Cambiar a mano en la consola algo que administra Terraform (genera *drift*).
- Hacer `apply` sin leer el `plan`, sobre todo si aparece `-/+` en un bucket o un dataset.
