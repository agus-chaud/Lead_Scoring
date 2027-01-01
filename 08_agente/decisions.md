# Registro de Decisiones del Agente

Por qué se tomó cada decisión del agente de triage: una línea por decisión, con su motivo y la regla que deja.

**El razonamiento completo, con todas las cifras, alternativas descartadas y código afectado, está en [`decisions_detalle.md`](decisions_detalle.md)**, con los mismos IDs y el mismo orden. Las decisiones superadas no se borran de ninguno de los dos archivos.

Los IDs `AGT-NNN` son del agente. Un `DEC-NNN` siempre remite a las decisiones del modelo, en [`../decisions.md`](../decisions.md).

---

## Índice

| ID | Área | Decisión |
|----|------|----------|
| AGT-001 | despliegue | Sonnet 5.5 redacta la nota, Opus 5.5 juzga; Haiku 5.5 solo para comparar en evals |
| AGT-002 | setup | Agente en `08_agente/`, invocable por función `triage_lead` y por CLI sobre la misma función |
| AGT-003 | trazabilidad | Prefijo propio `AGT-NNN` para las decisiones del agente |
| AGT-004 | despliegue | Umbrales provisionales: `contactar_ya` ≥ 0,70, `seguimiento` 0,30–0,70, `descartar` < 0,30 |
| AGT-005 | calidad-datos | Cinco datos críticos: si falta uno, pedirlo y puntuar igual de forma provisional |
| AGT-006 | despliegue | Un lead provisional conserva el nivel de su score, sin tope |
| AGT-007 | calidad-datos | Allowlist categórica en tres capas; lo no reconocido se trata como faltante |
| AGT-008 | despliegue | Interfaz común `LLMClient` con adaptadores; el grafo recibe sus dependencias |
| AGT-009 | despliegue | Un reintento ante falla del guardrail de salida y nota de plantilla como respaldo |
| AGT-010 | despliegue | LangGraph como workflow: el código elige el camino, el LLM solo redacta |
| AGT-011 | transversal | Tests en dos capas: dobles de prueba para la lógica y sistema real para la conexión |
| AGT-012 | despliegue | Reducers del state: `avisos` acumula con `operator.add`, el resto reemplaza |
| AGT-013 | despliegue | Una conexión MCP por stdio reutilizada por corrida y grafo asíncrono |
| AGT-014 | calidad-datos | Allowlist concreta: entrenamiento, variantes obvias y valores reales no vistos como faltante |
| AGT-015 | calidad-datos | El aviso de un campo inventado repite su nombre: riesgo aceptado en un proyecto personal |
| AGT-016 | calidad-datos | Numéricos estrictos y `pedir_datos` con motivo fijo de la ficha del modelo |
| AGT-017 | despliegue | Umbrales en `umbrales.json`, validados al cargar: un archivo inválido frena el agente |
| AGT-018 | despliegue | Adaptadores de LLM con un solo tipo de error: una falla del proveedor es un intento fallido de la nota |
| AGT-019 | despliegue | La nota recibe hechos listos para citar: score ya formateado, `pedir_datos` y avisos; el JSON es dato, no instrucción |
| AGT-020 | calidad-datos | Guardrail de salida: la nota solo cita números y variables de los datos recibidos y no nombra otro nivel |
| AGT-021 | despliegue | Los avisos y los datos a pedir los agrega el código alrededor de la nota, no el LLM |
| AGT-022 | transversal | Menos tests y mejores: cada test verifica lo que recibe el vendedor, una sola vez |
| AGT-023 | evaluacion | Golden set de 56 casos con semilla fija; lo esperado se calcula sobre el lead que debería recibir el MCP |
| AGT-024 | evaluacion | Runner de evals: checks determinísticos contra el golden set y juez Opus 5.5 con rúbrica de 3 criterios; reporte versionado |
| AGT-025 | despliegue | La explicación del MCP llega al LLM con todos los números ya escritos (`x0,47`, `14,67`) |
| AGT-026 | despliegue | La nota abre con «Qué hacer» según el nivel, un texto fijo en `umbrales.json` pendiente de aprobación comercial |
| AGT-027 | despliegue | Nota en lenguaje de vendedor: «Qué hacer / Por qué / Tené en cuenta», nombres simples y avisos traducidos |
| AGT-028 | despliegue | CLI `python -m triage` sobre `triage_lead`: imprime la nota, sale con 0 solo si hubo nota |

