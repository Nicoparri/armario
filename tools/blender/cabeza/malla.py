"""Malla de la cabeza y su mapa de textura."""

import numpy as np
from mathutils.kdtree import KDTree

from .geometria import ESPEJO, normales, triangular


class Malla:
    """Cuadros con textura. `uv` tiene una fila por esquina de cada cuadro.

    `cuenca` y `boca` marcan los cuadros de detrás de los párpados y de los labios.
    """

    def __init__(self, vertices, cuadros, uv, n=None, cuenca=None, boca=None, uv_cuerpo=None):
        self.v, self.cuadros, self.uv = vertices, cuadros, uv.reshape(-1, 2)
        self.triangulos = triangular(cuadros)
        self.esquinas = triangular(np.arange(len(cuadros) * 4).reshape(-1, 4))
        self.n = normales(vertices, self.triangulos) if n is None else n
        self.cuenca, self.boca, self.uv_cuerpo = cuenca, boca, uv_cuerpo

    def parejas(self):
        """Vértice que ocupa el sitio opuesto a cada uno. Solo vale para una malla simétrica."""
        arbol = KDTree(len(self.v))
        for i, p in enumerate(self.v):
            arbol.insert(p, i)
        arbol.balance()
        return np.array([arbol.find(p)[1] for p in self.v * ESPEJO])

    def con_forma(self, vertices):
        return Malla(vertices, self.cuadros, self.uv, None, self.cuenca, self.boca, self.uv_cuerpo)

    def con_mapa_propio(self):
        """La misma malla con el mapa de `desplegar`; el del cuerpo queda en `uv_cuerpo`."""
        return Malla(
            self.v, self.cuadros, desplegar(self.uv), self.n, self.cuenca, self.boca, self.uv
        )


def malla_de_la_cabeza(piezas):
    """La zona `cabeza` del cuerpo cortado, sin nada más."""
    suyos = piezas.zona == "cabeza"
    usados, cuadros = np.unique(piezas.cuadros[suyos], return_inverse=True)
    uv = piezas.uv[suyos]
    _, boca, *cuencas = _islas_uv(uv)
    v, cuadros, cuenca = piezas.v[usados], cuadros.reshape(-1, 4), cuencas[0] | cuencas[1]
    altura = v[cuadros, 2].mean(1)
    if altura[cuenca].min() < altura[boca].max():
        raise SystemExit("El corte del cuello entra en la piel del tronco: su textura es otra")
    return Malla(v, cuadros, uv, piezas.n[usados], cuenca, boca)


def _islas_uv(uv):
    """Islas del mapa de MPFB: la piel, el interior de la boca y las dos cuencas de los ojos."""
    centro = uv.reshape(-1, 4, 2).mean(1)
    derecha = centro[:, 0] > 0.6
    piel = derecha & (centro[:, 1] > 0.075)
    cuenca = ~derecha & (centro[:, 0] < 0.082)
    return piel, derecha & ~piel, cuenca, ~derecha & ~cuenca


def desplegar(uv):
    """Amplía la cara en la textura, que es donde se nota el detalle, y aparta lo interior."""
    piel, boca, *cuencas = _islas_uv(uv)
    nuevo, viejo = np.zeros((len(uv) // 4, 4, 2)), uv.reshape(-1, 4, 2)

    def encajar(isla, puntos, x0, y0, x1, y1):
        if len(puntos):
            menor, mayor = puntos.reshape(-1, 2).min(0), puntos.reshape(-1, 2).max(0)
            nuevo[isla] = (puntos - menor) / (mayor - menor) * [x1 - x0, y1 - y0] + [x0, y0]

    d = viejo[piel] - [0.868, 0.483]  # centro de la cara
    r = np.maximum(np.linalg.norm(d, axis=-1, keepdims=True), 1e-9)
    encajar(piel, d / r * np.arcsinh(r / 0.03), 0.008, 0.008, 0.992, 0.992)
    encajar(boca, viejo[boca], 0.90, 0.01, 0.99, 0.10)
    encajar(cuencas[0], viejo[cuencas[0]], 0.93, 0.90, 0.99, 0.99)
    encajar(cuencas[1], viejo[cuencas[1]], 0.86, 0.90, 0.92, 0.99)
    return nuevo.reshape(-1, 2)
