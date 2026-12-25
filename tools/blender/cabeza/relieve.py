"""Relieve fino de la piel, en metros, y el mapa de normales que lo dibuja.

Los dibujos se calculan en el espacio de la cara media, no en la textura: así no hay costuras ni se estiran.
"""

import numpy as np

from .geometria import escalon

MM = 1e-3
VECINAS = np.array(list(np.ndindex(3, 3, 3))) - 1


def _azar(celda, semilla, cuantos=1):
    """Números al azar, de 0 a 1 y siempre los mismos, para cada celda: `celda` son tres filas de enteros."""
    h = np.full(celda.shape[1], (semilla * 0x9E3779B1) & 0xFFFFFFFF, np.uint32)
    for eje, primo in zip(celda, (0x8DA6B343, 0xD8163841, 0xCB1AB31F)):
        h = (h ^ eje.astype(np.uint32)) * np.uint32(primo)
        h ^= h >> np.uint32(15)
    salen = []
    for primo in (0x2C1B3C6D, 0x297A2D39, 0x1B56C4E9)[:cuantos]:
        h = h * np.uint32(primo)
        h ^= h >> np.uint32(13)
        salen.append(h.astype(np.float32) * np.float32(2.0**-32))
    return salen


def ruido(p, celda, semilla):
    """Ruido suave, de -1 a 1, que cambia cada `celda` metros."""
    q = (p / celda).astype(np.float32)
    base = np.floor(q)
    f = q - base
    f, base = f * f * (3 - 2 * f), base.astype(np.int32).T
    sale = np.zeros(len(p), np.float32)
    for esquina in np.ndindex(2, 2, 2):
        peso = np.ones(len(p), np.float32)
        for k, hacia in enumerate(esquina):
            peso *= f[:, k] if hacia else 1 - f[:, k]
        sale += peso * _azar(base + np.array(esquina, np.int32)[:, None], semilla)[0]
    return sale * 2 - 1


def granos(p, celda, semilla):
    """Distancia a los dos granos más cercanos de un reparto al azar, uno por celda, y un número propio del primero."""
    q = (p / celda).astype(np.float32)
    base = np.floor(q)
    f, base = (q - base).T, base.astype(np.int32).T
    uno, dos = np.full((2, len(p)), 9, np.float32)
    suyo = np.zeros(len(p), np.float32)
    for salto in VECINAS.astype(np.int32):
        azar = _azar(base + salto[:, None], semilla, 3)
        d = sum((a + s - x) ** 2 for a, s, x in zip(azar, salto, f))
        gana = d < uno
        dos = np.where(gana, uno, np.minimum(dos, d))
        uno, suyo = np.where(gana, d, uno), np.where(gana, azar[2], suyo)
    return np.sqrt(uno), np.sqrt(dos), suyo


def alturas(lugar, poro, labio, parpado, liso):
    """Altura de cada píxel. `lugar` es su sitio en la cara media; el resto, cuánto hay de cada cosa, de 0 a 1.

    `poro` puede pasar de 1. `liso` lo apaga todo, donde la piel se une a la del cuerpo.
    """
    uno, dos, suyo = granos(lugar, 1.05 * MM, 1)
    hoyo = -0.050 * poro * (0.35 + 0.65 * suyo) * np.exp(-((uno / 0.24) ** 2))
    uno, dos, _ = granos(lugar, 0.62 * MM, 2)
    surcos = -0.014 * (1 - escalon(dos - uno, 0.0, 0.30)) * (0.4 + 0.6 * np.minimum(poro, 1))
    bultos = 0.030 * ruido(lugar, 3.6 * MM, 3) + 0.012 * ruido(lugar, 1.7 * MM, 4)
    piel = (hoyo + surcos + bultos) * (1 - labio) * (1 - 0.75 * parpado)

    # Los labios se arrugan de arriba abajo; los párpados, a lo largo.
    torcido = lugar + 0.5 * MM * np.stack([ruido(lugar, 2.5 * MM, s) for s in (5, 6, 7)], 1)
    uno, dos, suyo = granos(torcido / [1, 6, 6], 1.25 * MM, 8)
    lineas = -0.055 * (1 - escalon(dos - uno, 0.0, 0.42)) * (0.35 + 0.65 * suyo) - 0.03 * uno**2 + 0.02 * ruido(lugar, 0.7 * MM, 9)
    uno, dos, _ = granos(torcido / [5, 1, 1], 0.95 * MM, 10)
    pliegues = -0.030 * (1 - escalon(dos - uno, 0.0, 0.40))
    return ((piel + lineas * labio + pliegues * parpado * (1 - labio)) * liso * MM).astype(np.float32)


def mapa_de_normales(t, altura):
    """El de una altura por píxel, en el sistema que calculan los visores cuando el modelo no trae tangentes."""
    imagen, dentro = t.imagen(altura), t.dentro

    def paso(eje):
        """Lo que sube la altura de un píxel al siguiente, sin salirse de la piel."""
        delante, detras = np.roll(imagen, -1, eje), np.roll(imagen, 1, eje)
        hay_d, hay_t = np.roll(dentro, -1, eje), np.roll(dentro, 1, eje)
        sube = (delante - imagen) * hay_d + (imagen - detras) * hay_t
        return (sube / np.maximum(hay_d.astype(np.float32) + hay_t, 1))[dentro]

    por_metro = np.linalg.norm(t.en_pixeles, axis=2).max(1)[t.triangulo]
    # Donde el mapa se estira mucho, un píxel no tiene sentido: se deja plano.
    por_metro = np.where(por_metro < 40_000, por_metro, 0)
    n = np.stack([-paso(1) * por_metro, paso(0) * por_metro, np.ones(len(t), np.float32)], 1)
    n[:, :2] = np.clip(n[:, :2], -1.2, 1.2)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    return n / 2 + 0.5
