# Resultados completos

**Origen de los datos.** Son 9.093 leads de un caso de práctica público, el de *X Education*, una empresa que vende cursos online. Se comparó cada fila con una copia pública de ese dataset y coinciden los identificadores, la compra y el tiempo en el sitio. No son datos de un cliente propio.

## Modelo y evaluación

- Target: `compra`, clasificación binaria.
- Positivos en entrenamiento: **37,48 %** (37,9 % en validación); no se aplica balanceo porque la proporción no es extrema.
- Predictoras finales: **40**, seleccionadas con RFECV y análisis de correlación.
- Familia elegida: **Logistic Regression**, priorizada por su explicabilidad para el equipo comercial. El modelo desplegado agrega **splines** cúbicos (6 nodos) a las 4 variables continuas para capturar efectos no lineales (DEC-019).
- Comparación con árboles: un gradient boosting ajustado llega a un ROC AUC de 0,919 en validación cruzada, contra 0,914 de la logística en las mismas particiones. Se mantiene la logística porque la diferencia es chica y permite explicar cada score con exactitud ([`11_Comparacion_Arboles.ipynb`](../03_notebooks/11_Comparacion_Arboles.ipynb)).
- Configuración: `C=1.2229`, `penalty="l2"`, `solver="saga"`, `max_iter=5000`, entrenada con el 70 % de los leads.
- ROC AUC medio en validación cruzada (desarrollo): **0,9106**, medido en 4.070 leads (la logística lineal daba 0,8919). El 0,914 de la comparación con árboles es el mismo modelo medido en los 6.360 leads de entrenamiento.
- Validación externa (`02_datos/02_Validacion/validation.pkl`, 2.722 leads no vistos): ROC AUC **0,910**, frente a 0,887 de la logística lineal. Con el corte 0,39, precisión 0,768 y recall 0,814. Detalle en `06_resultados/Modelizacion/evaluacion_validacion.json`.

## Cuándo vale cada resultado

Cuatro variables podrían cargarse después del primer contacto: `ult_actividad`, `ocupacion`, `score_actividad` y `score_perfil`. El dataset no tiene fechas para comprobarlo, así que se midieron dos situaciones sobre los mismos 2.722 leads (DEC-021):

| Modelo | Cuándo se puede usar | ROC AUC | Compra en el 20 % con más score |
|---|---|---|---|
| Actual (el desplegado) | Durante el seguimiento, con el historial cargado | 0,910 | 92 % |
| Temprano, sin esas cuatro variables | Al registrarse el lead | 0,835 | 77 % |

Sin modelo, compra el 38 %. El modelo temprano es un análisis y no está desplegado. Detalle en [`03_notebooks/09_Momento_Scoring.ipynb`](../03_notebooks/09_Momento_Scoring.ipynb).

## Cómo interpretar el resultado

- `score`: probabilidad estimada de compra para un lead. Es una señal continua para ordenar prioridades, no una garantía de conversión.
- `prediccion`: 1 si el score llega al corte para contactar (`0,39`), 0 si no. Un 1 significa «conviene contactarlo», no «va a comprar».

**Desde qué score conviene contactar.** Este proyecto supone que el equipo puede contactar al **40 % de los leads**. Con esa capacidad el corte es **0,39** y se alcanza al **82 % de los compradores** (validación cruzada; en los 2.722 leads de validación es el 81 %). El 40 % es un supuesto, no un dato de un negocio real, y el corte vale para leads en seguimiento. [`03_notebooks/10_Eleccion_del_Corte.ipynb`](../03_notebooks/10_Eleccion_del_Corte.ipynb) permite probar otra capacidad y muestra cómo elegir el corte si se conocieran los costos. El mismo corte lo usan la API, el servidor MCP y el agente.

## Agente de triage

`08_agente/` agrega un agente en LangGraph que convierte el score en una acción comercial (DEC-020). El código decide cada paso y el LLM solo redacta el «por qué» de la nota. Detalle, decisiones y resultados: [`08_agente/README.md`](../08_agente/README.md).

```text
Qué hacer: No le dediques tiempo de llamada por ahora.

Por qué: Este lead tiene una probabilidad de compra de 33,8%, y lo que más pesa es su puntaje de actividad (15), que multiplica sus chances por 3,17, ...

Tené en cuenta:
- Parte del puntaje se apoya en estos datos: última actividad y ocupación. A veces se cargan después del primer contacto, así que tomalo con cautela.
```

- **Niveles provisionales** (pendientes de aprobación de negocio, AGT-004): `contactar_ya` si el score es ≥ 0,70, `seguimiento` entre 0,39 y 0,70, `descartar` por debajo de 0,39. Los dos primeros suman el 40 % de los leads, la capacidad supuesta.
- **Acceso al modelo:** solo a través del servidor MCP; el agente no importa el modelo ni recalcula el score.
- **Evals:** 56 de 56 casos pasaron los checks determinísticos y el juez dio 4,54 de 5 en fidelidad, 3,36 en claridad y 3,14 en «accionable». Es una corrida del 24/10/2026, con el corte anterior (0,30) y antes de agregar la acción por nivel. Falta repetirla con 0,39.

## Limitaciones

- El resultado principal vale para leads en seguimiento. Para uno recién registrado, el ROC AUC baja a 0,835.
- No se sabe cuándo se cargó cada dato, así que no se puede descartar que el modelo use información posterior al contacto.
- El 40 % de capacidad es un supuesto.
- El modelo predice quién compra, no quién compra *gracias* al contacto. Medirlo requiere un experimento.
- El modelo no se probó con leads reales de un equipo comercial. Más detalle en la [ficha del modelo](../07_despliegue/mcp_server/ficha_modelo.md).

## Qué aporta al equipo comercial

- **Mejor asignación del esfuerzo comercial:** permite priorizar los leads con mayor potencial y medir si mejora el contacto efectivo y la conversión.
- **Priorización consistente:** reduce la dependencia de la intuición individual para ordenar la cartera.
- **Explicabilidad:** la regresión logística con splines sigue siendo aditiva, lo que permite descomponer cada score en el aporte exacto de cada variable frente a un lead promedio (`POST /explain`, DEC-017).
- **Trazabilidad:** los leads con valores extremos quedan identificados con su motivo de rechazo, sin desaparecer silenciosamente del proceso.

## Qué falta para medir impacto real

- Medir conversión, contacto efectivo y tiempo comercial por segmentos de score después de ponerlo operativo.
- Monitorear drift en variables de entrada, categorías nuevas y distribución de scores.
- Reemplazar el supuesto del 40 % de capacidad, que define el corte `0,39`, por un dato real del equipo comercial.
- Resolver los pendientes técnicos listados en `decisions.md` (DEC-015, migración a `mcp` 2.x).
- Aprobar con negocio los umbrales y los textos de acción del agente de triage (`08_agente/decisions.md`, AGT-004 y AGT-026).
