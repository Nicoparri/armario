"""Texturas pequeñas de lo que no va en el patrón: cordón, punto del collar, cinta y lengüeta.

Cada función devuelve el color lineal, la altura en milímetros y los píxeles por milímetro.
"""

import numpy as np
from cabeza.geometria import escalon
from cabeza.imagen import a_lineal, desenfocar, muestrear

from .patron import HILO, MATERIALES

LARGO_CORDON = 56.0  # milímetros de cordón en una repetición
LADO_PUNTO, LADO_CINTA = 10.0, 6.0


def cordon(foto, eje, ancho):
    """Trama del cordón, sacada de su tramo más recto y sin costura al repetirse."""
    largo, alto = 512, 64
    eje = np.array(eje, float)
    t, v = (np.arange(largo) + 0.5) / largo, (np.arange(alto) + 0.5) / alto - 0.5
    x = eje[0, 0] + t * (eje[-1, 0] - eje[0, 0])
    y = np.interp(x, eje[:, 0], eje[:, 1]) + v[:, None] * 0.8 * ancho
    color = a_lineal(muestrear(foto, np.broadcast_to(x, y.shape), y)).astype(np.float32)
    # Sin la luz de la foto: el cordón es igual de claro en toda su anchura y su longitud.
    color /= desenfocar(np.tile(color, (3, 3, 1)), 11)[alto : 2 * alto, largo : 2 * largo]
    gris = color.mean(2)
    gris = np.clip(gris / gris.mean(1, keepdims=True), 0.35, 1.7)
    peso = escalon(np.abs(t - 0.5), 0.36, 0.5)[None]
    gris = gris * (1 - peso) + np.roll(gris, largo // 2, 1) * peso
    claro, oscuro = a_lineal(np.array([0.82, 0.82, 0.80])), a_lineal(np.array([0.55, 0.54, 0.55]))
    mezcla = escalon(gris, 0.4, 1.6)[..., None]
    trama = (oscuro * (1 - mezcla) + claro * mezcla) * (0.75 + 0.25 * gris[..., None])
    # La otra cara es la misma, reflejada.
    trama, gris = np.concatenate([trama, trama[::-1]]), np.concatenate([gris, gris[::-1]])
    return trama.astype(np.float32), (gris * 0.35).astype(np.float32), largo / LARGO_CORDON


def punto():
    """Punto grueso del collar: filas de mallas al tresbolillo."""
    lado, columnas, filas = 256, 4, 6
    azar = np.random.default_rng(5)
    y, x = (np.mgrid[:lado, :lado] + 0.5) / lado
    fila = np.floor(y * filas)
    a = (x * columnas + (fila % 2) * 0.5) % 1 * 2 - 1
    b = y * filas % 1 * 2 - 1
    malla = (np.clip(1 - np.abs(a) ** 2.4, 0, 1) * np.clip(1 - np.abs(b * 0.96) ** 2.6, 0, 1)) ** 0.55
    hebra = 0.5 + 0.5 * np.cos((a * 1.6 + b * 0.8) * np.pi * 2.5)
    ruido = np.tile(azar.normal(0, 1, (lado // 2, lado // 2)).repeat(2, 0).repeat(2, 1), 1)
    base = a_lineal(np.array(MATERIALES["punto"][0]))
    tono = 0.30 + 0.95 * malla * (0.82 + 0.18 * hebra) + 0.05 * ruido
    return (base * np.clip(tono, 0.1, 2)[..., None]).astype(np.float32), (malla * 0.55 + hebra * malla * 0.05).astype(
        np.float32
    ), lado / LADO_PUNTO


def cinta():
    """Cinta de canalé fino, con el canalé a lo ancho."""
    lado = 128
    azar = np.random.default_rng(6)
    y = np.broadcast_to((np.arange(lado)[:, None] + 0.5) / lado, (lado, lado))
    canal = 0.5 + 0.5 * np.cos(y * 2 * np.pi * 12)
    ruido = azar.normal(0, 1, (lado, lado // 4)).repeat(4, 1)
    base = a_lineal(np.array([0.35, 0.337, 0.36]))
    tono = 0.82 + 0.28 * canal + 0.07 * ruido
    return (base * tono[..., None]).astype(np.float32), (canal * 0.09).astype(np.float32), lado / LADO_CINTA


def lengueta(ancho, alto):
    """Lengüeta de raso marfil con ribete cosido. Recibe su tamaño en milímetros."""
    escala = 5.0
    y, x = (np.mgrid[: int(alto * escala), : int(ancho * escala)] + 0.5) / escala
    azar = np.random.default_rng(7)
    al_borde = np.minimum(np.minimum(x, ancho - x), y)
    canal = 0.5 + 0.5 * np.cos(y * 2 * np.pi / 0.9)
    ruido = azar.normal(0, 1, y.shape).astype(np.float32)
    raso, ribete = a_lineal(np.array([0.84, 0.835, 0.79])), a_lineal(np.array([0.66, 0.66, 0.61]))
    es_ribete = 1 - escalon(al_borde, 4.7, 5.1)
    color = raso * (1 - es_ribete[..., None]) + ribete * es_ribete[..., None]
    color *= (0.90 + 0.10 * canal + 0.02 * ruido)[..., None]
    # Pespunte del ribete y dos costuras que marcan la almohadilla a los lados de la cinta.
    corre = np.where(y < np.minimum(x, ancho - x), x, y)
    puntada = (corre % 2.6 < 1.9) * (1 - escalon(np.abs(al_borde - 3.6), 0.16, 0.36))
    color += (a_lineal(HILO) - color) * puntada[..., None] * 0.8
    costura = np.minimum(np.abs(x - ancho / 2 - 10), np.abs(x - ancho / 2 + 10))
    surco = np.exp(-((costura / 0.7) ** 2)) * (y > 6)
    color *= 1 - 0.30 * surco[..., None]
    relieve = canal * 0.05 + 0.35 * es_ribete + 0.2 * puntada - 0.8 * surco
    return color.astype(np.float32), relieve.astype(np.float32), escala
