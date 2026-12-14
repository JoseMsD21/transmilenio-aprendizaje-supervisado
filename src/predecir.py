"""Predice el tiempo real y el riesgo de demora de un viaje nuevo.

Une las dos actividades: A* (Actividad 2) calcula la ruta y el tiempo estimado,
y los arboles de decision (Actividad 3) corrigen ese estimado segun la hora,
el dia, la lluvia y el sentido de la congestion.

Requiere haber corrido antes:  python -m src.entrenar

Ejemplos:
    python -m src.predecir --origen "Portal de Usme" --destino "Calle 100" --hora 7 --dia lunes
    python -m src.predecir --origen "Calle 100" --destino "Portal de Usme" --hora 7 --dia lunes --lluvia
    python -m src.predecir --origen "Heroes" --destino "Portal de la 80" --hora 18 --dia viernes --evento
"""
from __future__ import annotations

import argparse

import joblib
import pandas as pd

from red.busqueda import SistemaRutas

from . import generar_datos as g
from . import modelos as m

RESULTADOS = m.RAIZ / "resultados"


def construir_viaje(sis: SistemaRutas, origen: str, destino: str, hora: int, dia: str,
                    lluvia: bool = False, evento: bool = False) -> pd.DataFrame:
    """Arma la fila de entrada con las mismas variables que se usaron al entrenar."""
    if dia not in g.DIAS:
        raise ValueError(f"Dia no valido: {dia}. Use uno de {g.DIAS}")
    if not 5 <= hora <= 22:
        raise ValueError("La hora debe estar entre 5 y 22 (horario de operacion del modelo)")
    o, d = sis.resolver_nombre(origen), sis.resolver_nombre(destino)
    if o == d:
        raise ValueError("El origen y el destino deben ser distintos")
    est = g.tabla_estaciones(sis).set_index("estacion")
    ruta = g._datos_ruta(sis, o, d, {})
    fin_semana = int(g.DIAS.index(dia) >= 5)
    pico = int(hora in g.HORAS_PICO and not fin_semana)
    orden = {"sur": 0, "centro": 1, "norte": 2}
    zo, zd = est.loc[o, "zona"], est.loc[d, "zona"]
    hacia_centro = orden[zd] > orden[zo] or (zo == "sur" and zd != "sur")
    cargado = int(pico and ((hora <= 9 and hacia_centro) or (hora >= 16 and not hacia_centro)))
    fila = {"hora": hora, "hora_pico": pico, "sentido_cargado": cargado, "lluvia": int(lluvia),
            "evento_especial": int(evento), "fin_de_semana": fin_semana, "dia_semana": dia,
            "zona_origen": zo, "zona_destino": zd, "origen_es_portal": int(o.lower().startswith("portal")),
            **ruta}
    return pd.DataFrame([fila])[m.ENTRADAS], o, d


def predecir(origen, destino, hora, dia, lluvia=False, evento=False, sis=None) -> dict:
    sis = sis or SistemaRutas()
    X, o, d = construir_viaje(sis, origen, destino, hora, dia, lluvia, evento)
    clasif = joblib.load(RESULTADOS / "arbol_clasificador.joblib")
    regres = joblib.load(RESULTADOS / "arbol_regresor.joblib")
    return {"origen": o, "destino": d,
            "tiempo_estimado_A*_min": float(X["tiempo_estimado_min"].iloc[0]),
            "transbordos": int(X["n_transbordos"].iloc[0]),
            "sentido_cargado": int(X["sentido_cargado"].iloc[0]),
            "tiempo_predicho_min": round(float(regres.predict(X)[0]), 1),
            "prob_demora_alta": round(float(clasif.predict_proba(X)[0, 1]), 3)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--origen", required=True)
    ap.add_argument("--destino", required=True)
    ap.add_argument("--hora", type=int, required=True, help="hora de salida, de 5 a 22")
    ap.add_argument("--dia", required=True, choices=g.DIAS)
    ap.add_argument("--lluvia", action="store_true", help="esta lloviendo")
    ap.add_argument("--evento", action="store_true", help="hay un evento especial (partido, concierto)")
    a = ap.parse_args(argv)
    r = predecir(a.origen, a.destino, a.hora, a.dia, a.lluvia, a.evento)
    print(f"Viaje: {r['origen']} -> {r['destino']}  ({a.dia}, {a.hora}:00"
          f"{', con lluvia' if a.lluvia else ''}{', con evento' if a.evento else ''})")
    print(f"  Estimado de A* (Actividad 2): {r['tiempo_estimado_A*_min']:.1f} min, {r['transbordos']} transbordo(s)")
    print(f"  Sentido de la congestion:     {'SI (bus lleno en esa direccion)' if r['sentido_cargado'] else 'no'}")
    print(f"  Tiempo predicho por el arbol: {r['tiempo_predicho_min']:.1f} min")
    nivel = "ALTO" if r["prob_demora_alta"] >= 0.5 else "bajo"
    print(f"  Riesgo de demora alta:        {r['prob_demora_alta']:.0%} ({nivel})")


if __name__ == "__main__":
    main()
