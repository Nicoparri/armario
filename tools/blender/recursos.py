"""Texturas y piezas CC0 de MakeHuman que usan los modelos.

La primera vez se descargan de los paquetes oficiales a `tools/blender/recursos/`, que no va
en git. Solo se bajan los archivos necesarios y se comprueba su huella.
"""

import hashlib
import io
import urllib.request
import zipfile
from pathlib import Path

CARPETA = Path(__file__).resolve().parent / "recursos"
PAQUETES = "https://files.makehumancommunity.org/asset_packs/"
SISTEMA, PIELES = "makehuman_system_assets/makehuman_system_assets_cc0.zip", "skins02/skins02_cc0.zip"

# Nombre local: paquete, ruta dentro de él y SHA-256.
ARCHIVOS = {
    "piel.png": (
        SISTEMA,
        "skins/young_caucasian_male/young_lightskinned_male_diffuse.png",
        "862a26e335e958b70534cb5f0d7c47ef30ab148a56c42b3e9da969cf76f12963",
    ),
    "piel-relieve.png": (
        PIELES,
        "skins/mindfront_aksel_skin/Aksel_Skin_NRM.png",
        "2bf3632a4bfb1631d9ae15568c7de5c7254c780e5168f1546827f32d50f5212d",
    ),
    "ojo.png": (
        SISTEMA,
        "eyes/materials/brownlight_eye.png",
        "3f43a4de70e446186dac1760cfa01dfe36d530ed7564208455395b0ebcdf788a",
    ),
    "ceja.obj": (
        SISTEMA,
        "eyebrows/eyebrow012/eyebrow012.obj",
        "0a8d119c47f2d037e0ace7d2121f756084d9c614a5aec24459b4aa3385c0811a",
    ),
    "ceja.mhclo": (
        SISTEMA,
        "eyebrows/eyebrow012/eyebrow012.mhclo",
        "780fa7314eb3775f09b0f804dbc9fa5be7ee5bc8960f5e27d0211b7827c3d8fa",
    ),
    "ceja.png": (
        SISTEMA,
        "eyebrows/eyebrow012/eyebrow012.png",
        "d352e9b3d6ccb9499be5e6cb5c0d462e8d7341539e1e28a003a29c83e5ca1b0f",
    ),
}


class _Remoto(io.RawIOBase):
    """Archivo remoto que se lee por trozos, para no descargar el paquete entero."""

    def __init__(self, url):
        self.url, self.posicion = url, 0
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD")) as respuesta:
            self.largo = int(respuesta.headers["Content-Length"])

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.posicion

    def seek(self, salto, desde=io.SEEK_SET):
        self.posicion = salto + {io.SEEK_SET: 0, io.SEEK_CUR: self.posicion, io.SEEK_END: self.largo}[desde]
        return self.posicion

    def readinto(self, destino):
        fin = min(self.posicion + len(destino), self.largo) - 1
        if fin < self.posicion:
            return 0
        rango = {"Range": f"bytes={self.posicion}-{fin}"}
        with urllib.request.urlopen(urllib.request.Request(self.url, headers=rango)) as respuesta:
            if respuesta.status != 206:
                raise SystemExit("El servidor de MakeHuman ya no permite descargas parciales.")
            datos = respuesta.read()
        destino[: len(datos)] = datos
        self.posicion += len(datos)
        return len(datos)


def recurso(nombre):
    """Ruta local de un recurso; lo descarga si falta."""
    paquete, interior, huella = ARCHIVOS[nombre]
    ruta = CARPETA / nombre
    if not ruta.exists():
        remoto = io.BufferedReader(_Remoto(PAQUETES + paquete), 1 << 20)
        with zipfile.ZipFile(remoto) as archivo:
            datos = archivo.read(interior)
        if hashlib.sha256(datos).hexdigest() != huella:
            raise SystemExit(f"{nombre} no es el archivo esperado")
        CARPETA.mkdir(exist_ok=True)
        ruta.write_bytes(datos)
    return ruta
