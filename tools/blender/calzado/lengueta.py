"""Lengüeta sujeta por los cordones y el forro que la rodea, para las zapatillas dibujadas por código."""

import numpy as np
from cabeza.geometria import arbol_de, escalon
from cabeza.imagen import desenfocar, muestrear
from mathutils import Vector

from . import cordones, horma
from .horma import cerrar, normales_de
from .montaje import repetir
from .paneles import MEDIA, a_los_cordones, tapado


class Empeine:
    """Donde se apoya la lengüeta: el pie corrido hacia la punta, sin llegar al corte.

    Los cordones la sujetan contra el corte; pegada al pie de verdad, por delante quedaría hundida y se
    vería la piel.
    """

    def __init__(self, pie, corte, cuanto, bajo_el_corte=0.0040):
        self.pie, self.corte, self.corre, self.bajo = pie, corte, Vector((cuanto, 0, 0)), bajo_el_corte

    def ray_cast(self, desde, hacia):
        desde, hacia = Vector(desde), Vector(hacia)
        lejos = lambda arbol, origen: arbol.ray_cast(origen, hacia)[3]  # noqa: E731
        real, corrido, corte = lejos(self.pie, desde), lejos(self.pie, desde - self.corre), lejos(self.corte, desde)
        if real is None:
            return (None,) * 4
        d = real if corrido is None else min(real, max(corrido, 0 if corte is None else corte + self.bajo))
        return desde + hacia * d, None, None, d


def prolongar(lengua, dorso, pie, corte, planta, filas=6, paso=0.0065):
    """Mete la lengüeta bajo la puntera, para que por la abertura no se vea la plantilla.

    Ahí el pie baja más deprisa que el corte: avanza casi recta, por encima de uno y por debajo del
    otro, y donde queda poco sitio se estrecha y adelgaza.
    """
    eje = lengua[0, :, 1].mean()
    delante, detras = [], []
    for k in range(filas, 0, -1):
        fila = lengua[0] + [k * paso, 0, -0.0012 * k]
        fila[:, 1] = eje + (fila[:, 1] - eje) * (1 - 0.05 * k)
        bajo = fila.copy()
        for p, q in zip(fila, bajo):
            techo = corte.ray_cast((p[0], p[1], planta + 0.012), (0, 0, 1))[0]
            suelo = pie.ray_cast((p[0], p[1], 0.2), (0, 0, -1))[0]
            techo = np.inf if techo is None else techo[2] - 0.0024
            suelo = -np.inf if suelo is None else suelo[2] + 0.0008
            p[2] = max(min(max(p[2], suelo + 0.0035), techo), suelo + 0.0004)
            q[2] = max(p[2] - 0.0035, suelo)
        delante.append(fila), detras.append(bajo)
    return np.concatenate([delante, lengua]), np.concatenate([detras, dorso])


def meter_bajo_los_ojales(puesto, collar, a, b, planta):
    """El forro, que pasada la esquina del collar se hunde bajo la pieza de los ojales en lugar de asomar por su borde."""
    forro = horma.forro(puesto, collar, planta - 0.0004)
    n = normales_de(cerrar(puesto))[-1, collar]
    entra = puesto[-1, collar] - puesto[-4, collar]
    entra /= np.linalg.norm(entra, axis=1, keepdims=True)
    pasada = np.where(collar > MEDIA, b - collar, collar - a).clip(0)
    hunde = escalon(pasada, 0, 2)[:, None] * (n * 0.0024 + entra * 0.0030) + (pasada / 8)[:, None] * entra * 0.0030
    return forro - hunde * np.linspace(1, 0, len(forro))[:, None, None]


def subida(p):
    """Por dónde va cada fila de la lengüeta, de 0 a 1, según lo que mide su centro."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, cordones.MEDIA_L], axis=0), axis=1))]
    return s / s[-1], s[-1]


def sombra_en_la_lengueta(z, forma):
    """La de los cordones y la de los bordes de la abertura, que la tapan por los lados."""
    cordon, borde = a_los_cordones(z), arbol_de(cerrar(z.puesto)[-1, z.abertura].tolist())
    n = normales_de(z.lengua)
    sombra = np.ones(z.lengua.shape[:2])
    for i, j in np.ndindex(sombra.shape):
        p = z.lengua[i, j]
        sombra[i, j] = tapado(cordon.find(p)[2], 0.45) * (1 - 0.55 * np.exp(-((borde.find(p)[2] / 0.0065) ** 2)))
        sitio = np.array(borde.find(p)[0])
        # Lo que queda ya bajo el corte no ve la luz.
        if (sitio - p) @ n[i, j] > 0 and abs(p[1]) > abs(sitio[1]):
            sombra[i, j] *= 0.55
    sombra = desenfocar(sombra[..., None].astype(np.float32), 0.9)
    # Las filas van de abajo arriba y la textura, al revés.
    f = np.interp(np.linspace(1, 0, forma[0]), subida(z.lengua)[0], np.arange(len(sombra)))
    c = np.linspace(0, sombra.shape[1] - 1, forma[1])
    return muestrear(sombra, c[None], f[:, None]).astype(np.float32)


def poner(m, z, forro, lado_del_forro):
    """La cara, del derecho en las dos zapatillas; el revés, forrado, y el canto. Su tela es «lengueta»."""
    uv = np.stack(np.meshgrid(np.linspace(0, 1, z.lengua.shape[1]), subida(z.lengua)[0]), -1)
    for lado in (1, -1):
        # Vista de frente, la izquierda de quien mira es el lado interior de la zapatilla izquierda.
        m.poner("lengueta", z.lengua, uv if lado < 0 else uv * [-1, 1] + [1, 0], lado=lado)
    alternas = np.r_[np.arange(0, len(z.dorso) - 1, 2), len(z.dorso) - 1]  # por dentro apenas se ve
    m.poner(forro, z.dorso, repetir(z.dorso, lado_del_forro), reves=True, filas=alternas)
    canto = np.stack([cordones.contorno(p) for p in (z.dorso, z.lengua)])
    vuelta = cordones.contorno(uv)
    m.poner("lengueta", canto, np.stack([vuelta * 0.98 + 0.01, vuelta]), reves=True)
