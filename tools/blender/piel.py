"""Texturas de la piel del cuerpo: color sin tono propio, sombras de contacto y relieve."""

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from cabeza.geometria import aristas_de, dibujar, escalon, triangular
from cabeza.imagen import a_lineal, a_srgb, con_margen, leer
from recursos import recurso

LADO = 2048
# Color lineal que la textura tiene de media: el del material es el tono de piel dividido entre él.
MEDIA = 0.75
CONTRASTE = 0.75  # cuánto se conserva de las diferencias de claridad de la piel
MATIZ = (0.4, 0.8)  # y de las de color, en el cuerpo y en la cara
SOMBRA = 0.6  # cuánto oscurecen los pliegues
RELIEVE = 0.8  # fuerza del mapa de normales
# En la textura, la cara está tumbada desde esta columna, y esta fila la parte en dos mitades iguales.
CARA, EJE = 0.63, 0.5168


def oclusion(v, cuadros, n, rayos=40, alcance=0.22):
    """De 0 a 1, cuánta luz ambiente llega a cada vértice."""
    arbol = BVHTree.FromPolygons(v.tolist(), cuadros.tolist())
    azar = np.random.default_rng(2)
    radio, giro = np.sqrt((np.arange(rayos) + 0.5) / rayos), np.arange(rayos) * 2.399963
    local = np.c_[radio * np.cos(giro), radio * np.sin(giro), np.sqrt(1 - radio**2)]
    luz = np.empty(len(v))
    for i, (p, normal) in enumerate(zip(v, n)):
        a = np.cross(normal, [1, 0, 0] if abs(normal[0]) < 0.8 else [0, 1, 0])
        a /= np.linalg.norm(a)
        c, s = np.cos(t := azar.uniform(0, 6.28)), np.sin(t)
        b = np.cross(normal, a)
        origen = Vector(p + normal * 0.0008)
        tapado = 0
        for d in (local @ np.array([a * c + b * s, b * c - a * s, normal])).tolist():
            lejos = arbol.ray_cast(origen, d, alcance)[3]
            if lejos is not None:
                tapado += 1 - lejos / alcance
        luz[i] = 1 - tapado / rayos
    a, b = aristas_de(cuadros)[0].T
    vecinos = np.maximum(np.bincount(np.r_[a, b], minlength=len(v)), 1)
    for _ in range(2):
        suma = np.bincount(a, luz[b], len(v)) + np.bincount(b, luz[a], len(v))
        luz = (luz + suma / vecinos) / 2
    return luz


def en_la_textura(valores, cuadros, uv, lado=LADO // 2):
    """Lleva unos valores por vértice a la textura. Devuelve la imagen y qué píxeles ocupa."""
    xy = uv.reshape(-1, 2) * [lado, -lado] + [-0.5, lado - 0.5]
    esquinas = triangular(np.arange(len(cuadros) * 4).reshape(-1, 4))
    cual, pesos, _ = dibujar(xy, np.zeros(len(xy)), esquinas, lado, lado)
    dentro = cual >= 0
    imagen = np.ones((lado, lado, valores.shape[1]), np.float32)
    imagen[dentro] = (valores[triangular(cuadros)[cual[dentro]]] * pesos[dentro][..., None]).sum(1)
    return con_margen(imagen, dentro, 1.0), dentro


def ampliar(imagen):
    return imagen.repeat(2, 0).repeat(2, 1)


def color(luz, en_la_cara, muestra):
    """Piel fotográfica dividida entre su color medio y oscurecida en los pliegues."""
    piel = a_lineal(leer(recurso("piel.png")))
    medio = np.median(piel[muestra], 0)
    piel = np.maximum(piel / medio, 1e-3)
    claridad = piel.mean(-1, keepdims=True)
    matiz = (piel / claridad) ** (MATIZ[0] + (MATIZ[1] - MATIZ[0]) * en_la_cara)
    piel = claridad**CONTRASTE * matiz * MEDIA
    return a_srgb(np.clip(piel * (1 - SOMBRA * (1 - luz)), 0, 1))


def sin_cicatrices(n, en_la_cara):
    """Media cara las trae en el relieve: se cambia por el reflejo de la otra media."""
    filas = np.arange(LADO) - EJE * LADO
    reflejo = np.clip(np.round(EJE * LADO - filas), 0, LADO - 1).astype(int)
    simetrica = np.where(filas[:, None, None] < 0, n[reflejo] * [1, -1, 1], n)
    # En el eje, sin inclinación hacia los lados: así casan las dos mitades.
    simetrica[..., 1] *= escalon(np.abs(filas), 0, 12)[:, None]
    return n + (simetrica - n) * en_la_cara * (np.arange(LADO) > CARA * LADO)[:, None]


def relieve(fuerza, en_la_cara):
    """Mapa de normales suavizado. Las dos van de 0 a 1 en cada píxel."""
    n = sin_cicatrices(leer(recurso("piel-relieve.png")) * 2 - 1, en_la_cara)
    n[..., :2] *= RELIEVE * fuerza
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n / 2 + 0.5
