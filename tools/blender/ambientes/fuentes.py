"""Panoramas HDR de Poly Haven (CC0): descarga comprobada y lectura con poca memoria."""

import hashlib
import json
import urllib.request
from pathlib import Path

import numpy as np
import OpenImageIO as oiio

CACHE = Path(__file__).resolve().parents[3] / ".cache/ambientes"
API = "https://api.polyhaven.com/files/"
AGENTE = {"User-Agent": "asset-fetcher/1.0"}
FRANJA = 256  # filas que se tratan de una vez
VUELTA = 4096  # columnas en las que se cuenta el giro: así los dos tamaños quedan alineados


def _abrir(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=AGENTE), timeout=60)


def _descargar(url, destino, huella):
    """Baja el archivo por trozos. Solo le pone su nombre si es el esperado."""
    a_medias, suma = destino.with_suffix(".parte"), hashlib.md5()
    with _abrir(url) as respuesta, a_medias.open("wb") as archivo:
        while trozo := respuesta.read(1 << 20):
            suma.update(trozo)
            archivo.write(trozo)
    if suma.hexdigest() != huella:
        a_medias.unlink()
        raise SystemExit(f"{destino.name} no es el archivo esperado")
    a_medias.replace(destino)


def fichas(hdri):
    """Lo que dice Poly Haven de cada tamaño de un panorama: `url`, `size` y `md5`."""
    with _abrir(API + hdri) as respuesta:
        return {tamano: formatos["hdr"] for tamano, formatos in json.load(respuesta)["hdri"].items()}


def panorama(hdri, tamano, huella):
    """Ruta local de un panorama, por ejemplo `("quattro_canti", "4k", md5)`; lo descarga si falta."""
    ruta = CACHE / f"{hdri}_{tamano}.hdr"
    if not ruta.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        print(f"Descargando {ruta.name}")
        _descargar(fichas(hdri)[tamano]["url"], ruta, huella)
    return ruta


def leer(ruta, giro, matriz, desde=0.0, veces=1, tipo=np.float32):
    """Panorama con el azimut `giro` (en grados) en el centro y la matriz de color aplicada.

    Empieza en la fracción `desde` de su altura (0 = arriba) y se puede reducir unas `veces`. Va por
    franjas, para que nunca haya dos copias enteras en la memoria. Devuelve también la primera fila.
    """
    entrada = oiio.ImageInput.open(str(ruta))
    if not entrada:
        raise SystemExit(f"No se puede leer {ruta}: {oiio.geterror()}")
    alto, ancho = entrada.spec().height, entrada.spec().width
    salto = round(giro / 360 * VUELTA) * ancho // VUELTA
    primera = int(desde * alto) // FRANJA * FRANJA
    imagen = np.empty(((alto - primera) // veces, ancho // veces, 3), tipo)
    for fila in range(primera, alto, FRANJA):
        franja = np.roll(entrada.read_scanlines(fila, fila + FRANJA, 0, 0, 3, "float"), -salto, 1)
        franja = np.clip(franja @ matriz.T, 0, np.finfo(tipo).max)
        if veces > 1:
            franja = franja.reshape(FRANJA // veces, veces, ancho // veces, veces, 3).mean((1, 3))
        lugar = (fila - primera) // veces
        imagen[lugar : lugar + FRANJA // veces] = franja
    entrada.close()
    return imagen, primera // veces
