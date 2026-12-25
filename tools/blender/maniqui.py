"""Genera public/models/maniqui.glb con unas proporciones cercanas a las de privado/medidas.json.

Uso: blender --background --factory-startup --python tools/blender/maniqui.py
Necesita la extensión MPFB (MakeHuman). Las imágenes de revisión y el informe de medidas
se guardan en privado/salida/revision/, y las texturas en privado/salida/texturas-maniqui/.
"""

import json
import sys
from collections import namedtuple
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import esqueleto  # noqa: E402
import piel  # noqa: E402
import revision  # noqa: E402
from cabeza import ojos, parpados  # noqa: E402
from cabeza.ajuste import PUNTOS  # noqa: E402
from cabeza.cejas import cejas  # noqa: E402
from cabeza.escena import material, objeto, pieza, tapon  # noqa: E402
from cabeza.geometria import arbol_de, escalon, normales, triangular  # noqa: E402
from cabeza.imagen import guardar, leer  # noqa: E402
from cabeza.malla import malla_de_la_cabeza  # noqa: E402
from cabeza.remallar import en_orden  # noqa: E402
from cuerpo import HUESOS_BRAZO, Cuerpo, activar_mpfb, ajustar, unidad  # noqa: E402
from glb import Glb  # noqa: E402
from recursos import recurso  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
SALIDA = RAIZ / "public/models/maniqui.glb"
REVISION = RAIZ / "privado/salida/revision"
TEXTURAS = RAIZ / "privado/salida/texturas-maniqui"
TOLERANCIA_CM = 1.5
RELIEVE_PECHO = 0.35  # 0 deja los pectorales como están; 1 quita todo su relieve
LADOS = (("l", "izq", 1), ("r", "der", -1))
CUELLO = 0.05  # metros en los que el cuello deja de girar con la cabeza
JUNTA = 0.0025, 0.0004  # metros que sube y baja la tira que tapa la junta de los dos, y los que va por dentro

# Cuerpo de proporciones ideales, y cuánto se acerca el maniquí a mis medidas: con 1 las cumple
# todas y con 0 solo la estatura, que siempre es la mía.
IDEAL = {
    "gender": 1.0, "muscle": 0.8, "weight": 0.5, "proportions": 1.0,
    "race": {"asian": 0.0, "caucasian": 1.0, "african": 0.0},
}
PARECIDO = 0.35

TONO = (0.50, 0.33, 0.25)  # piel genérica; el de cada persona lo pone la app
PIEL, TELA, GOMA = range(3)
GROSOR = {TELA: 0.0018, GOMA: 0.0026}

Piezas = namedtuple("Piezas", "v n cuadros uv zona material capas")


def objetivo(cuerpo, medidas):
    """Medidas a mitad de camino entre las del cuerpo ideal y las pedidas."""
    suya = cuerpo.medir(cuerpo.posar(cuerpo.forma({}, 1)))["altura"]
    ideal = cuerpo.medir(cuerpo.posar(cuerpo.forma({}, medidas["altura"] / suya)))
    return {k: PARECIDO * medidas[k] + (1 - PARECIDO) * float(ideal[k]) for k in medidas}


def mejor_cuerpo(medidas):
    cuerpo = Cuerpo(IDEAL)
    v = alisar(cuerpo, ajustar(cuerpo, objetivo(cuerpo, medidas), iteraciones=8, regularizacion=1)[0])
    v[:, 2] -= cuerpo.fina(v)[0][:, 2].min()
    return cuerpo, v


def alisar(cuerpo, v):
    """Deja la zona de la ropa interior tensa y rebaja un poco los pectorales."""
    entrepierna = cuerpo.alturas(v)["entrepierna"]
    _, medio = cuerpo.corte(v, np.zeros(3), (1, 0, 0), cuerpo.aristas_tronco)

    franja = medio[np.abs(medio[:, 2] - entrepierna - 0.05) < 0.02]
    pubis = franja[franja[:, 1].argmin()]
    # El pliegue de atrás, para que la ropa interior quede tensa y no parezca pintada.
    pliegue = (np.abs(v[:, 0]) < 0.035) & (v[:, 1] > 0) & (np.abs(v[:, 2] - entrepierna - 0.10) < 0.075)
    v = tensar(cuerpo, v, pliegue & cuerpo.de_cuerpo)
    v = tensar(cuerpo, v, (np.linalg.norm(v - pubis, axis=1) < 0.07) & cuerpo.de_cuerpo)

    return rebajar_pectorales(cuerpo, v, v[cuerpo.grupos["nipple"], 2].mean())


