# ¿A qué posibles clientes conviene contactar primero?

**De cada 100 personas que dejan sus datos, compran unas 38. Con un caso de práctica público, el de una empresa de cursos online, este proyecto estima quiénes son y le dice al vendedor qué hacer con cada una.**

![Contactando a 4 de cada 10 personas se llega al 81 % de los compradores si se eligen con el modelo, y al 40 % si se eligen al azar](docs/img/compradores_alcanzados.png)

`Python` · `scikit-learn` · `FastAPI` · `MCP` · `LangGraph`

> El resultado vale para personas con las que ya hubo algún contacto. Para alguien recién registrado el modelo acierta menos, y [también está medido](docs/resultados.md#cuándo-vale-cada-resultado).

## El proyecto en un minuto

- **El problema.** El equipo comercial no llega a contactar a todos. Sin un orden, pierde tiempo con quienes no van a comprar.
- **La solución.** Un modelo (regresión logística) estima la probabilidad de compra de cada persona, de 0 a 1. Un agente con IA convierte ese puntaje en una nota para el vendedor, con qué hacer y por qué.
- **El resultado.** Contactando al 40 % se llega al 81 % de los compradores. Eligiendo al azar sería el 40 %. Está medido en 2.722 personas que el modelo no había visto.

## Lo que aprendí

1. **Un buen resultado puede depender de datos que todavía no existen.** Cuatro datos, como la última actividad, quizás se cargan después del primer contacto. Sin ellos, la capacidad de ordenar (ROC AUC: 0,5 es azar y 1 es perfecto) baja de 0,91 a 0,84.
2. **El corte lo decide el negocio, no el modelo.** En vez del 0,5 habitual, elegí 0,39: el puntaje que alcanza si el equipo puede contactar al 40 %. Con 0,5 se llegaba al 76 % de los compradores y sobraba capacidad.
3. **El modelo más preciso no siempre es el que conviene.** Uno basado en árboles de decisión ordena apenas mejor (0,919 contra 0,914). Me quedé con el que permite explicar cada puntaje con exactitud.
4. **Que una nota sea correcta no la hace útil.** El agente pasó sus 56 casos de prueba, pero otro modelo de IA, usado como juez, puntuó sus notas con 3,14 de 5 en utilidad para actuar. Por eso ahora cada nota dice qué hacer. Esa evaluación es anterior al corte de 0,39 y falta repetirla.

## Qué hay adentro

| Parte | Qué muestra |
|---|---|
| [Control de fuga de datos](03_notebooks/09_Momento_Scoring.ipynb) | Cuánto depende el modelo de datos dudosos |
| [Decisión de negocio](03_notebooks/10_Eleccion_del_Corte.ipynb) | Cómo elegir a cuántos contactar, con o sin costos |
| [Comparación de modelos](03_notebooks/11_Comparacion_Arboles.ipynb) | Precisión contra facilidad de explicar |
| [API](07_despliegue/api/) | El modelo listo para otros programas, con tests |
| [Conexión con Claude](07_despliegue/mcp_server/) | Pedir un puntaje en lenguaje común |
| [Agente con IA](08_agente/) | Notas para el vendedor, con controles para que no invente datos |

**Para seguir leyendo:** [resultados completos](docs/resultados.md) · [cómo reproducir](docs/reproducir.md) · [por qué se tomó cada decisión](decisions.md)

## Cómo correrlo

Desde la raíz del repo, probado con Python 3.13:

```bash
pip install -r 07_despliegue/api/requirements.txt       # instala lo necesario
uvicorn api.main:app --app-dir 07_despliegue            # levanta la API con el modelo ya entrenado
```

En `http://127.0.0.1:8000/docs` se puede probar desde el navegador. Para reentrenar el modelo hace falta un archivo que no está en el repo: ver [la guía](docs/reproducir.md).

## Límites

- Los datos son de un caso de práctica: muestran que el método funciona, no cuánto ganaría una empresa real.
- Que el equipo pueda contactar al 40 % es un supuesto.
- El modelo predice quién compra, no quién compra gracias al contacto. [Todos los límites](docs/resultados.md#limitaciones).

**Próximo paso:** repetir la evaluación del agente con el corte actual.
