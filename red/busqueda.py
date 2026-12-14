"""Busqueda de la mejor ruta sobre los hechos derivados por el motor de reglas.

Estado de la busqueda: (estacion, troncal en la que va el pasajero).
Acciones:
  - viajar a la estacion contigua por la misma troncal (regla conectado/3),
  - cambiar de troncal en la misma estacion: sin costo si es el mismo
    corredor (regla cambio_directo/3) o con penalizacion si es transbordo
    (regla transbordo/3).

Algoritmos: BFS (menos estaciones), costo uniforme (Dijkstra), voraz
(primero el mejor) y A*. A* usa una heuristica admisible: la distancia en
linea recta dividida por una velocidad maxima, que nunca sobreestima el
tiempo real que falta.
"""
from __future__ import annotations

import heapq
import math
import unicodedata
from collections import deque
from dataclasses import dataclass, field
from difflib import get_close_matches
from pathlib import Path

from .motor_reglas import cargar_programa, consultar, encadenar_hacia_adelante

# ---------------------------------------------------------------------------
# Parametros del modelo (SUPUESTOS del ejercicio, ver README)
# ---------------------------------------------------------------------------
KM_POR_CUADRA = 0.11        # distancia aproximada entre calles/carreras en Bogota
VELOCIDAD_PROMEDIO = 22.0   # km/h de un articulado en troncal, con semaforos
VELOCIDAD_MAXIMA = 60.0     # km/h, cota superior usada por la heuristica
TIEMPO_PARADA = 0.5         # minutos de parada en cada estacion
TIEMPO_TRANSBORDO = 5.0     # minutos de caminar y esperar otro bus

NOMBRES_TRONCAL = {
    "a": "Caracas (A)",
    "b": "Autonorte (B)",
    "d": "Calle 80 (D)",
    "e": "NQS Central (E)",
    "f": "Americas tramo Calle 13 (F)",
    "h": "Caracas Sur (H)",
}

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "base_conocimiento"


def _normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.lower().split())


@dataclass
class Resultado:
    algoritmo: str
    encontrado: bool
    camino: list = field(default_factory=list)  # lista de estados (estacion, troncal, acaba_de_cambiar, anterior)
    minutos: float = 0.0
    nodos_expandidos: int = 0

    @property
    def estaciones(self) -> list[str]:
        salida = []
        for est, *_ in self.camino:
            if not salida or salida[-1] != est:
                salida.append(est)
        return salida

    @property
    def transbordos(self) -> int:
        return sum(1 for a, b in zip(self.camino, self.camino[1:]) if a[0] == b[0] and a[1] != b[1])

    def contar_transbordos(self, directos: set) -> int:
        """Cambios de troncal que si obligan a bajarse del bus."""
        return sum(
            1
            for a, b in zip(self.camino, self.camino[1:])
            if a[0] == b[0] and a[1] != b[1] and (a[0], a[1], b[1]) not in directos
        ) + sum(1 for a, b in zip(self.camino, self.camino[1:]) if b[3] is not None and b[0] == a[3])


