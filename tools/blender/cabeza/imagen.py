"""Imágenes como matrices de numpy, con la fila 0 arriba."""

import bpy
import numpy as np


def leer(ruta, canales=3):
    imagen = bpy.data.images.load(str(ruta))
    imagen.colorspace_settings.name = "Non-Color"
    ancho, alto = imagen.size
    datos = np.empty(ancho * alto * 4, np.float32)
    imagen.pixels.foreach_get(datos)
    bpy.data.images.remove(imagen)
    return datos.reshape(alto, ancho, 4)[::-1, :, :canales].copy()


def _sin_exif(ruta):
    """Quita el bloque EXIF que Blender añade a todos los PNG."""
    datos = ruta.read_bytes()
    limpio, i = datos[:8], 8
    while i < len(datos):
        fin = i + 12 + int.from_bytes(datos[i : i + 4], "big")
        if datos[i + 4 : i + 8] != b"eXIf":
            limpio += datos[i:fin]
        i = fin
    ruta.write_bytes(limpio)


def guardar(color, ruta, alfa=None, calidad=90):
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
    imagen.save(quality=calidad)
    bpy.data.images.remove(imagen)
    if ruta.suffix == ".png":
        _sin_exif(ruta)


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


def con_margen(imagen, dentro, fondo, pasos=10):
    """Extiende los bordes para que no asome el fondo al reducir la textura."""
    imagen, lleno = imagen.copy(), dentro.copy()
    for _ in range(pasos):
        for salto, eje in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
            nuevo = np.roll(lleno, salto, eje) & ~lleno
            imagen[nuevo] = np.roll(imagen, salto, eje)[nuevo]
            lleno |= nuevo
    imagen[~lleno] = fondo
    return imagen
