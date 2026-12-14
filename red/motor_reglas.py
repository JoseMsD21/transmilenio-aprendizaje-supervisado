"""Motor de inferencia por encadenamiento hacia adelante (estilo Datalog).

Lee hechos y reglas escritos en sintaxis tipo Prolog (archivos .pl de la
carpeta base_conocimiento), y aplica las reglas una y otra vez hasta que no
se pueda derivar ningun hecho nuevo (punto fijo).

Soporta:
  - hechos:   pred(arg1, arg2, ...).
  - reglas:   cabeza(...) :- literal1, literal2, ..., not literal3, X != Y.
  - constantes: "texto entre comillas", atomos en minuscula, enteros.
  - variables: palabras que empiezan en mayuscula.
  - negacion por falla ("not"), evaluada por estratos para que sea segura.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# ----------------------------------------------------------------------------
# Representacion
# ----------------------------------------------------------------------------


class Var(str):
    """Una variable logica (por ejemplo X, T1)."""


@dataclass(frozen=True)
class Literal:
    pred: str
    args: tuple
    negado: bool = False


@dataclass(frozen=True)
class Desigualdad:
    izq: object
    der: object


@dataclass(frozen=True)
class Regla:
    cabeza: Literal
    cuerpo: tuple  # de Literal y Desigualdad
    texto: str


# ----------------------------------------------------------------------------
# Lectura de los archivos .pl
# ----------------------------------------------------------------------------

_TOKEN_ARG = re.compile(r'\s*("[^"]*"|-?\d+|[A-Za-z_][A-Za-z0-9_]*)\s*')


def _quitar_comentarios(texto: str) -> str:
    lineas = []
    for linea in texto.splitlines():
        # el % solo es comentario si no esta dentro de comillas
        dentro = False
        corte = len(linea)
        for i, c in enumerate(linea):
            if c == '"':
                dentro = not dentro
            elif c == "%" and not dentro:
                corte = i
                break
        lineas.append(linea[:corte])
    return "\n".join(lineas)


def _sentencias(texto: str) -> list[str]:
    """Divide el texto en sentencias terminadas en punto (fuera de comillas)."""
    sentencias, actual, dentro = [], [], False
    for c in _quitar_comentarios(texto):
        if c == '"':
            dentro = not dentro
        if c == "." and not dentro:
            s = "".join(actual).strip()
            if s:
                sentencias.append(s)
            actual = []
        else:
            actual.append(c)
    if "".join(actual).strip():
        raise ValueError(f"Sentencia sin punto final: {''.join(actual).strip()}")
    return sentencias


def _termino(tok: str):
    if tok.startswith('"'):
        return tok[1:-1]
    if re.fullmatch(r"-?\d+", tok):
        return int(tok)
    if tok[0].isupper():
        return Var(tok)
    return tok  # atomo (por ejemplo, el nombre de una troncal)


def _dividir_por_comas(s: str) -> list[str]:
    partes, actual, nivel, dentro = [], [], 0, False
    for c in s:
        if c == '"':
            dentro = not dentro
        if not dentro:
            if c == "(":
                nivel += 1
            elif c == ")":
                nivel -= 1
            elif c == "," and nivel == 0:
                partes.append("".join(actual).strip())
                actual = []
                continue
        actual.append(c)
    partes.append("".join(actual).strip())
    return [p for p in partes if p]


def _literal(s: str):
    s = s.strip()
    if "!=" in s and "(" not in s:
        izq, der = (x.strip() for x in s.split("!="))
        return Desigualdad(_termino(izq), _termino(der))
    negado = False
    if s.startswith("not "):
        negado, s = True, s[4:].strip()
    m = re.fullmatch(r"([a-z_][A-Za-z0-9_]*)\((.*)\)", s, flags=re.S)
    if not m:
        raise ValueError(f"No entiendo el literal: {s}")
    pred, interior = m.group(1), m.group(2)
    args = tuple(_termino(a.strip()) for a in _dividir_por_comas(interior))
    return Literal(pred, args, negado)


def cargar_programa(*rutas: Path) -> tuple[set, list[Regla]]:
    """Devuelve (hechos, reglas) leidos de uno o varios archivos .pl."""
    hechos: set = set()
    reglas: list[Regla] = []
    for ruta in rutas:
        for sent in _sentencias(Path(ruta).read_text(encoding="utf-8")):
            if ":-" in sent:
                cab, cuerpo = sent.split(":-", 1)
                reglas.append(
                    Regla(_literal(cab), tuple(_literal(x) for x in _dividir_por_comas(cuerpo)), " ".join(sent.split()))
                )
            else:
                lit = _literal(sent)
                if any(isinstance(a, Var) for a in lit.args):
                    raise ValueError(f"Un hecho no puede tener variables: {sent}")
                hechos.add((lit.pred, *lit.args))
    return hechos, reglas


# ----------------------------------------------------------------------------
# Inferencia
# ----------------------------------------------------------------------------


def _unificar(args: tuple, hecho: tuple, sust: dict):
    if len(args) != len(hecho):
        return None
    nueva = dict(sust)
    for a, v in zip(args, hecho):
        if isinstance(a, Var):
            if a in nueva and nueva[a] != v:
                return None
            nueva[a] = v
        elif a != v:
            return None
    return nueva


def _valor(t, sust):
    return sust.get(t, t) if isinstance(t, Var) else t


def _estratos(reglas: list[Regla]) -> list[list[Regla]]:
    """Ordena las reglas para que la negacion se evalue sobre predicados ya cerrados."""
    derivados = {r.cabeza.pred for r in reglas}
    nivel = {p: 0 for p in derivados}
    for _ in range(len(derivados) + 1):
        cambio = False
        for r in reglas:
            for lit in r.cuerpo:
                if isinstance(lit, Literal) and lit.pred in derivados:
                    req = nivel[lit.pred] + (1 if lit.negado else 0)
                    if nivel[r.cabeza.pred] < req:
                        nivel[r.cabeza.pred] = req
                        cambio = True
        if not cambio:
            break
    else:
        raise ValueError("El programa no es estratificable (negacion circular).")
    maximo = max(nivel.values(), default=0)
    return [[r for r in reglas if nivel[r.cabeza.pred] == k] for k in range(maximo + 1)]


def _aplicar(regla: Regla, hechos: set, indice: dict) -> set:
    positivos = [l for l in regla.cuerpo if isinstance(l, Literal) and not l.negado]
    sustituciones = [{}]
    for lit in positivos:
        nuevas = []
        for s in sustituciones:
            for h in indice.get(lit.pred, ()):
                u = _unificar(lit.args, h[1:], s)
                if u is not None:
                    nuevas.append(u)
        sustituciones = nuevas
        if not sustituciones:
            return set()
    resultado = set()
    for s in sustituciones:
        ok = True
        for lit in regla.cuerpo:
            if isinstance(lit, Desigualdad):
                if _valor(lit.izq, s) == _valor(lit.der, s):
                    ok = False
                    break
            elif lit.negado:
                patron = tuple(_valor(a, s) for a in lit.args)
                if any(_unificar(patron, h[1:], {}) is not None for h in indice.get(lit.pred, ())):
                    ok = False
                    break
        if ok:
            resultado.add((regla.cabeza.pred, *(_valor(a, s) for a in regla.cabeza.args)))
    return resultado


def encadenar_hacia_adelante(hechos: set, reglas: list[Regla]) -> tuple[set, dict]:
    """Aplica las reglas hasta el punto fijo.

    Devuelve (todos_los_hechos, estadisticas) con las rondas y los hechos
    derivados por cada regla, para mostrarlos en las pruebas.
    """
    base = set(hechos)
    stats = {"hechos_iniciales": len(base), "rondas": 0, "por_regla": {}}
    for estrato in _estratos(reglas):
        while True:
            stats["rondas"] += 1
            indice: dict = {}
            for h in base:
                indice.setdefault(h[0], []).append(h)
            nuevos = set()
            for r in estrato:
                derivados = _aplicar(r, base, indice) - base
                if derivados:
                    stats["por_regla"][r.texto] = stats["por_regla"].get(r.texto, 0) + len(derivados)
                nuevos |= derivados
            if not nuevos:
                break
            base |= nuevos
    stats["hechos_finales"] = len(base)
    return base, stats


def consultar(hechos: set, pred: str, *patron) -> list[tuple]:
    """Consulta simple: None en el patron funciona como comodin."""
    salida = []
    for h in hechos:
        if h[0] == pred and len(h) - 1 == len(patron):
            if all(p is None or p == v for p, v in zip(patron, h[1:])):
                salida.append(h[1:])
    return sorted(salida, key=str)
