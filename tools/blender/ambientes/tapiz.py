"""Suelos con relieve (hojarasca, nieve pisada, arena) sin el remolino que forman al tenderlos.

La cámara del panorama ve de lado lo que sobresale del suelo. Extendido en el plano se alarga hacia fuera,
más cuanto más lejos, y desde cualquier otro punto parece girar alrededor de la marca. Aquí se cambia ese
dibujo por el de lo que la cámara tenía debajo, que no está deformado. Las manchas grandes de luz y de
color, que son las que hacen reconocible el sitio, se quedan donde estaban.
"""

import numpy as np

from . import esfera, vista

CELDA = 0.5  # metros entre los centros de dos retales vecinos
MANCHA = 0.22  # metros: lo más grande es la luz del sitio; lo más pequeño, el dibujo del suelo
PUNTO = 0.004  # metros por píxel de la muestra
GRUESO = 0.04  # metros por píxel del mapa de manchas
DESDE, FUNDIDO = 0.75, 0.6  # en radios de la muestra: dónde empieza el cambio y en cuánto se completa
NEGRO = 1e-3  # para poder tomar logaritmos
CORTE = 5  # exponente de los pesos: cuanto mayor, más estrecha es la costura entre retales
FRANJA = 64


def tejer(imagen, altura, bueno, hasta, relieve=1, primera=0, alto=None):
    """Rehace el suelo de un panorama, o de una franja suya, desde `bueno` metros de la cámara hasta `hasta`.

    Con `relieve` menor que 1, todo ese suelo queda más liso, también lo que hay debajo de la cámara.
    """
    alto = alto or len(imagen)
    muestra = _dibujo(imagen, altura, bueno, primera, alto)
    manchas = _manchas(imagen, altura, hasta, primera, alto)
    azimut = esfera.azimutes(imagen.shape[1])
    seno, coseno = np.sin(azimut).astype(np.float32), np.cos(azimut).astype(np.float32)
    # Filas del borde de lejos y del de cerca, y al revés: la distancia de una fila a la cámara.
    cerca = DESDE * bueno if relieve == 1 else 1e-3
    bordes = ((0.5 + np.arctan(altura / np.array([hasta, cerca])) / np.pi) * alto).astype(int) - primera

    def lejos_de(fila):
        return altura / np.tan((fila / alto - 0.5) * np.pi)

    for i in range(max(bordes[0], 0), min(bordes[1], len(imagen)), FRANJA):
        trozo = imagen[i : i + FRANJA]
        v = np.arange(i, i + len(trozo)) + primera
        lejos = lejos_de(v + 0.5)
        # Un píxel abarca más suelo a lo largo que a lo ancho: se promedian varios puntos.
        veces = int(np.clip(np.ceil((lejos[0] ** 2 + altura**2) / altura * np.pi / alto / PUNTO / 2), 1, 6))
        nuevo = 0
        for k in range(veces):
            r = lejos_de(v + (k + 0.5) / veces)[:, None]
            nuevo = nuevo + np.exp(_retales(muestra, r * seno, -r * coseno)) / veces
        base = _leer(manchas, lejos[:, None] * seno, -lejos[:, None] * coseno, 2 * hasta)
        dentro = np.clip((hasta - lejos) / bueno, 0, 1)
        t = np.clip((lejos / bueno - DESDE) / FUNDIDO, 0, 1) * dentro
        t = (t * t * (3 - 2 * t))[:, None, None].astype(np.float32)
        # Se funden los dos dibujos sin que el contraste baje a medio camino.
        propio = np.log((trozo + NEGRO) / base)
        dibujo = ((1 - t) * propio + t * np.log(nuevo)) / np.sqrt((1 - t) ** 2 + t**2)
        dibujo *= (1 - (1 - relieve) * dentro[:, None, None]).astype(np.float32)
        imagen[i : i + FRANJA] = np.maximum(base * np.exp(dibujo) - NEGRO, 0)


def _desde_arriba(imagen, altura, medio, paso, primera, alto):
    """Luz del suelo visto desde arriba, en un cuadrado centrado bajo la cámara."""
    n = int(round(2 * medio / paso))
    eje = (np.arange(n) + 0.5) / n * 2 * medio - medio
    d = np.stack(np.broadcast_arrays(eje[None, :], -altura, eje[:, None]), -1)
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    return np.maximum(esfera.muestrear(imagen, *esfera.lugar(d), primera, alto), 0) + NEGRO


def _dibujo(imagen, altura, bueno, primera, alto):
    """El de debajo de la cámara, sin sus manchas. En logaritmos; la media de la luz es 1."""
    foto = np.log(_desde_arriba(imagen, altura, bueno, PUNTO, primera, alto))
    foto -= _suavizar(foto, MANCHA / PUNTO)
    return foto - np.log(np.exp(foto).mean((0, 1)))


def _manchas(imagen, altura, hasta, primera, alto):
    return _suavizar(_desde_arriba(imagen, altura, hasta, GRUESO, primera, alto), MANCHA / GRUESO)


def _suavizar(foto, sigma):
    """Desenfoque gaussiano. Cerca de los bordes promedia solo lo que hay."""
    n = len(foto)
    eje = np.arange(n)
    nucleo = np.exp(-0.5 * ((eje[:, None] - eje) / sigma) ** 2).astype(np.float32)
    nucleo /= nucleo.sum(1, keepdims=True)
    return np.einsum("ij,jkc->ikc", nucleo, np.einsum("ij,kjc->kic", nucleo, foto))


def _leer(cuadrado, x, z, lado):
    x, z = np.broadcast_arrays(x, z)
    return vista.leer_textura(cuadrado, x / lado + 0.5, z / lado + 0.5, False).astype(np.float32)


def _retales(muestra, x, z):
    """Cubre el suelo con trozos de la muestra tomados al azar, uno en cada nudo de una malla de triángulos.

    En cada punto se mezclan los tres más cercanos (Heitz y Neyret, 2018). No se giran: la luz les daría
    de otro lado.
    """
    lado = len(muestra) * PUNTO
    j = z / CELDA * 2 / np.sqrt(3)
    i = x / CELDA - j / 2
    ai, aj = np.floor(i), np.floor(j)
    fi, fj = i - ai, j - aj
    arriba = fi + fj > 1
    nudos = (
        (ai + arriba, aj + arriba, np.where(arriba, fi + fj - 1, 1 - fi - fj)),
        (ai + 1, aj, np.where(arriba, 1 - fj, fi)),
        (ai, aj + 1, np.where(arriba, 1 - fi, fj)),
    )
    azar = np.random.default_rng(7).uniform(-1, 1, (64, 64, 2)) * (lado / 2 - CELDA)
    suma, cuadrados = 0, 0
    for a, b, peso in nudos:
        peso = peso.astype(np.float32)[..., None] ** CORTE
        salto = azar[a.astype(int) % 64, b.astype(int) % 64]
        lugar_x = x - (a + b / 2) * CELDA + salto[..., 0]
        lugar_z = z - b * np.sqrt(3) / 2 * CELDA + salto[..., 1]
        suma = suma + peso * _leer(muestra, lugar_x, lugar_z, lado)
        cuadrados = cuadrados + peso * peso
    # Al mezclar dibujos distintos se pierde contraste: así se queda como en la muestra.
    return suma / np.sqrt(np.maximum(cuadrados, 1e-12))
