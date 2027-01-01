# Cómo reproducir el proyecto

Todos los comandos se ejecutan desde la raíz del repo, salvo que se indique otra carpeta. Probado con Python 3.13.

| Querés... | Instalá |
|---|---|
| Usar la API | `07_despliegue/api/requirements.txt` |
| Usar el modelo desde Claude | Lo anterior y `07_despliegue/mcp_server/requirements.txt` |
| Usar el agente | `08_agente/requirements.txt` (incluye los dos anteriores) |
| Puntuar un archivo o reentrenar | `requirements.txt` |

> **Para reentrenar falta un archivo.** `02_datos/01_Originales/Leads.csv` no está en el repo, así que `reentrenar.py` falla en una copia recién descargada. La API, el scoring por archivo y el agente usan el modelo ya entrenado y no lo necesitan.

## Camino rápido: usar la API

Instalá las dependencias desde la raíz del repo:

```bash
pip install -r 07_despliegue/api/requirements.txt
```

Desde `07_despliegue/api/`, levantá el servicio:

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

## Puntuar un archivo o reentrenar

1. Instalá las dependencias:

   ```bash
   pip install -r requirements.txt
   ```

2. Reentrená el modelo (opcional, necesita `Leads.csv`). Un solo comando entrena, regenera la referencia de `/explain`, evalúa en `validation.pkl` y actualiza las cifras de la ficha del modelo:

   ```bash
   python 07_despliegue/reentrenar.py
   ```

   Después ejecutá `python docs/generar_grafico.py` (necesita `matplotlib`), actualizá a mano las cifras del README y de [`resultados.md`](resultados.md) y, si cambió `config_mejor_modelo.json`, la descripción del modelo en la ficha. Los tests de `07_despliegue/` fallan si la evaluación o las cifras de la ficha son de otro modelo.

3. Generá scores para leads nuevos:

   ```bash
   python 07_despliegue/02_produccion_scoring.py --input ruta/al/archivo.csv --output ruta/al/scoring.csv
   ```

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

## Usar el agente

Necesita una clave de Anthropic y la API levantada. Los pasos están en [`08_agente/README.md`](../08_agente/README.md#cómo-reproducir).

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

## Organización del proyecto

- `01_Documentos/`: diseño de transformaciones y variables aprobadas.
- `02_datos/`: entrenamiento, validación y tablones intermedios.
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
- `docs/`: esta guía, los resultados completos y el gráfico del README con su script.
