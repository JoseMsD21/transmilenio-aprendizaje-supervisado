# TransMilenio: aprendizaje supervisado para predecir la demora de un viaje

Actividad 3 – Métodos de aprendizaje supervisado · Inteligencia Artificial · IBERO
Autor: Jose Miguel Silva Díaz

**Video explicativo (máx. 5 min):** [pegar enlace] · **Descripción de los datos:** [docs/Descripcion_datos_Actividad_3.pdf](docs/Descripcion_datos_Actividad_3.pdf) · **Pruebas:** [docs/Pruebas_Actividad_3_Jose_Silva.pdf](docs/Pruebas_Actividad_3_Jose_Silva.pdf)

Este proyecto continúa el de la Actividad 2 ([ruta-transmilenio-ia](https://github.com/JoseMSD21/ruta-transmilenio-ia)). Allí, un sistema basado en reglas y la búsqueda A* calculaban la mejor ruta entre dos estaciones y su **tiempo estimado**. Ese estimado no tiene en cuenta la hora, la lluvia ni el sentido en que van llenos los buses. Este proyecto entrena modelos supervisados que aprenden de viajes anteriores para responder dos preguntas:

1. **Clasificación:** ¿este viaje va a tener una **demora alta**, es decir, 12 minutos o más por encima de lo que estimó A*?
2. **Regresión:** ¿cuántos **minutos reales** va a tardar?

El modelo central es el **árbol de decisión** (Palma Méndez, 2008, cap. 17). Se compara con una línea base, regresión logística, K vecinos y bosque aleatorio.

## Estructura

```
datos/
  estaciones.csv            69 estaciones de la red (troncales, coordenadas aproximadas, zona)
  viajes_muestra.csv        8.000 viajes simulados (24 columnas)
  diccionario_datos.csv     qué significa cada columna y de dónde sale
red/                        sistema de la Actividad 2 (motor de reglas + A*), reutilizado
base_conocimiento/          hechos y reglas de la red (Actividad 2)
src/
  generar_datos.py          construye los dos CSV de datos/
  modelos.py                variables de entrada, árboles y modelos de comparación
  entrenar.py               entrena, evalúa y guarda modelos, métricas y figuras
  predecir.py               predice un viaje nuevo desde la línea de comandos
resultados/                 metricas.json, reglas_arbol.txt, modelos .joblib y figuras
tests/test_modelos.py       13 pruebas automáticas
docs/                       descripción de los datos y documento de pruebas (PDF)
```

## Instalación

Requiere Python 3.10 o superior.

```bash
git clone https://github.com/JoseMSD21/transmilenio-aprendizaje-supervisado.git
cd transmilenio-aprendizaje-supervisado
pip install -r requirements.txt
```

## Comandos

```bash
# 1. Generar los datos (8.000 viajes, semilla 2026; siempre da el mismo archivo)
python -m src.generar_datos

# 2. Entrenar y evaluar los modelos (unos 10 segundos)
python -m src.entrenar

# 3. Predecir un viaje nuevo
python -m src.predecir --origen "Portal de Usme" --destino "Calle 100" --hora 7 --dia lunes
python -m src.predecir --origen "Calle 100" --destino "Portal de Usme" --hora 7 --dia lunes
python -m src.predecir --origen "Calle 100" --destino "Portal de Usme" --hora 18 --dia lunes --lluvia

# 4. Pruebas automáticas
python -m pytest -v
```

## Resultados (conjunto de prueba, 1.600 viajes)

**Clasificación (demora alta, 26 % de los viajes):**

| Modelo | Exactitud | Precisión | Sensibilidad | F1 | AUC |
|---|---|---|---|---|---|
| Línea base (siempre "normal") | 0,741 | 0,000 | 0,000 | 0,000 | 0,500 |
| **Árbol de decisión** (entropía, profundidad 6, hoja mín. 10) | 0,897 | 0,851 | 0,730 | 0,786 | 0,935 |
| Regresión logística | 0,900 | 0,835 | 0,766 | 0,799 | 0,950 |
| K vecinos (k = 15) | 0,904 | 0,880 | 0,728 | 0,797 | 0,949 |
| Bosque aleatorio (200 árboles) | 0,898 | 0,872 | 0,708 | 0,782 | 0,951 |

**Regresión (tiempo real en minutos):**

| Modelo | Error absoluto medio (min) | RMSE (min) | R² |
|---|---|---|---|
| Línea base: estimado de A* (Actividad 2) | 9,47 | 13,46 | 0,730 |
| **Árbol de regresión** (profundidad 10, hoja mín. 10) | 3,69 | 5,10 | 0,961 |
| Regresión lineal | 3,92 | 5,23 | 0,959 |
| Bosque aleatorio (200 árboles) | 3,27 | 4,52 | 0,970 |

Las variables que más usa el árbol son el **sentido de la congestión** (44 %), el **tiempo estimado por A*** (23 %), la **lluvia**, la **hora pico** y los **transbordos**. Las reglas del árbol de profundidad 3 están en `resultados/reglas_arbol.txt`.

## Sobre los datos

TransMilenio publica datos abiertos de estaciones, validaciones (entradas) y horarios GTFS, pero no el tiempo real que tarda cada viaje de puerta a puerta. Por eso, como permite la guía de la actividad, se construyó una **muestra simulada** a partir de la red de la Actividad 2, con supuestos explícitos documentados en `src/generar_datos.py` y en `docs/Descripcion_datos_Actividad_3.pdf`. **Los resultados muestran lo que aprenden los modelos sobre esa muestra, no mediciones reales del sistema.**
