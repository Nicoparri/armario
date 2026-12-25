"""Malla de la cabeza y su mapa de textura."""

import numpy as np

from .geometria import normales, triangular


class Malla:
    """Cuadros con textura. `uv` tiene una fila por esquina de cada cuadro.

    `cuenca` marca los cuadros de detrás de los párpados.
    """

    def __init__(self, vertices, cuadros, uv, n=None, cuenca=None):
        self.v, self.cuadros, self.uv = vertices, cuadros, uv.reshape(-1, 2)
        self.triangulos = triangular(cuadros)
        self.n = normales(vertices, self.triangulos) if n is None else n
        self.cuenca = cuenca

    def con_forma(self, vertices):
        return Malla(vertices, self.cuadros, self.uv, None, self.cuenca)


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
    return Malla(v, cuadros, uv, piezas.n[usados], cuenca)


def _islas_uv(uv):
    """Islas del mapa de MPFB: la piel, el interior de la boca y las dos cuencas de los ojos."""
    centro = uv.reshape(-1, 4, 2).mean(1)
    derecha = centro[:, 0] > 0.6
    piel = derecha & (centro[:, 1] > 0.075)
    cuenca = ~derecha & (centro[:, 0] < 0.082)
    return piel, derecha & ~piel, cuenca, ~derecha & ~cuenca
