# Agente de triage de leads (LangGraph + evals + guardrails)
Objetivo: agente LangGraph que puntúa (vía MCP), decide por código y redacta una nota al vendedor con guardrails, más golden set, evals, tests y docs. Sin GCP ni RAG.
Rama: feat/agente-triage | Entrega: ask-on-risk, un subentregable por vez con aprobación del usuario (sin push ni merge sin pedido) | Runner: pytest en `.venv` (raíz) desde `08_agente/`

## Specs
- S1. Grafo LangGraph: "validar → puntuar (MCP) → explicar (MCP) → decidir (código) → redactar nota (LLM) → chequeo de guardrails de salida". Ramas: inválido → rechazar; scores de `score_lead` y `explain_score` que no coinciden → error; guardrail falla → 1 reintento con feedback → si vuelve a fallar, nota de plantilla determinista.
- S2. "El LLM NUNCA calcula, modifica ni inventa el score ni su explicación. Solo redacta a partir de lo que devuelve el MCP."
- S3. "La decisión (contactar ya / nurturing / descartar / pedir datos) es código determinista con umbrales configurables, no el LLM." Umbrales provisionales (Q4): `contactar_ya` score ≥ 0,70; `seguimiento` 0,30 ≤ score < 0,70 (renombrado desde "nurturing", L5); `descartar` score < 0,30; marcados "PENDIENTE DE APROBACIÓN DE NEGOCIO" (DEC-013).
- S4. "El agente accede al modelo solo a través del MCP (cliente MCP por stdio), nunca importando el modelo."
- S5. "Agnóstico de proveedor: una interfaz común para Anthropic, OpenAI y Gemini. Las API keys vienen de variables de entorno". Anthropic probado en vivo; OpenAI y Gemini con fakes y marcados "implementado, no probado contra la API real" (Q8). Sin LangChain para los modelos.
- S6. Modelos (Q1/Q6): nota = `claude-sonnet-5-5`; juez = `claude-opus-5-5`; `claude-haiku-5-5` solo como alternativa configurable para comparar en evals. Detección de inyección sin LLM.
- S7. Datos críticos (Q5/Q6): `origen`, `no_enviar_email`, `descarga_lm`, `tiempo_en_site_total`, `ult_actividad`. Usuario: "si falta un critico, que se Devuelva pedir_datos con la lista exacta de lo que falta y, para cada campo, por qué hace falta. pero que tambien se puntue provisionalmente, aclarando qu elo ideal es volver a hacerlo cuando se haya recuperado el dato critico." Nivel provisional = el del score, sin tope, con `provisional: true`.
- S8. "Propagar siempre los `avisos` del MCP (datos faltantes, posible leakage de `ult_actividad` y `ocupacion`, DEC-014) en la nota al vendedor."
- S9. Guardrails: "validación de entrada (rangos, tipos), la nota solo puede citar variables y números presentes en la respuesta del MCP, no puede contradecir score ni nivel, sin datos personales en logs, resistencia a prompt injection en campos de texto." Allowlist en 3 capas (Q7): categorías de entrenamiento; normalización de variantes; lista amplia de valores reales no vistos → faltante con aviso propio y conteo de drift. Fuera de lista → faltante sin repetir el texto. Campos inventados → descartados. Numéricos imposibles (negativos, `visitas_total > 30`, `paginas_vistas_visita > 20`, no numéricos) → rechazo con motivo. Lista vacía y negativos protegidos (defectos previos de `/predict`).
- S10. Golden set: "40 a 60 leads, construido por un script determinista (semilla fija) desde `validation.pkl`". Cubre "típicos de score alto y bajo, datos faltantes, casos cerca del umbral (p. ej. 0,49 vs 0,51 y los cortes del agente), extremos que la API rechaza, y adversariales (instrucciones inyectadas en campos, campos inventados). Cada caso lleva el resultado esperado (nivel, si debe pedir datos, qué no puede aparecer en el texto)." Formato JSON (`*.csv` está en `.gitignore`).
- S11. Runner de evals: "checks determinísticos (nivel correcto, no inventa variables ni números, propaga avisos) + LLM-as-judge con rúbrica corta (clara, accionable, fiel a los datos). Reportá resultados en un archivo versionado."
- S12. Invocación (Q2): `triage_lead(lead: dict)` y CLI `python -m triage --input lead.json` sobre la misma función. Carpeta `08_agente/` con paquete `triage/`, `evals/`, `tests/`, `pytest.ini`.
- S13. Docs: tests pytest, README del agente, decisiones del agente en `08_agente/decisions.md` + `decisions_detalle.md` con IDs `AGT-NNN` (Q3) y formato de `ds-documentar-decision`; DEC-020 paraguas en la raíz.
- Restricciones: no ajustar ni reentrenar el modelo; código y comentarios en inglés; textos al vendedor, README y decisiones en español neutro; commits convencionales sin co-autoría.

