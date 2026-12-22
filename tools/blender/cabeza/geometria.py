"""Cámaras, normales y dibujo de triángulos con numpy."""

import numpy as np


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


def aristas_de(cuadros):
    """Aristas únicas y cuántas caras comparten cada una (1 = borde)."""
    lados = np.concatenate([cuadros[:, [i, (i + 1) % 4]] for i in range(4)])
    return np.unique(np.sort(lados, axis=1), axis=0, return_counts=True)


def dibujar(xy, z, triangulos, ancho, alto):
    """Triángulo visible en cada píxel (-1 si ninguno), sus baricéntricas y la profundidad."""
    cual = -np.ones((alto, ancho), np.int32)
    fondo = np.full((alto, ancho), np.inf)
    pesos = np.zeros((alto, ancho, 3), np.float32)
    puntos, hondo = xy[triangulos], z[triangulos]
    menor = np.floor(puntos.min(1)).astype(int)
    mayor = np.ceil(puntos.max(1)).astype(int)
    for k in range(len(triangulos)):
        x0, y0 = max(menor[k, 0], 0), max(menor[k, 1], 0)
        x1, y1 = min(mayor[k, 0], ancho - 1), min(mayor[k, 1], alto - 1)
        a, b, c = puntos[k]
        area = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if x1 < x0 or y1 < y0 or abs(area) < 1e-12:
            continue
        x, y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        u = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / area
        v = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / area
        w = 1 - u - v
        zz = u * hondo[k, 0] + v * hondo[k, 1] + w * hondo[k, 2]
        ventana = np.s_[y0 : y1 + 1, x0 : x1 + 1]
        dentro = (u >= -1e-5) & (v >= -1e-5) & (w >= -1e-5) & (zz < fondo[ventana])
        fondo[ventana][dentro] = zz[dentro]
        cual[ventana][dentro] = k
        pesos[ventana][dentro] = np.stack([u, v, w], -1)[dentro]
    return cual, pesos, fondo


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
