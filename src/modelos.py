"""Preparacion de variables y entrenamiento de los modelos supervisados.

Dos tareas sobre datos/viajes_muestra.csv:

  * CLASIFICACION: predecir si un viaje tendra demora alta (demora_alta = 1 si
    tarda 12 minutos o mas por encima de lo que estima A*).
  * REGRESION: predecir el tiempo real del viaje en minutos (tiempo_real_min).

El modelo central es el ARBOL DE DECISION (Palma Mendez, 2008, cap. 17), que
se compara con otros modelos de referencia. Las variables de entrada son solo
las que se conocen ANTES de viajar (hora, dia, lluvia, ruta de A*...). Nunca
se usan tiempo_real_min ni retraso_min como entrada, porque son la respuesta.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos" / "viajes_muestra.csv"
SEMILLA = 2026

NUMERICAS = ["hora", "hora_pico", "sentido_cargado", "lluvia", "evento_especial", "fin_de_semana",
             "tiempo_estimado_min", "distancia_km", "n_estaciones", "n_transbordos",
             "usa_caracas", "origen_es_portal"]
CATEGORICAS = ["dia_semana", "zona_origen", "zona_destino", "troncal_principal"]
ENTRADAS = NUMERICAS + CATEGORICAS
PROHIBIDAS = {"tiempo_real_min", "retraso_min", "demora_alta"}   # objetivos: nunca como entrada


def cargar(ruta: Path = DATOS) -> pd.DataFrame:
    df = pd.read_csv(ruta)
    faltan = set(ENTRADAS + ["tiempo_real_min", "demora_alta"]) - set(df.columns)
    if faltan:
        raise ValueError(f"Faltan columnas en el archivo: {sorted(faltan)}")
    return df


def preprocesador(escalar: bool = False) -> ColumnTransformer:
    num = StandardScaler() if escalar else "passthrough"
    return ColumnTransformer([
        ("num", num, NUMERICAS),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAS),
    ], verbose_feature_names_out=False)


def dividir(df: pd.DataFrame):
    """80 % entrenamiento y 20 % prueba, estratificado por la clase."""
    X = df[ENTRADAS]
    return train_test_split(X, df["demora_alta"], df["tiempo_real_min"], test_size=0.2,
                            random_state=SEMILLA, stratify=df["demora_alta"])


# ---------------------------------------------------------------------------
# Clasificacion
# ---------------------------------------------------------------------------
def arbol_clasificador_ajustado(X_tr, y_tr) -> GridSearchCV:
    """Busca la profundidad y el tamano de hoja con validacion cruzada de 5 pliegues."""
    pipe = Pipeline([("prep", preprocesador()),
                     ("modelo", DecisionTreeClassifier(criterion="entropy", random_state=SEMILLA))])
    rejilla = {"modelo__max_depth": [2, 3, 4, 5, 6, 8, 10, None],
               "modelo__min_samples_leaf": [1, 10, 30, 60]}
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEMILLA)
    busq = GridSearchCV(pipe, rejilla, scoring="f1", cv=cv, n_jobs=-1)
    busq.fit(X_tr, y_tr)
    return busq


def arbol_legible(X_tr, y_tr, profundidad: int = 3) -> Pipeline:
    """Arbol pequeno para leer sus reglas SI-ENTONCES (explicacion del modelo)."""
    pipe = Pipeline([("prep", preprocesador()),
                     ("modelo", DecisionTreeClassifier(criterion="entropy", max_depth=profundidad,
                                                       min_samples_leaf=30, random_state=SEMILLA))])
    return pipe.fit(X_tr, y_tr)


def clasificadores_referencia() -> dict:
    return {
        "Linea base (clase mayoritaria)": Pipeline([("prep", preprocesador()),
                                                    ("modelo", DummyClassifier(strategy="most_frequent"))]),
        "Regresion logistica": Pipeline([("prep", preprocesador(escalar=True)),
                                         ("modelo", LogisticRegression(max_iter=2000))]),
        "K vecinos (k = 15)": Pipeline([("prep", preprocesador(escalar=True)),
                                        ("modelo", KNeighborsClassifier(n_neighbors=15))]),
        "Bosque aleatorio (200 arboles)": Pipeline([("prep", preprocesador()),
                                                    ("modelo", RandomForestClassifier(
                                                        n_estimators=200, min_samples_leaf=5,
                                                        random_state=SEMILLA, n_jobs=-1))]),
    }


# ---------------------------------------------------------------------------
# Regresion
# ---------------------------------------------------------------------------
def arbol_regresor_ajustado(X_tr, t_tr) -> GridSearchCV:
    pipe = Pipeline([("prep", preprocesador()),
                     ("modelo", DecisionTreeRegressor(random_state=SEMILLA))])
    rejilla = {"modelo__max_depth": [3, 4, 5, 6, 8, 10, 12, None],
               "modelo__min_samples_leaf": [1, 10, 30, 60]}
    busq = GridSearchCV(pipe, rejilla, scoring="neg_mean_absolute_error", cv=5, n_jobs=-1)
    busq.fit(X_tr, t_tr)
    return busq


def regresores_referencia() -> dict:
    return {
        "Regresion lineal": Pipeline([("prep", preprocesador(escalar=True)),
                                      ("modelo", LinearRegression())]),
        "Bosque aleatorio (200 arboles)": Pipeline([("prep", preprocesador()),
                                                    ("modelo", RandomForestRegressor(
                                                        n_estimators=200, min_samples_leaf=5,
                                                        random_state=SEMILLA, n_jobs=-1))]),
    }


def nombres_variables(pipe: Pipeline) -> list[str]:
    return list(pipe.named_steps["prep"].get_feature_names_out())


def importancias(pipe: Pipeline) -> pd.Series:
    modelo = pipe.named_steps["modelo"]
    return pd.Series(modelo.feature_importances_, index=nombres_variables(pipe)).sort_values(ascending=False)


def metricas_regresion(real, pred) -> dict:
    err = np.asarray(pred) - np.asarray(real)
    ss_res = float((err ** 2).sum())
    ss_tot = float(((np.asarray(real) - np.mean(real)) ** 2).sum())
    return {"MAE_min": float(np.abs(err).mean()), "RMSE_min": float(np.sqrt((err ** 2).mean())),
            "R2": 1 - ss_res / ss_tot}
