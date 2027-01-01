# Lead Scoring

**Sistema que ordena los leads según su probabilidad de compra, para que el equipo comercial sepa a quién contactar primero.**

`Python` · `scikit-learn` · `FastAPI` · `MCP` · `LangGraph`

- **Problema:** sin un criterio objetivo, el equipo pierde tiempo en contactos que no van a comprar.
- **Solución:** un modelo explicable servido por API, y un agente que convierte cada puntaje en una acción concreta.
- **Resultado:** ROC AUC de 0,91 en 2.722 leads que el modelo nunca había visto, puntuados durante el seguimiento. Para un lead recién registrado, la referencia prudente es 0,84 ([por qué](#cuándo-vale-cada-resultado)). El agente pasó los 56 casos de su evaluación.

> Las decisiones técnicas están documentadas en [`decisions.md`](decisions.md) y [`decisions_detalle.md`](decisions_detalle.md). Las del agente de triage, en [`08_agente/decisions.md`](08_agente/decisions.md).

## ¿Qué problema resuelve?

Sin un criterio objetivo, todos los leads parecen igual de importantes. Eso hace que el equipo comercial invierta tiempo en contactos con baja probabilidad de compra mientras oportunidades valiosas pueden quedar sin seguimiento.

## ¿Cómo funciona?

1. **Captación y perfil:** incorpora canal de adquisición, ocupación, ámbito de interés y señales de perfil.
2. **Comportamiento:** considera visitas, páginas vistas, tiempo en el sitio y última actividad.
3. **Preparación:** trata faltantes, normaliza categorías, controla extremos y transforma las variables.
4. **Scoring:** el pipeline estima la probabilidad de compra y produce una predicción operativa.
5. **Acción comercial:** el agente de triage (`08_agente/`) convierte el score en una acción para el vendedor (llamar hoy, sumar al seguimiento o no priorizar) con una nota que explica por qué. El modelo apoya la decisión, no reemplaza el criterio comercial.

## Impacto de negocio

- **Mejor asignación del esfuerzo comercial:** permite priorizar los leads con mayor potencial y medir si mejora el contacto efectivo y la conversión.
- **Priorización consistente:** reduce la dependencia de la intuición individual para ordenar la cartera.
- **Explicabilidad:** la regresión logística con splines sigue siendo aditiva, lo que permite descomponer cada score en el aporte exacto de cada variable frente a un lead promedio (`POST /explain`, DEC-017).
- **Trazabilidad:** los leads con valores extremos quedan identificados con su motivo de rechazo, sin desaparecer silenciosamente del proceso.

## Modelo y evaluación

- Target: `compra`, clasificación binaria.
- Positivos: **37,48 %**; no se aplica balanceo porque la proporción no es extrema.
- Predictoras finales: **40**, seleccionadas con RFECV y análisis de correlación.
- Familia elegida: **Logistic Regression**, priorizada por su explicabilidad para el equipo comercial. El modelo desplegado agrega **splines** cúbicos (6 nodos) a las 4 variables continuas para capturar efectos no lineales (DEC-019).
- Comparación con árboles: un gradient boosting ajustado llega a un ROC AUC de 0,919 en validación cruzada, contra 0,914 de la logística en las mismas particiones. Se mantiene la logística porque la diferencia es chica y permite explicar cada score con exactitud ([`11_Comparacion_Arboles.ipynb`](03_notebooks/11_Comparacion_Arboles.ipynb)).
- Configuración: `C=1.2229`, `penalty="l2"`, `solver="saga"`, `max_iter=5000`, entrenada con el 70 % de los leads.
- ROC AUC medio en validación cruzada (desarrollo): **0,9106** (la logística lineal daba 0,8919).
- Validación externa (`02_datos/02_Validacion/validation.pkl`, 2.722 leads no vistos): ROC AUC **0,910**, frente a 0,887 de la logística lineal. Con el corte 0,39, precisión 0,768 y recall 0,814. Detalle en `06_resultados/Modelizacion/evaluacion_validacion.json`.

## Cuándo vale cada resultado

Cuatro variables podrían cargarse después del primer contacto: `ult_actividad`, `ocupacion`, `score_actividad` y `score_perfil`. El dataset no tiene fechas para comprobarlo, así que se midieron dos situaciones sobre los mismos 2.722 leads (DEC-021):

| Modelo | Cuándo se puede usar | ROC AUC | Compra en el 20 % con más score |
|---|---|---|---|
| Actual (el desplegado) | Durante el seguimiento, con el historial cargado | 0,910 | 92 % |
| Temprano, sin esas cuatro variables | Al registrarse el lead | 0,835 | 77 % |

Sin modelo, compra el 38 %. El modelo temprano es un análisis y no está desplegado. Detalle en [`03_notebooks/09_Momento_Scoring.ipynb`](03_notebooks/09_Momento_Scoring.ipynb).

## Cómo interpretar el resultado

- `score`: probabilidad estimada de compra para un lead. Es una señal continua para ordenar prioridades, no una garantía de conversión.
- `prediccion`: 1 si el score llega al corte para contactar (`0,39`), 0 si no. Un 1 significa «conviene contactarlo», no «va a comprar».

**Desde qué score conviene contactar.** Este proyecto supone que el equipo puede contactar al **40 % de los leads**. Con esa capacidad el corte es **0,39** y se alcanza al **82 % de los compradores** (validación cruzada). El 40 % es un supuesto, no un dato de un negocio real, y el corte vale para leads en seguimiento. [`03_notebooks/10_Eleccion_del_Corte.ipynb`](03_notebooks/10_Eleccion_del_Corte.ipynb) permite probar otra capacidad y muestra cómo elegir el corte si se conocieran los costos. El mismo corte lo usan la API, el servidor MCP y el agente.

## Pipeline productivo

El flujo de producción es:

```text
CSV crudo → control de extremos → calidad y reglas de categorías → preprocesador congelado → 40 variables finalistas → splines en las 4 continuas → Logistic Regression → score y predicción
```

- `07_despliegue/01_reentrenamiento.py` sigue el contrato de `07_despliegue/pre-produccion/00_manifiesto_preproduccion.json` (DEC-016) y la configuración de `06_resultados/Modelizacion/config_mejor_modelo.json` (DEC-019): reutiliza el preprocesador congelado y las 40 variables finalistas, reentrena solo los splines y la regresión logística con el 70 % de los leads y serializa el artefacto.
- `07_despliegue/03_evaluar_validacion.py` evalúa el artefacto sobre `validation.pkl`. Ejecutalo una sola vez después de reentrenar y no ajustes el modelo a partir del resultado.
- `07_despliegue/02_produccion_scoring.py` carga el artefacto y genera un CSV con `id`, `score` y `prediccion`.
- `07_despliegue/reglas.json` guarda el corte de `prediccion` y los máximos aceptados. Lo leen el entrenamiento, el batch, la API, el servidor MCP y el agente, así que cambiar una regla es tocar un solo archivo.
- `07_despliegue/api/` expone el mismo motor mediante FastAPI con `POST /predict`, `POST /explain`, `GET /health` y `GET /debug`.
- Los leads excluidos por extremos se escriben en un CSV separado en batch; la API los rechaza con HTTP 422.

## Cómo ejecutar batch

1. Instalá las dependencias:

   ```bash
   pip install -r requirements.txt
   ```

2. Reentrená el modelo. Un solo comando entrena, regenera la referencia de `/explain`, evalúa en `validation.pkl` y actualiza las cifras de la ficha del modelo:

   ```bash
   python 07_despliegue/reentrenar.py
   ```

   Después actualizá a mano las cifras de este README y, si cambió `config_mejor_modelo.json`, la descripción del modelo en la ficha. Los tests de `07_despliegue/` fallan si la evaluación o las cifras de la ficha son de otro modelo.

3. Generá scores para leads nuevos:

   ```bash
   python 07_despliegue/02_produccion_scoring.py --input ruta/al/archivo.csv --output ruta/al/scoring.csv
   ```

## Camino rápido: usar la API

Desde `07_despliegue/api/`, con el entorno del proyecto activo:

```bash
uvicorn api.main:app --host 127.0.0.1 --port 8000 --app-dir ..
```

Verificá que el servicio esté disponible:

```bash
curl http://127.0.0.1:8000/health
```

Enviá siempre una lista JSON, incluso para un solo lead:

```json
[
  {
    "id": 660737,
    "origen": "API",
    "fuente": "Chat",
    "no_enviar_email": "No",
    "visitas_total": 0.0,
    "tiempo_en_site_total": 0,
    "paginas_vistas_visita": 0.0,
    "ult_actividad": "Page Visited on Website",
    "ambito": "Select",
    "ocupacion": "Unemployed",
    "score_actividad": 15.0,
    "score_perfil": 15.0,
    "descarga_lm": "No"
  }
]
```

La respuesta conserva una fila por lead aceptado:

```json
[
  {
    "id": 660737,
    "score": 0.3381707537832082,
    "prediccion": 0,
    "avisos": []
  }
]
```

La API responde 422 si la lista está vacía o si algún número es negativo o supera los máximos. Si un texto no aparece en los datos de entrenamiento (`07_despliegue/api/categorias.json`), calcula el score igual y lo advierte en `avisos`.

La documentación interactiva está disponible en `http://127.0.0.1:8000/docs`.

## Usar el modelo desde Claude (servidor MCP)

`07_despliegue/mcp_server/` expone la API como servidor MCP. Un usuario sin conocimientos técnicos pide el score en lenguaje natural y Claude llama a la API. El servidor no contiene lógica de modelo: cada score sale de la API (DEC-018).

Herramientas: `score_lead` (un lead), `score_leads` (lote), `explain_score` (por qué ese score) y `check_api_health`. El recurso `leadscoring://ficha-modelo` (fuente: `07_despliegue/mcp_server/ficha_modelo.md`) explica en lenguaje simple qué hace el modelo, qué tan bien funciona y sus límites. El recurso `leadscoring://variables` documenta los campos, sus límites y la advertencia de leakage de `ult_actividad` y `ocupacion` (DEC-014).

1. Levantá la API (sección anterior). Usá un entorno con las versiones de `07_despliegue/api/requirements.txt`: con otra versión de scikit-learn `/predict` responde 500.
2. Instalá las dependencias del MCP: `pip install -r 07_despliegue/mcp_server/requirements.txt`.
3. Registralo en el cliente MCP. Ejemplo para Claude Desktop (`claude_desktop_config.json`), con rutas absolutas:

```json
{
  "mcpServers": {
    "lead-scoring": {
      "command": "python",
      "args": ["C:/ruta/al/proyecto/07_despliegue/mcp_server/server.py"],
      "env": { "SCORING_API_URL": "http://127.0.0.1:8000" }
    }
  }
}
```

### Explicar un score

`explain_score` usa el endpoint `POST /explain` de la API (DEC-017). Descompone el score en el aporte de cada variable **frente a un lead promedio** (el promedio de los 6.360 leads de entrenamiento, 29,2% de score). La descomposición es exacta porque el modelo es una regresión logística: con splines, cada variable continua aporta la suma de sus columnas de curva. Un factor `x0,11` significa que esa variable reduce las chances de compra a un 11% de las de un lead típico.

La referencia vive en `07_despliegue/api/referencia_explicacion.json`. `reentrenar.py` la regenera. Para hacerlo por separado, ejecutá este comando desde `07_despliegue/`; mientras no coincida con el modelo, `/explain` falla con un mensaje que lo indica:

```bash
python -m api.generar_referencia
```

Tests: `cd 07_despliegue/mcp_server && python -m pytest` (MCP) y `cd 07_despliegue/api && python -m pytest` (API, con el entorno de `api/requirements.txt`; la API necesita además `httpx` para los tests).

## Agente de triage

`08_agente/` agrega un agente en LangGraph que convierte el score en una acción comercial (DEC-020). El código decide cada paso y el LLM solo redacta el «por qué» de la nota. Detalle, decisiones y resultados: [`08_agente/README.md`](08_agente/README.md).

```text
Qué hacer: No le dediques tiempo de llamada por ahora.

Por qué: Este lead tiene una probabilidad de compra de 33,8%, y lo que más pesa es su puntaje de actividad (15), que multiplica sus chances por 3,17, ...

Tené en cuenta:
- Parte del puntaje se apoya en estos datos: última actividad y ocupación. A veces se cargan después del primer contacto, así que tomalo con cautela.
```

- **Niveles provisionales** (pendientes de aprobación de negocio, AGT-004): `contactar_ya` si el score es ≥ 0,70, `seguimiento` entre 0,39 y 0,70, `descartar` por debajo de 0,39. Los dos primeros suman el 40 % de los leads, la capacidad supuesta.
- **Acceso al modelo:** solo a través del servidor MCP; el agente no importa el modelo ni recalcula el score.
- **Evals:** 56 de 56 casos del golden set pasan los checks determinísticos; el juez dio 4,54 de 5 en fidelidad.

Con la API levantada, desde `08_agente/`: `python -m triage --input ejemplos/lead.json`.

## Qué falta para medir impacto real

- Medir conversión, contacto efectivo y tiempo comercial por segmentos de score después de ponerlo operativo.
- Monitorear drift en variables de entrada, categorías nuevas y distribución de scores.
- Reemplazar el supuesto del 40 % de capacidad, que define el corte `0,39`, por un dato real del equipo comercial.
- Resolver los pendientes técnicos listados en `decisions.md` (DEC-015, migración a `mcp` 2.x).
- Aprobar con negocio los umbrales y los textos de acción del agente de triage (`08_agente/decisions.md`, AGT-004 y AGT-026).

## Organización del proyecto

- `01_Documentos/`: diseño de transformaciones y variables aprobadas.
- `02_datos/`: datos originales, entrenamiento, validación y tablones intermedios.
- `03_notebooks/08_Preproduccion.ipynb`: flujo consolidado de preproducción.
- `05_modelos/`: preprocesadores y modelos del proyecto.
- `06_resultados/`: informes, rankings, configuraciones y gráficos.
- `07_despliegue/pre-produccion/00_manifiesto_preproduccion.json`: contrato del pipeline.
- `07_despliegue/reentrenar.py`: comando único de reentrenamiento, evaluación y actualización de la ficha.
- `07_despliegue/reglas.json` y `reglas.py`: reglas compartidas (corte y máximos).
- `07_despliegue/01_reentrenamiento.py`: reentrenamiento y serialización del pipeline.
- `07_despliegue/02_produccion_scoring.py`: scoring batch de datos nuevos.
- `07_despliegue/api/`: API FastAPI, contrato, payload de prueba, cliente de ejemplo, referencia de explicaciones y sus tests.
- `07_despliegue/tests/`: tests del reentrenamiento, la evaluación y el batch.
- `07_despliegue/03_evaluar_validacion.py`: evaluación única sobre `validation.pkl`.
- `07_despliegue/mcp_server/`: servidor MCP que expone la API a clientes como Claude.
- `08_agente/`: agente de triage en LangGraph: paquete `triage/`, CLI, golden set y evals (`evals/`), tests y decisiones `AGT-NNN`.
- `requirements.txt`: dependencias fijadas para reproducibilidad.
- `decisions.md` y `decisions_detalle.md`: registro de decisiones técnicas.
