"""Lo común a todas las zapatillas: colocarlas en el pie, juntar sus piezas y darles los huesos.

La horma se trabaja en las coordenadas de `camaras.py`; aquí se pasa a las del maniquí.
"""

import json
import sys
from dataclasses import asdict, dataclass
from hashlib import sha256

import bpy
import numpy as np
from cabeza.escena import objeto, pieza
from cabeza.geometria import escalon
from esqueleto import CUAL, HUESOS, poner
from glb import Glb
from mathutils.bvhtree import BVHTree

from . import camaras, patron, revisar, tejidos
from .horma import normales_de, rejilla

AL_MANIQUI = np.array([[0.0, -1, 0], [1, 0, 0], [0, 0, 1]])
DOBLEZ = 0.022  # a cada lado de la articulación de los dedos, lo que ocupa el doblez de la suela


@dataclass(frozen=True)
class Asiento:
    """Dónde queda el pie del maniquí dentro de la zapatilla: su eje, su talón y su planta, en metros."""

    eje: float
    talon: float
    planta: float

    @property
    def origen(self):
        return np.array([self.eje, self.talon, -self.planta])

    def al_maniqui(self, p):
        return p @ AL_MANIQUI + self.origen

    def a_la_zapatilla(self, v):
        return (v - self.origen) @ AL_MANIQUI.T


def cargar_pie(maniqui, asiento):
    """Pie y pierna izquierdos del maniquí, en coordenadas de la zapatilla."""
    v, caras = [], []
    for nombre, o in revisar.importar(maniqui).items():
        if nombre in ("pie_izq", "pierna_izq"):
            m = np.array(o.matrix_world)
            p = np.array([w.co for w in o.data.vertices]) @ m[:3, :3].T + m[:3, 3]
            caras += [[len(v) + i for i in c.vertices] for c in o.data.polygons]
            v += asiento.a_la_zapatilla(p).tolist()
    return BVHTree.FromPolygons(v, caras)


def reconstruir(marcas, centro, toma, carpeta):
    """Cámaras y curvas ajustadas a las marcas. Se guardan mientras no cambien las marcas ni la partida."""
    medido = {k: marcas[k] for k in ("puntos", "curvas", "aprox")}, asdict(toma)
    huella = sha256(json.dumps(medido, default=np.ndarray.tolist).encode()).hexdigest()
    ruta = carpeta / "ajuste.json"
    if ruta.exists() and "--sin-cache" not in sys.argv:
        guardado = json.loads(ruta.read_text())
        if guardado["huella"] == huella:
            return camaras.repartir(marcas, centro, toma, guardado["camaras"], guardado["puntos"])
    vistas, puntos, error = camaras.ajustar(marcas, centro, toma)
    print("Error medio del ajuste, en píxeles:", {k: round(e, 1) for k, e in error.items()})
    ruta.write_text(json.dumps({"huella": huella, "camaras": vistas.tolist(), "puntos": puntos.tolist()}))
    return camaras.repartir(marcas, centro, toma, vistas, puntos)


# --- Texturas ---


def aligerar(ruta, calidad=80):
    """Vuelve a guardar la textura grande con más compresión: a este tamaño no se nota."""
    imagen = bpy.data.images.load(str(ruta))
    imagen.save(quality=calidad)
    bpy.data.images.remove(imagen)


def con_rugosidad(m, ruta):
    """Da a un material una rugosidad por píxel, para que en la misma textura quepan ante, piel y goma."""
    nodos, enlaces = m.node_tree.nodes, m.node_tree.links
    imagen, canales = nodos.new("ShaderNodeTexImage"), nodos.new("ShaderNodeSeparateColor")
    imagen.image = bpy.data.images.load(str(ruta))
    imagen.image.colorspace_settings.name = "Non-Color"
    enlaces.new(imagen.outputs["Color"], canales.inputs[0])
    enlaces.new(canales.outputs[1], next(n for n in nodos if n.type == "BSDF_PRINCIPLED").inputs["Roughness"])
    return m


def repetir(p, lado):
    """UV de un tejido que se repite: milímetros recorridos a lo largo de filas y columnas."""
    mm = lambda eje: np.concatenate([  # noqa: E731
        np.zeros_like(p[..., 0]).take([0], eje),
        np.cumsum(np.linalg.norm(np.diff(p, axis=eje), axis=2), eje),
    ], eje) * 1000
    return np.stack([mm(1), mm(0)], -1) / lado


def en_textura(uv):
    return np.stack([uv[..., 0], patron.LADO - uv[..., 1]], -1) / patron.LADO


# --- Montaje ---


class Montaje:
    """Va juntando las rejillas de una zapatilla izquierda y monta con ellas las dos."""

    def __init__(self, materiales, asiento):
        self.materiales, self.asiento, self.piezas = materiales, asiento, []

    def poner(self, mat, p, uv=None, reves=False, lado=None, filas=slice(None), columnas=slice(None)):
        """`lado` limita la pieza a una zapatilla: 1 la izquierda, -1 la derecha.

        Las normales salen de la rejilla entera, aunque solo se use una parte.
        """
        uv = np.zeros((*p.shape[:2], 2)) if uv is None else uv
        n = normales_de(p) * (-1 if reves else 1)
        self.piezas.append((mat, *(a[filas][:, columnas] for a in (p, n, uv)), reves, lado))

    def montar(self, nombre, lado):
        juntas = {}
        for mat, p, n, uv, reves, solo in self.piezas:
            if solo not in (None, lado):
                continue
            q = rejilla(*p.shape[:2])
            v, n = self.asiento.al_maniqui(p.reshape(-1, 3)), n.reshape(-1, 3) @ AL_MANIQUI
            if reves != (lado < 0):
                q = q[:, ::-1]
            # Los triángulos sin área de los polos y las puntas no se exportan.
            llanos = np.linalg.norm(np.cross(v[q[:, 2]] - v[q[:, 0]], v[q[:, 3]] - v[q[:, 1]]), axis=1) < 1e-10
            q = q[~llanos]
            grupo = juntas.setdefault(mat, ([], [], [], []))
            grupo[1].append(q + sum(map(len, grupo[0])))
            grupo[0].append(v * [lado, 1, 1]), grupo[2].append(n * [lado, 1, 1])
            grupo[3].append(uv.reshape(-1, 2)[q])
        return objeto(nombre, [
            pieza(self.materiales[mat], *(np.concatenate(g) for g in grupo)) for mat, grupo in juntas.items()
        ])


def poner_cordones(montaje, tramos):
    for tubo, s in tramos:
        vuelta = np.linspace(0, 1, tubo.shape[1])
        uv = np.stack(np.broadcast_arrays(s[:, None] * 1000 / tejidos.LARGO_CORDON, vuelta + 0.25), -1)
        montaje.poner("cordon", tubo, uv, reves=True)


def poner_huesos(ruta, donde, compacto):
    """Al levantar el talón, la suela se dobla por donde se doblan los dedos. Lo demás va rígido con el pie."""
    def pesos(nombre, puntos):
        pie, punta = (CUAL[f"{hueso}_{nombre[-3:]}"] for hueso in ("pie", "punta"))
        delante = escalon(donde[punta, 1] - puntos[:, 1], -DOBLEZ, DOBLEZ)
        pesos = np.zeros((len(puntos), len(HUESOS)))
        pesos[:, punta], pesos[:, pie] = delante, 1 - delante
        return pesos

    archivo = Glb(ruta)
    poner(archivo, donde, pesos)
    if compacto:
        archivo.compactar(("NORMAL",))
    archivo.guardar(ruta)
