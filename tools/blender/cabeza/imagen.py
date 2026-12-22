"""Imágenes como matrices de numpy, con la fila 0 arriba."""

import bpy
import numpy as np


def leer(ruta):
    imagen = bpy.data.images.load(str(ruta))
    imagen.colorspace_settings.name = "Non-Color"
    ancho, alto = imagen.size
    datos = np.empty(ancho * alto * 4, np.float32)
    imagen.pixels.foreach_get(datos)
    bpy.data.images.remove(imagen)
    return datos.reshape(alto, ancho, 4)[::-1, :, :3].copy()


def guardar(color, ruta, alfa=None):
    """Escribe un archivo nuevo desde los píxeles: nunca arrastra los metadatos de la foto."""
    alto, ancho = color.shape[:2]
    imagen = bpy.data.images.new(ruta.stem, ancho, alto, alpha=alfa is not None)
    imagen.alpha_mode = "CHANNEL_PACKED"
    imagen.colorspace_settings.name = "Non-Color"
    datos = np.ones((alto, ancho, 4), np.float32)
    datos[..., :3] = np.clip(color[::-1], 0, 1)
    if alfa is not None:
        datos[..., 3] = alfa[::-1]
    imagen.pixels.foreach_set(datos.ravel())
    imagen.filepath_raw = str(ruta)
    imagen.file_format = "JPEG" if ruta.suffix == ".jpg" else "PNG"
    imagen.save(quality=90)
    bpy.data.images.remove(imagen)


def muestrear(imagen, x, y):
    """Lectura bilineal en coordenadas de píxel."""
    x = np.clip(x, 0, imagen.shape[1] - 1.001)
    y = np.clip(y, 0, imagen.shape[0] - 1.001)
    i, j = x.astype(int), y.astype(int)
    fx, fy = (x - i)[..., None], (y - j)[..., None]
    arriba = imagen[j, i] * (1 - fx) + imagen[j, i + 1] * fx
    abajo = imagen[j + 1, i] * (1 - fx) + imagen[j + 1, i + 1] * fx
    return arriba * (1 - fy) + abajo * fy


def a_lineal(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def a_srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def desenfocar(a, radio):
    """Tres pasadas de media móvil, casi una gaussiana."""
    k = max(1, int(radio))
    for _ in range(3):
        for eje in (0, 1):
            n = a.shape[eje]
            cero = np.zeros_like(a.take([0], eje))
            relleno = [np.repeat(cero, k + 1, eje), a, np.repeat(cero, k, eje)]
            suma = np.cumsum(np.concatenate(relleno, eje), eje, dtype=np.float64)
            fin = suma.take(range(2 * k + 1, 2 * k + 1 + n), eje)
            a = ((fin - suma.take(range(n), eje)) / (2 * k + 1)).astype(np.float32)
    return a
