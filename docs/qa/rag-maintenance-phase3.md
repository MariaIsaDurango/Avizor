# Avizor — Fase 3 de calidad RAG (base `dev` del 03-12-2026)

**Estado:** propuesta de pruebas y herramientas de diagnóstico *offline*. Sin cambios de lógica de producción. **No se modifica** `backend/app`, `mobile/src`, el modelo, las reglas `regex-v0`, `rag/src`, Dockerfile, Railway, ChromaDB ni ningún workflow.

## Qué incluye

1. `rag/scripts/audit_log_privacy.py`: búsqueda estática de posibles variables sensibles en llamadas directas de logging Python. No imprime mensajes, registros ni valores. Un hallazgo es una hipótesis para revisión, no una filtración probada. Tampoco detecta todas las posibles filtraciones.
2. `rag/scripts/evaluate_retrieval_threshold.py`: análisis de candidatos previamente recuperados y **etiquetados de forma independiente** con `query_id,distance,relevant`. Incluye métricas **por documento** (`candidate_precision`) además de métricas por consulta. **No recomienda ni cambia el umbral** (`0.35` en `rag/src/agent/retriever.py`).
3. `rag/scripts/compare_corpus_audits.py`: compara **dos informes JSON generados independientemente**; no se conecta a Railway ni abre ChromaDB.
4. `rag/tests/test_phase3_quality.py`: pruebas deterministas de las herramientas anteriores.
5. `rag/tests/test_phase3_poisoned_notices.py`: pruebas sintéticas sobre el contrato de salida, la preservación del riesgo y las referencias ante un **aviso recuperado que contiene instrucciones hostiles**.

> Limitación importante: estas pruebas verifican restricciones deterministas del código, **no** demuestran que un LLM externo siempre ignorará instrucciones maliciosas, elegirá las fuentes correctas o clasificará correctamente una estafa. La evaluación semántica y las pruebas adversariales del LLM requieren una batería independiente, permisos y documentación de resultados.

## Pruebas sin servicios externos

Desde la raíz de Avizor, en la rama creada para Fase 3:

```bash
PYTHONPATH=backend:. python -m pytest rag/tests/test_phase3_quality.py rag/tests/test_phase3_poisoned_notices.py -q
```

Con el entorno de desarrollo completo también puede ejecutarse el conjunto RAG:

```bash
PYTHONPATH=backend:. python -m pytest rag/tests -q -rs
ruff check rag
```

El workflow existente `RAG quality` ya ejecuta `ruff check rag` y `pytest rag/tests`; **no se modifica**. Sus reglas de formato explícitas no incluyen los nuevos archivos; eso no sustituye una revisión de estilo.

## Auditoría estática de privacidad en los logs

```bash
PYTHONPATH=backend:. python -m rag.scripts.audit_log_privacy \
  --root . --output /tmp/avizor-phase3-log-triage.json
```

Inspeccionar hallazgos con los propietarios de los módulos. No exportar registros reales ni información personal. El informe contiene rutas, números de línea y categorías, pero no contenido. Inspección complementaria requerida para móviles, excepciones de terceros, proxies y producción.

## Evaluación independiente de relevancia

En una exploración anterior se mencionaron **18 consultas y 333 candidatos**, pero el conjunto completo no se adjunta a este PR y no es reproducible con los archivos incluidos. La evaluación local documentada en esta fase utiliza **3 consultas y 15 fragmentos**, con etiquetas propuestas mediante revisión asistida. Para una evaluación representativa, un revisor debe decidir `relevant=1` o `0` mediante evidencia textual, nunca a partir de la distancia; hay que incluir consultas sin evidencia válida y documentar desacuerdos. La revisión asistida previa de Q01–Q03 tampoco sustituye un etiquetado humano ciego.

```bash
PYTHONPATH=backend:. python -m rag.scripts.evaluate_retrieval_threshold \
  --labels /tmp/avizor-candidatos-validados.csv \
  --output /tmp/avizor-phase3-thresholds.json
```

Las métricas distinguen:

- `candidate_precision`: proporción de documentos relevantes **entre todos los aceptados**. Si se aceptan 1 relevante y 9 irrelevantes, es 0,10.
- `candidate_recall_within_labeled_pool`: proporción de relevantes aceptados **entre los relevantes que ya están en el CSV**. No representa el recall sobre el universo de avisos.
- `query_recall`: fracción de consultas con alguna evidencia válida en el CSV que tienen al menos un candidato válido aceptado.
- `no_match_rejection_rate`: proporción de consultas sin evidencia válida para las que se rechazan todos los candidatos.
- `query_success_proxy`: éxito de consultas positivas frente a falsos positivos en consultas sin respuesta. **No equivale a precisión documental**.

El CSV debe contener candidatos tanto por encima como por debajo de los umbrales investigados. Una muestra generada solo con los cinco resultados finales puede sesgar la conclusión. No cambiar el recuperador con estos resultados antes de la revisión del equipo.

## Comparación entre corpus local y desplegado

