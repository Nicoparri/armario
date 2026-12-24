"""Cámaras, normales y dibujo de triángulos con numpy."""

import numpy as np
from mathutils.kdtree import KDTree

ESPEJO = np.array([-1, 1, 1])


def escalon(t, a, b):
    """Paso suave de 0 a 1 entre a y b."""
    u = np.clip((t - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def triangular(cuadros):
    return np.r_[cuadros[:, [0, 1, 2]], cuadros[:, [0, 2, 3]]]


def normales(v, triangulos):
    a, b, c = (v[triangulos[:, i]] for i in range(3))
    caras = np.cross(b - a, c - a)
    n = np.zeros_like(v, dtype=float)
    for i in range(3):
        np.add.at(n, triangulos[:, i], caras)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def arbol_de(puntos):
    """Para buscar los más cercanos: responde con su número."""
    arbol = KDTree(len(puntos))
    for i, p in enumerate(puntos):
        arbol.insert(p, i)
    arbol.balance()
    return arbol


def aristas_de(cuadros):
    """Aristas únicas y cuántas caras comparten cada una (1 = borde)."""
    lados = np.concatenate([cuadros[:, [i, (i + 1) % 4]] for i in range(4)])
    return np.unique(np.sort(lados, axis=1), axis=0, return_counts=True)


def dibujar(xy, z, triangulos, ancho, alto):
    """Triángulo visible en cada píxel (-1 si ninguno), sus baricéntricas y la profundidad."""
    cual = np.full(alto * ancho, -1, np.int32)
    fondo = np.full(alto * ancho, np.inf)
    pesos = np.zeros((alto * ancho, 3), np.float32)
    puntos = xy[triangulos]
    menor = np.maximum(np.floor(puntos.min(1)).astype(int), 0)
    mayor = np.minimum(np.ceil(puntos.max(1)).astype(int), [ancho - 1, alto - 1])
    lados = mayor - menor + 1
    a, b, c = puntos[:, 0], puntos[:, 1], puntos[:, 2]
    area = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    validos = np.flatnonzero((lados > 0).all(1) & (np.abs(area) >= 1e-12))
    # Se prueban de golpe todos los píxeles del rectángulo de muchos triángulos.
    tandas = np.cumsum(lados[validos].prod(1)) // 3_000_000
    for tanda in np.unique(tandas):
        grupo = validos[tandas == tanda]
        cuantos = lados[grupo].prod(1)
        k = np.repeat(grupo, cuantos)
        orden = np.arange(len(k)) - np.repeat(np.cumsum(cuantos) - cuantos, cuantos)
        x, y = menor[k, 0] + orden % lados[k, 0], menor[k, 1] + orden // lados[k, 0]
        dx, dy = x - c[k, 0], y - c[k, 1]
        u = ((b[k, 1] - c[k, 1]) * dx + (c[k, 0] - b[k, 0]) * dy) / area[k]
        v = ((c[k, 1] - a[k, 1]) * dx + (a[k, 0] - c[k, 0]) * dy) / area[k]
        w = 1 - u - v
        dentro = (u >= -1e-5) & (v >= -1e-5) & (w >= -1e-5)
        k, u, v, w, pixel = k[dentro], u[dentro], v[dentro], w[dentro], (y * ancho + x)[dentro]
        zz = (z[triangulos[k]] * np.stack([u, v, w], 1)).sum(1)
        cerca = np.lexsort((k, zz, pixel))
        cerca = cerca[np.r_[True, np.diff(pixel[cerca]) > 0]] if len(cerca) else cerca
        cerca = cerca[zz[cerca] < fondo[pixel[cerca]]]
        fondo[pixel[cerca]], cual[pixel[cerca]] = zz[cerca], k[cerca]
        pesos[pixel[cerca]] = np.stack([u, v, w], 1)[cerca]
    return cual.reshape(alto, ancho), pesos.reshape(alto, ancho, 3), fondo.reshape(alto, ancho)


def girar(r):
    """Matriz de giro de un vector de rotación."""
    angulo = np.linalg.norm(r)
    if angulo < 1e-12:
        return np.eye(3)
    x, y, z = r / angulo
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(angulo) * k + (1 - np.cos(angulo)) * k @ k


def vector_de_giro(m):
    angulo = np.arccos(np.clip((np.trace(m) - 1) / 2, -1, 1))
    eje = np.array([m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1]])
    return angulo / (2 * np.sin(angulo)) * eje


class Camara:
    """Cámara de una foto: x a la derecha, y hacia abajo y z hacia delante."""

    PIVOTE = np.array([0, -0.08, 1.60])

    def __init__(self, parametros, focal, tamano):
        self.parametros, self.focal, self.tamano = np.asarray(parametros, float), focal, tamano
        self.giro, self.traslacion = girar(self.parametros[:3]), self.parametros[3:]

    @property
    def posicion(self):
        return self.PIVOTE - self.giro.T @ self.traslacion

    def proyectar(self, p):
        q = (p - self.PIVOTE) @ self.giro.T + self.traslacion
        return q[:, :2] / q[:, 2:] * self.focal + np.array(self.tamano) / 2, q[:, 2]

    def rayo(self, pixel):
        lente = (np.array(pixel) - np.array(self.tamano) / 2) / self.focal
        d = self.giro.T @ np.r_[lente, 1]
        return d / np.linalg.norm(d)
