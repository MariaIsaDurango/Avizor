# Informe ético e inclusivo — Avizor

**Versión:** 1.0 — entrega académica MVP  
**Fecha:** 2026-12-01  
**Equipo:** MaríaJosé Alvarez, María Isabel Durango, María Roldán, Laura Silva, José Gregorio 
**Estado:** completado para revisión del equipo y entrega académica. No sustituye asesoramiento jurídico ni una evaluación con personas usuarias reales.

---

## 1. Descripción del sistema y población

Avizor es una aplicación móvil (Android) que analiza mensajes, SMS, llamadas y correos electrónicos para identificar posibles intentos de fraude dirigidos a personas mayores. Opera en dos modos:

- **Modo sénior vinculado:** la persona mayor usa la app y un familiar o cuidador (tutor) recibe alertas y puede aprobar desbloqueos.
- **Modo sénior autónomo (`senior_solo`):** la persona mayor usa la app sin tutor, con análisis y notificaciones propias.

**Población prevista:** personas mayores usuarias del modo sénior y sus tutores, según el diseño del proyecto. La edad no implica por sí sola incapacidad ni autoriza a un tercero a actuar en su nombre.

---

## 2. Riesgos éticos identificados y estado de las salvaguardas

| Tema | Riesgo | Salvaguarda | Estado |
|---|---|---|---|
| Autonomía | El tutor o el bloqueo automático sustituye la decisión de la persona mayor. | El sénior puede siempre desestimar la alerta (botón "Estoy protegido/a, gracias" en BlockScreen). Los desbloqueos los solicita el sénior; el tutor solo aprueba o deniega. | Implementado |
| Consentimiento y dignidad | La interfaz presupone incapacidad por edad o presiona a aceptar vigilancia. | Pantalla de consentimiento explícita, revocable y en lenguaje accesible. El modo `senior_solo` permite usar la app sin tutor. No se infiere incapacidad por edad. | Implementado |
| Errores de IA | Falso negativo expone a una estafa; falso positivo bloquea una comunicación legítima y genera ansiedad. | Sistema de desbloqueo con aprobación del tutor (caducidad 24 h). Métricas monitorizadas (recall email 92,7 %; recall SMS sospechosos 91 %). Las alertas usan lenguaje de posibilidad, no de certeza. | Implementado (mejora de recall pendiente) |
| Sesgo y representatividad | El sistema funciona peor según lenguaje, región, canal, discapacidad o familiaridad digital. | Datasets documentados con procedencia y limitaciones. Evaluación por canal separada (email vs. SMS). Análisis por subgrupos pendiente por tamaño insuficiente de datos. | Parcialmente implementado |
| Opacidad | La persona no sabe por qué se inspeccionan notificaciones o qué datos llegan al servidor. | Pantalla de consentimiento describe permisos, finalidad y alcance. Los servicios de accesibilidad y notificación se pueden desactivar sin penalización. | Implementado |
| Dependencia excesiva | La app se presenta como garantía de seguridad o induce a obedecer el resultado. | Los mensajes de alerta incluyen recomendación de verificar por canales independientes. La app no bloquea llamadas ni elimina mensajes. El sistema no puede usarse como único canal en situaciones urgentes. | Implementado |
| Accesibilidad Android | El acceso a contenido de pantalla o llamadas supera lo necesario o no es comprensible. | `AccessibilityService` limitado a Gmail y Outlook; `NotificationListenerService` limitado a SMS y llamadas perdidas. No se leen contraseñas, datos bancarios ni otras apps. Permisos explicados en onboarding. | Implementado |
| Protección de datos | El mensaje analizado o el número de teléfono se revela a tutores, logs o terceros. | Anonimización en origen (NER regex-v0 en el móvil). Backend rechaza datos no anonimizados (HTTP 422). Teléfonos almacenados solo como HMAC-SHA256 y valor enmascarado. Texto temporal purgado según nivel de riesgo. | Implementado |

---

## 3. Decisiones tomadas sobre las preguntas abiertas

### 3.1 ¿Qué hace Avizor automáticamente y qué requiere confirmación?

**Automático** (sin intervención del usuario):
- Clasificar mensajes, SMS y correos en verde / ámbar / rojo
- Enviar notificación push al sénior ante resultado ámbar o rojo
- Mostrar BlockScreen y navegar a ella ante resultado rojo

**Requiere confirmación del sénior:**
- Enviar un mensaje o archivo para análisis manual
- Solicitar el desbloqueo de un mensaje bloqueado

**Requiere confirmación del tutor:**
- Aprobar o denegar una solicitud de desbloqueo (caduca en 24 h)

**Lo que Avizor nunca hace:**
- Bloquear llamadas o eliminar mensajes
- Acceder a contraseñas, datos bancarios ni otras aplicaciones
- Tomar decisiones financieras o legales
- Garantizar que un mensaje es seguro

### 3.2 ¿Qué explicación recibe la persona ante cada veredicto?

| Resultado | Sénior ve | Tutor ve |
|---|---|---|
| Verde | Pantalla LOOKS_SAFE con mensaje tranquilizador | Alerta con nivel de riesgo, tipo de amenaza y evidencias |
| Ámbar | Notificación push con consejo concreto según plantilla | Alerta con nivel, tipo y explicación |
| Rojo | BlockScreen con instrucción clara (ej. "No hagas clic en ningún enlace") + notificación | Alerta con nivel, tipo, explicación (hasta 1000 caracteres) y hasta 5 evidencias de fuentes oficiales |

