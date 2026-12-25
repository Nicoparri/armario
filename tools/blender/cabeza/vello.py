"""Pelos cortos dibujados sobre la piel: cejas, bigote, perilla, barba de un día y sienes rapadas.

Las fotos dicen dónde hay pelo y cuánto; aquí se vuelve a dibujar, uno a uno, para que se vea nítido de cerca.
"""

import numpy as np

from .geometria import escalon
from .mechones import trazar
from .relieve import MM, ruido


def sembrar(t, por_mm2, azar):
    """Píxeles de los que sale un pelo, según los que haya por milímetro cuadrado en cada uno."""
    a, b = np.moveaxis(t.avanza, 2, 0)
    area = np.linalg.norm(np.cross(a, b), axis=1)[t.triangulo] / MM**2
    return np.repeat(np.arange(len(t)), azar.poisson(np.clip(por_mm2 * area, 0, 3)))


def pelos(t, i, angulo, largo, curva, grueso, fuerza, azar):
    """Opacidad de un pelo por cada píxel de `i`.

    `angulo` es hacia dónde sale, desde la horizontal de la textura; `curva`, lo que gira hasta la punta; `largo` va en
    metros y `grueso`, en píxeles.
    """
    dibujo = np.zeros((t.lado, t.lado), np.float32)
    if len(i):
        s = np.linspace(0, 1, 6)
        giro = (angulo[:, None] + curva[:, None] * s)[:, :-1]
        paso = np.linalg.norm(t.en_pixeles[t.triangulo[i]], axis=2) * largo[:, None] / 5
        x, y = (np.pad(np.cumsum(f(giro) * p[:, None], 1), ((0, 0), (1, 0))) for f, p in ((np.cos, paso[:, 0]), (np.sin, paso[:, 1])))
        sale = azar.uniform(-0.5, 0.5, (2, len(i), 1))
        for trozo in np.array_split(np.arange(len(i)), len(i) // 6000 + 1):
            trazar(
                dibujo, t.columna[i[trozo], None] + sale[0, trozo] + x[trozo],
                t.fila[i[trozo], None] + sale[1, trozo] - y[trozo], grueso[trozo], fuerza[trozo],
                pasos=int(np.clip(paso[trozo].max() * 5, 12, 96)),
            )
    return dibujo[t.dentro]


class Cejas:
    """Dónde está cada ceja en la textura: a lo largo (de 0, junto a la nariz, a 1), a lo alto (de -1 a 1) y su espesor."""

    CAJA = (0.192, 0.262, 0.222, 0.468)  # filas y columnas entre las que se busca la izquierda de la imagen

    def __init__(self, t, cubre):
        lado = t.lado
        f0, f1, c0, c1 = (int(x * lado) for x in self.CAJA)
        imagen = t.imagen(cubre)
        # La media entre las dos: así salen parejas.
        una = ((imagen + imagen[:, ::-1]) / 2)[f0:f1, c0:c1]
        una = np.where(una > 0.16, una, 0)
        filas, columnas = np.arange(f1 - f0)[:, None], np.arange(c1 - c0)
        suma = una.sum(0)
        hay = columnas[suma > 0.22 * np.percentile(suma, 95)]
        self.nariz, self.sien = c0 + hay.max(), c0 + hay.min()
        centro = (una * filas).sum(0) / np.maximum(suma, 1e-6)
        ancho = np.sqrt((una * (filas - centro) ** 2).sum(0) / np.maximum(suma, 1e-6))
        x = (columnas - hay.mean()) / np.ptp(hay)
        dentro = np.clip(x, x[hay].min(), x[hay].max())  # más allá de los extremos, la curva se dispararía
        medio = np.polyval(np.polyfit(x[hay], centro[hay], 4, w=suma[hay]), dentro) + f0
        alto = np.clip(np.polyval(np.polyfit(x[hay], ancho[hay], 3, w=suma[hay]), dentro), 3, None) * 1.45

        reflejo = np.where(t.columna < lado / 2, t.columna, lado - 1 - t.columna)
        k = np.clip(reflejo - c0, 0, c1 - c0 - 1)
        self.a_lo_largo = (self.nariz - reflejo) / (self.nariz - self.sien)
        self.hacia_la_sien = np.where(t.columna < lado / 2, -1, 1)
        self.alto = alto[k] * np.interp(self.a_lo_largo, [0.45, 1.0], [1, 0.62])  # hacia la sien se afina
        self.a_lo_alto = (medio[k] - t.fila) / self.alto
        juntas = ((imagen + imagen[:, ::-1]) / 2)[t.dentro]
        u, w = self.a_lo_largo, np.abs(self.a_lo_alto)
        forma = (1 - escalon(w, 0.45, 1.70)) * escalon(u, -0.24, 0.12) * (1 - escalon(u, 0.78, 1.10))
        # Junto a la nariz las fotos salen borrosas: allí los pelos se siembran igual, cada vez más separados.
        arranque = 0.62 * (1 - escalon(u, 0.10, 0.45))
        self.espesor = np.maximum(escalon(t.suavizar(juntas, 5), 0.05, 0.80), arranque) * forma
        self.zona = (1 - escalon(w, 1.1, 1.65)) * escalon(u, -0.28, -0.12) * (1 - escalon(u, 1.08, 1.22))

    def angulo(self, i):
        """Hacia dónde crece cada pelo: junto a la nariz, hacia arriba; después, hacia la sien y al centro de la ceja."""
        u, w = np.clip(self.a_lo_largo[i], 0, 1), np.clip(self.a_lo_alto[i], -1, 1)
        sube = np.interp(u, [0, 0.12, 0.30, 0.55, 0.80, 1.0], [80, 66, 38, 22, 6, -14])
        cierra = np.interp(u, [0, 0.20, 0.45, 1.0], [6, 20, 26, 12])
        grados = np.radians(sube - cierra * w)
        return np.where(self.hacia_la_sien[i] > 0, grados, np.pi - grados)


def cejas(t, donde, lugar, azar):
    """Los pelos de las cejas, en tres tandas: la pelusa de debajo, los que se ven y unos pocos más claros.

    Crecen a mechones: unos sitios quedan más poblados que otros y los vecinos se tuercen hacia el mismo lado.
    """
    grupo, tuerce = ruido(lugar, 1.7 * MM, 61), ruido(lugar, 2.6 * MM, 62)
    tandas = []
    for cuantos, desde, hasta, grueso, fuerza, suelto in (
        (1.50, 0.02, 0.75, (0.05, 0.28), 0.55, 0.30), (0.95, 0.10, 0.95, (0.16, 0.50), 0.85, 0.17), (0.22, 0.20, 0.95, (0.16, 0.42), 0.70, 0.20),
    ):
        i = sembrar(t, cuantos * escalon(donde.espesor, desde, hasta) * np.clip(1 + 0.75 * grupo, 0.15, 2), azar)
        u, n = np.clip(donde.a_lo_largo[i], 0, 1), len(i)
        borde = 0.55 + 0.45 * escalon(donde.espesor[i], 0.05, 0.60)  # en el borde, más cortos y finos
        largo = np.interp(u, [0, 0.15, 0.5, 0.85, 1], [4.6, 6.4, 7.6, 6.4, 4.2]) * azar.uniform(0.50, 1.20, n) * borde * MM
        curva = -np.radians(np.interp(u, [0, 0.3, 1], [24, 22, 12]) + azar.normal(0, 13, n)) * donde.hacia_la_sien[i]
        angulo = donde.angulo(i) + azar.normal(0, suelto, n) + 0.30 * tuerce[i]
        tandas.append(pelos(
            t, i, angulo, largo, curva, azar.uniform(*grueso, n) * borde * t.lado / 2048, fuerza * azar.uniform(0.35, 1, n) * borde, azar
        ))
    return tandas


def barba(t, espesor, lugar, azar):
    """Bigote, perilla y barba de un día. `lugar` son centímetros de la cara media, con la Y arriba."""
    x, y, _ = lugar.T
    arriba = escalon(y, -3.9, -3.3)  # el bigote, por encima de la boca
    filo = escalon(-y, 6.9, 7.7)  # el de abajo del mentón, donde es más cerrada y larga
    i = sembrar(t, escalon(espesor, 0.04, 0.75) * (0.75 + 0.45 * arriba + 0.75 * filo), azar)
    n, lado = len(i), np.sign(x[i])
    cae = -90 + np.clip(np.abs(x[i]) / 2.6, 0, 1) * np.where(arriba[i] > 0.5, 52, 18) - (1 - arriba[i]) * 4
    grados = np.radians(cae + azar.normal(0, 20, n))
    angulo = np.where(lado >= 0, grados, np.pi - grados)
    largo = (1.0 + 2.2 * arriba[i] + 2.0 * filo[i] + 0.8 * escalon(espesor[i], 0.3, 0.7)) * azar.uniform(0.4, 1.3, n) * MM
    curva, recio = np.radians(azar.normal(0, 22, n)), 1 + 0.30 * arriba[i] + 0.90 * filo[i]
    return pelos(t, i, angulo, largo, curva, azar.uniform(0.10, 0.32, n) * recio, azar.uniform(0.22, 0.78, n) * recio**0.4, azar)


def rapado(t, espesor, hacia, azar):
    """Pelo cortado casi al cero. `hacia` es la dirección en la que crece en cada píxel, en metros."""
    i = sembrar(t, 1.9 * espesor, azar)
    d = np.einsum("nij,nj->ni", t.en_pixeles[t.triangulo[i]], hacia[i])
    escala = np.linalg.norm(t.en_pixeles[t.triangulo[i]], axis=2)
    angulo = np.arctan2(-d[:, 1] / escala[:, 1], d[:, 0] / escala[:, 0]) + azar.normal(0, 0.28, len(i))
    largo = (0.8 + 2.7 * espesor[i]) * azar.uniform(0.7, 1.25, len(i)) * MM
    curva = np.radians(azar.normal(0, 14, len(i)))
    return pelos(
        t, i, angulo, largo, curva, azar.uniform(0.18, 0.46, len(i)),
        azar.uniform(0.35, 0.95, len(i)) * (0.30 + 0.70 * escalon(espesor[i], 0.05, 0.60)), azar,
    )
