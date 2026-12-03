# Resumen de métricas del modelo ML — Avizor

**Fecha de referencia:** 2 de diciembre de 2026
**Modelo:** `beto-3c-20261123-onnx-int8`
**Release documentada:** `model-beto-3c-20261123`
**Despliegue documentado:** Railway, 23-11-2026
**Umbral de fraude:** 0.30

## 1. Modelo y despliegue documentado

Avizor utiliza un clasificador BETO de tres clases:

- `none` (GREEN): mensaje sin señal de riesgo.
- `spam` (AMBER): spam o contenido sospechoso.
- `fraud` (RED): posible fraude.

Según el informe de resultados, la cuarta versión fue exportada a ONNX int8 y desplegada en Railway el 23 de noviembre de 2026. El modelo se identifica como `beto-3c-20261123-onnx-int8`, correspondiente a la release `model-beto-3c-20261123`.

El umbral de fraude utilizado es 0.30. La calibración no alcanzó el objetivo propuesto de 95 % de recall en el conjunto de validación; se seleccionó el umbral que proporcionaba el mejor recall posible sin utilizar el umbral mínimo que habría añadido falsos positivos sin mejorar la detección.

**Nota de verificación:** esta documentación recoge el despliegue indicado en el informe de resultados. No se ha realizado una comprobación independiente del estado actual de Railway ni de la versión que está ejecutándose actualmente en producción.

## 2. Resultados de evaluación

### Métricas de la cuarta versión evaluada

| Métrica | Resultado |
|---|---:|
| Email — recall de fraude | **93,6 %** |
| Email — precision de fraude | **94,4 %** |
| SMS SpamSpa — recall de fraude | **77,8 %** |
| SMS SpamSpa — precision de fraude | **70,0 %** |
| SMS SpamSpa — recall de mensajes sospechosos (spam + fraud) | **94,0 %** |

Estas métricas corresponden a conjuntos y canales distintos. No deben combinarse en una única cifra global ni interpretarse como una garantía de detección.

### Pruebas con mensajes sintéticos no usados en entrenamiento

| Prueba | Resultado |
|---|---:|
| Estafas modernas detectadas | **95 de 96** |
| Mensajes legítimos con enlace clasificados como fraude | **1 de 69** |
| Mensajes de smishing escritos manualmente detectados | **25 de 25** |

**Advertencia sobre el conjunto manual:** los 25 mensajes de smishing fueron escritos manualmente a partir de patrones descritos en avisos de INCIBE y OSI. No son SMS reales recibidos por usuarios. El conjunto sintético procede del mismo generador que los datos sintéticos de entrenamiento, por lo que puede ofrecer una estimación optimista.

### Comparación con el modelo anterior en las pruebas sintéticas

| Prueba | Modelo anterior | Cuarta versión |
|---|---:|---:|
| Legítimos con enlace marcados como fraude | 43/69 | **1/69** |
| Estafas modernas detectadas | 89/96 | **95/96** |
| Smishing manual detectado | 24/25 | **25/25** |

La cuarta versión reduce el error de clasificar mensajes legítimos con enlaces como fraude en este conjunto sintético. Esta mejora debe confirmarse con una muestra representativa de SMS legítimos reales.

## 3. Exportación y rendimiento de inferencia

- ONNX coincide con la versión PyTorch con una diferencia numérica indicada de aproximadamente `3e-9`.
- ONNX int8 coincide con fp32 en el 98,8 % de las predicciones.
- Tamaño del modelo: aproximadamente 111 MB.
- Latencia mediana de inferencia CPU: aproximadamente 35 ms por mensaje.

**Importante:** los 35 ms miden la inferencia aislada del modelo. No representan el tiempo total que espera una persona desde que envía un mensaje hasta que recibe el resultado de Avizor.

## 4. Limitaciones del MVP

1. **Datos SMS limitados:** el test real de SpamSpa contiene pocas estafas (9 en la evaluación descrita). Por tanto, cambios de unos pocos mensajes modifican mucho el recall y la precision.
2. **Representatividad:** SpamSpa no representa necesariamente los patrones actuales de smishing; los mensajes sintéticos ayudan a explorar escenarios, pero no sustituyen datos reales.
3. **Prueba manual no real:** los 25 mensajes de `real_test` fueron escritos manualmente, no recopilados de SMS reales recibidos.
4. **Falsos positivos:** falta una muestra suficientemente amplia de SMS legítimos reales, especialmente mensajes legítimos con enlaces, para estimar la tasa de falsos positivos en condiciones de uso.
5. **Objetivo de recall:** el objetivo propuesto de 95 % de recall no se alcanza en email con la cuarta versión (93,6 %) ni en SMS SpamSpa para fraude (77,8 %).
6. **Latencia end-to-end:** la medición de 35 ms es solo inferencia ONNX en CPU. No se ha acreditado con ella la latencia completa de API, red, base de datos, RAG o proveedores externos.
7. **Escalabilidad:** no se dispone aquí de una prueba de carga integral que permita afirmar capacidad concurrente, SLA o comportamiento bajo picos de tráfico.
8. **Dependencias externas:** el agente RAG depende de Groq y el corpus/vector store local; las consultas de reputación dependen de proveedores externos. Hay mecanismos de timeout y fallback, pero no equivalen a disponibilidad garantizada.
9. **Generalización:** los resultados de evaluación no garantizan el mismo rendimiento en otros idiomas, canales, regiones, grupos de edad o nuevas tipologías de fraude.

## 5. Conclusión para la defensa

La cuarta versión evaluada mejora de forma clara la detección de estafas modernas y reduce los falsos positivos sobre mensajes sintéticos legítimos con enlaces. En la evaluación disponible obtiene un 93,6 % de recall y un 94,4 % de precision en email. En SMS SpamSpa alcanza un 77,8 % de recall y un 70,0 % de precision para fraude, con un 94 % de recall al agrupar spam y fraude como mensajes sospechosos.

La conclusión debe presentarse con cautela: el rendimiento en SMS sigue limitado por el tamaño y representatividad del conjunto de evaluación; las pruebas sintéticas no sustituyen tráfico real; y los 35 ms corresponden únicamente a inferencia del clasificador, no al tiempo total del MVP.

## 6. Referencia y trazabilidad

Los resultados proceden de [finetune_3c_results.md](../../ml/reports/finetune_3c_results.md). El informe identifica el modelo como `beto-3c-20261123-onnx-int8`, release `model-beto-3c-20261123`, con SHA-256 documentado en el informe original (`8c1e2cb0…3f0701`).

La identificación de esta versión y su despliegue corresponde a la información registrada en dicho informe; no constituye una verificación independiente del estado actual de producción.