Los mensajes de alerta priorizan la acción clara sobre la incertidumbre: algunas plantillas usan lenguaje directo ("Este mensaje es falso", "Esto es un fraude") para reforzar la urgencia; otras usan lenguaje de posibilidad ("Esta llamada puede ser una estafa"). En todos los casos el sistema incluye un paso de desbloqueo que permite al sénior cuestionar el veredicto.

### 3.3 ¿Qué datos ve el tutor y cuáles permanecen privados para el sénior?

El tutor recibe: nivel de riesgo, tipo de amenaza, plantilla de bloqueo, explicación textual y referencias a avisos oficiales (INCIBE, OSI, Banco de España).

El tutor **no** recibe: el texto original del mensaje, el número de teléfono en claro, el contenido de adjuntos ni metadatos de localización.

### 3.4 ¿Cómo se gestiona el desacuerdo entre sénior y tutor?

El sénior puede desestimar cualquier alerta pulsando "Estoy protegido/a, gracias" y continuar con normalidad. El sistema incluye en el backend una API de solicitudes de desbloqueo (estados `pending_guardian`, `approved`, `rejected`, `expired`, caducidad de 24 h), pero la pantalla de solicitud desde el lado sénior no está implementada en el MVP. El tutor recibe alertas y puede gestionarlas desde su panel. La relación de tutor no equivale a representación legal: el sistema no verifica tutela jurídica formal.

### 3.5 ¿Qué diversidad cubre el sistema?

| Dimensión | Cobertura actual | Limitación conocida |
|---|---|---|
| Idioma | Español castellano | No cubre catalán, euskera, gallego ni otras lenguas |
| Accesibilidad visual | Modo daltónico, texto grande, compatibilidad TalkBack | No evaluado con usuarios reales |
| Accesibilidad auditiva | Vibración al recibir notificación si hay discapacidad auditiva | No evaluado con usuarios reales |
| Canal | Email (Gmail, Outlook), SMS, llamadas perdidas, contenido compartido | No cubre WhatsApp, Telegram ni otras apps de mensajería |
| Dispositivo | Android 7.0 o superior | No disponible en iOS |
| Región | España | Fraudes de otras geografías pueden no estar en el corpus RAG |

---

## 4. Límites explícitos del sistema

Avizor **no debe usarse** en los siguientes casos:

1. Como única medida de seguridad ante fraudes — siempre debe complementarse con verificación humana
2. Como canal de emergencia — ante situaciones urgentes, llamar al 112 o a un familiar directamente
3. Para tomar decisiones financieras o legales basadas exclusivamente en el veredicto de la app
4. Con mensajes en idiomas distintos al español castellano — el rendimiento no ha sido evaluado
5. Para vigilar a una persona sin su conocimiento y consentimiento

---

## 5. Métricas de calidad y honestidad sobre limitaciones

### Modelo de clasificación (BETO fine-tuneado, versión `beto-3c-20261121`)

| Métrica | Resultado | Objetivo | Observación |
|---|---|---|---|
| Email: recall de fraude | 92,7 % | ≥ 95 % | **No cumplido.** Con ~200 mensajes de test, la diferencia es 1 mensaje. |
| Email: precisión de fraude | 95,3 % | — | Cumplido |
| SMS: recall de sospechosos | 91 % | ≥ 80 % | Cumplido |
| SMS: recall de fraude | 66,7 % | — | Test de solo 9 casos; no estadísticamente fiable |
| Latencia (CPU, mediana) | 283 ms | < 500 ms | Cumplido |

**Limitaciones documentadas:**
- El test de SMS contiene solo 9 estafas reales; las métricas de fraude en SMS varían entre ejecuciones
- El modelo aprendió el sesgo "enlace = fraude" en una versión intermedia y fue corregido añadiendo SMS legítimos con enlace al entrenamiento
- El rendimiento en dialectos regionales, lenguaje coloquial o mezcla de idiomas no ha sido evaluado
- No existe todavía un bucle de mejora continua con feedback de usuarios reales

### Sistema RAG (recuperación de avisos oficiales)

- Corpus: 122 fragmentos de INCIBE, OSI y Banco de España (43 avisos)
- Umbral de distancia coseno inicial: 0,35 — hipótesis no calibrada con datos reales
- Las evidencias se construyen a partir de metadatos verificados, nunca generadas por el LLM
- El LLM (Gemma 3 local) no puede elevar ni rebajar el nivel de riesgo — solo selecciona plantilla y referencia fragmentos

---

## 6. Pendientes antes de un piloto con usuarios reales

1. Evaluar comprensión de permisos, consentimiento y mensajes de alerta con personas mayores de perfiles diversos
2. Validar el flujo de desbloqueo y recuperación con usuarios reales
3. Revisar la autorización de las fuentes del corpus RAG antes de despliegue público
4. Completar la revisión de privacidad de proveedores externos (R-11 en matriz de riesgos)
5. Establecer proceso de incidentes y canal de soporte humano alternativo
6. Alcanzar el objetivo de recall ≥ 95 % en fraude de email

---

## 7. Relación con otros documentos

- [Plan de pruebas](../qa/test_plan.md) Criterios funcionales, evaluación de modelos y pruebas Android
- [Matriz de riesgos](../qa/risk_matrix.md) Registro de impacto, salvaguardas y estado (R-01 a R-12)
- [Privacidad y protección de datos](./rgpd_compliance.md) Base jurídica, transparencia, derechos y EIPD
- [Model card del clasificador](../../ml/reports/finetune_3c_results.md) Datos, configuración, resultados y limitaciones
- [Arquitectura RAG](../architecture/rag_architecture.md) Diseño del sistema de recuperación
- [Guías AEPD](https://www.aepd.es/guias-y-herramientas/guias)
- [Guía Android sobre servicios de accesibilidad](https://developer.android.com/guide/topics/ui/accessibility/service)
