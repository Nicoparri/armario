"""Materiales y objetos de Blender a partir de matrices."""

import bpy
import numpy as np


def material(nombre, textura=None, color=None, rugosidad=0.6, brillo=0.5, recorte=False, doble=False):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    m.use_backface_culling = not doble
    nodos, enlaces = m.node_tree.nodes, m.node_tree.links
    bsdf = next(n for n in nodos if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = rugosidad
    bsdf.inputs["Specular IOR Level"].default_value = brillo
    if color is not None:
        bsdf.inputs["Base Color"].default_value = (*color, 1)
    if textura:
        imagen = nodos.new("ShaderNodeTexImage")
        imagen.image = bpy.data.images.load(str(textura))
        enlaces.new(imagen.outputs["Color"], bsdf.inputs["Base Color"])
        if recorte:
            imagen.image.alpha_mode = "CHANNEL_PACKED"
            umbral = nodos.new("ShaderNodeMath")
            umbral.operation = "GREATER_THAN"
            umbral.inputs[1].default_value = 0.4
            enlaces.new(imagen.outputs["Alpha"], umbral.inputs[0])
            enlaces.new(umbral.outputs[0], bsdf.inputs["Alpha"])
    return m


def pieza(mat, v, cuadros, n, uv=None):
    """Trozo de un objeto, solo con los vértices que usa. `uv` va por esquina."""
    usados, cuadros = np.unique(cuadros, return_inverse=True)
    uv = np.zeros((cuadros.size, 2)) if uv is None else uv
    return mat, v[usados], cuadros.reshape(-1, 4), n[usados], uv


def tapon(mat, izquierda, derecha, hondo=0.009, alto=0.018):
    """Fondo del color de los labios detrás de ellos, para que no se vea a través de la cabeza."""
    a, b = izquierda + [0, hondo, 0], derecha + [0, hondo, 0]
    medio = [0, 0, alto / 2]
    v = np.array([b - medio, a - medio, a + medio, b + medio])
    return pieza(mat, v, np.array([[0, 1, 2, 3]]), np.tile([0.0, -1.0, 0.0], (4, 1)))


def objeto(nombre, piezas):
    """Une varias piezas en un solo nodo con un material por pieza."""
    materiales, vertices, cuadros, normales, uv = zip(*piezas)
    saltos = np.cumsum([0, *map(len, vertices)])
    malla = bpy.data.meshes.new(nombre)
    caras = np.concatenate([c + s for c, s in zip(cuadros, saltos)])
    malla.from_pydata(np.concatenate(vertices).tolist(), [], caras.tolist())
    for m in materiales:
        malla.materials.append(m)
    cual = np.repeat(np.arange(len(piezas)), [len(c) for c in cuadros])
    malla.polygons.foreach_set("material_index", cual)
    malla.polygons.foreach_set("use_smooth", np.ones(len(caras), bool))
    malla.uv_layers.new(name="UVMap").data.foreach_set("uv", np.concatenate(uv).ravel())
    malla.normals_split_custom_set_from_vertices(np.concatenate(normales).tolist())
    nuevo = bpy.data.objects.new(nombre, malla)
    bpy.context.scene.collection.objects.link(nuevo)
    return nuevo