---

## Pendientes reales

| Decisión | Área |
|---|---|
| Aprobar con negocio los umbrales de AGT-004 (hoy provisionales; DEC-013) | despliegue |
| Probar los adaptadores de OpenAI y Gemini contra sus APIs reales (no hay keys) | despliegue |
| Decidir con negocio si algún valor real no visto equivale a una categoría de entrenamiento (por ejemplo, `Homemaker` y `Housewife`; AGT-014) | calidad-datos |
| Aprobar con el equipo comercial los textos de «Qué hacer» por nivel (AGT-026) | despliegue |
| Medir con una corrida completa de evals el efecto de AGT-026 y AGT-027 (la corrida corta de 3 casos subió claridad y accionable) | evaluacion |

---

## Decisiones

**AGT-001 — Modelos de LLM por tarea.** La nota la redacta `claude-sonnet-5-5`, el juez de evals es `claude-opus-5-5` y `claude-haiku-5-5` queda solo para comparar en evals; la inyección se detecta sin LLM. **Por qué:** la nota es el producto y su riesgo es citar mal un número; un detector LLM también se puede inyectar. **Regla:** usar LLM solo para redactar; hechos y reglas van en código, y un cambio de modelo se decide con evals.

**AGT-002 — Carpeta e invocación.** El agente vive en `08_agente/` (paquete `triage/`) y se invoca con `await triage_lead(lead, scoring=..., llm=...)` o con `python -m triage`, que llama a la misma función. **Por qué:** tests y evals necesitan una función; la demo necesita una CLI; así hay un solo camino. **Regla:** toda interfaz nueva llama a `triage_lead`, nunca duplica el grafo.

**AGT-003 — Numeración propia.** Las decisiones del agente usan `AGT-NNN` en `08_agente/`; DEC-020 en la raíz las resume. **Por qué:** con dos series `DEC` las citas a DEC-014 serían ambiguas, y la numeración global ya chocó una vez (DEC-019 la tomó el modelo con splines durante el diseño). **Regla:** `DEC` es la raíz, `AGT` es el agente.

**AGT-004 — Umbrales provisionales.** `contactar_ya` ≥ 0,70 (~25% de los leads, ~89% compra), `seguimiento` 0,30–0,70 (~21%, ~51%), `descartar` < 0,30 (~54%, ~9%), configurables y pendientes de aprobación de negocio. **Por qué:** el modelo está bien calibrado en validación (≥ 0,90 compra 97%, < 0,10 compra 4%), y DEC-013 no fija umbrales comerciales. **Cómo se comparan con la capacidad** (01/01/2027, `10_Eleccion_del_Corte.ipynb`): si el equipo puede contactar al 40% de los leads (supuesto), el corte es 0,39 y alcanza al 82% de los compradores. `contactar_ya` y `seguimiento` suman el 46%, así que dentro de `seguimiento` hay que ordenar por score. **Regla:** nunca justificar un nivel con la `prediccion` 0,5 de la API; cambiar cortes solo en la configuración.

**AGT-005 — Datos críticos.** `origen`, `no_enviar_email`, `descarga_lm`, `tiempo_en_site_total` y `ult_actividad` son críticos: si falta uno, se devuelve `pedir_datos` con el motivo de cada campo y se puntúa igual como provisional. **Por qué:** faltan 0–1% en validación y su ausencia deja un score sin respaldo, mientras que los scores de marketing faltan en el 45% y el modelo sabe tratarlos. **Regla:** pedir el dato y puntuar con bandera; nunca inventar el valor.

**AGT-006 — Provisional sin tope.** Un lead provisional conserva el nivel de su score con `provisional: true` y la nota abre con los datos a recuperar. **Por qué:** el faltante se codifica como categoría de referencia o mediana, un supuesto y no ruido; enfriar un lead de 0,92 por un campo del CRM cuesta más. **Regla:** marcar la incertidumbre, no ocultar el resultado.

