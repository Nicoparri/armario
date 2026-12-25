"""Letras y dibujos por fórmula, para que salgan nítidos a cualquier tamaño.

Cada función recibe las coordenadas de cada píxel, con la altura de la letra igual a uno, y devuelve
cuánto queda dentro de la tinta: positivo dentro y negativo fuera.
"""

import numpy as np

LEJOS = -9.0


def _caja(x, y, x0, y0, x1, y1):
    return np.minimum(np.minimum(x - x0, x1 - x), np.minimum(y - y0, y1 - y))


def _aro(x, y, cx, cy, rx, ry, grueso):
    """Óvalo hueco; `rx` y `ry` llegan al borde de fuera."""
    dentro = np.hypot((x - cx) / rx, (y - cy) / ry)
    return np.minimum((1 - dentro) * min(rx, ry), (np.hypot((x - cx) / (rx - grueso), (y - cy) / (ry - grueso)) - 1)
                      * (min(rx, ry) - grueso))


def _trazo(x, y, puntos, grueso):
    """Línea quebrada con grosor."""
    p, mejor = np.array(puntos, float), np.full(np.shape(x), 9.0)
    for a, b in zip(p[:-1], p[1:]):
        d = b - a
        t = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / (d @ d), 0, 1)
        mejor = np.minimum(mejor, np.hypot(x - a[0] - t * d[0], y - a[1] - t * d[1]))
    return grueso / 2 - mejor


def _arco(cx, cy, rx, ry, desde, hasta, pasos=14):
    a = np.radians(np.linspace(desde, hasta, pasos))
    return np.c_[cx + rx * np.cos(a), cy + ry * np.sin(a)].tolist()


def _ese(ancho, alto, grueso):
    m, r = grueso / 2, (alto - grueso) / 4
    c = ancho / 2
    return [
        *_arco(c, alto - m - r, c - m, r, 25, 180, 12), *_arco(c, alto - m - r, c - m, r, 180, 270, 6)[1:],
        *_arco(c, m + r, c - m, r, 90, 0, 6), *_arco(c, m + r, c - m, r, 0, -155, 12)[1:],
    ]


# --- «adidas», de palo seco y geométrica: la altura es la de la «a» ---

G = 0.27  # grueso del trazo
ANCHO_ADIDAS = 5.62


def adidas(x, y):
    tinta = np.full(np.shape(x), LEJOS)
    for sitio, letra in ((0.0, "a"), (1.12, "d"), (2.24, "i"), (2.62, "d"), (3.74, "a"), (4.84, "s")):
        u = x - sitio
        if letra in "ad":
            alto = 1.0 if letra == "a" else 1.42
            suya = np.maximum(_aro(u, y, 0.5, 0.5, 0.5, 0.5, G), _caja(u, y, 1 - G, 0, 1, alto))
        elif letra == "i":
            suya = np.maximum(_caja(u, y, 0, 0, G, 1), _caja(u, y, 0, 1.16, G, 1.42))
        else:
            suya = _trazo(u, y, _ese(0.78, 1.0, G * 0.94), G * 0.94)
        tinta = np.maximum(tinta, suya)
    return tinta


# --- Mayúsculas estrechas y gruesas de «SPEZIAL»: la altura es la de la letra ---

M = 0.19
ANCHO_SPEZIAL = 3.43


def spezial(x, y):
    e = lambda u: np.maximum.reduce([  # noqa: E731
        _caja(u, y, 0, 0, M, 1), _caja(u, y, 0, 0, 0.42, M), _caja(u, y, 0, 1 - M, 0.42, 1), _caja(u, y, 0, 0.41, 0.38, 0.59),
    ])
    letras = [
        (0.0, lambda u: _trazo(u, y, _ese(0.50, 1.0, M), M)),
        (0.57, lambda u: np.maximum(_caja(u, y, 0, 0, M, 1), _trazo(u, y, [
            [M / 2, 1 - M / 2], [0.24, 1 - M / 2], *_arco(0.24, 0.695, 0.165, 0.21, 90, -90, 10), [M / 2, 0.485]], M))),
        (1.13, e),
        (1.62, lambda u: np.maximum.reduce([
            _caja(u, y, 0, 0, 0.46, M), _caja(u, y, 0, 1 - M, 0.46, 1),
            np.minimum(_trazo(u, y, [[0.10, 0.08], [0.36, 0.92]], M), _caja(u, y, 0, 0, 0.46, 1)),
        ])),
        (2.15, lambda u: _caja(u, y, 0, 0, M, 1)),
        (2.40, lambda u: np.maximum(
            np.minimum(_trazo(u, y, [[0.08, -0.05], [0.28, 1.0], [0.48, -0.05]], M), _caja(u, y, 0, 0, 0.56, 1)),
            _caja(u, y, 0.14, 0.18, 0.42, 0.34),
        )),
        (3.03, lambda u: np.maximum(_caja(u, y, 0, 0, M, 1), _caja(u, y, 0, 0, 0.40, M))),
    ]
    return np.maximum.reduce([letra(x - sitio) for sitio, letra in letras])