class SistemaRutas:
    """Sistema inteligente: base de conocimiento + inferencia + busqueda."""

    def __init__(self, cerradas: list[str] | None = None, base: Path = BASE):
        hechos, self.reglas = cargar_programa(base / "hechos.pl", base / "reglas.pl")
        self.estaciones_nombres = sorted({h[1] for h in hechos if h[0] == "estacion"})
        self._por_normal = {_normalizar(n): n for n in self.estaciones_nombres}
        for c in cerradas or []:
            hechos.add(("cerrada", self.resolver_nombre(c)))
        self.hechos, self.stats_inferencia = encadenar_hacia_adelante(hechos, self.reglas)
        self.coord = {}
        self.troncales_de = {}
        for est, tr, x, y in consultar(self.hechos, "estacion", None, None, None, None):
            self.coord[est] = (x, y)
            self.troncales_de.setdefault(est, set()).add(tr)
        self.vecinos = {}
        for x, y, t in consultar(self.hechos, "conectado", None, None, None):
            self.vecinos.setdefault((x, t), []).append((y, t))
        for lista in self.vecinos.values():
            lista.sort()
        self.transbordos = {(x, t1, t2) for x, t1, t2 in consultar(self.hechos, "transbordo", None, None, None)}
        self.directos = {(x, t1, t2) for x, t1, t2 in consultar(self.hechos, "cambio_directo", None, None, None)}
        self.validos = {x for (x,) in consultar(self.hechos, "punto_valido", None)}

    # ------------------------------------------------------------------ util
    def resolver_nombre(self, texto: str) -> str:
        clave = _normalizar(texto)
        if clave in self._por_normal:
            return self._por_normal[clave]
        sugerencias = get_close_matches(clave, self._por_normal.keys(), n=3, cutoff=0.5)
        sug = ", ".join(self._por_normal[s] for s in sugerencias) or "ninguna"
        raise ValueError(f"No conozco la estacion '{texto}'. Quisiste decir: {sug}?")

    def distancia_km(self, a: str, b: str) -> float:
        (x1, y1), (x2, y2) = self.coord[a], self.coord[b]
        return math.hypot(x1 - x2, y1 - y2) * KM_POR_CUADRA

    def costo_viaje(self, a: str, b: str) -> float:
        return self.distancia_km(a, b) / VELOCIDAD_PROMEDIO * 60 + TIEMPO_PARADA

    def heuristica(self, estacion: str, destino: str) -> float:
        return self.distancia_km(estacion, destino) / VELOCIDAD_MAXIMA * 60

    def sucesores(self, estado):
        """Estado = (estacion, troncal, acaba_de_cambiar, estacion_anterior).

        acaba_de_cambiar evita encadenar dos cambios de troncal en la misma
        estacion (por ejemplo Caracas -> Autonorte -> NQS en Heroes), que
        permitiria saltarse un transbordo real.
        Devolverse a la estacion anterior obliga a bajarse y tomar un bus en
        sentido contrario, asi que se cobra como un transbordo.
        """
        est, tr, cambio, anterior = estado
        for sig_est, sig_tr in self.vecinos.get((est, tr), []):
            costo = self.costo_viaje(est, sig_est)
            if sig_est == anterior:
                costo += TIEMPO_TRANSBORDO
            yield (sig_est, sig_tr, False, est), costo
        if cambio:
            return
        # solo se cambia de troncal si la estacion esta abierta (reglas R5/R6)
        for otra in sorted(self.troncales_de.get(est, ())):
            if otra == tr:
                continue
            if (est, tr, otra) in self.directos:
                yield (est, otra, True, anterior), 0.0
            elif (est, tr, otra) in self.transbordos:
                yield (est, otra, True, None), TIEMPO_TRANSBORDO

    def _inicios(self, origen: str):
        # al empezar ya se elige troncal, por eso no se permite otro cambio alli
        return [(origen, t, True, None) for t in sorted(self.troncales_de[origen])]

    def _validar(self, origen: str, destino: str) -> tuple[str, str]:
        o, d = self.resolver_nombre(origen), self.resolver_nombre(destino)
        for nombre in (o, d):
            if nombre not in self.validos:
                raise ValueError(f"La estacion '{nombre}' esta cerrada: no se puede iniciar ni terminar alli.")
        return o, d

    # ----------------------------------------------------------- algoritmos
    def bfs(self, origen: str, destino: str) -> Resultado:
        """Anchura: minimiza el numero de pasos, no el tiempo."""
        o, d = self._validar(origen, destino)
        cola = deque((s, [s]) for s in self._inicios(o))
        vistos = set(self._inicios(o))
        expandidos = 0
        while cola:
            estado, camino = cola.popleft()
            expandidos += 1
            if estado[0] == d:
                return Resultado("BFS (anchura)", True, camino, self._costo_camino(camino), expandidos)
            for sig, _ in self.sucesores(estado):
                if sig not in vistos:
                    vistos.add(sig)
                    cola.append((sig, camino + [sig]))
        return Resultado("BFS (anchura)", False, nodos_expandidos=expandidos)

    def _mejor_primero(self, origen, destino, nombre, peso_g, peso_h) -> Resultado:
        o, d = self._validar(origen, destino)
        frontera, contador = [], 0
        mejor_g = {}
        for s in self._inicios(o):
            heapq.heappush(frontera, (peso_h * self.heuristica(o, d), contador, 0.0, s, [s]))
            mejor_g[s] = 0.0
            contador += 1
        cerrados = set()
        expandidos = 0
        while frontera:
            _, _, g, estado, camino = heapq.heappop(frontera)
            if estado in cerrados:
                continue
            cerrados.add(estado)
            expandidos += 1
            if estado[0] == d:
                return Resultado(nombre, True, camino, round(g, 2), expandidos)
            for sig, c in self.sucesores(estado):
                ng = g + c
                if sig in cerrados or ng >= mejor_g.get(sig, math.inf):
                    continue
                mejor_g[sig] = ng
                f = peso_g * ng + peso_h * self.heuristica(sig[0], d)
                heapq.heappush(frontera, (f, contador, ng, sig, camino + [sig]))
                contador += 1
        return Resultado(nombre, False, nodos_expandidos=expandidos)

    def costo_uniforme(self, origen, destino) -> Resultado:
        return self._mejor_primero(origen, destino, "Costo uniforme (Dijkstra)", 1, 0)

    def voraz(self, origen, destino) -> Resultado:
        return self._mejor_primero(origen, destino, "Voraz (primero el mejor)", 0, 1)

    def a_estrella(self, origen, destino) -> Resultado:
        return self._mejor_primero(origen, destino, "A* (A estrella)", 1, 1)

    def _costo_camino(self, camino) -> float:
        total = 0.0
        for a, b in zip(camino, camino[1:]):
            for sig, c in self.sucesores(a):
                if sig == b:
                    total += c
                    break
        return round(total, 2)

    # ----------------------------------------------------------- reporte
    def instrucciones(self, res: Resultado) -> list[str]:
        """Convierte el camino en indicaciones para el pasajero."""
        if not res.encontrado:
            return ["No existe una ruta entre esas estaciones."]
        pasos = []
        tramo_inicio, tramo_tr, n = res.camino[0][0], res.camino[0][1], 0
        for a, b in zip(res.camino, res.camino[1:]):
            (e1, t1, _, ant1), (e2, t2, _, _) = a, b
            if e1 == e2:  # cambio de troncal en la misma estacion
                if n:
                    pasos.append(f"Por {NOMBRES_TRONCAL[tramo_tr]}: de {tramo_inicio} a {e1} ({n} estaciones).")
                tipo = "sigue en el mismo corredor" if (e1, t1, t2) in self.directos else "TRANSBORDO"
                pasos.append(f"En {e1}: {tipo} hacia {NOMBRES_TRONCAL[t2]}.")
                tramo_inicio, tramo_tr, n = e1, t2, 0
            elif e2 == ant1:  # se devuelve: baja y toma el bus en sentido contrario
                if n:
                    pasos.append(f"Por {NOMBRES_TRONCAL[tramo_tr]}: de {tramo_inicio} a {e1} ({n} estaciones).")
                pasos.append(f"En {e1}: TRANSBORDO para cambiar de sentido.")
                tramo_inicio, n = e1, 1
            else:
                n += 1
        if n:
            pasos.append(f"Por {NOMBRES_TRONCAL[tramo_tr]}: de {tramo_inicio} a {res.camino[-1][0]} ({n} estaciones).")
        return pasos
