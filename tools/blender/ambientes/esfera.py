"""Geometría del panorama: cada píxel es una dirección vista desde el punto de captura.

Los ejes son los de la app: Y arriba y, delante del avatar, +Z. El centro de la imagen mira a −Z, que
es lo que se ve detrás del avatar en la vista inicial; los azimutes crecen hacia +X. La fila 0 es la de arriba.
"""

import numpy as np

LUMINANCIA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def elevaciones(alto):
    """Ángulo sobre el horizonte del centro de cada fila."""
    return (0.5 - (np.arange(alto) + 0.5) / alto) * np.pi


def azimutes(ancho):
    return ((np.arange(ancho) + 0.5) / ancho - 0.5) * 2 * np.pi


def angulos_solidos(alto, ancho):
    """Lo que abarca un píxel de cada fila, en estereorradianes: cerca de los polos, casi nada."""
    bordes = np.sin((0.5 - np.arange(alto + 1) / alto) * np.pi)
    return (bordes[:-1] - bordes[1:]) * (2 * np.pi / ancho)


def direccion(azimut, elevacion):
    """Vector unitario de uno o varios ángulos en radianes."""
    plano = np.cos(elevacion)
    return np.stack(
        np.broadcast_arrays(plano * np.sin(azimut), np.sin(elevacion), -plano * np.cos(azimut)), -1
    )


def direcciones(alto, ancho):
    return direccion(azimutes(ancho)[None, :], elevaciones(alto)[:, None]).astype(np.float32)


def reducir(imagen, veces):
    """Media por bloques. Las filas pesan casi lo mismo que sus vecinas, así que no hace falta más."""
    if veces == 1:
        return imagen
    alto, ancho = imagen.shape[:2]
    bloques = imagen.reshape(alto // veces, veces, ancho // veces, veces, -1)
    return bloques.mean((1, 3), dtype=np.float32)


def irradiancia(imagen, normales):
    """Luz que recibe una superficie con cada una de las normales, por canal."""
    alto, ancho = imagen.shape[:2]
    d = direcciones(alto, ancho)
    pesos = angulos_solidos(alto, ancho)[:, None].astype(np.float32)
    return np.array([
        np.einsum("ij,ijc->c", np.maximum(d @ np.asarray(n, np.float32), 0) * pesos, imagen, dtype=np.float64)
        for n in np.atleast_2d(normales)
    ])


def lugar(d):
    """Coordenadas (u, v) de unas direcciones, de 0 a 1 y con v = 0 arriba."""
    u = np.arctan2(d[..., 0], -d[..., 2]) / (2 * np.pi) + 0.5
    return u, 0.5 - np.arcsin(np.clip(d[..., 1], -1, 1)) / np.pi


def muestrear(imagen, u, v, primera=0, alto=None):
    """Lectura bicúbica del panorama, continua al dar la vuelta y al pasar por los polos.

    `imagen` puede ser solo una franja: `primera` es su primera fila y `alto`, las que tendría entera.
    """
    ancho = imagen.shape[1]
    alto = alto or imagen.shape[0]
    x, y = u * ancho - 0.5, v * alto - 0.5
    i, j = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    px, py = (_pesos((t - np.floor(t)).astype(np.float32)) for t in (x, y))
    suma = np.zeros((*u.shape, imagen.shape[2]), np.float32)
    for b in range(4):
        fila = j + b - 1
        # Al otro lado del polo está el meridiano opuesto.
        cruza = (fila < 0) | (fila >= alto)
        fila = np.where(fila < 0, -1 - fila, np.where(fila >= alto, 2 * alto - 1 - fila, fila)) - primera
        fila = np.clip(fila, 0, imagen.shape[0] - 1)
        for a in range(4):
            columna = (i + a - 1 + cruza * (ancho // 2)) % ancho
            suma += imagen[fila, columna] * (px[a] * py[b])[..., None]
    return suma


def _pesos(t):
    """Catmull-Rom: pasa por los puntos y no ablanda la imagen como la lectura bilineal."""
    return (
        ((-0.5 * t + 1) * t - 0.5) * t,
        (1.5 * t - 2.5) * t * t + 1,
        ((-1.5 * t + 2) * t + 0.5) * t,
        (0.5 * t - 0.5) * t * t,
    )
