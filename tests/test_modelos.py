"""Pruebas automaticas del componente de aprendizaje supervisado.

Ejecutar desde la raiz del proyecto:  python -m pytest -v
"""
import json

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import f1_score

from red.busqueda import SistemaRutas
from src import generar_datos as g
from src import modelos as m
from src import predecir as p


@pytest.fixture(scope="module")
def datos():
    return m.cargar()


@pytest.fixture(scope="module")
def particion(datos):
    return m.dividir(datos)


# ----------------------------------------------------------------- datos
def test_dataset_tamano_y_sin_vacios(datos):
    assert len(datos) == 8000
    assert datos.isna().sum().sum() == 0


def test_rangos_validos(datos):
    assert datos.hora.between(5, 22).all()
    assert datos.n_transbordos.between(0, 3).all()
    assert (datos.tiempo_estimado_min > 0).all()
    assert (datos.tiempo_real_min >= 0.9 * datos.tiempo_estimado_min - 0.01).all()
    assert set(datos.demora_alta.unique()) == {0, 1}
    assert (datos.origen != datos.destino).all()


def test_clase_coincide_con_su_definicion(datos):
    calculada = (datos.tiempo_real_min - datos.tiempo_estimado_min).round(2) >= g.UMBRAL_DEMORA_MIN
    assert (calculada.astype(int) == datos.demora_alta).mean() > 0.999


def test_generador_reproducible():
    _, a = g.simular_viajes(300, semilla=11)
    _, b = g.simular_viajes(300, semilla=11)
    _, c = g.simular_viajes(300, semilla=12)
    pd.testing.assert_frame_equal(a, b)
    assert not a.equals(c)


def test_tiempo_estimado_igual_a_estrella(datos):
    """La columna tiempo_estimado_min sale exactamente del A* de la Actividad 2."""
    sis = SistemaRutas()
    for _, fila in datos.sample(15, random_state=1).iterrows():
        assert sis.a_estrella(fila.origen, fila.destino).minutos == pytest.approx(fila.tiempo_estimado_min, abs=0.01)


# ----------------------------------------------------------------- modelos
def test_sin_fuga_de_informacion():
    assert not (set(m.ENTRADAS) & m.PROHIBIDAS)


def test_particion_estratificada(particion):
    X_tr, X_te, y_tr, y_te, *_ = particion
    assert len(X_te) == 1600 and len(X_tr) == 6400
    assert abs(y_tr.mean() - y_te.mean()) < 0.01


def test_arbol_supera_linea_base(particion):
    X_tr, X_te, y_tr, y_te, *_ = particion
    arbol = m.arbol_legible(X_tr, y_tr, profundidad=4)
    assert f1_score(y_te, arbol.predict(X_te)) > 0.6     # la linea base tiene F1 = 0


def test_arbol_regresion_mejora_a_estrella(particion):
    X_tr, X_te, _, _, t_tr, t_te = particion
    busq = m.arbol_regresor_ajustado(X_tr, t_tr)
    arbol = m.metricas_regresion(t_te, busq.predict(X_te))["MAE_min"]
    base = m.metricas_regresion(t_te, X_te["tiempo_estimado_min"])["MAE_min"]
    assert arbol < 0.6 * base


def test_metricas_regresion_caso_conocido():
    r = m.metricas_regresion([10, 20, 30], [12, 18, 30])
    assert r["MAE_min"] == pytest.approx(4 / 3)
    assert r["RMSE_min"] == pytest.approx(np.sqrt(8 / 3))


def test_resultados_guardados():
    met = json.loads((m.RAIZ / "resultados" / "metricas.json").read_text(encoding="utf-8"))
    assert met["n_viajes"] == 8000
    reglas = (m.RAIZ / "resultados" / "reglas_arbol.txt").read_text(encoding="utf-8")
    assert "sentido_cargado" in reglas


# ----------------------------------------------------------------- prediccion
def test_prediccion_sentido_cargado_es_mas_riesgosa():
    sis = SistemaRutas()
    ida = p.predecir("Portal de Usme", "Calle 100", 7, "lunes", sis=sis)        # con el flujo de la manana
    vuelta = p.predecir("Calle 100", "Portal de Usme", 7, "lunes", sis=sis)     # contra el flujo
    assert ida["sentido_cargado"] == 1 and vuelta["sentido_cargado"] == 0
    assert ida["prob_demora_alta"] > vuelta["prob_demora_alta"]
    assert ida["tiempo_predicho_min"] > ida["tiempo_estimado_A*_min"]


def test_prediccion_valida_entradas():
    with pytest.raises(ValueError):
        p.predecir("Portal de Usme", "Portal de Usme", 7, "lunes")
    with pytest.raises(ValueError):
        p.predecir("Portal de Usme", "Calle 100", 3, "lunes")
    with pytest.raises(ValueError):
        p.predecir("Estacion Inventada", "Calle 100", 7, "lunes")