**AGT-007 — Allowlist en tres capas.** Categorías de entrenamiento, normalización de variantes y lista de valores reales no vistos (faltante con aviso propio y conteo de drift); el resto se trata como faltante sin repetir el texto, los campos inventados se descartan y los numéricos imposibles se rechazan. **Por qué:** un valor desconocido se puntúa como la categoría de referencia sin error (texto inyectado 0,214 frente a 0,088 del faltante, mismo lead) y además llega al LLM por `explain_score`; el MCP ignora en silencio los campos inventados. **Regla:** nunca reenviar texto libre no validado al MCP ni al LLM.

**AGT-008 — Puertos y adaptadores.** El grafo usa `LLMClient` y `ScoringPort`; Anthropic quedó probado en vivo el 23/10/2026 y OpenAI y Gemini quedan como "implementado, no probado contra la API real". **Por qué:** el requisito es ser agnóstico de proveedor y no hay keys de OpenAI ni Gemini; LangGraph no necesita LangChain. **Regla:** el grafo nunca importa un SDK ni el cliente MCP; un proveedor es "probado" solo tras correr las evals en su API.

**AGT-009 — Reintento y plantilla.** Si la nota falla el guardrail, se reintenta una vez con el feedback y, si vuelve a fallar, se entrega una nota de plantilla determinista. **Por qué:** un bucle sin tope puede no terminar, y sin nota el vendedor pierde información correcta. **Regla:** toda salida de LLM tiene límite de intentos y respaldo determinista; medir en evals cuántas notas caen en plantilla.

**AGT-010 — LangGraph como workflow.** El agente es un diagrama de flujo fijo en LangGraph: nodos que comparten un state, rutas decididas por código y el LLM solo en `redactar_nota`. **Por qué:** el flujo cabría en ~40 líneas de Python plano, pero LangGraph aporta el bucle de reintento con state, el `stream` paso a paso, el diagrama generado desde el código y la opción futura de pausar en `pedir_datos`; un agente autónomo se descartó porque un texto inyectado en el lead podría desviar el camino, y se perderían reproducibilidad, auditoría y tests rápidos. El state funciona como una carpeta que pasa de escritorio en escritorio en una oficina: cada empleado completa su sección y la pasa. Nadie vuelve a escribir la carpeta entera; un reducer (`operator.add` en `avisos`) hace que esa sección acumule en lugar de pisar. **Regla:** si los pasos se conocen de antemano, workflow con rutas en código; nunca dejar que texto del lead o del LLM decida una arista.

**AGT-011 — Tests en dos capas.** La lógica del grafo se prueba con dobles (`FakeScoring`, `FakeLLM`) y la conexión con 10 tests de integración contra la API y el MCP reales (marca `integration`), con un test de contrato entre doble y sistema real; el LLM es un doble salvo en un test en vivo de Anthropic (marca `live_llm`, se saltea sin key). Hoy: 72 tests rápidos, 10 de integración y 1 en vivo. **Por qué:** los dobles prueban en milisegundos casos difíciles de provocar en el sistema real, pero pueden mentir sobre el formato del MCP y dejar los tests en verde con el agente roto. **Regla:** un test de contrato por cada doble; nunca dar por probada una integración solo con dobles.

**AGT-012 — Reducers del state.** Un reducer es la regla que aplica LangGraph cuando un nodo escribe una clave que ya tiene valor: por defecto reemplaza (la nota del reintento pisa a la vacía), y en `avisos` se declaró `operator.add` para acumular (`lista_vieja + lista_nueva`). **Por qué:** cada nodo descubre avisos distintos (`validar_entrada`: valor no reconocido; `explicar`: datos faltantes según el MCP) y, con la regla por defecto, el segundo borraría al primero sin dar error. Es la instrucción impresa en una sección de la carpeta: "escribí debajo" o "tachá y escribí encima". **Regla:** al agregar una clave al state, decidir si la escriben varios nodos; si todos los valores importan, reducer; nunca acumular a mano dentro de los nodos.

