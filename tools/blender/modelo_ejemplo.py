"""Genera dos modelos de prueba para la tarea T2. No usa ninguna medida personal.

- public/models/ejemplo.glb: figura genérica con los nodos y la orientación del contrato.
- privado/salida/prueba-importar.glb: archivo de varios MB para probar la importación.

Uso: blender --background --factory-startup --python tools/blender/modelo_ejemplo.py
"""

import random
from pathlib import Path

import bpy

RAIZ = Path(__file__).resolve().parents[2]


def vaciar():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(nombre, color, imagen=None):
    mat = bpy.data.materials.new(nombre)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = 0.8
    if imagen:
        textura = mat.node_tree.nodes.new("ShaderNodeTexImage")
        textura.image = imagen
        mat.node_tree.links.new(textura.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def imagen_ruido(nombre, lado):
    """Ruido de color: apenas se comprime, así que controla el peso del archivo."""
    azar = random.Random(1)
    imagen = bpy.data.images.new(nombre, lado, lado)
    pixeles = []
    for _ in range(lado * lado):
        pixeles += (azar.random(), azar.random(), azar.random(), 1.0)
    imagen.pixels.foreach_set(pixeles)
    imagen.pack()
    return imagen


def terminar(nombre, mat):
    objeto = bpy.context.object
    objeto.name = nombre
    objeto.data.name = nombre
    objeto.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def esfera(nombre, centro, escala, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, location=centro)
    bpy.context.object.scale = escala
    terminar(nombre, mat)


def tramo(nombre, inicio, fin, radio, mat):
    from mathutils import Vector

    a, b = Vector(inicio), Vector(fin)
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=24, radius=radio, depth=(b - a).length, location=(a + b) / 2
    )
    objeto = bpy.context.object
    objeto.rotation_mode = "QUATERNION"
    objeto.rotation_quaternion = (b - a).to_track_quat("Z", "Y")
    terminar(nombre, mat)


def exportar(destino):
    destino.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(destino), export_format="GLB", export_yup=True, export_apply=True
    )
    print(f"{destino.relative_to(RAIZ)}: {destino.stat().st_size} bytes")


def figura():
    # En Blender el frente es -Y y arriba +Z; el exportador lo pasa a +Z y +Y.
    vaciar()
    piel = material("neutro", (0.62, 0.6, 0.58))
    nariz = material("nariz", (0.8, 0.25, 0.2))
    esfera("cabeza", (0, 0, 1.6), (0.09, 0.105, 0.125), piel)
    esfera("nariz", (0, -0.11, 1.59), (0.015, 0.02, 0.02), nariz)
    tramo("cuello", (0, 0, 1.4), (0, 0, 1.52), 0.05, piel)
    esfera("torso", (0, 0, 1.22), (0.18, 0.11, 0.25), piel)
    esfera("cadera", (0, 0, 0.95), (0.16, 0.11, 0.13), piel)
    # La izquierda de la figura queda en +X porque mira a -Y.
    for lado, s in (("izq", 1), ("der", -1)):
        hombro, codo = (s * 0.19, 0, 1.38), (s * 0.33, 0, 1.13)
        muneca = (s * 0.45, 0, 0.9)
        tramo(f"brazo_{lado}", hombro, codo, 0.042, piel)
        tramo(f"antebrazo_{lado}", codo, muneca, 0.034, piel)
        esfera(f"mano_{lado}", (s * 0.48, 0, 0.84), (0.035, 0.025, 0.07), piel)
        tramo(f"muslo_{lado}", (s * 0.09, 0, 0.92), (s * 0.1, 0, 0.5), 0.07, piel)
        tramo(f"pierna_{lado}", (s * 0.1, 0, 0.5), (s * 0.1, 0, 0.08), 0.05, piel)
        esfera(f"pie_{lado}", (s * 0.1, -0.05, 0.04), (0.045, 0.12, 0.04), piel)
    exportar(RAIZ / "public/models/ejemplo.glb")


def prueba_importar():
    vaciar()
    mat = material("ruido", (1, 1, 1), imagen_ruido("ruido", 1536))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
    terminar("cubo", mat)
    bpy.ops.object.shade_flat()
    exportar(RAIZ / "privado/salida/prueba-importar.glb")


figura()
prueba_importar()