ANCHO_TREBOL = 1.24


def trebol(x, y):
    """Tres hojas con tres rayas que las cortan por abajo."""
    u = x - ANCHO_TREBOL / 2

    def hoja(giro, largo, ancho):
        c, s = np.cos(np.radians(giro)), np.sin(np.radians(giro))
        a, b = c * u + s * (y - 0.10), -s * u + c * (y - 0.10)
        # Dos arcos que se cruzan en las puntas.
        medio, flecha = largo / 2, ancho / 2
        r = (medio**2 + flecha**2) / (2 * flecha)
        return r - np.hypot(np.abs(a) + r - flecha, b - medio)

    tinta = np.maximum(hoja(0, 0.92, 0.44), np.maximum(hoja(52, 0.80, 0.40), hoja(-52, 0.80, 0.40)))
    # El pie, que junta las tres.
    tinta = np.maximum(tinta, _caja(u, y, -0.20, 0.0, 0.20, 0.20))
    for abajo in (0.10, 0.215, 0.33):
        tinta = np.minimum(tinta, np.maximum(abajo - y, y - abajo - 0.042))
    return tinta


# --- «NIKE» y su ala: la altura es la de la letra ---


def ancho_nike(ancho, grueso, hueco):
    return 2.85 * ancho + grueso + 3 * hueco


def nike(x, y, ancho=0.62, grueso=0.2, hueco=0.12):
    """Mayúsculas de palo seco. Para inclinarlas basta con inclinar los ejes al estamparlas."""
    g = grueso
    dentro = lambda u, hasta: _caja(u, y, 0, 0, hasta, 1)  # noqa: E731
    ene = lambda u: np.maximum.reduce([  # noqa: E731
        _caja(u, y, 0, 0, g, 1), _caja(u, y, ancho - g, 0, ancho, 1),
        np.minimum(_trazo(u, y, [[g / 2, 1.0], [ancho - g / 2, 0.0]], g * 1.05), dentro(u, ancho)),
    ])
    ka = lambda u: np.maximum(  # noqa: E731
        _caja(u, y, 0, 0, g, 1),
        np.minimum(np.maximum(
            _trazo(u, y, [[g * 0.6, 0.34], [ancho - g * 0.35, 1.08]], g * 0.95),
            _trazo(u, y, [[ancho * 0.42, 0.62], [ancho - g * 0.40, -0.08]], g),
        ), dentro(u, ancho * 1.06)),
    )
    largo = ancho * 0.85
    e = lambda u: np.maximum.reduce([  # noqa: E731
        _caja(u, y, 0, 0, g, 1), _caja(u, y, 0, 0, largo, g * 0.92), _caja(u, y, 0, 1 - g * 0.92, largo, 1),
        _caja(u, y, 0, 0.5 - g * 0.45, largo * 0.94, 0.5 + g * 0.45),
    ])
    sitio = np.cumsum([0, ancho + hueco, g + hueco, ancho + hueco])
    return np.maximum.reduce([
        ene(x), _caja(x - sitio[1], y, 0, 0, g, 1), ka(x - sitio[2]), e(x - sitio[3]),
    ])


ANCHO_ALA = 2.86
_ALA = [
    (24, 7.8), (15.2, 11.54), (6.44, 15.28), (4.5, 15.93), (2.77, 16.2), (1.25, 15.93), (0.34, 15.02), (0.03, 14.15),
    (0.06, 13.11), (0.42, 11.9), (1.09, 10.63), (2.05, 9.36), (3.39, 7.83), (2.86, 8.73), (2.61, 9.68), (2.52, 10.6),
    (2.72, 11.55), (3.36, 12.31), (4.05, 12.62), (4.90, 12.7), (5.75, 12.63), (6.67, 12.45),
]  # fmt: skip


def ala(x, y):
    """El ala, con la punta larga arriba a la derecha."""
    p = np.array([(a / 8.4, (16.2 - b) / 8.4) for a, b in _ALA])
    dentro = np.zeros(np.shape(x), bool)
    for (x0, y0), (x1, y1) in zip(p, np.roll(p, -1, 0)):
        if y0 != y1:
            dentro ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    borde = -_trazo(x, y, np.r_[p, p[:1]].tolist(), 0.0)
    return np.where(dentro, borde, -borde)
