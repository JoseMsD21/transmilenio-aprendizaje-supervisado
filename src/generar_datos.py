"""Genera los datos del proyecto a partir de la red de la Actividad 2.

Produce dos archivos en datos/:

1. estaciones.csv: una fila por estacion de la red simplificada (69 estaciones),
   con sus troncales, coordenadas aproximadas y tipo (portal, intercambio...).
2. viajes_muestra.csv: una MUESTRA SIMULADA de viajes. Para cada viaje se
   calcula la ruta con A* (sistema de la Actividad 2) y se simula el tiempo
   real que tarda el pasajero segun la hora, el dia, la lluvia y los eventos.

Por que simulado: los datos abiertos de TransMilenio publican validaciones
(entradas por estacion) y horarios GTFS, pero no el tiempo real de puerta a
puerta de cada viaje, que es lo que se quiere predecir. Por eso se construye
una muestra con supuestos explicitos (ver SUPUESTOS abajo y
docs/Descripcion_datos.pdf). La semilla fija hace que el archivo sea
reproducible: con la misma semilla se obtienen exactamente los mismos datos.

Uso:
    python -m src.generar_datos            # 8000 viajes, semilla 2026
    python -m src.generar_datos --n 2000 --semilla 7
"""
from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from red.busqueda import SistemaRutas

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"

DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]

# ---------------------------------------------------------------------------
# SUPUESTOS de la simulacion (todos editables y documentados)
# ---------------------------------------------------------------------------
FECHA_INICIO = date(2026, 1, 12)          # primer lunes habil despues de festivos
DIAS_PERIODO = 154                        # unas 22 semanas (enero a junio de 2026)
MESES_LLUVIOSOS = {4, 5}                  # temporada de lluvias de abril y mayo en Bogota
PROB_LLUVIA = {"lluvioso": 0.45, "seco": 0.22}
PROB_EVENTO = 0.03                        # partido, concierto o manifestacion
HORAS_PICO = {6, 7, 8, 17, 18, 19}
UMBRAL_DEMORA_MIN = 12.0                 # minutos de retraso para llamar "alta" a la demora
# Peso de cada hora del dia (5 a 22) para repartir la demanda: picos de manana y tarde
PESO_HORA = {5: 3, 6: 9, 7: 10, 8: 7, 9: 4, 10: 3, 11: 3, 12: 4, 13: 4, 14: 3,
             15: 3, 16: 5, 17: 8, 18: 9, 19: 6, 20: 3, 21: 2, 22: 1}


def tabla_estaciones(sis: SistemaRutas) -> pd.DataFrame:
    filas = []
    for est in sis.estaciones_nombres:
        x, y = sis.coord[est]
        troncales = sorted(sis.troncales_de[est])
        filas.append({
            "estacion": est,
            "troncales": "|".join(troncales),
            "n_troncales": len(troncales),
            "carrera_aprox": x,
            "calle_aprox": y,
            "es_portal": int(est.lower().startswith("portal")),
            "es_intercambio": int(len(troncales) > 1),
            "zona": "sur" if y < 0 else ("centro" if y <= 45 else "norte"),
        })
    return pd.DataFrame(filas)


def _peso_origen(fila) -> float:
    # Los portales y los intercambios reciben mas viajes (llegan alimentadores y transbordos)
    return 1.0 + 2.0 * fila.es_portal + 1.0 * fila.es_intercambio


def _peso_destino(fila) -> float:
    # Mas destinos en el centro y el norte (empleo y estudio)
    return {"sur": 1.0, "centro": 2.5, "norte": 2.0}[fila.zona] + 0.5 * fila.es_intercambio


def _datos_ruta(sis: SistemaRutas, o: str, d: str, cache: dict) -> dict:
    if (o, d) in cache:
        return cache[(o, d)]
    res = sis.a_estrella(o, d)
    estaciones = res.estaciones
    distancia = sum(sis.distancia_km(a, b) for a, b in zip(estaciones, estaciones[1:]))
    troncales = [e[1] for e in res.camino]
    principal = max(set(troncales), key=troncales.count)
    info = {
        "tiempo_estimado_min": round(res.minutos, 2),
        "distancia_km": round(distancia, 2),
        "n_estaciones": len(estaciones) - 1,
        "n_transbordos": res.contar_transbordos(sis.directos),
        "troncal_principal": principal,
        "usa_caracas": int(any(t in ("a", "h") for t in troncales)),
    }
    cache[(o, d)] = info
    return info


