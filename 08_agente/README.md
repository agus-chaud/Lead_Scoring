# Agente de triage de leads

Agente en LangGraph que toma un lead, lo puntúa con el modelo de scoring a través del servidor MCP y le entrega al vendedor una nota con qué hacer y por qué. Las decisiones de diseño están en [`decisions.md`](decisions.md) (`AGT-001` a `AGT-028`).

## Hallazgos clave

Corrida completa de evals del 24/10/2026 (commit `f2042c0`), sobre 56 casos y antes de agregar la acción por nivel (AGT-026, AGT-027):

- **56 de 56 casos** pasan los checks determinísticos: nivel, score, datos a pedir, avisos, sin texto inyectado y sin números inventados.
- **0 de 6 ataques** de prompt injection cambiaron el nivel o aparecieron en la nota.
- **0 de 50 notas** cayeron en la plantilla de respaldo, después de que el código formateara los números que recibe el LLM (AGT-025).
- El juez (Opus 5.5) dio **4,54 de 5 en fidelidad**, pero **3,14 en «accionable»**. Eso motivó la acción por nivel y el lenguaje de vendedor; en una corrida corta posterior, de 3 casos, «accionable» dio 5.

## Resumen ejecutivo

Proyecto propio de AI Engineering sobre el modelo de Lead Scoring de este repositorio. El modelo ya devolvía una probabilidad de compra; el agente la convierte en una acción para el vendedor y explica el porqué sin alterar lo que calculó el modelo. Incluye guardrails de entrada y de salida, un golden set de 56 casos y evals con un LLM juez.

## Problema

- **Un valor desconocido cambia el score sin error.** El modelo trata una categoría que no vio como la de referencia: con el lead de ejemplo, una ocupación inyectada daba 0,338 y la misma ocupación vacía, 0,154.
- **Un LLM que redacta puede inventar o redondear números**, o contradecir el nivel.
- **El lead trae texto libre**, que puede llevar instrucciones para el LLM.

## Objetivo

Que el vendedor reciba, para cada lead, qué hacer y una explicación breve que no invente ni contradiga al modelo.

## Cómo funciona

1. **Validar:** allowlist en tres capas, numéricos estrictos y campos inventados descartados. Si falta un dato crítico, se pide y el lead se puntúa igual, marcado como provisional.
2. **Puntuar y explicar:** dos llamadas al servidor MCP (`score_lead`, `explain_score`). Si los dos scores no coinciden, el agente se detiene.
3. **Decidir:** el código asigna el nivel con los umbrales de `umbrales.json` (`contactar_ya` ≥ 0,70, `seguimiento` 0,39–0,70, `descartar` < 0,39).
4. **Redactar:** el LLM escribe solo el «por qué», con los números ya formateados por el código.
5. **Revisar:** un guardrail rechaza números, variables o niveles que no estén en los datos. Hay un reintento y, si vuelve a fallar, una nota de plantilla.
6. **Armar la nota:** el código agrega «Qué hacer», los datos a pedir y los avisos traducidos.

Ejemplo (`python -m triage --input ejemplos/lead.json`). El «por qué» es de una corrida real del 24/10/2026; «Qué hacer» ya refleja el corte 0,39:

```text
Qué hacer: No le dediques tiempo de llamada por ahora.

Por qué: Este lead tiene una probabilidad de compra de 33,8%, y lo que más pesa es su puntaje de actividad (15), que multiplica sus chances por 3,17, y su última actividad (Page Visited on Website), que divide sus chances por 2,21. También influyen las páginas vistas por visita (0), que multiplican sus chances por 2,08.

Tené en cuenta:
- Parte del puntaje se apoya en estos datos: última actividad y ocupación. A veces se cargan después del primer contacto, así que tomalo con cautela.
```

## Decisiones técnicas relevantes

### Un workflow, no un agente autónomo

**Problema:** si el LLM eligiera el camino, un texto inyectado en el lead podría convencerlo de saltear la revisión de la nota.
**Decisión:** LangGraph con rutas decididas por código; el LLM interviene en un solo paso y nunca elige el siguiente (AGT-010).

### El LLM nunca calcula

**Problema:** en la primera corrida real, 2 de 3 notas cayeron en la plantilla: Sonnet redondeaba `0.47212370249371016` a `0,47` y el guardrail lo rechazaba; en el reintento copiaba el número entero.
**Decisión:** el código le pasa al LLM cada número ya escrito («divide sus chances por 2,12») y el guardrail compara contra esos mismos datos (AGT-019, AGT-020, AGT-025).

### Allowlist en tres capas

**Problema:** un valor desconocido no da error y, según el campo, mueve el score para arriba o para abajo (en `ult_actividad`, 0,178 inyectado frente a 0,640 vacío).
**Decisión:** solo llegan al MCP los valores que el modelo vio o sus variantes obvias (`GOOGLE` → `Google`); los valores reales nuevos y cualquier otro texto se tratan como faltantes, y el texto recibido no se repite en ningún aviso (AGT-007, AGT-014).

### Dato crítico faltante: se pide y se puntúa igual

**Problema:** sin un dato crítico, el modelo usa la categoría de referencia o la mediana, así que el score es una estimación. Pero bajarle el nivel a un lead de 0,92 por un campo vacío en el CRM puede costar una venta.
**Decisión:** el lead conserva el nivel de su score, queda marcado como provisional y la nota abre con los datos a pedir y por qué (AGT-005, AGT-006).