def rebajar_pectorales(cuerpo, v, altura):
    """Acerca el pecho a una superficie sin relieve, para que no parezca abultado."""
    brazos = cuerpo.peso(HUESOS_BRAZO, "L") + cuerpo.peso(HUESOS_BRAZO, "R") > 0.5
    delante = cuerpo.de_cuerpo & ~brazos & (v[:, 1] < cuerpo.articulacion(v, "l-shoulder")[1])
    x, z = v[:, 0] / 0.17, (v[:, 2] - altura) / 0.14
    distancia = np.hypot(x, z)
    base = np.stack([x**i * z**j for i in (0, 2, 4) for j in range(4)], axis=1)
    zona = delante & (distancia < 1)
    coeficientes = np.linalg.lstsq(base[zona], v[zona, 1], rcond=None)[0]
    t = np.clip(1.6 * (1 - distancia), 0, 1) * zona
    v = v.copy()
    v[:, 1] += RELIEVE_PECHO * t * t * (3 - 2 * t) * (base @ coeficientes - v[:, 1])
    return v


def tensar(cuerpo, v, zona):
    """Sustituye una zona por la superficie de curvatura mínima que continúa su entorno."""
    aristas = cuerpo.aristas_cuerpo
    # Las dos filas de alrededor fijan la posición y la inclinación de los bordes.
    interior = zona.copy()
    interior[aristas[zona[aristas].any(1)]] = True
    entorno = interior.copy()
    entorno[aristas[interior[aristas].any(1)]] = True
    indices = np.flatnonzero(entorno)
    fila = np.full(len(v), -1)
    fila[indices] = np.arange(len(indices))
    a, b = aristas[entorno[aristas].all(1)].T
    peso = 1 / np.maximum(np.linalg.norm(v[a] - v[b], axis=1), 1e-5)
    laplaciano = np.zeros((len(indices), len(indices)))
    np.add.at(laplaciano, (fila[a], fila[b]), peso)
    np.add.at(laplaciano, (fila[b], fila[a]), peso)
    laplaciano /= laplaciano.sum(1, keepdims=True)
    laplaciano -= np.eye(len(indices))

    libres = zona[indices]
    # La fila exterior no tiene todos sus vecinos dentro: no sirve como ecuación.
    ecuaciones = laplaciano[interior[indices]]
    solucion = np.linalg.lstsq(
        ecuaciones[:, libres], -ecuaciones[:, ~libres] @ v[indices[~libres]], rcond=None
    )[0]
    v = v.copy()
    v[indices[libres]] = solucion
    return v


def axila(cuerpo, v, letra):
    """Punto más bajo de la frontera entre el brazo y el tronco."""
    de_brazo = cuerpo.peso(HUESOS_BRAZO, letra) > 0.5
    a, b = cuerpo.aristas_cuerpo.T
    frontera = (v[a] + v[b])[de_brazo[a] != de_brazo[b]] / 2
    return frontera[frontera[:, 2].argmin()]


