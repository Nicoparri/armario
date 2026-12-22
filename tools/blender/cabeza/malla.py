"""Malla de la cabeza y su mapa de textura."""

import numpy as np
from mathutils.kdtree import KDTree

from .geometria import ESPEJO, escalon, normales, triangular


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


def _contorno(x, z, elige, ancho, partes=8):
    """Altura del canto de un labio (el punto más bajo o el más alto) según la distancia al centro."""
    parte = np.minimum(x / ancho * partes, partes - 1).astype(int)
    hay = np.unique(parte)
    altura = np.polyfit((hay + 0.5) * ancho / partes, [elige(z[parte == i]) for i in hay], 3)
    return lambda x: np.polyval(altura, np.minimum(x, 0.95 * ancho))


def cerrar_la_boca(malla, centro, comisura):
    """Junta los labios.

    La cara base los tiene algo separados: desde abajo se vería una franja oscura entre los dos.
    Baja sobre todo el de arriba: si subiera el otro, el centro quedaría más alto que las comisuras
    y la cara parecería triste.
    """
    d = malla.v - centro
    x, z, ancho = np.abs(d[:, 0]), d[:, 2], abs(comisura[0] - centro[0])
    interior, piel = np.zeros((2, len(malla.v)), bool)
    interior[malla.cuadros[malla.boca]] = True
    piel[malla.cuadros[~malla.boca]] = True
    # Los labios se curvan hacia atrás: la profundidad se mide desde su canto de dentro.
    canto = interior & piel & (x < ancho) & (z > -0.005) & (z < 0) & (d[:, 1] < 0.025)
    curva = np.polyfit(x[canto], d[canto, 1], 3)
    hondo = d[:, 1] - np.polyval(curva, np.minimum(x, 0.95 * ancho))
    cerca = ~interior & (x < ancho) & (np.abs(z) < 0.004)
    techo = cerca & (malla.n[:, 2] < -0.5) & (z > 0) & (hondo > -0.0075) & (hondo < -0.002)
    suelo = cerca & (malla.n[:, 2] > 0.5) & (hondo > -0.004) & (hondo < 0.001)
    arriba = _contorno(x[techo], z[techo], np.min, ancho)(x)
    abajo = _contorno(x[suelo], z[suelo], np.max, ancho)(x)
    hueco = np.maximum(arriba - abajo, 0) + 0.0002
    donde = (1 - escalon(hondo, 0.003, 0.012)) * (1 - escalon(x, 0.85 * ancho, 1.05 * ancho))
    baja = -0.8 * (z > (arriba + abajo) / 2) * (1 - escalon(z, 0.0030, 0.0120))
    sube = 0.2 * (z <= (arriba + abajo) / 2) * escalon(z, -0.0095, -0.0010)
    v = malla.v.copy()
    v[:, 2] += donde * hueco * (baja + sube)
    print("Hueco de la boca cerrado, en mm:", round(float(hueco.max()) * 1000, 1))
    cerrada = malla.con_forma(v)
    # Las normales del cuello son las del maniquí: lejos de la boca no se tocan.
    cerrada.n = np.where(np.linalg.norm(d, axis=1, keepdims=True) < 0.04, cerrada.n, malla.n)
    return cerrada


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