## Tasks
- [x] T0 (S12,S13) Setup: rama, este documento, esqueleto `08_agente/`, AGT-001..AGT-008, DEC-020, dependencias | inline | estructura creada | commit: chore(agente) setup
- [x] T1 (S1,S2,S3) Grafo esqueleto con puertos y fakes: state, nodos, aristas condicionales, reintento y plantilla | inline | RED: ModuleNotFoundError triage.graph; GREEN: 11 tests | commit: feat(agente) grafo esqueleto
- [ ] T2 (S7,S9) Guardrails de entrada (allowlist 3 capas, rangos, campos inventados, críticos) | inline | — | —
- [ ] T3 (S4,S8) Cliente MCP stdio, nodos puntuar/explicar con cross-check | inline | — | —
- [ ] T4 (S3,S7) Decidir: umbrales a config, bordes, provisional | inline | — | —
- [ ] T5 (S5,S6) Adaptadores LLM y redactar_nota | inline | — | —
- [ ] T6 (S2,S8,S9) Guardrails de salida, reintento, plantilla | inline | — | —
- [ ] T7 (S10) Script del golden set | inline | — | —
- [ ] T8 (S11) Runner de evals + reporte | inline | — | —
- [ ] T9 (S12,S13) CLI, README, DEC-020 final, cierre | inline | — | —

## Log
- L1 (2026-10-22, usuario): pedido original completo guardado en Engram (prompt de sesión): "Construir en este repo (Lead_Scoring) un AGENTE DE TRIAGE DE LEADS en LangGraph, junto con sus EVALS y GUARDRAILS. [...] Trabaja avanzando en subentregables chicos, explicandome en el chat cada subentregable cuando lo termiens. quiero usar este caso para aprender langgraph, explicame como un trainee. esperá mi aprobacion para avanzar de un subentregable al siguiente".
- L2 (2026-10-23, usuario): "a me didad que avances, usá /ds-documentar-decision para crear archivos aarte con decisions sobre el agente. quiero que eso me sirva despues para poder revisaro y aprender".
- L3 (2026-10-23, usuario): "vamos con la allowlist. dame una lista amplia de valores posibles, porqu en la vida real pueden existir valores reales no vistos en el entrenamiento" → resuelto con las 3 capas (S9).
- L4 (2026-10-23, usuario): "arranca los subentregables 0 y 1".
- Hallazgo: `main` avanzó a 63bc2ac durante el diseño (DEC-019 = splines). Métricas actuales en validación: AUC 0,910, precisión 0,806, recall 0,764. La decisión paraguas pasa a DEC-020.
- Hallazgo: valores categóricos desconocidos se codifican igual que la categoría de referencia (mismo lead: ocupación inyectada 0,214 = `Unemployed`; faltante 0,088). Motiva la allowlist.
- Hallazgo: distribución de scores en validación bien calibrada (≥0,90 → 97% compra; <0,10 → 4%). Base de los umbrales provisionales.
- Route declaration: todo inline; ningún Writer trigger aplica (subentregables secuenciales y aprobados de a uno).
- Entorno: se reutiliza `.venv` de la raíz (scikit-learn 1.9.1); se agregaron langgraph 1.2.16, mcp 1.30.0, anthropic 2.2.0, openai 3.37.0, google-genai 2.33.0, pytest 9.1.1, pytest-asyncio 1.4.0.
- T1 (2026-10-23): grafo esqueleto con puertos `ScoringPort`/`LLMClient` y fakes. `decidir` ya aplica los umbrales de AGT-004 (T4 los lleva a configuración externa y cubre `provisional`); `validar_entrada` solo exige `id` entero (T2 completa); `check_note` solo rechaza nota vacía (T6 completa). Gotcha: LangGraph reserva el parámetro `config` de los nodos para su `RunnableConfig` (warning al usarlo con otro tipo); los ajustes del agente viajan como `ajustes`. 11 tests verdes. Risk: none (paquete nuevo, no toca código compartido).
- L5 (2026-10-23, usuario): "1) llamala 'seguimiento' 2) resumi esta explicacion y agregala a los decisions de los agentes. al leerlo, tengo que poder responder a los motivos por los que decidi usar langgraph. me gustó la analogia 'Es como una carpeta que pasa de escritorio en escritorio en una oficina: cada empleado completa su sección y la pasa. Nadie vuelve a escribir la carpeta entera.'" → nivel renombrado a `seguimiento` (código, tests, AGT-004, DEC-020); explicación registrada como AGT-010 (LangGraph como workflow) y AGT-011 (estrategia de tests). RED: 2 tests con `seguimiento` fallaron; GREEN: 11 tests.
- L6 (2026-10-23, usuario): "4) resumi la explicacion de los reducers y agregala a los decisions de los agentes" → AGT-012. También preguntó si construimos un agente autónomo y cómo testear contra el MCP real (respondido en chat; los tests de integración y contrato entran en T3).