def planos(cuerpo, v):
    """Cortes entre zonas: punto, normal hacia fuera del tronco y radio en el que actúan."""
    j = lambda nombre: cuerpo.articulacion(v, nombre)  # noqa: E731
    z = cuerpo.alturas(v)
    talle = z["entrepierna"] + 0.18
    cortes = {
        "cabeza": (j("head") + [0, 0, -0.034], (0, -0.6, 1), 0.16),
        "cuello": (j("neck") + [0, 0, -0.005], (0, -0.45, 1), 0.14),
        "talle": (np.array([0, 0, talle]), (0, 0, -1), 0.30),
    }
    semillas = {
        "cabeza": (j("head") + j("head-2")) / 2,
        "cuello": (j("head") + j("neck")) / 2 + [0, 0.07, 0],  # la nuca
        "torso": np.array([0, -0.1, (z["pecho"] + z["cintura"]) / 2]),
        "cadera": np.array([0, 0.1, z["entrepierna"] + 0.10]),
    }
    ropa = {"goma": (np.array([0, 0, talle - 0.032]), (0, 0, -1), 0.30)}
    for l, lado, s in LADOS:
        hombro, codo, muneca = j(f"{l}-shoulder"), j(f"{l}-elbow"), j(f"{l}-hand")
        ingle, rodilla, tobillo = j(f"{l}-upper-leg"), j(f"{l}-knee"), j(f"{l}-ankle")
        brazo, antebrazo = unidad(codo - hombro), unidad(muneca - codo)
        pierna = unidad(tobillo - rodilla)
        muslo = np.array([ingle[0], ingle[1], z["entrepierna"] - 0.008])
        cortes |= {
            f"brazo_{lado}": (axila(cuerpo, v, l.upper()), (s, 0, 0.3), 0.24),
            f"antebrazo_{lado}": (codo, brazo + antebrazo, 0.10),
            f"mano_{lado}": (muneca, antebrazo, 0.07),
            f"muslo_{lado}": (muslo, (0, 0, -1), 0.17),
            f"pierna_{lado}": (rodilla, pierna, 0.13),
            f"pie_{lado}": (tobillo + [0, 0, 0.035], (0, 0, -1), 0.11),
        }
        semillas |= {
            f"brazo_{lado}": (hombro + codo) / 2,
            f"antebrazo_{lado}": (codo + muneca) / 2,
            f"mano_{lado}": j(f"{l}-finger-3-1"),
            f"muslo_{lado}": (muslo + rodilla) / 2,
            f"pierna_{lado}": (rodilla + tobillo) / 2,
            f"pie_{lado}": j(f"{l}-toe-3-1"),
        }
        ropa[lado] = (muslo + [0, 0, -0.055], (s * 0.22, 0, -1), 0.17)
    return cortes, semillas, ropa


