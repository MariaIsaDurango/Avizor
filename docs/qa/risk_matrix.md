# Matriz inicial de riesgos

**Estado:** inicial y cualitativa; pendiente de revisión con el equipo.

**Alcance:** riesgos de calidad, seguridad, privacidad, IA e inclusión identificados en los issues y en el estado actual del repositorio.

Esta matriz no sustituye un análisis de amenazas ni una evaluación de impacto en protección de datos (EIPD). La probabilidad no se ha medido: las etiquetas son estimaciones preliminares para ordenar trabajo, no resultados de pruebas.

## Escala

- **Probabilidad:** baja / media / alta, a revisar con evidencia y arquitectura.
- **Impacto:** moderado / alto / muy alto, considerando seguridad de la persona usuaria, privacidad y disponibilidad.
- **Prioridad inicial:** crítica / alta / media. Se revisa tras implementar controles y probarlos.
- **Estado:** pendiente hasta que exista evidencia verificable del control.

## Registro

| ID | Riesgo y escenario | Probabilidad inicial | Impacto | Prioridad | Controles y prueba de verificación | Responsable/estado |
|---|---|---:|---:|---:|---|---|
| R-01 | Un falso negativo clasifica un phishing, smishing o vishing como seguro y la persona sigue instrucciones fraudulentas. | Media | Muy alto | Crítica | Modelo BETO de tres clases desplegado: email recall 93,6 %; SMS SpamSpa recall de fraude 77,8 %; SMS recall de sospechosos 94 %. El conjunto de SMS reales contiene pocas estafas, por lo que la estimación es limitada. Mantener evaluación por canal, clase y nuevos datos representativos. | Modelo implementado y desplegado; riesgo residual alto/crítico. No se alcanza el objetivo propuesto de 95 % de recall en email ni se acredita rendimiento general en tráfico real. |
| R-02 | Falsos positivos bloquean mensajes legítimos o erosionan la confianza de la persona mayor. | Media | Alto | Alta | Email precision 94,4 % y SMS SpamSpa precision de fraude 70 % en la cuarta versión desplegada. En el conjunto sintético de SMS con enlaces, 1 de 69 mensajes legítimos fue clasificado como fraude; este resultado no sustituye una evaluación con SMS legítimos reales. Mantener medición de falsos positivos y revisión/desbloqueo accesible. | Métricas disponibles, pero falta una muestra representativa de SMS legítimos reales y validación de uso. Riesgo residual alto. |
| R-03 | Una instrucción maliciosa dentro del mensaje, fuente RAG o adjunto induce al agente a cambiar su veredicto o acciones. | Media | Muy alto | Crítica | Tests automatizados verifican que el texto de inyección se envía como dato JSON separado del prompt de sistema, que no puede elegir plantillas no permitidas y que se rechazan salidas inválidas o intentos de rebajar el riesgo rápido. Falta una evaluación adversarial amplia del agente integrado con fuentes RAG y adjuntos. | Controles y tests unitarios implementados; riesgo residual alto/crítico. La cobertura existente no acredita resistencia completa a prompt injection (#51). |
| R-04 | Mensaje, teléfono, adjunto, credencial o dato sensible aparece en base de datos, logs, telemetría o proveedor externo. | Media | Muy alto | Crítica | `applied=false` se rechaza con `422 CONTENT_NOT_ANONYMIZED`; HMAC-SHA256 y enmascarado tienen tests; los adjuntos guardan metadatos, no binarios. Hay extracción de texto de PDF y OCR de imágenes en servidor, con anonimización de IBAN/teléfonos antes del análisis. La anonimización `regex-v0` no elimina nombres ni enlaces. El agente puede enviar texto anonimizado y fragmentos de avisos a Groq. | Controles técnicos y tests implementados; no se garantiza anonimización completa. Revisión de logs, Groq, OpenSpam, transferencias, contratos y despliegue pendiente (#49, #52). Mantener OpenSpam desactivado hasta revisión de privacidad. |
| R-05 | Retención o purga incorrecta conserva contenido más tiempo del informado o elimina datos necesarios sin proceso definido. | Media | Alto | Alta | Purga implementada para texto, desbloqueos e indicadores; CI levanta PostgreSQL, aplica migraciones y ejecuta la suite backend. Revisar y aprobar plazos por finalidad, despliegue, backups y terceros. | Suite local con PostgreSQL 16: 412 passed, 1 warning y ningún test omitido; incluye el punto de entrada del job de purga. Aprobación de privacidad y verificación de despliegue/backups pendientes (#19, #49, #52). |
| R-06 | Autorización incorrecta permite acceso de tutor/sénior a datos o acciones de otra persona/dispositivo. | Media | Muy alto | Crítica | Hay pruebas de roles y aislamiento por recurso que verifican rechazos `403` y respuestas `404` para recursos ajenos/no existentes en análisis, alertas, pairing y desbloqueos. Completar revisión sistemática de todos los endpoints y permisos. | Controles y tests de API implementados; revisión integral de autorización pendiente (#50). |
| R-07 | Consentimiento ausente, no informado, no demostrable o atribuido indebidamente a un tutor/representante. | Media | Muy alto | Crítica | Describir finalidades y datos en lenguaje accesible; separar consentimientos cuando corresponda; permitir retirada; verificar autoridad de representación y no inferirla solo por la relación de tutor. | Producto + privacidad/legal; pendiente (#49). |
| R-08 | AccessibilityService, NotificationListenerService o CallScreeningService accede a más contenido del necesario o sorprende a la persona usuaria. | Media | Muy alto | Alta | Limitar eventos/datos/permisos; explicar activación y alcance; desactivar sin penalización; revisar políticas de Android/Google Play y probar en dispositivo. | Mobile/Android + QA; pendiente (#31, #32, #49). |
| R-09 | Rendimiento desigual o datos de evaluación no representativos generan protección insuficiente para idioma, canal o perfil de usuario. | Media | Alto | Alta | Documentar procedencia/licencia y composición de datos; métricas por subgrupos cuando sean éticas y tengan tamaño suficiente; informar incertidumbre y limitaciones. | ML + QA; pendiente (#33–#37). |
| R-10 | La persona confía excesivamente en el resultado, o no entiende por qué se bloqueó un mensaje ni cómo pedir ayuda. | Media | Alto | Alta | Mensajes claros, no alarmistas y accesibles; explicar límites; revisión humana y recuperación apropiada; pruebas de usabilidad/inclusión. | Producto + QA; pendiente. |
| R-11 | Una dependencia/servicio de IA o reputación comparte datos con terceros o fuera del EEE sin base y garantías comprobadas. | Media | Muy alto | Alta | Inventariar proveedores, datos, ubicación, subencargados, entrenamiento y conservación; evaluación contractual y de transferencias antes de enviar datos reales. | Privacidad + arquitectura; proveedores por decidir (#7). |
| R-12 | CI informa verde aunque omita suites que aún no existen, creando una falsa sensación de cobertura. | Alta | Alto | Alta | Hacer visible qué suites se ejecutaron y cuáles se omitieron; convertir requisitos de cobertura en puertas explícitas al implementarse los módulos; revisar CI junto con los tests. | Backend ejecuta migraciones y tests con PostgreSQL cuando hay tests (los hay actualmente); Mobile y ML se omiten si faltan su paquete/tests. El riesgo permanece hasta que el cambio de CI se integre y se verifique. |

## Tratamiento y revisión

1. Confirmar con cada responsable si el escenario aplica y quién implementa el control, sin asumir tareas asignadas a otros.
2. Convertir riesgos críticos/altos en requisitos y casos de prueba rastreables.
3. Registrar riesgo residual, evidencia, responsable y fecha de revisión cuando exista una mitigación.
4. Revisar esta matriz al decidir arquitectura/modelos, incorporar proveedores, habilitar funciones Android y antes de pilotos con personas reales.

## Fuentes de requisitos

- Issues del proyecto: [#7](https://github.com/MariaIsaDurango/Avizor/issues/7), [#19](https://github.com/MariaIsaDurango/Avizor/issues/19), [#31](https://github.com/MariaIsaDurango/Avizor/issues/31), [#32](https://github.com/MariaIsaDurango/Avizor/issues/32), [#48](https://github.com/MariaIsaDurango/Avizor/issues/48), [#49](https://github.com/MariaIsaDurango/Avizor/issues/49), [#50](https://github.com/MariaIsaDurango/Avizor/issues/50), [#51](https://github.com/MariaIsaDurango/Avizor/issues/51) y [#52](https://github.com/MariaIsaDurango/Avizor/issues/52).
- Para protección de datos y evaluación formal del tratamiento, véase [documentación legal inicial](../legal/rgpd_compliance.md).
