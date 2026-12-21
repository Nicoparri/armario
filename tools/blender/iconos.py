"""Dibuja los iconos de la app (una percha) en public/icons/.

Uso: blender --background --factory-startup --python tools/blender/iconos.py
"""

from pathlib import Path

import bpy
import numpy as np

SALIDA = Path(__file__).resolve().parents[2] / "public/icons"
FONDO = np.array([0x1F, 0x24, 0x30]) / 255
TRAZO = np.array([0xF4, 0xEF, 0xE6]) / 255
GROSOR = 0.026

# Coordenadas de 0 a 1 con el origen abajo a la izquierda, dentro de la zona segura.
gancho = [
    (0.5 + 0.06 * np.cos(a), 0.69 + 0.06 * np.sin(a))
    for a in np.linspace(np.pi, -np.pi / 2, 24)
]
PUNTOS = [*gancho, (0.5, 0.56), (0.77, 0.38), (0.75, 0.34), (0.25, 0.34), (0.23, 0.38), (0.5, 0.56)]


def dibujar(lado):
    eje = (np.arange(lado) + 0.5) / lado
    x, y = np.meshgrid(eje, eje)
    distancia = np.full((lado, lado), 9.0)
    for (ax, ay), (bx, by) in zip(PUNTOS, PUNTOS[1:]):
        dx, dy = bx - ax, by - ay
        t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
        distancia = np.minimum(distancia, np.hypot(x - ax - t * dx, y - ay - t * dy))
    tinta = np.clip((GROSOR - distancia) * lado + 0.5, 0, 1)[..., None]

    pixeles = np.ones((lado, lado, 4), dtype=np.float32)
    pixeles[..., :3] = FONDO * (1 - tinta) + TRAZO * tinta
    imagen = bpy.data.images.new(f"icono-{lado}", lado, lado)
    imagen.pixels.foreach_set(pixeles.ravel())
    imagen.file_format = "PNG"
    imagen.filepath_raw = str(SALIDA / f"icono-{lado}.png")
    imagen.save()


SALIDA.mkdir(parents=True, exist_ok=True)
for lado in (32, 180, 192, 512):
    dibujar(lado)
