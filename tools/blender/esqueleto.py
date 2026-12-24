"""Esqueleto del avatar: los huesos con los que la app lo mueve y cuánto tira cada uno de la piel y de la ropa.

Todo lo que se mueve con él lleva los mismos huesos, en el mismo orden y sin giro en reposo: así el giro de
un hueso va siempre en los ejes del modelo (ver el contrato de docs/arquitectura.md). En este archivo las
posiciones están en los ejes de Blender, y las matrices de pesos tienen una fila por punto y una columna por hueso.
"""

from collections import namedtuple

import numpy as np
from cabeza.geometria import escalon
from cuerpo import DEDOS_PIE, giro, rotacion, unidad
from glb import Glb

PREFIJO = "hueso_"
INFLUENCIAS = 4  # huesos por vértice que lee la tarjeta gráfica

# `articulacion` es la de MakeHuman en la que gira y `suyos`, los huesos de MakeHuman cuyos pesos reúne.
Hueso = namedtuple("Hueso", "nombre padre articulacion suyos")


def _brazo(lado, l, letra):
    yield Hueso(f"clavicula_{lado}", "columna_3", f"{l}-clavicle", [f"clavicle.{letra}", f"shoulder01.{letra}"])
    yield Hueso(f"brazo_{lado}", f"clavicula_{lado}", f"{l}-shoulder", [f"upperarm0{i}.{letra}" for i in (1, 2)])
    yield Hueso(f"antebrazo_{lado}", f"brazo_{lado}", f"{l}-elbow", [f"lowerarm0{i}.{letra}" for i in (1, 2)])
    palma = [f"wrist.{letra}", *(f"metacarpal{i}.{letra}" for i in range(1, 5))]
    yield Hueso(f"mano_{lado}", f"antebrazo_{lado}", f"{l}-hand", palma)
    for i, dedo in enumerate(("pulgar", "indice", "corazon", "anular", "menique"), 1):
        padre = f"mano_{lado}"
        for falange in (1, 2, 3):
            nombre = f"{dedo}_{falange}_{lado}"
            yield Hueso(nombre, padre, f"{l}-finger-{i}-{falange}", [f"finger{i}-{falange}.{letra}"])
            padre = nombre


def _pierna(lado, l, letra):
    yield Hueso(f"muslo_{lado}", "cadera", f"{l}-upper-leg", [f"upperleg0{i}.{letra}" for i in (1, 2)])
    yield Hueso(f"pierna_{lado}", f"muslo_{lado}", f"{l}-knee", [f"lowerleg0{i}.{letra}" for i in (1, 2)])
    yield Hueso(f"pie_{lado}", f"pierna_{lado}", f"{l}-ankle", [f"foot.{letra}"])
    yield Hueso(f"punta_{lado}", f"pie_{lado}", f"{l}-toe-2-1", [f"{dedo}.{letra}" for dedo in DEDOS_PIE])


HUESOS = [
    Hueso("raiz", None, None, []),
    Hueso("cadera", "raiz", "pelvis", ["root", "pelvis.L", "pelvis.R", "spine05"]),
    Hueso("columna_1", "cadera", "spine-4", ["spine04"]),
    Hueso("columna_2", "columna_1", "spine-3", ["spine03"]),
    Hueso("columna_3", "columna_2", "spine-2", ["spine02", "spine01", "breast.L", "breast.R"]),
    # Al respirar se hinchan estos dos: no hay huesos así en un cuerpo.
    Hueso("pecho", "columna_3", None, []),
    Hueso("vientre", "columna_1", None, []),
    Hueso("cuello", "columna_3", "neck", ["neck01", "neck02", "neck03"]),
    Hueso("cabeza", "cuello", "head", []),  # y toda la cara
    *_brazo("izq", "l", "L"),
    *_brazo("der", "r", "R"),
    *_pierna("izq", "l", "L"),
    *_pierna("der", "r", "R"),
]
NOMBRES = [h.nombre for h in HUESOS]
CUAL = {nombre: i for i, nombre in enumerate(NOMBRES)}
PADRES = [CUAL.get(h.padre, -1) for h in HUESOS]


def articulaciones(cuerpo, v):
    """Dónde gira cada hueso."""
    alturas = cuerpo.alturas(v)
    pecho, talle = cuerpo.articulacion(v, "spine-2"), cuerpo.articulacion(v, "spine-4")
    propias = {"raiz": np.zeros(3), "pecho": pecho * [0, 1, 0] + [0, 0, alturas["pecho"]], "vientre": talle}
    return np.array([propias[h.nombre] if h.nombre in propias else cuerpo.articulacion(v, h.articulacion) for h in HUESOS])