def construir(cuerpo, v, cortes, semillas, ropa, capas=None):
    """Cuerpo subdividido y cortado por los límites de zona, como matrices.

    `capas` son valores de cada punto del cuerpo subdividido: los cortes los llevan consigo. Las tres primeras
    son su lugar definitivo, porque se corta en la pose A, con los brazos separados del tronco.
    """
    finos, cuadros, uv = cuerpo.fina(v)
    bm = bmesh.new()
    capa = bm.loops.layers.uv.new("UVMap")
    for k in range(0 if capas is None else capas.shape[1]):
        bm.verts.layers.float.new(str(k))
    lechos = bm.verts.layers.float.values()
    vertices = [bm.verts.new(p) for p in finos]
    for vertice, valores in zip(vertices, [] if capas is None else capas.tolist()):
        for lecho, valor in zip(lechos, valores):
            vertice[lecho] = valor
    for cuadro, coordenadas in zip(cuadros, uv):
        cara = bm.faces.new([vertices[i] for i in cuadro])
        for esquina, coordenada in zip(cara.loops, coordenadas):
            esquina[capa].uv = coordenada

    def cortar(punto, normal, radio):
        punto = Vector(punto)
        caras = [f for f in bm.faces if (f.calc_center_median() - punto).length < radio]
        geometria = {e for f in caras for e in (f, *f.edges, *f.verts)}
        corte = bmesh.ops.bisect_plane(
            bm, geom=list(geometria), dist=1e-6, plane_co=punto, plane_no=unidad(normal)
        )
        return {e for e in corte["geom_cut"] if isinstance(e, bmesh.types.BMEdge)}

    for corte in ropa.values():
        cortar(*corte)
    limites = set().union(*[cortar(*corte) for corte in cortes.values()])

    # Cada zona es una isla de caras rodeada de cortes; la semilla más cercana le da nombre.
    zona, islas = {}, []
    for inicio in bm.faces:
        if inicio in zona:
            continue
        isla, pila = [], [inicio]
        zona[inicio] = None
        while pila:
            cara = pila.pop()
            isla.append(cara)
            for arista in cara.edges:
                if arista not in limites:
                    for otra in arista.link_faces:
                        if otra not in zona:
                            zona[otra] = None
                            pila.append(otra)
        islas.append(isla)
    centros = [np.array([f.calc_center_median() for f in isla]) for isla in islas]
    nombres = {}
    for nombre, semilla in semillas.items():
        cercana = min(range(len(islas)), key=lambda i: np.linalg.norm(centros[i] - semilla, axis=1).min())
        if cercana in nombres:
            raise SystemExit(f"Las zonas {nombre} y {nombres[cercana]} no están separadas")
        nombres[cercana] = nombre
    for i, isla in enumerate(islas):
        # El interior de la boca es una pieza suelta dentro de la cabeza.
        nombre = nombres.get(i, "cabeza")
        if i not in nombres and centros[i][:, 2].min() < cortes["cuello"][0][2]:
            donde = centros[i].mean(0).round(3).tolist()
            raise SystemExit(f"Trozo de cuerpo sin zona: {len(isla)} caras en {donde}")
        for cara in isla:
            zona[cara] = nombre

    if lechos:
        for w in bm.verts:
            w.co = [w[lecho] for lecho in lechos[:3]]
    bm.normal_update()
    bm.verts.index_update()
    filas = []
    for cara in bm.faces:
        nombre, centro, tela = zona[cara], cara.calc_center_median(), PIEL
        if nombre == "cadera":
            tela = GOMA if centro.z > ropa["goma"][0][2] else TELA
        elif nombre.startswith("muslo"):
            punto, normal, _ = ropa[nombre[-3:]]
            tela = TELA if (centro - Vector(punto)).dot(normal) < 0 else PIEL
        # Los cortes dejan triángulos y pentágonos: todo se guarda como cuadros.
        esquinas = [(w.vert.index, *w[capa].uv) for w in cara.loops]
        for i in range(1, len(esquinas) - 1, 2):
            trozo = [esquinas[0], esquinas[i], esquinas[i + 1], esquinas[min(i + 2, len(esquinas) - 1)]]
            filas.append((trozo, nombre, tela))
    trozos = np.array([f[0] for f in filas])
    piezas = Piezas(
        np.array([w.co[:] for w in bm.verts]), np.array([w.normal[:] for w in bm.verts]),
        trozos[..., 0].astype(int), trozos[..., 1:],
        np.array([f[1] for f in filas]), np.array([f[2] for f in filas]),
        np.array([[w[lecho] for lecho in lechos] for w in bm.verts]),
    )
    bm.free()
    return piezas


def borde_del_cuello(piezas):
    """Los vértices en los que el maniquí acaba su cabeza, en orden."""
    cuadros = piezas.cuadros[piezas.zona == "cabeza"]
    lados = np.concatenate([cuadros[:, [i, (i + 1) % 4]] for i in range(4)])
    lados = lados[lados[:, 0] != lados[:, 1]]
    _, cual, veces = np.unique(np.sort(lados, 1), axis=0, return_inverse=True, return_counts=True)
    return en_orden(lados[veces[cual.ravel()] == 1])


def tapar_la_junta(piezas, corte):
    """Pone en el cuello una tira por dentro de su junta con la cabeza.

    La cabeza va rígida y el cuello se dobla: al redondear cada uno por su lado quedan rendijas de menos de un píxel,
    por las que se vería el fondo.
    """
    anillo, eje = borde_del_cuello(piezas), unidad(corte[1])
    p, n, capas = piezas.v[anillo], piezas.n[anillo], piezas.capas[anillo]
    sube = eje - (n @ eje)[:, None] * n
    sube *= JUNTA[0] / np.linalg.norm(sube, axis=1, keepdims=True)
    # Cada tramo lleva el trozo de textura del cuadro del cuello que lo toca, que lo recorre al revés.
    suyos, en_la_textura = piezas.zona == "cuello", {}
    for cuadro, uv in zip(piezas.cuadros[suyos].tolist(), piezas.uv[suyos]):
        for i in range(4):
            en_la_textura[cuadro[i], cuadro[i - 3]] = uv[i], uv[i - 3]
    siguiente = np.roll(anillo, -1)
    fin, principio = np.moveaxis(np.array([en_la_textura[par] for par in zip(siguiente.tolist(), anillo.tolist())]), 1, 0)
    este = np.arange(len(anillo)) + len(piezas.v)
    otro = np.roll(este, -1)
    return Piezas(
        np.r_[piezas.v, p + sube - JUNTA[1] * n, p - sube - JUNTA[1] * n], np.r_[piezas.n, n, n],
        np.r_[piezas.cuadros, np.c_[este, este + len(anillo), otro + len(anillo), otro]],
        np.r_[piezas.uv, np.stack([principio, principio, fin, fin], 1)],
        np.r_[piezas.zona, np.full(len(anillo), "cuello")], np.r_[piezas.material, np.full(len(anillo), PIEL)],
        np.r_[piezas.capas, capas, capas],
    )


