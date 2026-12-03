# Limitaciones de rendimiento del MVP — Avizor

**Revisión documental:** 03/12/2026. **Ámbito:** backend, clasificación ML, reputación y RAG. No se realizan pruebas nuevas sobre Android ni se modifica código funcional. Las evidencias de Fase 4 se incorporan como parte de la documentación de QA. Comprobar que su PR esté integrado antes de fusionar este complemento.

## Resumen ejecutivo

Avizor dispone de límites de ejecución y mecanismos de degradación controlada, pero **los objetivos arquitectónicos no equivalen a un SLA ni a percentiles p95 de producción**. Los tests locales comprueban funciones concretas con datos simulados y, en ocasiones, bases de datos de prueba. No se ha presentado una campaña representativa de carga extremo a extremo en Railway con proveedores remotos y dispositivo móvil.

| Recorrido o componente | Objetivo/límite documentado | Evidencia actual | Qué no demuestra |
|---|---|---|---|
| Vía rápida | Objetivo **< 800 ms** (`docs/architecture/overview.md`) | Tests del puente/endpoint de reputación con dependencias simuladas y casos locales por debajo del objetivo (`docs/architecture/reputation_apis.md`) | p95 real bajo carga, red móvil y latencia de Railway |
| Reputación | Presupuesto máximo de **350 ms** en `rag/src/reputation/config.py`, con tareas concurrentes (`rag/src/reputation/service.py`) | Tests de timeout, caída, paralelismo, aislamiento y `deadline_exceeded` | Tiempo total real de las peticiones HTTP ni éxito/actualización de proveedores externos |
| ML — modelo ONNX int8 seleccionado | Latencia CPU reportada **35 ms por mensaje**, en la medición del modelo (informe ML) | `ml/reports/finetune_3c_results.md` | Latencia del endpoint ni p95/p99 de inferencia real con concurrencia |
| Análisis manual con RAG | Objetivo **< 15 s**, con fallback rápido (`docs/architecture/overview.md`) | Tests del grafo/selección y validaciones deterministas de Fase 3 | p95 con Groq real, variabilidad de red, indexación y carga de producción |
| Feed de PhishTank | Antigüedad admitida **24 h** desde mtime local según documentación de Fase 4 | Auditoría local: **359,546 h** y **43.538 URL utilizables** | Vigencia efectiva del feed alojado en Railway ni verificación individual de cada URL |

## Evidencias cuantitativas de rendimiento

### Fase 4: simulación offline de fallos y concurrencia

Comando utilizado desde la raíz del proyecto (ejecución local comunicada):

```bash
PYTHONPATH=backend:. python rag/scripts/audit_reputation_phase4.py \
  --output /tmp/avizor-phase4-performance.json \
  simulate --samples 20 --concurrency 4 --budget-ms 100
```

| Parámetro o resultado | Valor |
|---|---:|
| Análisis simulados | 20 |
| Concurrencia | 4 |
| Presupuesto configurado | 100 ms |
| p50 | 100,760 ms |
| p95 | 102,391 ms |
| Máximo | 102,531 ms |
| Clasificación base conservada | 20/20 |
| Señal `malicious` | 20/20 |
| Señal `provider_failed` | 20/20 |
| Señal `deadline_exceeded` | 20/20 |

La prueba utiliza **tres proveedores ficticios** (positivo, error y demora), no los servicios externos reales. Los tres recuentos se observan en cada análisis del escenario; no representan una distribución estadística de fallos reales. El exceso de ~2,5 ms sobre el presupuesto en el máximo se observa en el simulador, pero no autoriza a concluir incumplimiento del sistema desplegado. No es una prueba de concurrencia de usuarios HTTP y **no se puede comparar su p95 con el objetivo total de 800 ms**.

### Fase 4: antigüedad del feed de reputación

Comando local:

```bash
PYTHONPATH=backend:. python rag/scripts/audit_reputation_phase4.py \
  --output /tmp/avizor-phase4-feed.json feed
```

