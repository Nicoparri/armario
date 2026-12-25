"""Lo que usan los modelos y viene de fuera: texturas y piezas CC0 de MakeHuman, y la cara de ICT-FaceKit (MIT).

La primera vez se descarga de los sitios oficiales a `tools/blender/recursos/`, que no va
en git. Solo se bajan los archivos necesarios y se comprueba su huella.
"""

import hashlib
import io
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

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

# La cara del USC Institute for Creative Technologies, en una revisión fija: la malla media, sus formas de identidad y
# el parpadeo de cada ojo. La huella es la de todos los archivos seguidos.
ICT = "https://raw.githubusercontent.com/USC-ICT/ICT-FaceKit/da5f95a607f5e6b37755b38d3385d7f2853732e5/FaceXModel/"
FORMAS_ICT = ("generic_neutral_mesh", *(f"identity{i:03d}" for i in range(100)), "eyeBlink_L", "eyeBlink_R")
HUELLA_ICT = "7c353fb4f5155840cc73ed4616a1dd0e4d8b086072b56e7f15673df74e15363f"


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


def _cara_de_ict(ruta):
    """Baja las mallas, que son 260 MB de texto, y las guarda como matrices."""

    def bajar(forma):
        with urllib.request.urlopen(f"{ICT}{forma}.obj") as respuesta:
            return respuesta.read()

    with ThreadPoolExecutor(8) as hilos:
        archivos = list(hilos.map(bajar, FORMAS_ICT))
    if hashlib.sha256(b"".join(archivos)).hexdigest() != HUELLA_ICT:
        raise SystemExit("La cara de ICT-FaceKit no es la esperada")
    lineas = [archivo.decode().splitlines() for archivo in archivos]
    uv, caras, materiales, cual = [], [], [], []
    for linea in lineas[0]:
        tipo, *datos = linea.split() or [""]
        if tipo == "vt":
            uv.append(datos[:2])
        elif tipo == "usemtl":
            materiales.append(datos[0])
        elif tipo == "f":
            esquinas = [[int(n) - 1 for n in esquina.split("/")[:2]] for esquina in datos]
            caras.append(esquinas + [esquinas[-1]] * (4 - len(esquinas)))
            cual.append(len(materiales) - 1)
    caras = np.array(caras, np.int32)
    formas = {
        forma: np.array([linea.split()[1:4] for linea in suyas if linea.startswith("v ")], np.float32)
        for forma, suyas in zip(FORMAS_ICT, lineas)
    }
    np.savez(
        ruta, uv=np.array(uv, np.float32), cuadros=caras[..., 0], cuadros_uv=caras[..., 1],
        material=np.array(cual), materiales=np.array(materiales), **formas,
    )


def recurso(nombre):
    """Ruta local de un recurso; lo descarga si falta."""
    ruta = CARPETA / nombre
    if nombre == "ict.npz":
        if not ruta.exists():
            CARPETA.mkdir(exist_ok=True)
            _cara_de_ict(ruta)
        return ruta
    paquete, interior, huella = ARCHIVOS[nombre]
    if not ruta.exists():
        remoto = io.BufferedReader(_Remoto(PAQUETES + paquete), 1 << 20)
        with zipfile.ZipFile(remoto) as archivo:
            datos = archivo.read(interior)
        if hashlib.sha256(datos).hexdigest() != huella:
            raise SystemExit(f"{nombre} no es el archivo esperado")
        CARPETA.mkdir(exist_ok=True)
        ruta.write_bytes(datos)
    return ruta