def vestir(piezas, tela, suyos, mat):
    """Trozo de ropa interior de una zona, con su grosor y su canto."""
    v, cuadros = piezas.v, piezas.cuadros
    fuera = v + piezas.n * GROSOR[tela]
    # El canto va donde el borde de la tela toca otra cosa, no donde cambia la zona del cuerpo.
    vecinas = {}
    for i in np.flatnonzero(piezas.material == tela):
        for a, b in zip(cuadros[i], np.roll(cuadros[i], -1)):
            if a != b:
                vecinas.setdefault((min(a, b), max(a, b)), []).append((i, a, b))
    canto = [(a, b) for (i, a, b), *otras in vecinas.values() if not otras and suyos[i]]
    n = len(v)
    todos = np.r_[cuadros[suyos] + n, np.array([(a, b, b + n, a + n) for a, b in canto]).reshape(-1, 4)]
    return pieza(mat, np.r_[v, fuera], todos, np.r_[piezas.n, piezas.n])


def rasgos(cuerpo, v, malla, texturas):
    """Ojos, pestañas, cejas y fondo de la boca de la cara genérica. Los globos van aparte, para que giren."""
    foto = ojos.generico()
    y, x = np.mgrid[-1 : 1 : 512j, -1 : 1 : 512j]
    foto *= np.where(np.hypot(x, y)[..., None] < ojos.PARTE, [0.95, 0.72, 0.62], 1)  # iris castaño
    opacidad = leer(recurso("ceja.png"), 4)[..., 3]
    guardar(np.tile([0.15, 0.10, 0.075], (*opacidad.shape, 1)), texturas / "cejas.png", opacidad)
    m_cejas = material("cejas", texturas / "cejas.png", rugosidad=0.8, brillo=0.2, alfa="mezcla", doble=True)
    m_boca = material("boca", color=(0.20, 0.065, 0.06), rugosidad=0.9, brillo=0, doble=True)

    # A lo ancho, el iris va en medio de lo que se ve: el pliegue de la nariz tapa algo de la abertura.
    dentro, fuera = ([v[PUNTOS[f"ojo_{e}_{lado}"]] for lado in ojos.LADOS] for e in ("int", "ext"))
    iris = [
        [0.45 * a[0] + 0.55 * b[0], 0, cuerpo.articulacion(v, f"{l}-eye")[2]]
        for a, b, l in zip(dentro, fuera, "rl")
    ]
    centros = parpados.centrar(iris, v[PUNTOS["entrecejo"]])
    malla = parpados.cenir(malla, centros, dentro)
    malla = ojos.despejar(malla, centros)
    de_los_ojos, globos, parpadeo = ojos.montar(malla, centros, [foto, foto], texturas)
    pelos, c_pelos, uv_pelos = cejas(v)
    pelos[:, 1] -= 0.0006
    parpadeo.piel("piel", malla)
    ojos.colgar(globos, centros)
    return malla, parpadeo, [
        *de_los_ojos,
        pieza(m_cejas, pelos, c_pelos, normales(pelos, triangular(c_pelos)), uv_pelos),
        tapon(m_boca, v[PUNTOS["boca_izq"]], v[PUNTOS["boca_der"]]),
    ]