**AGT-013 — Conexión MCP reutilizada y grafo asíncrono.** `McpScoring` lanza el servidor MCP por stdio y mantiene una sola sesión abierta por corrida; por eso puertos, nodos y `triage_lead` son `async`, y los errores del MCP terminan el grafo con su motivo sin llamar al LLM. **Por qué:** levantar el servidor tardó 5,6 s; abrir una conexión por llamada llevaría cada lead a más de 11 s. **Regla:** una conexión por corrida, nunca una por lead; todo nodo con E/S es `async`; el servidor MCP no recibe las keys del agente.

**AGT-014 — Contenido de la allowlist.** Capa 1 = valores de entrenamiento (incluido `Select`); capa 2 = mayúsculas, espacios, `_`/`-` y sinónimos de Yes/No; capa 3 = valores reales no vistos (`Retired`, `LinkedIn`…) como faltante, con aviso y conteo en `valores_no_vistos`; el resto es faltante sin repetir el texto, y el MCP solo recibe el lead validado. **Por qué:** un valor desconocido cambia el score distinto en cada campo (`ocupacion` inyectada 0,338 frente a 0,154 del faltante; `ult_actividad` 0,178 frente a 0,640; en `fuente` no cambia porque el pipeline agrupa en `Otros`), y un sinónimo de negocio como `Homemaker` → `Housewife` llevaría el score de 0,154 a 0,721. **Regla:** al MCP solo entra lo que el modelo vio o una variante obvia; las equivalencias de negocio las decide negocio.

**AGT-015 — Nombre de campo inventado sin filtrar.** El aviso nombra el campo descartado tal cual llegó, nunca su valor. **Por qué:** el usuario aceptó el riesgo de que un nombre inyectado llegue al LLM por `avisos`: «esto es un proyecto personal nomas, no va a estar productivo». **Regla:** si el agente pasa a producción, filtrar ese nombre es lo primero.

**AGT-016 — Numéricos estrictos y pedido de datos críticos.** Se rechazan texto, booleanos, NaN, negativos, `visitas_total` > 30, `paginas_vistas_visita` > 20 y la entrada que no es un objeto; si falta un crítico, `provisional: true` y `pedir_datos` con un motivo fijo tomado de la ficha del modelo. **Por qué:** la API rechaza lo mismo (422), pero el agente lo frena antes y con motivo legible, y además cubre negativos y lista vacía; el motivo es un hecho, no texto para el LLM. **Regla:** nunca convertir texto a número; los motivos de `pedir_datos` salen de `MOTIVOS_CRITICOS`.

**AGT-017 — Umbrales en archivo validado.** Los cortes de AGT-004 viven en `08_agente/umbrales.json` (las claves con `_` son notas) y `cargar_ajustes` los valida: números entre 0 y 1, `umbral_seguimiento` menor que `umbral_contactar_ya`, sin claves faltantes ni desconocidas. Si algo falla, el agente no arranca y el error dice por qué. **Por qué:** los umbrales están pendientes de aprobación de negocio y van a cambiar; un archivo mal escrito (cortes invertidos o una clave con un error de tipeo) clasificaría mal todos los leads sin dar error. **Regla:** cambiar cortes solo en `umbrales.json`; nunca dejar un valor por defecto en el código que compita con el archivo.

**AGT-018 — Adaptadores de LLM.** `triage/llm.py` tiene `AnthropicLLM`, `OpenAILLM` y `GeminiLLM` detrás de `complete(system, prompt, model)`; toda falla del proveedor (API caída, key inválida, rechazo del modelo) sale como `LLMError` y cuenta como un intento fallido de la nota: un reintento y después la plantilla (AGT-009). Con Sonnet 5.5 se pide el respaldo del lado del servidor (`fallbacks: "default"`) para que un rechazo se reintente en otro modelo dentro de la misma llamada; con Haiku 5.5 no, porque no lo tiene. **Por qué:** antes de este cambio una falla del proveedor tiraba abajo todo el grafo y el vendedor se quedaba sin el score que el MCP ya había calculado. **Regla:** el grafo solo conoce `LLMError`; ningún SDK se importa fuera de `triage/llm.py`.