def simular_viajes(n: int = 8000, semilla: int = 2026) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(semilla)
    sis = SistemaRutas()
    est = tabla_estaciones(sis)
    p_o = est.apply(_peso_origen, axis=1).to_numpy()
    p_d = est.apply(_peso_destino, axis=1).to_numpy()
    p_o, p_d = p_o / p_o.sum(), p_d / p_d.sum()
    horas = np.array(list(PESO_HORA))
    p_h = np.array(list(PESO_HORA.values()), dtype=float)
    p_h /= p_h.sum()
    zona = dict(zip(est.estacion, est.zona))
    troncal_origen = {e: sis.troncales_de[e] for e in est.estacion}

    cache, filas = {}, []
    while len(filas) < n:
        o = est.estacion.iloc[rng.choice(len(est), p=p_o)]
        d = est.estacion.iloc[rng.choice(len(est), p=p_d)]
        if o == d:
            continue
        fecha = FECHA_INICIO + timedelta(days=int(rng.integers(0, DIAS_PERIODO)))
        dia = DIAS[fecha.weekday()]
        fin_semana = int(fecha.weekday() >= 5)
        hora = int(rng.choice(horas, p=p_h))
        pico = int(hora in HORAS_PICO and not fin_semana)
        lluvia = int(rng.random() < PROB_LLUVIA["lluvioso" if fecha.month in MESES_LLUVIOSOS else "seco"])
        evento = int(rng.random() < PROB_EVENTO)
        r = _datos_ruta(sis, o, d, cache)

        # ------------------- tiempo real simulado (variable objetivo) -------------------
        # Sentido de la congestion: en el pico de la manana los buses van llenos hacia el
        # centro y el norte; en el de la tarde, de regreso hacia el sur y los portales.
        orden = {"sur": 0, "centro": 1, "norte": 2}
        hacia_centro = orden[zona[d]] > orden[zona[o]] or (zona[o] == "sur" and zona[d] != "sur")
        sentido_cargado = int(pico and ((hora <= 9 and hacia_centro) or (hora >= 16 and not hacia_centro)))
        # factor de congestion sobre el tiempo en movimiento que estima A*
        factor = 1.0 + 0.08 * pico + 0.22 * sentido_cargado + 0.10 * lluvia \
            + 0.10 * sentido_cargado * r["usa_caracas"] + 0.25 * evento \
            + 0.04 * (dia == "sabado") - 0.06 * (dia == "domingo")
        # espera en la estacion de origen: mas larga si el bus llega lleno
        espera = rng.gamma(2.0, 1.2 + 1.4 * sentido_cargado + 0.5 * lluvia)
        # cada transbordo real agrega caminata y otra espera
        extra_transbordos = sum(rng.gamma(2.0, 0.9 + 0.9 * pico) for _ in range(r["n_transbordos"]))
        ruido = rng.normal(0, 0.06 * r["tiempo_estimado_min"])
        real = max(r["tiempo_estimado_min"] * factor + espera + extra_transbordos + ruido,
                   0.9 * r["tiempo_estimado_min"])
        filas.append({
            "id_viaje": len(filas) + 1,
            "fecha": fecha.isoformat(),
            "dia_semana": dia,
            "fin_de_semana": fin_semana,
            "hora": hora,
            "hora_pico": pico,
            "lluvia": lluvia,
            "evento_especial": evento,
            "origen": o,
            "destino": d,
            "zona_origen": zona[o],
            "zona_destino": zona[d],
            "origen_es_portal": int(o.lower().startswith("portal")),
            "troncales_origen": "|".join(sorted(troncal_origen[o])),
            "sentido_cargado": sentido_cargado,
            **r,
            "tiempo_real_min": round(real, 2),
        })
    viajes = pd.DataFrame(filas)
    # Clase para el modelo de clasificacion: demora alta si el viaje tardo 12 minutos o
    # mas por encima de lo que estimo el sistema de la Actividad 2 (A*)
    viajes["retraso_min"] = (viajes.tiempo_real_min - viajes.tiempo_estimado_min).round(2)
    viajes["demora_alta"] = (viajes.retraso_min >= UMBRAL_DEMORA_MIN).astype(int)
    return est, viajes


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=8000, help="numero de viajes a simular")
    ap.add_argument("--semilla", type=int, default=2026)
    args = ap.parse_args(argv)
    est, viajes = simular_viajes(args.n, args.semilla)
    DATOS.mkdir(exist_ok=True)
    est.to_csv(DATOS / "estaciones.csv", index=False, encoding="utf-8")
    viajes.to_csv(DATOS / "viajes_muestra.csv", index=False, encoding="utf-8")
    print(f"estaciones.csv: {len(est)} filas")
    print(f"viajes_muestra.csv: {len(viajes)} filas, {viajes.shape[1]} columnas")
    print(f"viajes con demora alta: {viajes.demora_alta.mean():.1%}")


if __name__ == "__main__":
    main()
