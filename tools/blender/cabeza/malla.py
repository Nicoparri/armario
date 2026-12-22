"""Malla de la cabeza: recorte por el cuello, subdivisión y mapa de textura propio."""

import bmesh
import bpy
import numpy as np
from cuerpo import unidad

from .geometria import aristas_de, normales, triangular


class Malla:
    """Cuadros con textura. `uv` tiene una fila por esquina de cada cuadro."""

    def __init__(self, vertices, cuadros, uv):
        self.v, self.cuadros, self.uv = vertices, cuadros, uv
        self.triangulos = triangular(cuadros)
        self.esquinas = triangular(np.arange(len(cuadros) * 4).reshape(-1, 4))
        self.n = normales(vertices, self.triangulos)


def recortar(cuerpo, partida, v, uv, corte):
    """Mitad superior del corte del cuello, sin las piezas sueltas y subdividida una vez."""
    punto, normal = np.asarray(corte[0], float), unidad(corte[1])
    altura = (partida - punto) @ normal
    bm = bmesh.new()
    capa = bm.loops.layers.uv.new("UVMap")
    vertices = {}
    for cara, uv_cara in zip(cuerpo.caras, uv):
        i = list(cara)
        lejos = np.abs(partida[i, 0]).max() > 0.13 or partida[i, 2].min() < punto[2] - 0.1
        if lejos or altura[i].max() < 0 or not cuerpo.de_cuerpo[i].all():
            continue
        for j in i:
            if j not in vertices:
                vertices[j] = bm.verts.new(v[j])
        nueva = bm.faces.new([vertices[j] for j in i])
        for esquina, coordenada in zip(nueva.loops, uv_cara):
            esquina[capa].uv = coordenada
    geometria = [*bm.verts, *bm.edges, *bm.faces]
    bmesh.ops.bisect_plane(
        bm, geom=geometria, dist=1e-6, plane_co=punto, plane_no=normal, clear_inner=True
    )
    islas = sorted(_islas(bm), key=len)
    bmesh.ops.delete(bm, geom=[c for isla in islas[:-1] for c in isla], context="FACES")

    def en_el_corte(p):
        return np.abs((p - punto) @ normal)

    lados = [np.array([w.co[:] for w in a.verts]) for a in bm.edges if a.is_boundary]
    lados = np.array([a for a in lados if en_el_corte(a).max() < 1e-4])

    malla = bpy.data.meshes.new("cabeza")
    bm.to_mesh(malla)
    bm.free()
    p, cuadros, uv = _subdividir(malla)

    # Subdividir redondea el borde: se devuelve a la línea exacta del cuello del maniquí.
    aristas, usos = aristas_de(cuadros)
    borde = np.unique(aristas[usos == 1])
    a, b = lados[:, 0], lados[:, 1]
    for i in borde[en_el_corte(p[borde]) < 0.006]:
        t = np.clip(((p[i] - a) * (b - a)).sum(1) / ((b - a) ** 2).sum(1), 0, 1)
        cercanos = a + t[:, None] * (b - a)
        p[i] = cercanos[((cercanos - p[i]) ** 2).sum(1).argmin()]
    return Malla(p, cuadros, desplegar(uv))


def _islas(bm):
    vistas, islas = set(), []
    for inicio in bm.faces:
        if inicio in vistas:
            continue
        vistas.add(inicio)
        isla, pila = [], [inicio]
        while pila:
            cara = pila.pop()
            isla.append(cara)
            for otra in {c for a in cara.edges for c in a.link_faces} - vistas:
                vistas.add(otra)
                pila.append(otra)
        islas.append(isla)
    return islas


def _subdividir(malla):
    objeto = bpy.data.objects.new("cabeza", malla)
    bpy.context.scene.collection.objects.link(objeto)
    objeto.modifiers.new("suave", "SUBSURF").levels = 1
    fina = objeto.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    v = np.empty(len(fina.vertices) * 3)
    esquinas = np.empty(len(fina.loops), int)
    uv = np.empty(len(fina.loops) * 2)
    fina.vertices.foreach_get("co", v)
    fina.loops.foreach_get("vertex_index", esquinas)
    fina.uv_layers[0].data.foreach_get("uv", uv)
    bpy.data.objects.remove(objeto)
    return v.reshape(-1, 3), esquinas.reshape(-1, 4), uv.reshape(-1, 2)


def _islas_uv(uv):
    """Islas del mapa de MPFB: la piel, el interior de la boca y las dos cuencas de los ojos."""
    centro = uv.reshape(-1, 4, 2).mean(1)
    derecha = centro[:, 0] > 0.6
    piel = derecha & (centro[:, 1] > 0.145)
    cuenca = ~derecha & (centro[:, 0] < 0.082)
    return piel, derecha & ~piel, cuenca, ~derecha & ~cuenca


def desplegar(uv):
    """Amplía la cara en la textura, que es donde se nota el detalle, y aparta lo interior."""
    piel, boca, *cuencas = _islas_uv(uv)
    nuevo, viejo = np.zeros((len(uv) // 4, 4, 2)), uv.reshape(-1, 4, 2)

    def encajar(isla, puntos, x0, y0, x1, y1):
        if len(puntos):
            menor, mayor = puntos.reshape(-1, 2).min(0), puntos.reshape(-1, 2).max(0)
            nuevo[isla] = (puntos - menor) / (mayor - menor) * [x1 - x0, y1 - y0] + [x0, y0]

    d = viejo[piel] - [0.868, 0.483]  # centro de la cara
    r = np.maximum(np.linalg.norm(d, axis=-1, keepdims=True), 1e-9)
    encajar(piel, d / r * np.arcsinh(r / 0.03), 0.008, 0.008, 0.992, 0.992)
    encajar(boca, viejo[boca], 0.90, 0.01, 0.99, 0.10)
    encajar(cuencas[0], viejo[cuencas[0]], 0.93, 0.90, 0.99, 0.99)
    encajar(cuencas[1], viejo[cuencas[1]], 0.86, 0.90, 0.92, 0.99)
    return nuevo.reshape(-1, 2)


def es_cuenca(malla):
    """Cuadros del interior de los ojos, detrás de los párpados."""
    centro = malla.uv.reshape(-1, 4, 2).mean(1)
    return (centro[:, 0] > 0.85) & (centro[:, 1] > 0.89)


def es_interior(malla):
    """Cuadros de la boca y las cuencas, que ninguna foto muestra."""
    centro = malla.uv.reshape(-1, 4, 2).mean(1)
    return es_cuenca(malla) | ((centro[:, 0] > 0.89) & (centro[:, 1] < 0.11))
