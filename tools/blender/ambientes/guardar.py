"""Escribe los archivos de un ambiente. Ninguno lleva metadatos: solo la imagen."""

import json

import numpy as np
import OpenImageIO as oiio

CALIDADES = (50, 98)  # entre estas se busca la más alta que cabe


def _escribir(ruta, imagen, tipo, ajustes=()):
    alto, ancho, canales = imagen.shape
    ficha = oiio.ImageSpec(ancho, alto, canales, tipo)
    ficha.attribute("oiio:UnassociatedAlpha", 1)  # el alfa es un dato más: que no toque el color
    for nombre, valor in ajustes:
        ficha.attribute(nombre, valor)
    salida = oiio.ImageOutput.create(str(ruta))
    if not (salida and salida.open(str(ruta), ficha) and salida.write_image(imagen)):
        raise SystemExit(f"No se puede escribir {ruta}: {oiio.geterror() if not salida else salida.geterror()}")
    salida.close()


def webp(ruta, imagen, maximo):
    """Guarda la imagen (de 8 bits) con la mejor calidad que no pasa de `maximo` bytes. La devuelve."""
    menor, mayor = CALIDADES
    while menor < mayor:
        calidad = (menor + mayor + 1) // 2
        _escribir(ruta, imagen, "uint8", [("compression", f"webp:{calidad}")])
        if ruta.stat().st_size <= maximo:
            menor = calidad
        else:
            mayor = calidad - 1
    _escribir(ruta, imagen, "uint8", [("compression", f"webp:{menor}")])
    return menor


def jpg(ruta, imagen):
    _escribir(ruta, imagen, "uint8", [("CompressionQuality", 92)])


def hdr(ruta, imagen):
    _escribir(ruta, imagen.astype(np.float32), "float")


def leer(ruta):
    """Vuelve a leer una imagen guardada, tal como la recibirá la app. De 0 a 1, salvo los `.hdr`."""
    return oiio.ImageBuf(str(ruta)).get_pixels("float")


def redondear(valores, cifras=4):
    return [round(float(v), cifras) for v in valores]


def datos(ruta, contenido):
    """El JSON que lee la app, con cada vector en una línea."""
    texto = json.dumps(contenido, ensure_ascii=False, indent=2)
    en_linea, dentro = [], False
    for linea in texto.split("\n"):
        limpia = linea.strip()
        if dentro:
            en_linea[-1] += limpia if limpia.startswith("]") else (" " if en_linea[-1][-1] == "," else "") + limpia
            dentro = not limpia.startswith("]")
        else:
            en_linea.append(linea)
            dentro = limpia.endswith("[") and "luces" not in limpia
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("\n".join(en_linea) + "\n", encoding="utf-8", newline="\n")
