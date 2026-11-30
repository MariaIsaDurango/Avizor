# Avizor · Fase 2A/2B — cierre del código de mantenimiento

**Rama prevista:** `feat/rag-daily-knowledge-update` (base `fb2ec24`).
**Dependencia:** PR #219 (`780a9a2`) y los commits 2A (`85302c2`) y 2B (`fb2ec24`).
**Seguridad:** este parche **no crea variables de Railway, no despliega, no habilita automáticamente RAG y no altera datos de producción**.

## Automatización y límites reales

1. `.github/workflows/rag-daily-discovery.yml` programa descubrimiento a las 07:00 de Madrid (dos horarios UTC y filtro local para horario de verano). Se activa **solo cuando esté integrado en la rama predeterminada de GitHub**; GitHub no garantiza empezar al minuto exacto.
2. El proceso recupera avisos de INCIBE, OSI y Banco de España y puede intentar Policía Nacional únicamente si se aprueba expresamente la política de cookies. Un error o listado vacío **no borra** el último snapshot bueno. La cache de Actions puede caducar; **no** es historial persistente ni fuente de aprobación.
3. Nuevo `rag.scripts.discovery_review` genera `review-queue.json` con candidatos por URL y motivos de descubrimiento. Nunca incluye contenido completo ni concede aprobación. El reporte y la cola aparecen como **artefactos** del workflow.
4. Para texto íntegro, el equipo debe verificar permiso aplicable, descargar con los scrapers existentes en modo autorizado, verificar URL/hash/fecha/clasificación y **aprobar externamente cada versión**. `corpus_maintenance review` y `verify-approvals` ya realizan controles técnicos antes de indexar.
5. Nuevo `rag.scripts.approved_sync` ofrece **simulación por defecto**. Solo indexa con `--apply`, `--confirm`, fingerprint actual del mismo volumen y una ruta de copia de recuperación inexistente. Reutiliza el pipeline incremental de Fase 1 y el manifest aprobado del issue #41. Rechaza colecciones vacías/incompatibles, aprobaciones ausentes, fuentes falsas y diferencias de revisión E5.
6. `corpus_maintenance plan-expiry` prepara la retirada según fecha de publicación, no según la desaparición de enlaces. `apply-expiry` sigue siendo **manual, con fingerprint, límite de borrado y copia previa**. No hemos programado borrados sin revisión humana.

## Ejecución segura: primero en copia aislada de la colección

No ejecutes estos comandos en Railway antes de que el equipo identifique su volumen persistente, el procedimiento de backup/restauración y una ventana exclusiva de escritura. **Nunca uses `CHROMA_PATH` local para asumir que escribes en el volumen de Railway**.

```bash
# Diagnóstico sin modificar datos
PYTHONPATH=backend:. python -m rag.scripts.corpus_maintenance audit

# Revisión técnica de documentos nuevos. El JSON NO concede permisos.
PYTHONPATH=backend:. python -m rag.scripts.corpus_maintenance review \
  --input /secure/notices-fulltext.json --output /secure/review-queue.json

# Validación con el manifest realmente aprobado por el equipo
PYTHONPATH=backend:. python -m rag.scripts.corpus_maintenance verify-approvals \
  --input /secure/notices-fulltext.json --approvals /secure/approvals.json

# Simulación de ingesta; anota fingerprint y revisión obtenidos
PYTHONPATH=backend:. python -m rag.scripts.approved_sync \
  --input /secure/notices-fulltext.json --approvals /secure/approvals.json

# SOLO con autorización explícita, en el entorno dueño del volumen persistente:
# PYTHONPATH=backend:. python -m rag.scripts.approved_sync \
#   --input /secure/notices-fulltext.json --approvals /secure/approvals.json \
#   --expected-fingerprint FINGERPRINT_VERIFICADO \
#   --backup /secure/backups/official-YYYYMMDD.json \
#   --confirm INDEX_APPROVED_WITH_BACKUP --apply

# Plan de caducidad: NO borra nada
PYTHONPATH=backend:. python -m rag.scripts.corpus_maintenance plan-expiry \
  --plan /secure/plans/expiry.json
```

La copia JSON de recuperación contiene **documentos, metadatos y embeddings**: se crea con permisos 0600, debe quedar fuera de GitHub/artefactos públicos y custodiada según la política del proyecto. El proceso no es una transacción distribuida ni bloquea otros escritores: se requiere ventana de mantenimiento con una sola instancia de escritura y **ensayo de restauración previo**.

## Pendientes que ningún PR por sí solo puede resolver

- **Confirmación del despliegue actual** (`AVIZOR_RAG_ENABLED`, `CHROMA_PATH`, volumen persistente y auditoría del corpus de Railway). El corpus local de 43 URL/122 fragmentos no confirma el corpus de Railway.
- **Autorización jurídica y humana** de contenidos nuevos; no es seguro ni honesto crear autoaprobaciones legales.
- **Operación programada dentro del volumen de Railway**. Un runner de GitHub no comparte automáticamente el filesystem del contenedor: no se incluye un `cron` que finja actualizar producción. Antes de automatizar esa fase, el equipo deberá instalar un ejecutor autorizado junto al volumen o implementar un mecanismo seguro de sincronización, con exclusión mutua, versionado y rollback ensayado.
- Verificación de RSS/API/sitemap oficial del Banco de España: los índices actuales son múltiples, pero no se debe inventar un feed no verificado. El workflow detecta `failed_or_empty` y conserva el último snapshot bueno.
- No se habilita scraping policial con cookies por defecto ni indexación de sus textos sin permiso validado.

## Calidad

```bash
ruff check rag
ruff format --check rag/scripts/approved_sync.py rag/scripts/discovery_review.py \
  rag/tests/test_approved_sync.py rag/tests/test_discovery_review.py
PYTHONPATH=backend:. python -m pytest rag/tests -q -rs
```

**PR:** abrir de la rama de Fase 2 hacia `feat/rag-quality-automation-phase1` mientras #219 no esté integrado; o esperar a integrar #219 y abrir contra `dev`. **No fusionar durante las demos.**