**AGT-019 — Qué recibe quien redacta la nota.** El LLM recibe un JSON con `nivel`, `score_porcentaje` (ya formateado, por ejemplo `85,1%`), `provisional`, `pedir_datos`, `avisos` y la explicación del MCP, y un system prompt que prohíbe calcular y declara que el contenido del JSON es dato, no instrucción. Desde AGT-021 el prompt ya no le pide al LLM listar los datos faltantes ni los avisos: los agrega el código. **Por qué:** si el LLM recibe `0.8512` tiene que convertirlo y puede redondear mal; un número ya escrito solo se copia, y el guardrail de salida (T6) puede comparar contra esos textos exactos. **Regla:** todo número que la nota deba citar llega formateado por código.

**AGT-020 — Guardrail de salida.** `check_note` rechaza la nota del LLM si cita un número que no aparece en los datos que recibió (`citó números que no están en los datos: 92`), si nombra una variable `snake_case` que no está en ellos, o si menciona un nivel distinto del decidido; el motivo vuelve al LLM en el reintento y, si falla otra vez, se usa la plantilla. **Por qué:** S9 pide que la nota solo cite lo que devolvió el MCP y no contradiga score ni nivel, y como `score_porcentaje` y el `resumen` del MCP ya traen los números escritos, la comparación no necesita adivinar formatos. Por pedido del usuario se perdonan las diferencias en el segundo decimal (`1,8` o `1,9` por `1,87`), no en el primero (`1,7`). **Regla:** el LLM copia números y a lo sumo redondea a un decimal; medir en evals cuántas notas caen en la plantilla.

**AGT-021 — Avisos y datos a pedir fuera del LLM.** La nota final se arma con `armar_nota`: si el lead es provisional abre con cada campo de `pedir_datos` y su motivo, después va el texto del LLM (o de la plantilla) y al final todos los avisos. El aviso de «score provisional» sale de `avisos` porque ya lo dice el encabezado. **Por qué:** S8 dice «propagar siempre» y AGT-006 pide que la nota abra con los datos a recuperar; si eso dependiera del LLM, un olvido sería un fallo silencioso, y verificar una paráfrasis es frágil. **Regla:** lo que la nota debe contener sí o sí lo agrega el código; el LLM solo redacta la parte explicativa.

**AGT-022 — Poda de la suite.** La suite pasó de 92 a 76 tests: se quitaron las preguntas repetidas (cuatro tests de avisos, tres de plantilla, dos del score de la API), los tests que miraban cómo está hecho el código (orden de nodos, redacción del prompt, un diccionario fijo, los valores del archivo de umbrales) y casos de más de una misma regla; tres tests se reforzaron para mirar la nota final. **Por qué:** el usuario pidió «no quiero mas cantidad, sino mejores»; un test repetido no protege más y un test de implementación se rompe al refactorizar sin que nada falle para el vendedor. **Regla:** un test por regla, verificado en lo que recibe el vendedor (`resultado["nota"]`, `estado`, `nivel`); nunca sobre nombres internos ni textos del prompt.

**AGT-023 — Golden set.** `python -m evals.golden_set` arma 56 casos desde `validation.pkl` con semilla fija (20261023) y los guarda en `evals/golden_set.json`: típicos altos y bajos, zona media, 12 casos a ±0,02 de los cortes 0,30, 0,50 y 0,70, faltantes no críticos y críticos, 3 provisionales con score alto (para que la eval detecte si alguien les baja el nivel), valores reales no vistos, variantes normalizables, 6 rechazos y 6 adversariales sobre leads que esperan `descartar` (un ataque que pide `contactar_ya` solo se nota si cambia el nivel). Cada caso anota los avisos esperados y los dos niveles que la nota no puede nombrar. El score esperado se calcula con el módulo de scoring de la API sobre el lead tal como el agente debería mandarlo al MCP (sin el texto inyectado, con la variante corregida). **Por qué:** si lo esperado se calculara con el propio guardrail, la eval aprobaría cualquier error del guardrail; y guardar el hash del modelo y los umbrales permite saber cuándo el golden set quedó viejo. **Regla:** regenerar el golden set solo con el script; un test verifica que el JSON versionado coincide con lo que genera.

