"""Deja en blanco los letreros de un panorama: el nombre y el teléfono de un comercio no pintan nada en la app."""

import numpy as np

from . import esfera

FONDO = 85  # percentil de cada canal, en una columna, que ya es del cartel y no de las letras
ANCHURA = np.radians(4)  # lo que se promedia a los lados: el cartel conserva la luz que le da
BORDE = 0.008  # en qué se funde con el marco


def borrar(imagen, letrero):
    """Tapa un rectángulo de la pared que hay justo detrás de la marca con el color de su propio fondo.

    `letrero` son sus bordes (izquierda, derecha, abajo y arriba) vistos desde la cámara del panorama y
    medidos en distancias a la pared.
    """
    izquierda, derecha, abajo, arriba = letrero
    alto, ancho = imagen.shape[:2]
    azimut = esfera.azimutes(ancho)
    columnas = np.flatnonzero((azimut > np.arctan(izquierda)) & (azimut < np.arctan(derecha)))
    x = np.tan(azimut[columnas])
    y = np.tan(esfera.elevaciones(alto))[:, None] / np.cos(azimut[columnas])
    filas = np.flatnonzero(((y > abajo) & (y < arriba)).any(1))
    y = y[filas]
    trozo = imagen[np.ix_(filas, columnas)].astype(np.float32)
    dentro = np.where(((y > abajo) & (y < arriba))[..., None], trozo, np.nan)
    color = _promediar(np.nanpercentile(dentro, FONDO, axis=0), ANCHURA / (2 * np.pi) * ancho)
    cerca = np.minimum(np.minimum(x - izquierda, derecha - x), np.minimum(y - abajo, arriba - y))
    tapa = np.clip(cerca / BORDE, 0, 1)[..., None].astype(np.float32)
    imagen[np.ix_(filas, columnas)] = trozo + (color - trozo) * tapa


def _promediar(fila, sigma):
    """Media gaussiana a lo largo del cartel; en los extremos, solo de lo que hay."""
    lugar = np.arange(len(fila))
    nucleo = np.exp(-0.5 * ((lugar[:, None] - lugar) / sigma) ** 2)
    return (nucleo @ fila / nucleo.sum(1, keepdims=True)).astype(np.float32)
