"""Imágenes para revisar un modelo desde varios ángulos. Se guardan en `privado/`."""

import math

import bpy

VISTAS = {"frente": 0, "tres-cuartos": 40, "lado": 90, "espalda": 180}


def fotografiar(carpeta, prefijo, altura, por_objeto=False):
    carpeta.mkdir(parents=True, exist_ok=True)
    escena = bpy.context.scene
    escena.render.engine = "BLENDER_WORKBENCH"
    escena.render.resolution_x, escena.render.resolution_y = 620, 1000
    sombreado = escena.display.shading
    sombreado.light = "STUDIO"
    sombreado.show_cavity = not por_objeto
    sombreado.color_type = "RANDOM" if por_objeto else "MATERIAL"
    escena.world = escena.world or bpy.data.worlds.new("fondo")

    camara = bpy.data.objects.new("camara", bpy.data.cameras.new("camara"))
    escena.collection.objects.link(camara)
    camara.data.type = "ORTHO"
    camara.data.ortho_scale = altura * 1.08
    escena.camera = camara
    for nombre, grados in VISTAS.items():
        a = math.radians(grados)
        camara.location = (4 * math.sin(a), -4 * math.cos(a), altura / 2)
        camara.rotation_euler = (math.pi / 2, 0, a)
        escena.render.filepath = str(carpeta / f"{prefijo}-{nombre}.png")
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(camara)