def material_de_la_piel(piezas, corte):
    """Texturas de la piel de todo el cuerpo. El relieve se desvanece junto al corte del cuello."""
    TEXTURAS.mkdir(parents=True, exist_ok=True)
    luz = piel.oclusion(piezas.v, piezas.cuadros, piezas.n)
    altura = (piezas.v - corte[0]) @ unidad(corte[1])
    lejos = np.abs(piezas.v[:, 0]) > 0.12
    fuerza = np.where(lejos, 1, escalon(np.abs(altura), 0.002, 0.02) * np.where(altura > 0, 0.35, 1))
    en_la_cara = escalon(piezas.v[:, 2], corte[0][2] - 0.1, corte[0][2] + 0.02)
    capas, dentro = piel.en_la_textura(np.c_[luz, fuerza, en_la_cara], piezas.cuadros, piezas.uv)
    luz, fuerza, en_la_cara = np.split(piel.ampliar(capas), 3, axis=-1)
    muestra = piel.ampliar(dentro) & (en_la_cara[..., 0] < 0.01)
    guardar(piel.color(luz, en_la_cara, muestra), TEXTURAS / "piel.jpg")
    guardar(piel.relieve(fuerza, en_la_cara), TEXTURAS / "piel-relieve.jpg")
    m = material(
        "piel", TEXTURAS / "piel.jpg", color=np.divide(TONO, piel.MEDIA),
        relieve=TEXTURAS / "piel-relieve.jpg", rugosidad=0.55, brillo=0.4,
    )
    m["color_medio"] = piel.MEDIA
    return m


def pesos_de_la_piel(cuerpo, v):
    """Los del cuerpo subdividido: `fina` redondea igual unas coordenadas que tres columnas de pesos."""
    pesos = esqueleto.pesos_del_cuerpo(cuerpo, v)
    pesos = np.pad(pesos, ((0, 0), (0, -pesos.shape[1] % 3)))
    tandas = [cuerpo.fina(pesos[:, i : i + 3])[0] for i in range(0, pesos.shape[1], 3)]
    return np.concatenate(tandas, 1)[:, : len(esqueleto.HUESOS)]


def poner_esqueleto(ruta, cuerpo, v, piezas, corte):
    """La cabeza es rígida, para poder cambiarla por la importada: el borde del cuello gira con ella."""
    pesos = piezas.capas[:, 3:]
    altura = (piezas.v - corte[0]) @ unidad(corte[1])
    # Los hombros también quedan cerca de ese plano.
    con_la_cabeza = escalon(altura, -CUELLO, 0) * (np.abs(piezas.v[:, 0]) < 0.12)
    pesos = pesos * (1 - con_la_cabeza[:, None])
    pesos[:, esqueleto.CUAL["cabeza"]] += con_la_cabeza

    arbol, archivo = arbol_de(piezas.v), Glb(ruta)
    esqueleto.poner(
        archivo, esqueleto.articulaciones(cuerpo, v),
        lambda _, puntos: pesos[[arbol.find(p)[1] for p in puntos]], rigidos=("cabeza", *ojos.NODOS),
    )
    piel.reflejo(archivo.json)
    archivo.compactar()
    archivo.guardar(ruta)


def ancla(nombre, matriz):
    objeto_vacio = bpy.data.objects.new(nombre, None)
    objeto_vacio.matrix_world = matriz
    bpy.context.scene.collection.objects.link(objeto_vacio)


def anclas_de_la_cabeza(v, aristas, ojos):
    """Posición de las anclas de la gorra y de las gafas, según la altura de los `ojos`."""
    _, frente = Cuerpo.corte(v, np.array([0, 0, ojos + 0.045]), (0, 0, 1), aristas)
    _, medio = Cuerpo.corte(v, np.zeros(3), (1, 0, 0), aristas)
    puente = medio[np.abs(medio[:, 2] - ojos - 0.006) < 0.006]
    return {
        "anchor_gorra": (frente.min(0) + frente.max(0)) / 2,
        "anchor_gafas": puente[puente[:, 1].argmin()] * [0, 1, 1],
    }


