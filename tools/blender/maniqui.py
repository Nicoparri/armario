"""Genera public/models/maniqui.glb con las proporciones de privado/medidas.json.

Uso: blender --background --factory-startup --python tools/blender/maniqui.py
Necesita la extensión MPFB (MakeHuman). Las imágenes de revisión y el informe de medidas
se guardan en privado/salida/revision/.
"""

import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
import revision  # noqa: E402
from cuerpo import HUESOS_BRAZO, Cuerpo, activar_mpfb, ajustar, unidad  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
SALIDA = RAIZ / "public/models/maniqui.glb"
REVISION = RAIZ / "privado/salida/revision"
TOLERANCIA_CM = 1.5
RELIEVE_PECHO = 0.7  # 0 deja los pectorales como están; 1 quita todo su relieve
LADOS = (("l", "izq", 1), ("r", "der", -1))

# Cuerpos de partida que se prueban; gana el que necesita menos correcciones.
COMPLEXIONES = [(m, p) for m in (0.5, 0.75, 1.0) for p in (0.45, 0.6, 0.75)]


def mejor_cuerpo(objetivo):
    candidatos = []
    for musculo, peso in COMPLEXIONES:
        cuerpo = Cuerpo({"gender": 1.0, "muscle": musculo, "weight": peso})
        candidatos.append((ajustar(cuerpo, objetivo, iteraciones=4)[-1], len(candidatos), cuerpo))
    cuerpo = min(candidatos)[-1]
    # Alisar resta algo de contorno: se pide de más en la segunda vuelta para compensarlo.
    alisado = alisar(cuerpo, ajustar(cuerpo, objetivo)[0])
    pecho = 2 * objetivo["pecho"] - cuerpo.medir(alisado)["pecho"]
    return cuerpo, alisar(cuerpo, ajustar(cuerpo, objetivo | {"pecho": pecho})[0])


def alisar(cuerpo, v):
    """Quita los detalles anatómicos para dejarlo como un maniquí de tienda."""
    entrepierna = cuerpo.alturas(v)["entrepierna"]
    _, medio = cuerpo.corte(v, np.zeros(3), (1, 0, 0), cuerpo.aristas_tronco)

    franja = medio[np.abs(medio[:, 2] - entrepierna - 0.05) < 0.02]
    pubis = franja[franja[:, 1].argmin()]
    # El pliegue de atrás, para que la ropa interior quede tensa y no parezca pintada.
    pliegue = (np.abs(v[:, 0]) < 0.035) & (v[:, 1] > 0) & (np.abs(v[:, 2] - entrepierna - 0.10) < 0.075)
    v = tensar(cuerpo, v, pliegue & cuerpo.de_cuerpo)
    v = tensar(cuerpo, v, (np.linalg.norm(v - pubis, axis=1) < 0.07) & cuerpo.de_cuerpo)

    pezones = v[cuerpo.grupos["nipple"]]
    for lado in (1, -1):
        v = allanar(cuerpo, v, pezones[pezones[:, 0] * lado > 0].mean(0))
    return rebajar_pectorales(cuerpo, v, pezones[:, 2].mean())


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


def allanar(cuerpo, v, centro, radio=0.03):
    """Lleva un detalle del pecho a la superficie cuadrática que pasa por su alrededor."""
    distancia = np.linalg.norm(v - centro, axis=1)
    x, z = (v[:, 0] - centro[0]) / radio, (v[:, 2] - centro[2]) / radio
    base = np.c_[np.ones(len(v)), x, z, x * x, x * z, z * z]
    alrededor = cuerpo.de_cuerpo & (distancia > radio) & (distancia < radio * 1.8)
    coeficientes = np.linalg.lstsq(base[alrededor], v[alrededor, 1], rcond=None)[0]
    t = np.clip(2 - 1.25 * distancia / radio, 0, 1) * cuerpo.de_cuerpo
    v = v.copy()
    v[:, 1] += t * t * (3 - 2 * t) * (base @ coeficientes - v[:, 1])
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


def material(nombre, color, rugosidad):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    m.diffuse_color = (*color, 1)
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rugosidad
    return m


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
        "cabeza": (j("head") + [0, 0, -0.037], (0, -0.45, 1), 0.16),
        "cuello": (j("neck") + [0, 0, -0.005], (0, -0.45, 1), 0.14),
        "talle": (np.array([0, 0, talle]), (0, 0, -1), 0.30),
    }
    semillas = {
        "cabeza": (j("head") + j("head-2")) / 2,
        "cuello": (j("head") + j("neck")) / 2 + [0, 0.07, 0],  # la nuca
        "torso": np.array([0, -0.1, (z["pecho"] + z["cintura"]) / 2]),
        "cadera": np.array([0, 0.1, z["entrepierna"] + 0.10]),
    }
    ropa = {}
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