El **`dev` proporcionado NO contiene** `rag/scripts/corpus_maintenance.py` (permanece pendiente de integración en Fase 2 / PR #220). Este parche **no crea** un mecanismo alternativo que acceda a Railway ni escribe en la base. El comparador se puede usar cuando las personas responsables proporcionen **dos informes de inventario equivalentes**, producidos de forma independiente y autorizada:

```bash
PYTHONPATH=backend:. python -m rag.scripts.compare_corpus_audits \
  --local /tmp/avizor-local-audit.json \
  --remote /tmp/avizor-railway-audit.json
```

Campos requeridos: `chunks`, `distinct_urls`, `chunks_per_source`, `fingerprint`, `embedding_revision`. Los valores idénticos no prueban conectividad del backend, persistencia del volumen, legitimidad de los documentos ni coincidencia del texto original. **No tocar el volumen Chroma de Railway ni sus variables antes de la demo.**

## Despliegue, privacidad y coordinación

- **No** hay scraping programado, cookies de Policía, descargas externas ni credenciales.
- Se utilizó un instalador local para preparar los archivos de Fase 3. Dicho instalador no forma parte de este PR ni se ejecuta en producción.
- Para preservar la antigua Fase 3 en `stash@{0}`, no ejecutar `git stash pop` ni modificar sus otros `stash`.
- Abrir una rama **desde `origin/dev` actualizado** y crear un PR independiente de la Fase 2; no se debe fusionar nada en `dev` sin la revisión y aprobación del equipo.
## Resultados de la auditoría local — 03/12/2026

### 1. Privacidad de logs

Se analizaron estáticamente 119 archivos Python:
81 de backend/app y 38 de rag/src.

Se identificaron cinco posibles puntos de exposición:

- Cuatro llamadas registran únicamente nombres de clases,
  tipos de excepción o nombres de módulos.
- Una llamada, en LogEmailSender, registra destinatario,
  asunto y cuerpo completo del correo.

El equipo confirmó que el despliegue actual utiliza Brevo.
No se ha verificado directamente la configuración de Railway.

Riesgo residual: MAIL_PROVIDER tiene como valor predeterminado
"log". Debe valorarse una protección frente a configuraciones
incorrectas en futuros despliegues.

La auditoría no inspeccionó logs reales, servicios externos
ni registros de infraestructura.

### 2. Relevancia de evidencias RAG

Se evaluaron tres consultas y quince fragmentos recuperados
de la colección local official_notices.

Corpus local:
- 122 fragmentos.
- 43 URL distintas.
- Fuentes: INCIBE, OSI y Banco de España.

Clasificación estricta de los quince fragmentos:
- 4 directamente pertinentes.
- 6 contextuales.
- 5 no pertinentes.

Precisión estricta provisional: 26,7 %.

Los umbrales entre 0,20 y 0,50 produjeron idénticos
resultados en esta muestra, porque todas las distancias
eran inferiores a 0,20.

Los resultados no representan la precisión general del RAG.
Las etiquetas proceden de una revisión asistida y requieren
validación humana independiente.

### 3. Reordenación contextual

El reordenador modificó el orden de los documentos en dos
de las tres consultas, pero no descartó ninguno.

Se observaron varios fragmentos pertenecientes a las mismas
publicaciones oficiales. La construcción final de evidencias
elimina referencias duplicadas por fuente y URL.

### 4. Validación semántica

Se reprodujo que un aviso oficial sobre la estafa del familiar
en apuros puede incorporarse como evidencia para una consulta
sobre un paquete retenido, cuando el selector lo elige.

La prueba se realizó sin Groq ni Railway.

Se incorporaron dos pruebas de caracterización:
- Validación mediante output_from_selection().
- Integración mediante build_graph() con selector simulado.

Ambas documentan el comportamiento actual, no el comportamiento
deseado. No demuestran que Groq seleccione habitualmente
referencias incorrectas.

### 5. Validación técnica

- Tests específicos de Fase 3: 17 superados.
- Suite completa de RAG: 355 superados.
- Ruff: sin errores.
- Código de producción: sin modificaciones en esta fase.

### 6. Trabajo pendiente

1. Ampliar la evaluación con consultas sin evidencia pertinente.
2. Obtener etiquetas de relevancia validadas independientemente.
3. Evaluar la selección real de Groq con ejemplos ficticios.
4. Valorar una comprobación adicional de pertinencia antes
   de publicar referencias oficiales.
5. Revisar la configuración predeterminada del emisor de correo.

### Pruebas adicionales de ausencia de evidencias

Se añadieron dos pruebas de integración:

- Cuando el recuperador no devuelve avisos, el grafo no invoca
  el selector ni genera una respuesta enriquecida.
- Cuando el selector devuelve `references=[-1]`, la selección
  se rechaza y no se incorpora una referencia oficial.

Ambas pruebas se ejecutaron con componentes simulados,
sin llamadas a Groq ni a Railway.

Estos resultados validan el tratamiento de la ausencia de
evidencias y de la abstención explícita. No demuestran que
el modelo identifique siempre las noticias poco pertinentes.
