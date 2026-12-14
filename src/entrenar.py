"""Entrena, evalua y guarda los modelos. Genera las figuras y las metricas.

Uso:
    python -m src.entrenar

Salidas en resultados/:
    metricas.json               metricas de todos los modelos en el conjunto de prueba
    reglas_arbol.txt            reglas SI-ENTONCES del arbol de decision legible
    arbol_clasificador.joblib   arbol ajustado (lo usa src/predecir.py)
    arbol_regresor.joblib       arbol de regresion ajustado
    fig_*.png                   figuras para los documentos y el video
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from sklearn.metrics import (ConfusionMatrixDisplay, accuracy_score, confusion_matrix,  # noqa: E402
                             f1_score, precision_score, recall_score, roc_auc_score)
from sklearn.tree import export_text, plot_tree  # noqa: E402

from . import modelos as m  # noqa: E402

RESULTADOS = m.RAIZ / "resultados"
AZUL, DORADO, GRIS, ROJO = "#1f4e79", "#C9A227", "#666666", "#b03a2e"


def _metricas_clasif(nombre, pipe, X_te, y_te) -> dict:
    pred = pipe.predict(X_te)
    prob = pipe.predict_proba(X_te)[:, 1]
    return {"modelo": nombre,
            "exactitud": accuracy_score(y_te, pred),
            "precision": precision_score(y_te, pred, zero_division=0),
            "sensibilidad": recall_score(y_te, pred),
            "F1": f1_score(y_te, pred),
            "AUC": roc_auc_score(y_te, prob) if len(set(prob)) > 1 else 0.5}


def main():
    RESULTADOS.mkdir(exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    df = m.cargar()
    X_tr, X_te, y_tr, y_te, t_tr, t_te = m.dividir(df)
    print(f"Datos: {len(df)} viajes -> entrenamiento {len(X_tr)}, prueba {len(X_te)}")
    print(f"Proporcion de demora alta: entrenamiento {y_tr.mean():.1%}, prueba {y_te.mean():.1%}\n")

    # ------------------------------------------------------------ clasificacion
    busq = m.arbol_clasificador_ajustado(X_tr, y_tr)
    arbol = busq.best_estimator_
    print("Arbol de decision - mejores hiperparametros:", busq.best_params_,
          f"(F1 medio en validacion cruzada = {busq.best_score_:.3f})")
    filas = [_metricas_clasif("Arbol de decision (ajustado)", arbol, X_te, y_te)]
    for nombre, pipe in m.clasificadores_referencia().items():
        pipe.fit(X_tr, y_tr)
        filas.append(_metricas_clasif(nombre, pipe, X_te, y_te))
    legible = m.arbol_legible(X_tr, y_tr, profundidad=3)
    filas.append(_metricas_clasif("Arbol legible (profundidad 3)", legible, X_te, y_te))
    tabla_c = pd.DataFrame(filas).set_index("modelo")
    print("\nCLASIFICACION (conjunto de prueba)\n", tabla_c.round(3).to_string())

    # curva de profundidad: sobreajuste vs. subajuste
    cv = pd.DataFrame(busq.cv_results_)
    hoja = busq.best_params_["modelo__min_samples_leaf"]
    curva = cv[cv.param_modelo__min_samples_leaf == hoja].copy()
    curva["prof"] = curva.param_modelo__max_depth.apply(lambda v: 20 if v is None else v)
    curva = curva.sort_values("prof")

    # reglas del arbol legible
    reglas = export_text(legible.named_steps["modelo"], feature_names=m.nombres_variables(legible),
                         class_names=["normal", "demora alta"], decimals=1)
    (RESULTADOS / "reglas_arbol.txt").write_text(
        "Reglas del arbol de decision legible (profundidad 3, criterio entropia)\n"
        "Clase: demora alta = el viaje tarda 12 min o mas sobre el estimado de A*\n\n" + reglas,
        encoding="utf-8")

    imp = m.importancias(arbol)

    # ------------------------------------------------------------ regresion
    busq_r = m.arbol_regresor_ajustado(X_tr, t_tr)
    arbol_r = busq_r.best_estimator_
    print("\nArbol de regresion - mejores hiperparametros:", busq_r.best_params_)
    filas_r = [{"modelo": "Linea base: estimado de A* (Actividad 2)",
                **m.metricas_regresion(t_te, X_te["tiempo_estimado_min"])},
               {"modelo": "Arbol de regresion (ajustado)", **m.metricas_regresion(t_te, arbol_r.predict(X_te))}]
    preds_r = {}
    for nombre, pipe in m.regresores_referencia().items():
        pipe.fit(X_tr, t_tr)
        preds_r[nombre] = pipe.predict(X_te)
        filas_r.append({"modelo": nombre, **m.metricas_regresion(t_te, preds_r[nombre])})
    tabla_r = pd.DataFrame(filas_r).set_index("modelo")
    print("\nREGRESION (conjunto de prueba)\n", tabla_r.round(3).to_string())

    # ------------------------------------------------------------ guardar
    joblib.dump(arbol, RESULTADOS / "arbol_clasificador.joblib")
    joblib.dump(arbol_r, RESULTADOS / "arbol_regresor.joblib")
    cm = confusion_matrix(y_te, arbol.predict(X_te))
    salida = {
        "n_viajes": int(len(df)), "n_entrenamiento": int(len(X_tr)), "n_prueba": int(len(X_te)),
        "proporcion_demora_alta": float(df.demora_alta.mean()),
        "arbol_clasificador_mejores_parametros": {k.split("__")[1]: v for k, v in busq.best_params_.items()},
        "arbol_clasificador_f1_validacion_cruzada": float(busq.best_score_),
        "arbol_regresor_mejores_parametros": {k.split("__")[1]: v for k, v in busq_r.best_params_.items()},
        "clasificacion": tabla_c.round(4).reset_index().to_dict(orient="records"),
        "regresion": tabla_r.round(4).reset_index().to_dict(orient="records"),
        "matriz_confusion_arbol": {"VN": int(cm[0, 0]), "FP": int(cm[0, 1]), "FN": int(cm[1, 0]), "VP": int(cm[1, 1])},
        "importancia_variables_arbol": imp.head(10).round(4).to_dict(),
    }
    (RESULTADOS / "metricas.json").write_text(json.dumps(salida, indent=2, ensure_ascii=False), encoding="utf-8")

    # ------------------------------------------------------------ figuras
    fig, ax = plt.subplots(figsize=(6.2, 3.6))
    ax.errorbar(curva.prof, curva.mean_test_score, yerr=curva.std_test_score, color=AZUL, marker="o",
                capsize=3, label="F1 en validacion cruzada (5 pliegues)")
    mejor = busq.best_params_["modelo__max_depth"]
    mejor = 20 if mejor is None else mejor
    ax.axvline(mejor, color=DORADO, ls="--", label=f"Profundidad elegida = {mejor}")
    ax.set_xticks(list(curva.prof)); ax.set_xticklabels([("sin limite" if p == 20 else str(p)) for p in curva.prof])
    ax.set_xlabel("Profundidad maxima del arbol"); ax.set_ylabel("F1"); ax.grid(alpha=.3)
    ax.set_title("Ajuste de la profundidad del arbol de decision"); ax.legend(fontsize=8.5)
    fig.tight_layout(); fig.savefig(RESULTADOS / "fig_profundidad.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(4.6, 3.8))
    ConfusionMatrixDisplay(cm, display_labels=["normal", "demora alta"]).plot(ax=ax, cmap="Blues", colorbar=False)
    ax.set_title("Matriz de confusion del arbol\n(conjunto de prueba)"); ax.set_xlabel("Prediccion"); ax.set_ylabel("Real")
    fig.tight_layout(); fig.savefig(RESULTADOS / "fig_matriz_confusion.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.2, 3.6))
    top = imp.head(8)[::-1]
    ax.barh(top.index, top.values, color=AZUL); ax.set_xlabel("Importancia (reduccion de entropia)")
    ax.set_title("Variables mas importantes para el arbol"); ax.grid(axis="x", alpha=.3)
    fig.tight_layout(); fig.savefig(RESULTADOS / "fig_importancia.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(11, 5.2))
    plot_tree(legible.named_steps["modelo"], feature_names=m.nombres_variables(legible),
              class_names=["normal", "demora alta"], filled=True, rounded=True, fontsize=8, impurity=False,
              proportion=True, precision=2, ax=ax)
    ax.set_title("Arbol de decision legible (profundidad 3)")
    fig.tight_layout(); fig.savefig(RESULTADOS / "fig_arbol.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.2, 3.6))
    tc = tabla_c.drop(index="Arbol legible (profundidad 3)")
    colores = [DORADO if "Arbol" in n else (GRIS if "base" in n else AZUL) for n in tc.index]
    ax.barh(tc.index[::-1], tc.F1[::-1], color=colores[::-1])
    for i, v in enumerate(tc.F1[::-1]):
        ax.text(v + 0.01, i, f"{v:.2f}", va="center", fontsize=9)
    ax.set_xlim(0, 1); ax.set_xlabel("F1 en el conjunto de prueba"); ax.set_title("Comparacion de clasificadores")
    fig.tight_layout(); fig.savefig(RESULTADOS / "fig_comparacion.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.4, 4.2))
    pr = arbol_r.predict(X_te)
    ax.scatter(t_te, X_te["tiempo_estimado_min"], s=6, alpha=.35, color=GRIS, label="Estimado A* (Actividad 2)")
    ax.scatter(t_te, pr, s=6, alpha=.45, color=AZUL, label="Arbol de regresion")
    lim = [0, float(max(t_te.max(), pr.max())) * 1.03]
    ax.plot(lim, lim, color=ROJO, lw=1, label="Prediccion perfecta")
    ax.set_xlim(lim); ax.set_ylim(lim); ax.set_xlabel("Tiempo real (min)"); ax.set_ylabel("Tiempo predicho (min)")
    ax.set_title("Regresion: tiempo real vs. predicho"); ax.legend(fontsize=8); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(RESULTADOS / "fig_regresion.png", dpi=200); plt.close(fig)

    print("\nArchivos guardados en resultados/")


if __name__ == "__main__":
    main()