def pesos_del_cuerpo(cuerpo, v):
    """Los de MakeHuman, reunidos en nuestros huesos, con la parte del tronco que se mueve al respirar."""
    pesos = np.zeros((len(v), len(HUESOS)))
    sueltos = set(cuerpo.pesos)
    for i, hueso in enumerate(HUESOS):
        for nombre in hueso.suyos:
            pesos[:, i] += cuerpo.pesos[nombre]
        sueltos -= set(hueso.suyos)
    for nombre in sueltos:
        pesos[:, CUAL["cabeza"]] += cuerpo.pesos[nombre]

    donde = articulaciones(cuerpo, v)
    for nombre, de, abajo, arriba, espalda in (
        ("pecho", ("columna_3", "columna_2"), (-0.17, -0.03), (0.05, 0.16), 0.3),
        ("vientre", ("columna_2", "columna_1", "cadera"), (-0.12, -0.01), (0.05, 0.14), 0.0),
    ):
        z = v[:, 2] - donde[CUAL[nombre], 2]
        delante = espalda + (1 - espalda) * escalon(donde[CUAL[nombre], 1] - v[:, 1], -0.06, 0.07)
        parte = 0.85 * escalon(z, *abajo) * (1 - escalon(z, *arriba)) * delante
        for otro in de:
            pesos[:, CUAL[nombre]] += parte * pesos[:, CUAL[otro]]
            pesos[:, CUAL[otro]] *= 1 - parte
    return pesos / np.maximum(pesos.sum(1, keepdims=True), 1e-9)


def movimiento(donde, giros, traslados=None):
    """Matriz (3×4) de cada hueso, de la pose de reposo a la que dan unos giros locales `{hueso: matriz}`."""
    traslados = traslados or {}
    hechas = np.empty((len(HUESOS), 3, 4))
    for i, (nombre, padre) in enumerate(zip(NOMBRES, PADRES)):
        m, t = (hechas[padre, :, :3], hechas[padre, :, 3]) if padre >= 0 else (np.eye(3), np.zeros(3))
        propio = giros.get(nombre, np.eye(3))
        centro = m @ (donde[i] + traslados.get(nombre, 0)) + t
        hechas[i, :, :3] = m @ propio
        hechas[i, :, 3] = centro - m @ propio @ donde[i]
    return hechas


def mover(v, pesos, matrices):
    """Cada punto, llevado por sus huesos."""
    suya = (pesos @ matrices.reshape(len(matrices), 12)).reshape(-1, 3, 4)
    return np.einsum("nij,nj->ni", suya[:, :, :3], v) + suya[:, :, 3]


def desde(antes, despues):
    """Lo que hay que mover algo que ya está en la pose `antes` para llevarlo a `despues`."""
    vuelta = np.linalg.inv(antes[:, :, :3])
    giros = despues[:, :, :3] @ vuelta
    return np.concatenate([giros, (despues[:, :, 3:] - giros @ antes[:, :, 3:])], 2)


# La pose en la que se cose la ropa: los brazos separados del cuerpo, para que quepan las mangas.
BRAZO_ABIERTO = {"izq": (0.574, 0.03, -0.819), "der": (-0.574, 0.03, -0.819)}
ANTEBRAZO_ABIERTO = {"izq": (0.574, -0.06, -0.819), "der": (-0.574, -0.06, -0.819)}


def abrir_brazos(donde, cuanto=1.0):
    """Giros que llevan los brazos de la pose relajada (0) a la de coser (1)."""
    giros = {}
    for lado, s in (("izq", 1), ("der", -1)):
        hombro, codo, muneca = (donde[CUAL[f"{n}_{lado}"]] for n in ("brazo", "antebrazo", "mano"))
        clavicula = giro([0, 1, 0], -4 * s * cuanto)
        brazo = _parte(rotacion(unidad(codo - hombro), unidad(BRAZO_ABIERTO[lado])), cuanto)
        antebrazo = _parte(rotacion(unidad(muneca - codo), unidad(ANTEBRAZO_ABIERTO[lado])), cuanto)
        giros |= {
            f"clavicula_{lado}": clavicula,
            f"brazo_{lado}": clavicula.T @ brazo,
            f"antebrazo_{lado}": brazo.T @ antebrazo,
        }
    return giros


def _parte(vuelta, cuanto):
    """Una fracción de un giro."""
    eje = np.array([vuelta[2, 1] - vuelta[1, 2], vuelta[0, 2] - vuelta[2, 0], vuelta[1, 0] - vuelta[0, 1]])
    seno = np.linalg.norm(eje) / 2
    if seno < 1e-9:
        return np.eye(3)
    return giro(eje, cuanto * np.degrees(np.arctan2(seno, (np.trace(vuelta) - 1) / 2)))


# --- en el GLB ---------------------------------------------------------------------------------