def poner_anclas(cuerpo, v):
    for nombre, posicion in anclas_de_la_cabeza(v, cuerpo.aristas_tronco, cuerpo.articulacion(v, "l-eye")[2]).items():
        ancla(nombre, Matrix.Translation(posicion))

    # En el GLB: +Y hacia el codo y +Z hacia el dorso de la mano, donde va la esfera del reloj.
    for l, lado, s in LADOS:
        j = lambda nombre: cuerpo.articulacion(v, f"{l}-{nombre}")  # noqa: E731
        arriba = unidad(j("elbow") - j("hand"))
        dorso = np.cross(j("finger-2-1") - j("hand"), j("finger-5-1") - j("hand"))
        dorso = dorso * np.sign(dorso[0] * s)
        dorso = unidad(dorso - (dorso @ arriba) * arriba)
        matriz = Matrix(np.c_[np.cross(-dorso, arriba), -dorso, arriba].tolist()).to_4x4()
        matriz.translation = j("hand") + arriba * 0.02
        ancla(f"anchor_muneca_{lado}", matriz)


def main():
    REVISION.mkdir(parents=True, exist_ok=True)
    medidas = json.loads((RAIZ / "privado/medidas.json").read_text(encoding="utf-8"))
    pedidas = {nombre: cm / 100 for nombre, cm in medidas.items()}
    activar_mpfb()
    cuerpo, abierto = mejor_cuerpo(pedidas)
    meta, finales = objetivo(cuerpo, pedidas), cuerpo.medir(abierto)
    informe = {
        k: {n: round(float(m[k]) * 100, 1) for n, m in (("mia", pedidas), ("objetivo", meta), ("modelo", finales))}
        for k in medidas
    }
    bpy.ops.wm.read_factory_settings(use_empty=True)

    cortes, semillas, ropa = planos(cuerpo, abierto)
    v = cuerpo.relajar(abierto)
    capas = np.c_[cuerpo.fina(v)[0], pesos_de_la_piel(cuerpo, v)]
    piezas = construir(cuerpo, abierto, cortes, semillas, ropa, capas)
    m_piel = material_de_la_piel(piezas, cortes["cabeza"])
    telas = {
        TELA: material("ropa_interior", color=(0.045, 0.048, 0.055), rugosidad=0.9, brillo=0.2),
        GOMA: material("ropa_interior_goma", color=(0.10, 0.105, 0.115), rugosidad=0.75, brillo=0.3),
    }
    cara, parpadeo, sueltas = rasgos(cuerpo, v, malla_de_la_cabeza(piezas), TEXTURAS)
    piezas = tapar_la_junta(piezas, cortes["cabeza"])
    for zona in semillas:
        suyos = piezas.zona == zona
        if zona == "cabeza":
            trozos = [pieza(m_piel, cara.v, cara.cuadros, piezas.n[np.unique(piezas.cuadros[suyos])], cara.uv)]
            trozos += sueltas
        else:
            desnudos = suyos & (piezas.material == PIEL)
            trozos = []
            if desnudos.any():
                trozos.append(
                    pieza(m_piel, piezas.v, piezas.cuadros[desnudos], piezas.n, piezas.uv[desnudos])
                )
            for tela, mat in telas.items():
                vestidos = suyos & (piezas.material == tela)
                if vestidos.any():
                    trozos.append(vestir(piezas, tela, vestidos, mat))
        objeto(zona, trozos)
    poner_anclas(cuerpo, v)
    (REVISION / "maniqui-medidas.json").write_text(json.dumps(informe, indent=2), encoding="utf-8")

    malas = [k for k, m in informe.items() if abs(m["objetivo"] - m["modelo"]) > TOLERANCIA_CM]
    if malas:
        raise SystemExit(f"Medidas fuera de tolerancia: {', '.join(malas)}")
    bpy.ops.export_scene.gltf(
        filepath=str(SALIDA), export_format="GLB", export_yup=True, export_extras=True,
        export_image_format="AUTO",
    )
    poner_esqueleto(SALIDA, cuerpo, v, piezas, cortes["cabeza"])
    parpadeo.guardar(SALIDA)
    print(f"{SALIDA.relative_to(RAIZ)}: {SALIDA.stat().st_size} bytes")
    revision.maniqui(REVISION, SALIDA, float(finales["altura"]))


if __name__ == "__main__":
    main()
