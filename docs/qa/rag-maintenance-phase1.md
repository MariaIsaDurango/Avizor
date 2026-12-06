# Avizor RAG — fase 1 (30-11-2026)

Base: `dev` commit `8f6d0ec`. Esta entrega **no** modifica las APIs, móvil, migraciones, agente ni el flujo de aprobaciones oficial.

## CI
Workflow `.github/workflows/rag-ci.yml`: Ruff + pytest `rag/tests` en PR/push y manual. Sin claves ni llamadas a Groq; los casos que requieren modelos descargados dependen de sus mecanismos de omisión. Revisar resultados en GitHub Actions antes de fusionar.

## Embeddings
La ingesta compara IDs, textos completos y metadatos de todos los fragmentos **antes** de llamar a E5. La revisión de embedding se comprueba al abrir `ChromaStore`. Si faltan fragmentos, cambia la huella o cambian los metadatos, vuelve a calcular y reemplaza. Nuevo contador `unchanged`; nunca se borran avisos por un scraping parcial.

## Confianza interna (no visible al usuario)
`PYTHONPATH=. python -m rag.scripts.evaluate_confidence --input /ruta/casos_etiquetados.jsonl --output /ruta/metricas.json`
Formato por línea JSON: `{"confidence":0.9,"predicted":"red","actual":"red"}`. `confidence` se interpreta como probabilidad de **acierto de la clase predicha**, no de que el mensaje sea fraudulento. ECE y Brier se calculan sobre acierto/fallo. **No se ha demostrado calibración** hasta disponer de muestras representativas con etiquetas humanas independientes (idealmente centenares y desgloses por amenazas). El umbral 100 es un aviso de muestra pequeña, no una garantía de representatividad. No exportar contenido personal al reporte.

## Pendiente expresamente (NO automatizado ni verificado)
- Actualización diaria de fuentes oficiales a las 07:00 de Madrid (DST); respetar robots, derechos, límites y errores.
- Revisión humana y aprobación de URL/hash exactos; nunca autoaprobar ni autoindexar texto sin autorización legal.
- Sincronización/volumen compartido de ChromaDB con Railway (GitHub Actions no tiene acceso automático a ese disco).
- Retirada programada de documentos >24 meses con salvaguarda ante extracciones parciales.
- Evaluación empírica del umbral `0.35` con consultas etiquetadas.
- Auditoría de logs reales y pruebas controladas bajo carga de proveedores externos (respetar cuotas y TOS).
- Renovación periódica autorizada del feed PhishTank y transporte seguro al entorno donde se usa.

No activar las tareas anteriores sin definir transporte, permisos, secretos, responsable de aprobación y plan de reversión.
