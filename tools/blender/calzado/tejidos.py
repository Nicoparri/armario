"""Texturas pequeñas de lo que no va en el patrón: cordón, punto del collar, cinta y lengüeta.

Cada función devuelve el color lineal, la altura en milímetros y los píxeles por milímetro.
"""

import numpy as np
from cabeza.geometria import escalon
from cabeza.imagen import a_lineal, desenfocar, muestrear

from . import rotulos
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


def mallas(x, y):
    """Punto grueso al tresbolillo, con una malla por unidad: el bulto de cada una y sus hebras."""
    fila = np.floor(y)
    a = (x + (fila % 2) * 0.5) % 1 * 2 - 1
    b = y % 1 * 2 - 1
    malla = (np.clip(1 - np.abs(a) ** 2.4, 0, 1) * np.clip(1 - np.abs(b * 0.96) ** 2.6, 0, 1)) ** 0.55
    return malla, 0.5 + 0.5 * np.cos((a * 1.6 + b * 0.8) * np.pi * 2.5)


def punto(color=MATERIALES["punto"][0], columnas=4, filas=6, hondo=0.30):
    """Punto grueso del collar. `hondo` es lo claro que queda el fondo entre malla y malla."""
    lado = 256
    azar = np.random.default_rng(5)
    y, x = (np.mgrid[:lado, :lado] + 0.5) / lado
    malla, hebra = mallas(x * columnas, y * filas)
    ruido = np.tile(azar.normal(0, 1, (lado // 2, lado // 2)).repeat(2, 0).repeat(2, 1), 1)
    base = a_lineal(np.array(color))
    tono = hondo + (1.25 - hondo) * malla * (0.82 + 0.18 * hebra) + 0.05 * ruido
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


# --- Dibujados del todo por código: ninguno necesita fotos ---

LADO_CORDON_PLANO, LADO_SARGA, LADO_PIEL, LADO_PISO = 14.0, 12.0, 60.0, 24.0  # milímetros de una repetición


def _tono(color, tono):
    return (a_lineal(np.array(color)) * np.clip(tono, 0.05, 2)[..., None]).astype(np.float32)


def _sin_costura(lado, radio, semilla):
    """Ruido suave que casa consigo mismo al repetirse."""
    r = np.random.default_rng(semilla).normal(size=(lado, lado)).astype(np.float32)
    k = 3 * radio + 2
    r = desenfocar(np.pad(r, k, mode="wrap"), radio)[k:-k, k:-k]
    return (r - r.mean()) / r.std()


def cordon_plano(color):
    """Cordón tubular aplastado: canalé fino a lo ancho, algo irregular. `y` da la vuelta al cordón."""
    lado = 256
    y, x = (np.mgrid[:lado, :lado] + 0.5) / lado
    hilera = np.abs((y * 14) % 1 * 2 - 1)
    onda = 0.5 + 0.5 * np.cos(2 * np.pi * (x * 15 + 0.16 * hilera + 0.10 * _sin_costura(lado, 7, 13)))
    malla = onda**0.8 * (0.62 + 0.38 * (1 - hilera**3))
    ruido = _sin_costura(lado, 1, 11)
    # Las dos orillas quedan algo hundidas y más oscuras.
    orilla = np.minimum(np.abs(y - 0.25), np.abs(y - 0.75))
    borde = np.exp(-((orilla / 0.035) ** 2))
    # Lo de abajo queda siempre en sombra: así se separa de lo que tiene debajo.
    sombra = 1 - 0.55 * (1 - escalon(np.abs(y - 0.5), 0.10, 0.30))
    tono = (0.62 + 0.52 * malla + 0.05 * ruido) * (1 - 0.34 * borde) * sombra
    return _tono(color, tono), (0.30 * malla - 0.15 * borde).astype(np.float32), lado / LADO_CORDON_PLANO


def trenza(color):
    """Cordón ancho de algodón: espigas de hilo grueso que se abren desde el centro. `y` da la vuelta al cordón."""
    lado = 256
    y, x = (np.mgrid[:lado, :lado] + 0.5) / lado
    cara = (y * 2) % 1  # de una orilla a la otra, por cada cara
    tira = np.abs((cara * 6) % 1 * 2 - 1)
    hacia = np.where(np.floor(cara * 6) % 2 == 0, 1, -1)
    hebra = 0.5 + 0.5 * np.cos(2 * np.pi * (x * 11 + hacia * (cara * 6 % 1) * 0.6 + 0.05 * _sin_costura(lado, 5, 17)))
    malla = hebra**0.7 * (1 - 0.55 * tira**4)
    borde = np.exp(-((np.minimum(cara, 1 - cara) / 0.05) ** 2))
    sombra = 1 - 0.40 * (1 - escalon(np.abs(y - 0.5), 0.10, 0.25))
    tono = (0.80 + 0.26 * malla + 0.03 * _sin_costura(lado, 1, 18)) * (1 - 0.14 * borde) * sombra
    return _tono(color, tono), (0.30 * malla - 0.10 * borde).astype(np.float32), lado / LADO_CORDON_PLANO


def sarga(color):
    """Forro de sarga fina, con la diagonal marcada."""
    lado = 256
    y, x = (np.mgrid[:lado, :lado] + 0.5) / lado
    diagonal = 0.5 + 0.5 * np.cos(2 * np.pi * (x * 12 + y * 12))
    hilo = 0.5 + 0.5 * np.cos(2 * np.pi * (y * 36 - x * 12))
    trama = diagonal * (0.65 + 0.35 * hilo)
    return _tono(color, 0.68 + 0.50 * trama + 0.05 * _sin_costura(lado, 1, 12)), (0.14 * trama).astype(np.float32), lado / LADO_SARGA


def piel_lisa(color):
    """Piel blanda de los forros: poro fino y arrugas de uso."""
    lado = 384
    poro, onda, donde = (_sin_costura(lado, r, 20 + r) for r in (1, 9, 30))
    cresta = np.exp(-((onda / 0.13) ** 2)) * escalon(donde, 0.0, 1.2)
    tono = 1 + 0.012 * poro + 0.022 * _sin_costura(lado, 26, 5) - 0.06 * cresta
    return _tono(color, tono), (0.012 * poro - 0.10 * cresta).astype(np.float32), lado / LADO_PIEL


def piso(color):
    """Dibujo de la suela por abajo: espiga menuda."""
    lado = 256
    y, x = (np.mgrid[:lado, :lado] + 0.5) / lado
    zig = np.abs((x * 4) % 1 * 2 - 1)
    onda = np.abs((y * 8 + zig * 0.7) % 1 * 2 - 1)
    taco = escalon(onda, 0.35, 0.6)
    return _tono(color, 0.72 + 0.32 * taco), (0.7 * taco).astype(np.float32), lado / LADO_PISO


# Lo que ocupa una repetición de la plantilla: un renglón con el nombre y el trébol, y otro corrido medio paso.
RENGLON, ALTO_RENGLON = 84.0, 22.0


def plantilla(fondo, tinta):
    """Lona clara con «adidas» en hueco y tréboles, en renglones al tresbolillo."""
    escala = 512 / RENGLON
    alto, ancho = int(round(2 * ALTO_RENGLON * escala)), 512
    y, x = (np.mgrid[:alto, :ancho] + 0.5) / escala
    cubre = np.zeros(x.shape)
    for fila in (0, 1):
        for vuelta in (-1, 0, 1):
            u, v = x - fila * RENGLON / 2 - vuelta * RENGLON, (fila + 1) * ALTO_RENGLON - 5.5 - y
            letras = rotulos.adidas((u - 3) / 9.6, v / 9.6) * 9.6
            hueco = 0.45 - np.abs(letras - 0.1)  # solo el contorno
            hoja = rotulos.trebol((u - 62) / 13.0, (v + 1.2) / 13.0) * 13.0
            cubre = np.maximum(cubre, np.clip(np.maximum(hueco, hoja) * escala + 0.5, 0, 1))
    lona = 0.5 + 0.25 * (np.cos(2 * np.pi * x / 0.7) + np.cos(2 * np.pi * y / 0.7))
    color = _tono(fondo, 0.90 + 0.14 * lona) * (1 - cubre[..., None]) + _tono(tinta, np.ones(x.shape)) * cubre[..., None]
    return color.astype(np.float32), (0.06 * lona).astype(np.float32), escala
