# Síntesis Económica V2

Pipeline ELT de indicadores económicos de la Región de Valparaíso y Chile: descarga → GCS (raw) → BigQuery → Dataform (ADR-0001).
Proyecto de portafolio: debe correr sin intervención de su autor y cada decisión debe poder defenderse.
Plan completo: docs/plan.md. Decisiones: docs/adr/. Fuentes: docs/fuentes.md. Planes por tarea: docs/plans/.

## Forma de trabajo
- Toda tarea no trivial empieza en plan mode. El plan aprobado se guarda en docs/plans/AAAA-MM-DD-<tarea>.md (máximo una página). Al cerrar se agrega "Resultado de la verificación" en no más de ~15 líneas (qué falló, cómo se resolvió, cifras); el detalle largo va en el PR.
- Rafael valida y aprueba; no hacer merge, no correr `terraform apply`, no cambiar IAM sin que él lo pida.
- Bindings IAM y la sección "Decisión" de los ADR los escribe Rafael. Claude puede revisarlos y explicarlos y debe tenerlos en cuenta al planificar.
- Al cerrar una tarea, listar explícitamente qué debe validar Rafael (diff, cifras, resultados).
- Al cerrar una tarea, incluir "Oportunidades de delegación": qué pudo hacer un subagente/skill existente y qué patrón se repitió. Registrar en docs/delegacion.md; crear uno nuevo solo tras 2–3 repeticiones.
- Explicar el porqué de cada decisión no obvia; Rafael está aprendiendo y debe poder defenderla.
- Proyecto de aprendizaje: Rafael hace esto por primera vez. Cada concepto nuevo se presenta con su nombre y una analogía antes de usarlo. Cada decisión y cada prueba se explica: por qué se hace, cómo se ve si falla, cómo se conecta con lo demás y qué no se puede hacer. En tareas con varios pasos nuevos, detenerse en puntos de control para que Rafael vea el resultado antes de seguir. No borrar spikes ni artefactos de aprendizaje antes de que Rafael los revise.
- Registro de aprendizaje por tarea en docs/aprendizaje/<tarea>.md, escrito mientras se avanza (no al final): conceptos (término + analogía), decisiones (opciones, elegida, por qué), pruebas (qué protegen, cómo se ven al fallar) y errores y límites.

## Reglas
- V1 (/mnt/c/Users/rafae/Workspace Rafael/02_Trabajo/Codes/Sintesis Economica/V1) es solo lectura. No copiar su código: portar con tests.
- Nunca leer ni copiar V1/scripts/core/.env.local.
- Sin rutas absolutas en el código. Toda configuración por variables de entorno (pydantic-settings) o sources.yaml.
- Nunca credenciales en código, tfvars, fixtures ni logs. La API BDE pasa usuario/clave en la URL: no loguear URLs completas.
- Raw es inmutable e idempotente por sha256. Los cálculos (variaciones, KPI) van en Dataform (SQL), no en Python.
- Prueba gratuita de GCP activa desde 2026-11-06 (vence ~2027-02-04; sin cobro salvo que Rafael pase a cuenta pagada). Tablas de Dataform como table/view; `incremental` solo con un ADR. Raw se recarga con load jobs WRITE_TRUNCATE (los archivos raw son la fuente de verdad). No tocar facturación (`gcloud billing`) sin que Rafael lo pida.
- User-Agent honesto con contacto y pausa entre solicitudes. No evadir bloqueos (WAF) de las fuentes.
- Niveles de log: INFO hitos normales · WARNING inesperado pero la corrida siguió · ERROR la fuente falló y su dato no se guardó · CRITICAL la corrida no puede seguir (detalle en docs/plans/2026-10-30-0.7-logging.md).
- Sin datos de empresas ni marca ASIVA en el repo (fixtures incluidos).
- Todo test que protege algo (credenciales, idempotencia, aislamiento, permisos) se comprueba haciéndolo fallar a propósito antes de darlo por bueno.

## Comandos
- make test · make lint · make run-local SOURCE=<id> · make transform   (se completan a medida que existan)

## Convenciones
- Código e identificadores en inglés; documentación de dominio en español (D5). Excepción: los valores de ids de fuentes y series (datos del dominio) en español, `snake_case` (p. ej. `empleo_regional`, `senado_leyes_publicadas`); los nombres de columnas y campos van en inglés (`source_id`, `series_id`, `period`, `value`).
- Commits pequeños, una rama y un PR por tarea.
- Estilo de lo que queda en el repo y en GitHub (docs, comentarios, descripciones, commits, PR): impersonal y ejecutivo, sin autoría en tercera persona (nada de "escrito por Rafael", "decisión de Rafael", "Claude agrega"). La autoría ya está en git. Se mantiene la atribución de Claude Code (Co-Authored-By y pie del PR). Excepción: `CLAUDE.md` y `.claude/`, que son instrucciones para el agente.
