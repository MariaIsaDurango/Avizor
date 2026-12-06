# Arquitectura general de Avizor

**Estado:** refleja `dev` a 2 de diciembre de 2026. Detalle del RAG en
[rag_architecture.md](rag_architecture.md) y de la reputación en
[reputation_apis.md](reputation_apis.md).

## Componentes

```mermaid
flowchart LR
    subgraph Movil["App móvil (React Native + Expo, development build)"]
        S["Modo Sénior / Sénior Solo<br/>Android"]
        T["Modo Tutor<br/>Android e iOS"]
        N["Servicios nativos Kotlin<br/>Accessibility · NotificationListener<br/>CallScreening · Share"]
        N --> S
    end

    subgraph Railway["Railway"]
        API["Backend FastAPI<br/>/api/v1"]
        WEB["Portal web<br/>Jinja2 + Chart.js"]
        DB[("PostgreSQL")]
        VOL[("Volumen /data<br/>ChromaDB")]
        API --- WEB
        API --> DB
        API --> VOL
    end

    S -- "texto anonimizado<br/>o archivo (multipart)" --> API
    T -- "alertas, desbloqueos,<br/>accesibilidad" --> API
    API -- "push sin contenido privado" --> EXPO["Expo Push"]
    EXPO --> T
    API -- "texto anonimizado<br/>(solo análisis manual)" --> GROQ["Groq LLM"]
    API -- "correos de verificación" --> BREVO["Brevo"]
```

| Componente | Tecnología | Función |
|---|---|---|
| App Sénior | React Native, Expo (development build), Kotlin | Protección automática en Android, análisis manual y pantallas de aviso con plantillas fijas. |
| App Tutor | React Native, Expo | Vinculación, alertas, falsos positivos, desbloqueos y accesibilidad del Sénior. |
| Backend | FastAPI, Pydantic, SQLAlchemy, Alembic | API `/api/v1`, decisión de riesgo, anonimización en servidor y trabajos de purga. |
| Portal web | Jinja2, HTML/CSS/JS, Chart.js | Estadísticas agregadas, soporte, privacidad y descarga de la app. |
| Base de datos | PostgreSQL | Usuarios, dispositivos, análisis (sin texto original), alertas, consentimientos e indicadores. |
| Clasificador | BETO (ONNX int8) | Clasifica en `none`/`spam`/`fraud` → GREEN/AMBER/RED. Métricas: [finetune_3c_results.md](../../ml/reports/finetune_3c_results.md). |
| RAG | ChromaDB, E5, Groq | Contrasta el análisis manual con avisos de INCIBE, OSI y Banco de España. |

## Dos vías de análisis

| | Vía rápida | Vía manual con agente |
|---|---|---|
| Entrada | Protección automática, texto, enlace y teléfono | Archivos (PDF e imagen) que el Sénior reenvía |
| Pasos | Clasificador + reglas de URL + reputación | Extracción (pypdf/Tesseract) → anonimización → vía rápida → agente RAG |
| Cuándo corre el agente | Nunca | Solo si la vía rápida da AMBER o RED |
| Objetivo de tiempo | < 800 ms | < 15 s (si no llega, se queda la decisión rápida) |
| Respuesta | `Verdict` con `phase = fast` | `Verdict` con `phase = agent` y `evidence` de avisos oficiales |

El agente no puede cambiar el nivel de riesgo: el backend descarta su salida si no
coincide con la decisión rápida o si cita un aviso que no se recuperó.

## Privacidad en el flujo

1. **Móvil:** el texto se anonimiza en el dispositivo con `regex-v0` (IBAN,
   tarjetas, teléfonos, correos, DNI/NIE). El texto original no sale del móvil.
2. **Servidor (solo archivos):** el binario se procesa en memoria y se descarta.
   Al texto extraído se le aplican `regex-v0` y el NER de nombres
   ([ADR 0009](../decisions/0009-ner-nombres-servidor.md)).
3. **Base de datos:** `analyses` no guarda el texto original. El texto
   anonimizado va a `temp_content` con fecha de borrado según el riesgo.
4. **Teléfonos:** HMAC-SHA256 y versión enmascarada; el valor en claro se descarta.
5. **Push:** sin contenido del mensaje, solo plantillas fijas.
6. **Groq:** recibe solo texto anonimizado del análisis manual, tratado como dato
   no confiable (protección frente a prompt injection).
7. **Reputación:** PhishTank se consulta con una lista local. Los proveedores
   externos solo se activan con configuración expresa y nunca reciben URLs
   arbitrarias ni teléfonos.

## Endpoints

| Área | Endpoints |
|---|---|
| Autenticación | `POST /auth/register`, `/verify-email`, `/resend-verification`, `/login`, `/forgot-password`, `/reset-password`, `/change-password` · `GET/PATCH/DELETE /auth/me` |
| Vinculación | `POST /pairings`, `POST /pairings/redeem` |
| Consentimientos | `POST /consents`, `POST /consents/me/revoke`, `POST /consents/{id}/revoke` |
| Análisis | `POST /analyses`, `GET /analyses/{id}/verdict`, `GET /my-analyses` |
| Alertas | `GET /alerts`, `GET/PATCH /alerts/{id}` |
| Desbloqueos | `POST/GET /unlocks`, `GET/PATCH /unlocks/{id}` |
| Dispositivos | `POST /devices`, `DELETE /devices/{id}` |
| Sénior | `GET/DELETE /senior`, `GET /senior/me`, `PATCH /senior/accessibility`, `PATCH /senior/me/accessibility`, `PATCH /senior/phone`, `POST /senior/logout` |
| Indicadores y estadísticas | `POST /indicators`, `GET /stats/daily`, `/stats/summary`, `/stats/indicators` |

Todos cuelgan de `/api/v1`. Documentación interactiva en `/api/v1/docs`.

## Roles

| Rol | Quién | Puede |
|---|---|---|
| `senior` | Sénior vinculado a un Tutor | Enviar análisis y ver el aviso en pantalla. Su accesibilidad la decide el Tutor. |
| `senior_solo` | Sénior sin Tutor ([ADR 0006](../decisions/0006-senior-solo.md)) | Lo anterior, ver su historial y editar su accesibilidad. No puede desbloquear. |
| `guardian` | Tutor | Vincular, recibir alertas, revisar falsos positivos y aprobar desbloqueos. |
| `admin` | Equipo | Puede iniciar sesión. El MVP no tiene pantallas de administración: la tabla `cases` existe, pero sin endpoints. |

## Tablas

`users`, `devices`, `pairings`, `consents`, `analyses`, `analysis_attachments`,
`temp_content`, `alerts`, `unlocks`, `indicators`, `indicator_reports`, `cases`.

## Despliegue

- **Backend y portal:** un servicio en Railway (Docker). Despliega
  automáticamente desde la rama configurada. Guía: [railway.md](../deploy/railway.md).
- **ChromaDB:** volumen persistente `/data/chroma_db` (122 avisos oficiales).
- **APK:** GitHub Actions (`release.yml`) al crear una etiqueta `v*`.
- **CI:** backend, mobile (lint, tipos y tests unitarios), ML, RAG y validación del modelo ONNX en cada PR.

## Limitaciones conocidas del MVP

- La protección automática solo existe en Android (restricciones de iOS).
- La app no graba ni escucha llamadas: el vishing se evalúa solo por el número.
- No hay pruebas automáticas de interfaz móvil (Detox/Maestro) ni de carga; hay tests
  unitarios de los servicios móviles y pruebas manuales en Android.
- El recall de fraude en email es 93,6 %, por debajo del objetivo del 95 %.
