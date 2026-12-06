# Contrato Schemas: registro de cambios

El contrato v1.0.0 es el documento "Escudo Familiar — Contrato Schemas"
(4/11/2026), guardado fuera del repositorio. Este archivo recoge lo que cambió
después. La versión que expone la API va en la cabecera `X-Contract-Version` y
en `GET /api/v1/health`.

Reglas del propio contrato: MINOR = campos opcionales, rutas o valores de enum
nuevos; MAJOR = campos eliminados o renombrados (y `/api/v2`).

## 1.1.0 — 2026-12-06

**Compatibilidad:** ningún campo se elimina ni se renombra. Una excepción:
`POST /pairings` pide ahora `senior_display_name` (obligatorio), que en la
v1.0.0 no existía. Las dos apps ya lo envían, así que no afecta a ningún
cliente real; según las reglas sería MAJOR, y se deja como MINOR porque no hay
clientes de la v1.0.0 fuera del equipo.

### Endpoints nuevos

La v1.0.0 definía 9 endpoints. Se añaden:

| Área | Endpoints | PR / issue |
|---|---|---|
| Cuenta | `POST /auth/register`, `/verify-email`, `/resend-verification`, `/login`, `/forgot-password`, `/reset-password`, `/change-password` · `GET/PATCH /auth/me` | — |
| Borrado de cuenta (RGPD) | `DELETE /auth/me` (pide la contraseña) | #194 |
| Consentimientos | `POST /consents/me/revoke`, `POST /consents/{id}/revoke` | #184 |
| Análisis | `GET /my-analyses` (historial del Sénior Solo) | #174 |
| Alertas | `GET /alerts/{id}` | — |
| Desbloqueos | `GET /unlocks`, `GET /unlocks/{id}` | — |
| Dispositivos | `POST /devices`, `DELETE /devices/{id}` | — |
| Sénior | `GET /senior`, `DELETE /senior`, `GET /senior/me`, `PATCH /senior/accessibility`, `PATCH /senior/me/accessibility`, `PATCH /senior/phone`, `POST /senior/logout` | #215 y otros |
| Indicadores | `POST /indicators` (reporte manual de un número o enlace) | #170 |
| Portal | `GET /stats/daily`, `/stats/summary`, `/stats/indicators` | — |

Lista completa y roles: [overview.md](../architecture/overview.md).

### Schemas

- **`Verdict.evidence`** (lista, máximo 4, por defecto `[]`): solo avisos
  oficiales `{"type": "official_notice", "source", "url"}` que encontró el
  agente RAG. Sigue sin texto libre: el Sénior no recibe explicaciones (#213).
- **`POST /pairings`**: `senior_display_name` (obligatorio, solo el nombre) y
  los opcionales `senior_accessibility_profile` y `guardian_phone`.
- **`POST /auth/register`**: `role` (`guardian` por defecto o `senior_solo`),
  `device` y `accessibility_profile`, estos dos solo con `senior_solo` (#215).
- **`AccessibilityProfile`**: `color_blindness`, `low_vision`, `blindness`,
  `hearing_impairment`. Rechaza campos desconocidos (dato de salud).

### Enums y errores

- `user_role`: nuevo valor **`senior_solo`**, Sénior sin Tutor (ADR 0006).
- Código de error nuevo **`UNREADABLE_CONTENT`** (422): ningún adjunto aportó
  texto legible (ADR 0007, #206).

### Comportamiento

- Reenvío manual verde: plantilla **`LOOKS_SAFE`** en lugar de
  `UNSURE_CALL_FAMILY` (el contrato ya permitía las dos). Los teléfonos sin
  reportes siguen con `UNSURE_CALL_FAMILY` (#214).
- Duración del token según el rol: Sénior y Sénior Solo 180 días, Tutor 30
  días, admin 60 minutos. Cambiar la contraseña invalida las sesiones (#231).
- `DELETE /senior` borra las alertas de ese Tutor sobre ese Sénior (#231).
- Anonimización en servidor (solo archivos): nombres de personas con NER y
  tratamientos encadenados, e IBAN o números partidos en dos líneas
  (ADR 0009, #193, #223). `regex-v0` del móvil no cambia.

### Modelo de datos

Migraciones `0002` a `0011` (todas añaden; ninguna elimina columnas):

| Migración | Cambio |
|---|---|
| 0002 | `pairings.senior_display_name` |
| 0003 | `analyses.final` (veredicto provisional del reenvío manual) |
| 0004 | verificación del correo del Tutor |
| 0005 | perfil de accesibilidad del Sénior |
| 0006 | `pairings.guardian_phone` |
| 0007 | `users.token_version` |
| 0008 | `users.phone` |
| 0009 | valor `senior_solo` en `user_role` |
| 0010 | tabla `indicator_reports` (un reporte por dispositivo e indicador) |
| 0011 | `analyses.official_evidence` |
