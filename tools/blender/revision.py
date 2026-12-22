"""Imágenes para revisar un modelo desde varios ángulos. Se guardan en `privado/`."""

import math

import bpy
import numpy as np
from cabeza.imagen import guardar, leer
from mathutils import Matrix, Vector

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


def iluminar():
    """Luz de estudio parecida a la del visor de la app."""
    escena = bpy.context.scene
    escena.render.engine = "BLENDER_EEVEE"
    escena.view_settings.view_transform = "Standard"
    escena.eevee.taa_render_samples = 32
    escena.world = bpy.data.worlds.new("estudio")
    escena.world.use_nodes = True
    fondo = next(n for n in escena.world.node_tree.nodes if n.type == "BACKGROUND")
    fondo.inputs["Color"].default_value = (1, 1, 1, 1)
    fondo.inputs["Strength"].default_value = 0.75
    for lugar, energia in (((-1.2, -2, 2.6), 28), ((1.6, -1.6, 2), 10)):
        luz = bpy.data.lights.new("luz", "AREA")
        luz.energy, luz.size = energia, 1.2
        objeto = bpy.data.objects.new("luz", luz)
        objeto.location = lugar
        objeto.rotation_euler = (Vector((0, -0.05, 1.6)) - Vector(lugar)).to_track_quat("-Z", "Y").to_euler()
        escena.collection.objects.link(objeto)


def _disparar(ruta, matriz, lente, tamano):
    """`lente` es la distancia focal partida por la altura de la imagen."""
    escena = bpy.context.scene
    camara = bpy.data.objects.new("camara", bpy.data.cameras.new("camara"))
    escena.collection.objects.link(camara)
    camara.matrix_world = matriz
    camara.data.sensor_fit, camara.data.sensor_height = "VERTICAL", 24
    camara.data.lens = 24 * lente
    escena.camera = camara
    escena.render.resolution_x, escena.render.resolution_y = tamano
    escena.render.filepath = str(ruta)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(camara)


def retratar(ruta, grados, centro, alto=0.34, distancia=1.6):
    """Primer plano de la cabeza girada unos grados alrededor de su eje."""
    a = math.radians(grados)
    lugar = Vector(centro) + distancia * Vector((math.sin(a), -math.cos(a), 0))
    giro = Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")
    _disparar(ruta, Matrix.Translation(lugar) @ giro, distancia / alto, (600, 700))


def desde_la_foto(ruta, camara):
    """La misma vista que una de las fotos, a la mitad de su tamaño."""
    matriz = Matrix(camara.giro.T.tolist()).to_4x4() @ Matrix.Diagonal((1, -1, -1, 1))
    matriz.translation = camara.posicion.tolist()
    ancho, alto = camara.tamano
    _disparar(ruta, matriz, camara.focal / alto, (ancho // 2, alto // 2))


def _importar(ruta):
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ruta))
    return {o.name.split(".")[0]: o for o in set(bpy.data.objects) - antes}


