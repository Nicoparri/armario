"""Cejas de MakeHuman colocadas sobre la cara del cuerpo base."""

import numpy as np
from recursos import recurso

from .geometria import ESPEJO


def cejas(v):
    """Vértices, cuadros y uv por esquina. `v` son todos los vértices del cuerpo de MPFB."""
    escala, filas = {}, []
    for linea in recurso("ceja.mhclo").read_text(encoding="utf-8").splitlines():
        trozos = linea.split()
        if len(trozos) == 4 and trozos[0] in ("x_scale", "y_scale", "z_scale"):
            eje = {"x": 0, "z": 1, "y": 2}[trozos[0][0]]  # MakeHuman: Y arriba y Z hacia delante
            a, b, largo = int(trozos[1]), int(trozos[2]), float(trozos[3])
            escala[eje] = abs(v[a, eje] - v[b, eje]) / largo
        elif len(trozos) == 9 and trozos[0].isdigit():
            filas.append([float(t) for t in trozos])
    filas = np.array(filas)
    tres, pesos, separa = filas[:, :3].astype(int), filas[:, 3:6], filas[:, 6:]
    separa = separa[:, [0, 2, 1]] * [1, -1, 1] * [escala[0], escala[1], escala[2]]
    puntos = (v[tres] * pesos[..., None]).sum(1) + separa

    uv, cuadros, esquinas = [], [], []
    for linea in recurso("ceja.obj").read_text(encoding="utf-8").splitlines():
        tipo, *resto = linea.split() or [""]
        if tipo == "vt":
            uv.append([float(t) for t in resto[:2]])
        elif tipo == "f":
            pares = [[int(t) - 1 for t in r.split("/")[:2]] for r in resto]
            pares += pares[-1:] * (4 - len(pares))
            cuadros.append([p[0] for p in pares])
            esquinas.append([p[1] for p in pares])
    # Se usa la izquierda y su reflejo, para que queden iguales.
    cuadros, uv = np.array(cuadros), np.array(uv)[np.array(esquinas)]
    izquierda = (puntos[cuadros, 0] > 0).all(1)
    cuadros, uv = cuadros[izquierda], uv[izquierda]
    reflejo = cuadros[:, [1, 0, 3, 2]] + len(puntos)
    return (
        np.r_[puntos, puntos * ESPEJO],
        np.r_[cuadros, reflejo],
        np.r_[uv, uv[:, [1, 0, 3, 2]]].reshape(-1, 2),
    )
