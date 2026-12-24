"""Genera las miniaturas del catálogo en public/thumbs/: el artículo solo, sobre transparente.

Uso: blender --background --factory-startup --python tools/blender/miniaturas.py -- <id> [<id>...]
Sin identificadores hace las de todo el catálogo. Necesita los modelos ya generados.
"""

import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ropa.colision import importar, malla_de  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
LADO, MARGEN = 512, 0.06  # píxeles y parte libre a cada lado
LEJOS = 8  # la cámara, en veces el tamaño del artículo: casi sin perspectiva
# Giro y altura de la cámara, en grados. La ropa va de frente, porque en la app cuelga de una percha;
# lo demás se entiende mejor en escorzo.
ROPA, CALZADO, ACCESORIO = (0, 3), (58, 12), (26, 8)
VISTAS = {
    **dict.fromkeys(("zapatillas", "zapatos", "botas", "sandalias"), CALZADO),
    **dict.fromkeys(("gorra", "gorro", "gafas_vista", "gafas_sol", "reloj", "pulsera"), ACCESORIO),
}
# Lugar respecto al artículo, tamaño y fuerza de cada luz, para un artículo de un metro.
LUCES = (((-1.3, -2.2, 1.7), 1.6, 62), ((1.9, -1.7, 0.6), 2.0, 16), ((0.4, 2.2, 1.9), 1.2, 45))


def iluminar():
    escena = bpy.context.scene
    escena.render.engine = "BLENDER_EEVEE"
    escena.view_settings.view_transform = "Standard"
    escena.view_settings.look = "Medium High Contrast"  # sin él, la ropa negra sale gris
    escena.eevee.taa_render_samples = 64
    escena.render.film_transparent = True
    escena.world = bpy.data.worlds.new("estudio")
    escena.world.use_nodes = True
    fondo = next(n for n in escena.world.node_tree.nodes if n.type == "BACKGROUND")
    fondo.inputs["Color"].default_value = (1, 1, 1, 1)
    fondo.inputs["Strength"].default_value = 0.45
    for lugar, tamano, energia in LUCES:
        luz = bpy.data.lights.new("luz", "AREA")
        luz.energy, luz.size = energia, tamano
        objeto = bpy.data.objects.new("luz", luz)
        objeto.matrix_world = Matrix.Translation(lugar) @ Vector(lugar).to_track_quat("Z", "Y").to_matrix().to_4x4()
        escena.collection.objects.link(objeto)


def encuadrar(objetos, giro, altura):
    """Lleva el artículo al origen con un metro de tamaño aparente y pone la cámara."""
    a, b = math.radians(giro), math.radians(altura)
    camara = Matrix.Rotation(a, 3, "Z") @ Matrix.Rotation(math.pi / 2 - b, 3, "X")
    v, _ = malla_de(objetos)
    p = v @ np.array(camara)
    centro, tamano = (p.max(0) + p.min(0)) / 2, np.ptp(p, 0)[:2].max()
    lugar = Matrix.Scale(1 / tamano, 4) @ Matrix.Translation(-(camara @ Vector(centro)))
    for objeto in objetos:
        objeto.matrix_world = lugar @ objeto.matrix_world
    vista = bpy.data.objects.new("camara", bpy.data.cameras.new("camara"))
    bpy.context.scene.collection.objects.link(vista)
    vista.matrix_world = camara.to_4x4() @ Matrix.Translation((0, 0, LEJOS))
    vista.data.sensor_width = 36
    vista.data.lens = 36 * LEJOS * (1 - 2 * MARGEN)
    bpy.context.scene.camera = vista


def sin_metadatos(ruta):
    """Deja en el WEBP solo la imagen: ni EXIF, ni XMP, ni el perfil de color, que es el normal."""
    datos = ruta.read_bytes()
    limpio, i = b"", 12
    while i < len(datos):
        largo = int.from_bytes(datos[i + 4 : i + 8], "little")
        fin = i + 8 + largo + largo % 2
        bloque = datos[i:fin]
        if bloque[:4] == b"VP8X":
            # Sus bits 2, 3 y 5 anuncian esos bloques.
            bloque = bloque[:8] + bytes([bloque[8] & ~0b101100]) + bloque[9:]
        if bloque[:4] not in (b"EXIF", b"XMP ", b"ICCP"):
            limpio += bloque
        i = fin
    ruta.write_bytes(b"RIFF" + (len(limpio) + 4).to_bytes(4, "little") + b"WEBP" + limpio)


def retratar(modelo, salida, vista):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    encuadrar(importar(modelo), *vista)
    iluminar()
    escena = bpy.context.scene
    escena.render.resolution_x = escena.render.resolution_y = LADO
    ajustes = escena.render.image_settings
    ajustes.file_format, ajustes.color_mode, ajustes.quality = "WEBP", "RGBA", 92
    escena.render.filepath = str(salida)
    bpy.ops.render.render(write_still=True)
    sin_metadatos(salida)
    print(f"{salida.relative_to(RAIZ)}: {salida.stat().st_size} bytes")


def main():
    pedidos = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    catalogo = json.loads((RAIZ / "src/catalog/catalog.json").read_text(encoding="utf-8"))
    for articulo in catalogo:
        if pedidos and articulo["id"] not in pedidos:
            continue
        modelo, salida = (RAIZ / "public" / articulo[k] for k in ("model", "thumb"))
        salida.parent.mkdir(parents=True, exist_ok=True)
        retratar(modelo, salida, VISTAS.get(articulo["category"], ROPA))


if __name__ == "__main__":
    main()