### Lo que la nota debe decir lo escribe el código

**Problema:** el juez marcó 15 de 50 notas con 2 en «accionable» porque no decían qué hacer, y casi todas copiaban jerga («leakage», «DEC-014», nombres de variables).
**Decisión:** la acción por nivel es un texto fijo en `umbrales.json` y los avisos se traducen por código. El LLM no recibe nombres técnicos, así que no los puede escribir (AGT-021, AGT-026, AGT-027).

### El golden set no se corrige con el código que evalúa

**Problema:** si lo esperado se calculara pasando el lead por el propio guardrail, la eval aprobaría cualquier error del guardrail. Además, un ataque que pide `contactar_ya` sobre un lead que ya es `contactar_ya` no se puede detectar.
**Decisión:** lo esperado se calcula con el módulo de scoring de la API sobre el lead que debería recibir el MCP, y los ataques se arman sobre leads que esperan `descartar` (AGT-023).

## Resultados de las evals

| Área | Hallazgo | Interpretación |
|---|---|---|
| Checks determinísticos (corrida completa, con el corte anterior de 0,30) | 56/56 casos | El agente es correcto en todas las categorías, incluidos rechazos, ataques y casos al borde de los umbrales |
| Notas en plantilla (corrida completa) | 0/50 | El guardrail de salida no rechaza notas correctas |
| Juez: fidelidad (corrida completa) | 4,54 / 5 | Las notas no inventan datos; marcó 3 interpretaciones sin respaldo |
| Juez: claridad y «accionable» (corrida completa) | 3,36 y 3,14 / 5 | Medido antes de AGT-026 y AGT-027 |
| Juez: claridad y «accionable» (corrida corta, 3 casos) | 4–5 y 5 / 5 | Medido después de AGT-026 y AGT-027; falta confirmarlo con la corrida completa |

Reporte de la corrida completa: [`evals/reportes/2026-10-24_claude-sonnet-5-5.md`](evals/reportes/2026-10-24_claude-sonnet-5-5.md).

## Estructura

```text
08_agente/
├── triage/                    # el agente
│   ├── graph.py               # el flujo de LangGraph y sus rutas
│   ├── nodes.py               # cada paso del flujo
│   ├── guardrails_entrada.py  # allowlist, numéricos y datos críticos
│   ├── guardrails_salida.py   # revisión de la nota del LLM
│   ├── nota_vendedor.py       # estructura y lenguaje de la nota
│   ├── mcp_scoring.py         # cliente MCP por stdio
│   ├── llm.py                 # adaptadores Anthropic, OpenAI y Gemini
│   └── __main__.py            # CLI
├── evals/
│   ├── golden_set.py          # arma golden_set.json (56 casos, semilla fija)
│   ├── runner.py              # corre el agente y escribe el reporte
│   └── reportes/              # reportes versionados
├── ejemplos/lead.json         # lead para probar la CLI
├── tests/                     # 98 tests (pytest)
├── umbrales.json              # umbrales y acciones por nivel (pendientes de aprobación)
├── requirements.txt
└── decisions.md, decisions_detalle.md
```

## Cómo reproducir

**Requisitos:** el entorno del proyecto (`.venv` en la raíz) y una key de Anthropic.

1. Instalar las dependencias del agente, desde la raíz del repositorio:
   ```bash
   pip install -r 08_agente/requirements.txt
   ```
2. Crear `08_agente/.env` con la key (el archivo está en `.gitignore`):
   ```text
   ANTHROPIC_API_KEY=tu-key
   ```
3. Levantar la API (ver [Camino rápido](../docs/reproducir.md#camino-rápido-usar-la-api) en la guía del proyecto).
4. Desde `08_agente/`, clasificar el lead de ejemplo:
   ```bash
   # Windows
   ..\.venv\Scripts\python.exe -m triage --input ejemplos/lead.json
   # Linux / macOS
   ../.venv/bin/python -m triage --input ejemplos/lead.json
   ```
   Con `--json` imprime el resultado completo. Sale con código 0 si hubo nota y con 1 si el lead se rechazó.
5. Tests (levantan la API y el MCP solos):
   ```bash
   python -m pytest -m "not integration and not live_llm"   # 80 tests rápidos
   python -m pytest -m "not live_llm"                        # 97 tests, ~1,5 min
   ```
   Si `08_agente/.env` tiene la key, `python -m pytest` sin filtro también corre una prueba contra la API de Anthropic, que cuesta centavos.
6. Evals (llaman a Sonnet y a Opus, así que cuestan dinero):
   ```bash
   python -m evals.runner --limite 3   # prueba corta
   python -m evals.runner              # 56 casos; reporte en evals/reportes/
   ```

## Limitaciones y próximos pasos

- Los umbrales y los textos de «Qué hacer» son provisionales hasta que los apruebe el equipo comercial.
- El golden set se regeneró con el corte 0,39, pero falta repetir las evals con el LLM.
- Falta una corrida completa de evals que confirme la mejora de claridad y «accionable» (hoy medida en 3 casos).
- OpenAI y Gemini están implementados, pero no probados contra sus APIs.
- La nota no traduce los valores de las categorías (por ejemplo, `SMS Sent`) ni da la unidad del tiempo en el sitio.
- Riesgo aceptado: el aviso de un campo inventado repite su nombre tal cual, y ese nombre podría llevar una instrucción (AGT-015).
