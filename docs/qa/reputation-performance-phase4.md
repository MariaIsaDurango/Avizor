# Fase 4 — Reputación, frescura del feed y diagnóstico de concurrencia

## Alcance

Esta fase añade **exclusivamente herramientas offline, tests y documentación**. No actualiza PhishTank, no activa proveedores externos, no cambia el clasificador, la política de riesgo, los presupuestos ni el backend, y no toca Railway o workflows.

## Estado encontrado en `dev` (`2e4d019`, 03/12/2026)

- `ReputationService` ejecuta proveedores en paralelo y comparte un presupuesto de **350 ms como máximo** (`Config.budget_ms`). Los resultados tardíos pasan a `unavailable`, motivo `deadline_exceeded`.
- `fast_path` obtiene clasificación base y reputación en paralelo; la reputación no sustituye automáticamente a la clasificación base.
- PhishTank utiliza un snapshot local `online-valid.json` válido **24 horas desde su mtime**, cargado por proceso. Si está caducado, devuelve `unavailable/stale_snapshot`. El feed no se renueva por sí solo.
- VirusTotal y Google Safe Browsing son opcionales, con activación explícita. Los planes, licencias y privacidad deben verificarse antes de uso real.
- Ya existen tests de límite temporal, fallos, paralelismo, cuotas, feed inválido y descarga manual autorizada en `rag/tests/test_issue42*`. Esta fase **no los duplica** deliberadamente.

## Comandos offline

Desde la raíz del repositorio:

```bash
PYTHONPATH=. python rag/scripts/audit_reputation_phase4.py feed \
  --path rag/data/reputation/online-valid.json
PYTHONPATH=. python rag/scripts/audit_reputation_phase4.py simulate \
  --samples 20 --concurrency 4 --budget-ms 100
PYTHONPATH=backend:. python -m pytest rag/tests/test_phase4_reputation_quality.py -q
```

La herramienta `feed` muestra **solo** estado, número de URLs utilizables y edad aproximada. Si el archivo no existe informa `missing`; no descarga nada. El ZIP de Git no incluye el feed local, de modo que no permite inferir la frescura real del feed de Railway. La fecha del archivo indica edad del snapshot, **no la fecha de verificación de cada URL en PhishTank**.

La herramienta `simulate` utiliza tres proveedores ficticios: uno responde positivo, otro lanza una excepción y otro tarda demasiado. Mide p50/p95/máximo de los chequeos **simulados** y comprueba la conservación de la clasificación base; no envía URLs, teléfonos ni mensajes reales. Los resultados pueden variar según el equipo y carga del sistema. **No representan** latencia de APIs reales, inferencia ML, app móvil, Railway ni p95 de extremo a extremo.

## Evidencias y límites

- Guardar como evidencia el JSON de `feed` (cuando exista localmente), indicando fecha, ruta examinada y entorno.
- Registrar resultados de `simulate`, versión/commit, sistema y valores `samples`, `concurrency`, `budget_ms`.
- Los informes `unavailable` son fallos de disponibilidad, no pruebas de ausencia de fraude.
- El presupuesto configurado **no constituye una garantía** de latencia con carga real o proveedores remotos.
- La concurrencia simulada no es una prueba de carga del servicio HTTP de producción.
- No ejecutar consultas reales o actualizar feeds para esta evaluación sin autorización, revisión de condiciones de uso y privacidad.

## Pendientes fuera del alcance

1. Verificar por los responsables la fecha y política de renovación del snapshot del entorno desplegado.
2. Medir tiempos de la aplicación de extremo a extremo con pruebas autorizadas de Android/backend y muestras suficientes.
3. Revisar privacidad, cuotas y licencias antes de activar proveedores externos.
4. Valorar con evidencia si hace falta automatizar renovación del feed, teniendo en cuenta sus condiciones de uso y posibles errores de disponibilidad.

## Resultados de la auditoría local — 03/12/2026

### Vigencia de PhishTank

- Archivo: `rag/data/reputation/online-valid.json`
- URLs utilizables: 43.538
- Antigüedad calculada: 359,546 horas
- Límite configurado: 24 horas
- Estado: `stale_or_future`

La copia local supera el límite de antigüedad configurado.

Este resultado se basa en la fecha de modificación del
archivo y no demuestra que la copia utilizada en Railway
presente el mismo estado.

No se ha actualizado ni modificado el feed durante la
auditoría.

### Simulación de concurrencia y fallos

Configuración:

- 20 análisis simulados.
- Concurrencia: 4.
- Presupuesto: 100 ms.
- Sin conexiones a servicios externos.

Resultados:

| Métrica | Valor |
|---|---:|
| P50 | 100,760 ms |
| P95 | 102,391 ms |
| Máximo | 102,531 ms |
| Resultado base conservado | 20/20 |
| Señal maliciosa | 20/20 |
| Fallo de proveedor | 20/20 |
| Plazo excedido | 20/20 |

La simulación demuestra que los escenarios probados
conservan el resultado base ante fallos y demoras.

No permite establecer la latencia real de Railway,
VirusTotal, Google Safe Browsing, PhishTank, la aplicación
móvil o el flujo completo de Avizor.

### Validación técnica

- 7 tests específicos de Fase 4 superados.
- 362 tests de RAG superados.
- Ruff sin errores.
- Sin modificaciones en código de producción.

### Conclusión

La Fase 4 incorpora cobertura de pruebas y herramientas
de diagnóstico para reputación, caducidad y concurrencia.

Se identifica una antigüedad superior al límite
configurado en la copia local de PhishTank. Su posible
impacto en producción no se ha verificado.

No se realizan cambios funcionales ni de configuración.