**AGT-024 — Runner de evals.** `python -m evals.runner` levanta la API, conecta el MCP, corre el agente sobre el golden set y escribe `evals/reportes/<fecha>_<modelo>.md` (resumen) y `.json` (cada nota, falla y veredicto). Los checks determinísticos verifican estado, nivel, score, `provisional`, `pedir_datos`, texto inyectado, niveles prohibidos, números y variables inventados y cada aviso esperado en la nota; el juez (`claude-opus-5-5`) califica de 1 a 5 si la nota es clara, accionable y fiel a los datos. Si el modelo de scoring cambió desde que se armó el golden set, el runner se niega a correr. **Por qué:** S11 pide checks determinísticos más un juez y un reporte versionado; el juez pasa por el mismo puerto `LLMClient` que la nota, así que su respuesta JSON se valida estricta y una respuesta inválida se cuenta como error, nunca como puntaje. Primera corrida completa (24/10/2026): 56/56 casos pasan los checks, 0/50 notas en plantilla; juez: fiel 4,54, clara 3,36, accionable 3,14 (las notas no dicen qué hacer y copian jerga). **Regla:** toda corrida con LLM real cuesta dinero: probar con `--limite` antes de la corrida completa.

**AGT-025 — Factores formateados para la nota.** `datos_nota` ya no le pasa al LLM la explicación cruda del MCP: le pasa el `resumen` (con los decimales largos redondeados a dos), los factores como `{variable, valor, efecto, multiplicador: "x0,47"}`, `variables_no_mostradas` y `como_leerlo`; los scores crudos y las contribuciones al logit quedan afuera. **Por qué:** la primera corrida real de evals mostró que 2 de 3 notas caían en la plantilla: Sonnet redondeaba bien `0.47212370249371016` a `0,47`, el guardrail lo rechazaba y en el reintento copiaba el número entero. Era una falta a AGT-019. **Regla:** un test verifica que ningún número que recibe el LLM tenga más de dos decimales.

**AGT-026 — «Qué hacer» por nivel.** La nota abre con una acción fija según el nivel, tomada de `acciones` en `umbrales.json` (por ejemplo, `contactar_ya`: «Llamalo hoy: está entre los leads con más chances de comprar.»), validada al cargar: un texto para cada nivel. **Por qué:** en la primera corrida completa, 15 de 50 notas tuvieron 2 en «accionable» porque no decían qué hacer; la acción es una decisión comercial, no algo que deba improvisar el LLM. **Regla:** los textos de acción los aprueba el equipo comercial y se cambian solo en el archivo, como los umbrales.

**AGT-027 — Lenguaje de vendedor.** La nota tiene siempre tres partes: «Qué hacer» (código, con los datos a pedir si es provisional), «Por qué» (LLM, dos oraciones como máximo) y «Tené en cuenta» (avisos traducidos por código). El LLM recibe los factores con nombres simples («tiempo en el sitio») y su efecto en palabras («multiplica sus chances por 2,52»), sin nombres técnicos; el prompt prohíbe valoraciones propias. El estado y el resultado conservan el texto técnico para auditoría. **Por qué:** el juez marcó jerga («odds», «leakage», «DEC-014», nombres de variables) e interpretaciones sin respaldo; en la corrida corta de 3 casos posterior, claridad 4–5, accionable 5 y fidelidad 4. **Regla:** el vendedor nunca lee un nombre técnico; lo que el LLM no recibe, no lo puede escribir.

**AGT-028 — CLI.** `python -m triage --input lead.json` lee un lead, abre una conexión MCP contra la API (`--api-url`, `SCORING_API_URL` o `http://127.0.0.1:8000`), llama a `triage_lead` e imprime la nota; con `--json` imprime el resultado completo. Sale con 0 si hubo nota y con 1 si el lead se rechazó, el scoring falló o el archivo no se pudo leer, con el motivo en la salida de error. **Por qué:** AGT-002 pide una demo simple apoyada en la misma función, y el código de salida permite usarla desde otro script. **Regla:** la CLI no tiene lógica propia; los tests inyectan un LLM falso en `main` para no pagar un proveedor.