def construir(cuerpo, v):
    """Malla completa, cortada por los límites de zona. Devuelve la malla y la zona de cada cara."""
    visibles = cuerpo.de_cuerpo | cuerpo.mascara("helper-l-eye") | cuerpo.mascara("helper-r-eye")
    bm = bmesh.new()
    vertices = {i: bm.verts.new(v[i]) for i in np.flatnonzero(visibles)}
    for cara in cuerpo.caras:
        if visibles[list(cara)].all():
            bm.faces.new([vertices[i] for i in cara]).smooth = True

    cortes, semillas, ropa = planos(cuerpo, v)

    def cortar(punto, normal, radio):
        punto = np.asarray(punto, float)
        caras = [f for f in bm.faces if np.linalg.norm(np.array(f.calc_center_median()) - punto) < radio]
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
        # Los ojos y el interior de la boca son piezas sueltas dentro de la cabeza.
        nombre = nombres.get(i, "cabeza")
        if i not in nombres and centros[i][:, 2].min() < cortes["cuello"][0][2]:
            donde = centros[i].mean(0).round(3).tolist()
            raise SystemExit(f"Trozo de cuerpo sin zona: {len(isla)} caras en {donde}")
        for cara in isla:
            zona[cara] = nombre

    for cara in bm.faces:
        nombre, centro = zona[cara], np.array(cara.calc_center_median())
        vestida = nombre == "cadera"
        if nombre.startswith("muslo"):
            punto, normal, _ = ropa[nombre[-3:]]
            vestida = (centro - punto) @ np.array(normal) < 0
        cara.material_index = int(vestida)
    bm.normal_update()
    return bm, zona


def separar(bm, zona, materiales):
    """Un objeto por zona, con las normales del cuerpo entero para que no se vean las uniones."""
    objetos = {}
    for nombre in sorted(set(zona.values())):
        caras = [f for f in bm.faces if zona[f] == nombre]
        indices = {w: i for i, w in enumerate(dict.fromkeys(w for f in caras for w in f.verts))}
        malla = bpy.data.meshes.new(nombre)
        malla.from_pydata([w.co[:] for w in indices], [], [[indices[w] for w in f.verts] for f in caras])
        for m in materiales:
            malla.materials.append(m)
        malla.polygons.foreach_set("material_index", [f.material_index for f in caras])
        malla.polygons.foreach_set("use_smooth", [True] * len(caras))
        malla.normals_split_custom_set_from_vertices([w.normal[:] for w in indices])
        objetos[nombre] = bpy.data.objects.new(nombre, malla)
        bpy.context.scene.collection.objects.link(objetos[nombre])
    return objetos


def ancla(nombre, matriz):
    objeto = bpy.data.objects.new(nombre, None)
    objeto.matrix_world = matriz
    bpy.context.scene.collection.objects.link(objeto)


def anclas_de_la_cabeza(cuerpo, v):
    """Posición de las anclas de la gorra y de las gafas."""
    ceja = cuerpo.alturas(v)["cejas"]
    _, frente = cuerpo.corte(v, np.array([0, 0, ceja + 0.01]), (0, 0, 1), cuerpo.aristas_tronco)
    ojos = (cuerpo.articulacion(v, "l-eye") + cuerpo.articulacion(v, "r-eye")) / 2
    _, medio = cuerpo.corte(v, np.zeros(3), (1, 0, 0), cuerpo.aristas_tronco)
    puente = medio[np.abs(medio[:, 2] - ojos[2] - 0.006) < 0.006]
    return {
        "anchor_gorra": (frente.min(0) + frente.max(0)) / 2,
        "anchor_gafas": puente[puente[:, 1].argmin()] * [0, 1, 1],
    }


def poner_anclas(cuerpo, v):
    for nombre, posicion in anclas_de_la_cabeza(cuerpo, v).items():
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
    medidas = json.loads((RAIZ / "privado/medidas.json").read_text(encoding="utf-8"))
    activar_mpfb()
    cuerpo, v = mejor_cuerpo({nombre: cm / 100 for nombre, cm in medidas.items()})
    finales = cuerpo.medir(v)
    informe = {k: {"pedida": medidas[k], "modelo": round(float(finales[k]) * 100, 1)} for k in medidas}

    bm, zona = construir(cuerpo, v)
    piel = material("piel", (0.62, 0.56, 0.51), 0.6)
    tela = material("ropa_interior", (0.20, 0.21, 0.23), 0.9)
    separar(bm, zona, [piel, tela])
    poner_anclas(cuerpo, v)

    revision.fotografiar(REVISION, "maniqui", finales["altura"])
    revision.fotografiar(REVISION, "maniqui-zonas", finales["altura"], por_objeto=True)
    (REVISION / "maniqui-medidas.json").write_text(json.dumps(informe, indent=2), encoding="utf-8")

    malas = [k for k, m in informe.items() if abs(m["pedida"] - m["modelo"]) > TOLERANCIA_CM]
    if malas:
        raise SystemExit(f"Medidas fuera de tolerancia: {', '.join(malas)}")
    bpy.ops.export_scene.gltf(filepath=str(SALIDA), export_format="GLB", export_yup=True)
    print(f"{SALIDA.relative_to(RAIZ)}: {SALIDA.stat().st_size} bytes")


if __name__ == "__main__":
    main()