def a_la_app(v):
    """De los ejes de Blender a los del GLB."""
    return np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)


def de_la_app(v):
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)


def _repartir(pesos):
    """Los cuatro huesos que más pesan en cada punto, en enteros que suman 255."""
    orden = np.argsort(-pesos, 1, kind="stable")[:, :INFLUENCIAS]
    suyos = np.take_along_axis(pesos, orden, 1)
    suyos = suyos / suyos.sum(1, keepdims=True) * 255
    enteros = np.floor(suyos)
    falta = (255 - enteros.sum(1)).astype(int)
    puesto = np.argsort(np.argsort(enteros - suyos, 1, kind="stable"), 1)
    enteros += puesto < falta[:, None]
    orden = np.where(enteros > 0, orden, 0)
    return orden.astype(np.uint8), enteros.astype(np.uint8)


def poner(archivo, donde, pesos_de, rigidos=()):
    """Añade el esqueleto a un GLB. `pesos_de(nodo, puntos)` da los pesos de los puntos de cada nodo.

    Los nodos `rigidos` se quedan como están: la app los cuelga del hueso que les toca.
    """
    gltf = archivo.json
    for nombre, nodo, primitivas in list(archivo.nodos_con_malla()):
        if nombre in rigidos:
            continue
        nodo["skin"] = 0
        for primitiva in primitivas:
            atributos = primitiva["attributes"]
            huesos, pesos = _repartir(pesos_de(nombre, de_la_app(archivo.leer(atributos["POSITION"]).astype(float))))
            atributos["JOINTS_0"], atributos["WEIGHTS_0"] = archivo.poner(huesos), archivo.poner(pesos, True)

    primero, lugares = len(gltf["nodes"]), a_la_app(donde)
    for i, nombre in enumerate(NOMBRES):
        padre = PADRES[i]
        suelto = lugares[i] - (lugares[padre] if padre >= 0 else 0)
        nodo = {"name": PREFIJO + nombre, "translation": np.round(suelto, 6).tolist()}
        hijos = [primero + j for j, p in enumerate(PADRES) if p == i]
        gltf["nodes"].append(nodo | ({"children": hijos} if hijos else {}))
    gltf["scenes"][0]["nodes"].append(primero)
    inversas = np.tile(np.eye(4, dtype=np.float32), (len(HUESOS), 1, 1))
    # Por columnas, como las quiere el formato.
    inversas[:, 3, :3] = -_lugares(gltf, primero)
    gltf["skins"] = [{
        "name": "esqueleto", "skeleton": primero,
        "joints": list(range(primero, primero + len(HUESOS))),
        "inverseBindMatrices": archivo.poner(inversas.reshape(-1, 16)),
    }]


def _lugares(gltf, primero):
    """Posición de cada hueso tal como ha quedado escrita, con su redondeo."""
    lugares = np.zeros((len(HUESOS), 3))
    for i, padre in enumerate(PADRES):
        lugares[i] = np.add(gltf["nodes"][primero + i]["translation"], lugares[padre] if padre >= 0 else 0)
    return lugares


class Muneco:
    """El maniquí exportado, para vestirlo en la pose que haga falta."""

    def __init__(self, ruta):
        archivo = Glb(ruta)
        primero = next(i for i, n in enumerate(archivo.json["nodes"]) if n.get("name") == PREFIJO + NOMBRES[0])
        self.donde = de_la_app(_lugares(archivo.json, primero))
        self.quieto = movimiento(self.donde, {})
        v, t, pesos, zona = [], [], [], []
        cuantos = 0
        for nombre, _, primitivas in archivo.nodos_con_malla():
            for primitiva in primitivas:
                atributos = primitiva["attributes"]
                puntos = de_la_app(archivo.leer(atributos["POSITION"]).astype(float))
                suyos = np.zeros((len(puntos), len(HUESOS)))
                if "JOINTS_0" in atributos:
                    huesos, cuanto = (archivo.leer(atributos[a]) for a in ("JOINTS_0", "WEIGHTS_0"))
                    np.add.at(suyos, (np.arange(len(puntos))[:, None], huesos), cuanto)
                else:
                    suyos[:, CUAL["cabeza"]] = 1
                v.append(puntos), pesos.append(suyos)
                t.append(archivo.leer(primitiva["indices"]).reshape(-1, 3).astype(np.int64) + cuantos)
                zona.append(np.full(len(t[-1]), nombre))
                cuantos += len(puntos)
        self.v, self.t, self.pesos, self.zona = (np.concatenate(lista) for lista in (v, t, pesos, zona))

    def posar(self, giros):
        """Vértices en otra pose y las matrices que los llevan a ella."""
        matrices = movimiento(self.donde, giros)
        return mover(self.v, self.pesos, matrices), matrices