def _accesorios(cabeza, ancla_gorra, ancla_gafas):
    """Gorra y gafas sencillas, hechas a la medida de la cabeza del maniquí y respecto a sus anclas."""
    puntos = np.array([cabeza.matrix_world @ w.co for w in cabeza.data.vertices])
    negro = bpy.data.materials.new("prueba")
    negro.diffuse_color = (0.02, 0.03, 0.08, 1)
    negro.use_nodes = True
    bsdf = next(n for n in negro.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.02, 0.03, 0.08, 1)
    grupos = {}

    def nueva(ancla, objeto):
        objeto.data.materials.append(negro)
        for cara in objeto.data.polygons:
            cara.use_smooth = True
        grupos.setdefault(ancla, []).append(objeto)

    # Gorra: una bóveda que baja hacia la nuca y una visera.
    p = puntos - np.array(ancla_gorra.matrix_world.translation)
    franja = np.abs(p[:, 2]) < 0.012
    radios = np.abs(p[franja, :2]).max(0) + 0.007
    alto = p[:, 2].max() + 0.012
    for radio_x, radio_y, radio_z, y in (
        (radios[0], radios[1], alto, 0),
        (radios[0] * 0.8, 0.085, 0.012, -radios[1] + 0.012),
    ):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32)
        esfera = bpy.context.object
        for w in esfera.data.vertices:
            x, yy, z = w.co
            hinchado = (abs(x) ** 2.6 + abs(yy) ** 2.6 + abs(z) ** 2.6) ** (-1 / 2.6)
            x, yy, z = x * hinchado, yy * hinchado, max(z, 0) * hinchado
            fondo = yy * radio_y + y
            w.co = (x * radio_x, fondo, z * radio_z - (1 - z) * 0.217 * (fondo + radios[1]))
        nueva("anchor_gorra", esfera)

    # Gafas: dos aros, el puente y las patillas.
    p = puntos - np.array(ancla_gafas.matrix_world.translation)
    sien = np.abs(p[(np.abs(p[:, 2]) < 0.012) & (p[:, 1] < 0.075), 0]).max() + 0.003
    for lado in (-1, 1):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.023, minor_radius=0.0016, location=(lado * 0.033, -0.006, -0.006),
            rotation=(math.pi / 2, 0, 0),
        )
        nueva("anchor_gafas", bpy.context.object)
        for medida, lugar in (
            ((sien - 0.055, 0.003, 0.003), (lado * (sien + 0.055) / 2, -0.004, 0.0)),
            ((0.0025, 0.105, 0.004), (lado * sien, 0.048, 0.0)),
        ):
            bpy.ops.mesh.primitive_cube_add(size=1, location=lugar)
            bpy.context.object.scale = medida
            nueva("anchor_gafas", bpy.context.object)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.006, 0.0))
    bpy.context.object.scale = (0.021, 0.003, 0.003)
    nueva("anchor_gafas", bpy.context.object)
    return grupos


def _tira(rutas, salida):
    guardar(np.concatenate([leer(r) for r in rutas], axis=1), salida)
    for ruta in rutas:
        ruta.unlink()


def cabeza(carpeta, ruta_cabeza, ruta_maniqui, tono, camaras, fotos):
    """Mi cabeza exportada, puesta en el maniquí: sola, con accesorios y junto a las fotos."""
    carpeta.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    maniqui = _importar(ruta_maniqui)
    accesorios = _accesorios(*(maniqui[n] for n in ("cabeza", "anchor_gorra", "anchor_gafas")))
    for nombre in ("cabeza", "anchor_gorra", "anchor_gafas"):
        bpy.data.objects.remove(maniqui[nombre])
    piel = next(n for n in bpy.data.materials["piel"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    piel.inputs["Base Color"].default_value = (*tono, 1)
    mia = _importar(ruta_cabeza)
    bpy.context.view_layer.update()
    for ancla, piezas in accesorios.items():
        for objeto in piezas:
            objeto.matrix_world = mia[ancla].matrix_world @ objeto.matrix_world
            objeto.hide_render = True
    iluminar()

    ancla = mia["anchor_gorra"].matrix_world.translation
    centro = (0, ancla.y, ancla.z - 0.05)

    def serie(nombre, grados):
        rutas = [carpeta / f"_{nombre}{g}.png" for g in grados]
        for ruta, g in zip(rutas, grados):
            retratar(ruta, g, centro)
        _tira(rutas, carpeta / f"cabeza-{nombre}.png")

    for nombre, camara in camaras.items():
        ruta = carpeta / f"_{nombre}.png"
        desde_la_foto(ruta, camara)
        modelo = leer(ruta)
        alto, ancho = modelo.shape[:2]
        foto = fotos[nombre][: alto * 2, : ancho * 2].reshape(alto, 2, ancho, 2, 3).mean((1, 3))
        franja = np.s_[int(alto * 0.15) : int(alto * 0.8)]
        guardar(np.concatenate([foto[franja], modelo[franja]], 1), ruta)
    _tira([carpeta / f"_{n}.png" for n in camaras], carpeta / "cabeza-fotos.png")

    serie("sola", (0, -45, -90, 180, 90, 45))
    for objeto in accesorios["anchor_gafas"]:
        objeto.hide_render = False
    serie("gafas", (0, -45, -90, 45))
    for objeto in accesorios["anchor_gorra"]:
        objeto.hide_render = False
    mia["pelo_superior"].hide_render = True
    serie("gorra-y-gafas", (0, -45, -90, 180, 45))