Resultado: `status=stale_or_future`, `usable_urls=43538`, `age_hours=359.546`, `max_age_hours=24.0` en `rag/data/reputation/online-valid.json` **local**. La auditoría examina la fecha del archivo; no consulta PhishTank ni se conecta a Railway. Un `unavailable/stale_snapshot` debe entenderse como **falta de señal actual**, no como una validación de seguridad de la URL.

### Resultados anteriores y otras mediciones

- `docs/architecture/reputation_apis.md` contiene mediciones puntuales de proveedores del 18/11/2026 (PhishTank local 0,54 ms; varios proveedores remotos agotaron el presupuesto rápido alrededor de 351–353 ms). Son tiempos de una prueba individual, **no percentiles bajo carga**.
- `ml/reports/finetune_3c_results.md` identifica la versión ONNX int8 `beto-3c-20261123-onnx-int8`, 111 MB y 35 ms por mensaje en CPU en su evaluación. Son valores del modelo, no una medición conjunta con OCR, red, base de datos o reputación.
- La persona responsable ejecutó **7 tests nuevos de Fase 4** y la suite **362 passed** de `rag/tests`; Ruff sin errores. Los tests no permiten inferir el rendimiento real de Railway.

## Limitaciones y riesgos residuales

1. **Representatividad:** faltan series suficientes de solicitudes por canal, tamaño de mensaje, tipo de amenaza, carga y horas de uso. No hay p50/p95/p99 representativos del MVP completo.
2. **Proveedores:** VirusTotal, Google Safe Browsing, PhishTank y Groq pueden tener cuotas, variabilidad, fallos y restricciones contractuales. Los adaptadores opcionales no implican que estén activos en el despliegue.
3. **Vigencia de señales:** el feed local de PhishTank supera las 24 horas; no está comprobado el estado de Railway. La degradación no debe traducirse en «sin fraude».
4. **RAG:** la corrección estructural de referencias no implica pertinencia semántica. En Fase 3 se reprodujo aceptación de una fuente oficial no pertinente si un selector simulado la elegía; no hay una evaluación de Groq real representativa.
5. **Infraestructura:** no se dispone aquí de mediciones verificadas de arranque en frío, memoria/cpu, persistencia de ChromaDB, saturación de PostgreSQL, OCR ni costes por concurrencia en Railway.
6. **Experiencia de usuario:** no se dispone aquí de medidas end-to-end del dispositivo Android, conectividad móvil, renderizado o accesibilidad. Estos puntos corresponden al equipo de móvil y QA; no forman parte del alcance de este PR documental.

## Qué conviene comunicar en la defensa

> El MVP dispone de mecanismos de timeout, ejecución concurrente y conservación del resultado base cuando fallan señales externas. Las pruebas offline verifican esos comportamientos, pero **no se ha acreditado un p95 real extremo a extremo en producción**. La Fase 4 encontró una copia **local** de PhishTank fuera de la ventana de frescura; su estado en Railway no se ha verificado.

No convertir los tiempos **35 ms** de inferencia, **100–102 ms** del simulador o **350 ms** de reputación en el «tiempo de respuesta de Avizor», porque corresponden a conceptos y entornos distintos.

## Verificaciones pendientes (fuera de este PR)

- Medición autorizada del endpoint completo sobre el entorno que determine el equipo, con datos sintéticos, número de muestras suficiente y p50/p95/p99 por recorrido.
- Inventario de activación de proveedores y presupuesto efectivo en el entorno desplegado; revisión de cuotas y privacidad.
- Comprobación por los responsables de la actualización, fecha y procedencia del feed de PhishTank en Railway.
- Si el equipo desea medir Android, ejecutar un protocolo separado bajo responsabilidad de móvil/QA; no se incluye aquí.

## Referencias internas

- `docs/architecture/overview.md`
- `docs/architecture/reputation_apis.md`
- `docs/architecture/rag_architecture.md`
- `docs/qa/rag-maintenance-phase3.md`
- `docs/qa/reputation-performance-phase4.md` (Fase 4)
- `ml/reports/finetune_3c_results.md`
- `rag/src/reputation/config.py` y `rag/src/reputation/service.py`
- `rag/tests/test_phase4_reputation_quality.py`

**Estado:** limitaciones documentadas; sin cambio de funcionalidades, API, modelos, umbrales, Android ni despliegue.
