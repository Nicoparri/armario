"""El suelo que rodea al avatar, visto desde arriba.

Sale del mismo panorama y con el mismo desenfoque que el fondo, pero al doble de resolución: donde el
visor pasa de una textura a otra, las dos enseñan lo mismo.
"""

import numpy as np

from . import esfera, vista


def desde_que_altura(captura, lado):
    """Fracción de la altura del panorama a partir de la que está el suelo que hace falta."""
    lejos = lado / np.sqrt(2) + np.hypot(captura[0], captura[2])
    # Con margen para lo que recoge el desenfoque de la última fila.
    return 0.5 + np.arctan(captura[1] / (1.35 * lejos)) / np.pi


def cenital(captura, lado, pixeles, franja=128):
    """Coordenadas del panorama de cada punto de la textura, por franjas. La fila 0 es la de más atrás."""
    x, alto, z = captura
    eje = ((np.arange(pixeles) + 0.5) / pixeles - 0.5) * lado
    for i in range(0, pixeles, franja):
        d = np.stack(np.broadcast_arrays(eje[None, :] - x, -alto, eje[i : i + franja, None] - z), -1)
        d /= np.linalg.norm(d, axis=-1, keepdims=True)
        yield slice(i, i + franja), *esfera.lugar(d)


def tapado(u, v, captura, lado):
    """1 en los puntos del panorama que el visor nunca enseña, porque encima va `suelo.webp`."""
    d = esfera.direccion((u - 0.5) * 2 * np.pi, (0.5 - v) * np.pi)
    lejos = captura[1] / np.maximum(-d[..., 1], 1e-3)
    r = np.hypot(captura[0] + d[..., 0] * lejos, captura[2] + d[..., 2] * lejos) / lado
    t = np.clip((vista.FUNDIDO[0] - 0.01 - r) / 0.06, 0, 1)
    return (t * t * (3 - 2 * t))[..., None].astype(np.float32)
