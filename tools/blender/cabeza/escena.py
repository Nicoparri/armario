"""Materiales y objetos de Blender a partir de matrices."""

import bpy
import numpy as np


def material(
    nombre, textura=None, color=None, relieve=None, mate=None, mapa=None,
    rugosidad=0.6, brillo=0.5, alfa=None, doble=False, barniz=None,
):
    """Con textura y color a la vez, el color multiplica a la textura.

    `alfa` dice qué se hace con la opacidad de la textura: "recorte" o "mezcla". `barniz` es el peso
    (un número, o una imagen que lo lleva en el rojo) y la rugosidad de una capa brillante por encima, a la que no
    afecta el relieve. `mate` es una
    imagen cuya opacidad dice dónde hay brillo, y `mapa`, una con la luz del ambiente en el rojo (`poner_la_luz`) y la
    rugosidad en el verde.
    """
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    m.use_backface_culling = not doble
    nodos, enlaces = m.node_tree.nodes, m.node_tree.links
    bsdf = next(n for n in nodos if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = rugosidad
    bsdf.inputs["Specular IOR Level"].default_value = brillo
    if barniz:
        peso, bsdf.inputs["Coat Roughness"].default_value = barniz
        if isinstance(peso, float):
            bsdf.inputs["Coat Weight"].default_value = peso
        else:
            enlaces.new(_canal(nodos, enlaces, peso, "Red"), bsdf.inputs["Coat Weight"])
    if color is not None:
        bsdf.inputs["Base Color"].default_value = (*color, 1)
        m.diffuse_color = (*color, 1)
    if mate:
        imagen = nodos.new("ShaderNodeTexImage")
        imagen.image = bpy.data.images.load(str(mate))
        imagen.image.colorspace_settings.name = "Non-Color"
        por = nodos.new("ShaderNodeMath")
        por.operation = "MULTIPLY"
        por.inputs[1].default_value = brillo
        enlaces.new(imagen.outputs["Alpha"], por.inputs[0])
        enlaces.new(por.outputs[0], bsdf.inputs["Specular IOR Level"])
    if mapa:
        enlaces.new(_canal(nodos, enlaces, mapa, "Green"), bsdf.inputs["Roughness"])
    if relieve:
        imagen = nodos.new("ShaderNodeTexImage")
        imagen.image = bpy.data.images.load(str(relieve))
        imagen.image.colorspace_settings.name = "Non-Color"
        normal = nodos.new("ShaderNodeNormalMap")
        enlaces.new(imagen.outputs["Color"], normal.inputs["Color"])
        enlaces.new(normal.outputs["Normal"], bsdf.inputs["Normal"])
    if textura:
        imagen = nodos.new("ShaderNodeTexImage")
        imagen.image = bpy.data.images.load(str(textura))
        salida = imagen.outputs["Color"]
        if color is not None:
            tinte = nodos.new("ShaderNodeMix")
            tinte.data_type, tinte.blend_type = "RGBA", "MULTIPLY"
            tinte.inputs["Factor"].default_value = 1
            a, b = (e for e in tinte.inputs if e.type == "RGBA")
            enlaces.new(salida, a)
            b.default_value = (*color, 1)
            salida = next(s for s in tinte.outputs if s.type == "RGBA")
        enlaces.new(salida, bsdf.inputs["Base Color"])
        if alfa:
            imagen.image.alpha_mode = "CHANNEL_PACKED"
        if alfa == "mezcla":
            enlaces.new(imagen.outputs["Alpha"], bsdf.inputs["Alpha"])
        elif alfa == "recorte":
            umbral = nodos.new("ShaderNodeMath")
            umbral.operation = "GREATER_THAN"
            umbral.inputs[1].default_value = 0.22
            enlaces.new(imagen.outputs["Alpha"], umbral.inputs[0])
            enlaces.new(umbral.outputs[0], bsdf.inputs["Alpha"])
    return m


def _canal(nodos, enlaces, ruta, cual):
    """Un canal de una imagen que no es un color."""
    imagen, canales = nodos.new("ShaderNodeTexImage"), nodos.new("ShaderNodeSeparateColor")
    imagen.image = bpy.data.images.load(str(ruta))
    imagen.image.colorspace_settings.name = "Non-Color"
    enlaces.new(imagen.outputs["Color"], canales.inputs["Color"])
    return canales.outputs[cual]


def pieza(mat, v, cuadros, n, uv=None):
    """Trozo de un objeto, solo con los vértices que usa. `uv` va por esquina."""
    usados, cuadros = np.unique(cuadros, return_inverse=True)
    uv = np.zeros((cuadros.size, 2)) if uv is None else uv
    return mat, v[usados], cuadros.reshape(-1, 4), n[usados], uv


def tenir(m, color):
    """Cambia el color que multiplica a la textura de un material."""
    tinte = next(n for n in m.node_tree.nodes if n.type == "MIX")
    conectado = next(e for e in tinte.inputs if e.type == "RGBA" and not e.is_linked)
    conectado.default_value = (*color, 1)


def tapon(mat, izquierda, derecha, hondo=0.0035, alto=0.014):
    """Fondo del color de los labios detrás de ellos, para que no se vea a través de la cabeza."""
    a, b = izquierda + [0, hondo, 0], derecha + [0, hondo, 0]
    medio = [0, 0, alto / 2]
    v = np.array([b - medio, a - medio, a + medio, b + medio])
    return pieza(mat, v, np.array([[0, 1, 2, 3]]), np.tile([0.0, -1.0, 0.0], (4, 1)))


def objeto(nombre, piezas):
    """Une varias piezas en un solo nodo con un material por pieza.

    Un triángulo es un cuadro con las dos últimas esquinas iguales.
    """
    materiales, vertices, cuadros, normales, uv = zip(*piezas)
    saltos = np.cumsum([0, *map(len, vertices)])
    malla = bpy.data.meshes.new(nombre)
    caras = np.concatenate([c + s for c, s in zip(cuadros, saltos)])
    esquina = np.ones(caras.shape, bool)
    esquina[:, 3] = caras[:, 3] != caras[:, 2]
    lista = [c[:4] if e else c[:3] for c, e in zip(caras.tolist(), esquina[:, 3])]
    malla.from_pydata(np.concatenate(vertices).tolist(), [], lista)
    for m in materiales:
        malla.materials.append(m)
    cual = np.repeat(np.arange(len(piezas)), [len(c) for c in cuadros])
    malla.polygons.foreach_set("material_index", cual)
    malla.polygons.foreach_set("use_smooth", np.ones(len(caras), bool))
    malla.uv_layers.new(name="UVMap").data.foreach_set(
        "uv", np.concatenate([np.reshape(c, (-1, 4, 2)) for c in uv])[esquina].ravel()
    )
    malla.normals_split_custom_set_from_vertices(np.concatenate(normales).tolist())
    nuevo = bpy.data.objects.new(nombre, malla)
    bpy.context.scene.collection.objects.link(nuevo)
    return nuevo
