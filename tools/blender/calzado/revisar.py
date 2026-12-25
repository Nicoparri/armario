"""Comprobaciones e imágenes de las zapatillas ya exportadas. Todo se guarda en `privado/`."""

import math

import bpy
import numpy as np
import revision
from cabeza.imagen import guardar, leer
from mathutils import Matrix, Vector

from .horma import arbol

importar = revision._importar


def comprobar_el_pie(pie, piezas):
    """El pie del maniquí no puede asomar: sus caras no cortan ninguna pieza de la zapatilla."""
    for nombre, p in piezas.items():
        cortes = {cara for cara, _ in pie.overlap(arbol(p))}
        print(f"Caras del pie que cortan {nombre}: {len(cortes)}")
        if cortes:
            raise SystemExit(f"El pie atraviesa la zapatilla ({nombre})")


def _vista(ruta, acimut, elevacion, centro, alto, tamano):
    """Retrato desde unos grados a la izquierda del frente y otros por encima."""
    a, b = math.radians(acimut), math.radians(elevacion)
    hacia = Vector((math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), math.sin(b)))
    giro = Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(math.pi / 2 - b, 4, "X")
    revision._disparar(ruta, Matrix.Translation(Vector(centro) + hacia * alto * 5) @ giro, 5, tamano)
    return leer(ruta)


def _hoja(carpeta, nombre, vistas, por_fila):
    """Varias vistas en una sola imagen."""
    ruta = carpeta / "_vista.png"
    fotos = [_vista(ruta, *v) for v in vistas]
    filas = [np.concatenate(fotos[i : i + por_fila], 1) for i in range(0, len(fotos), por_fila)]
    guardar(np.concatenate(filas), carpeta / f"{nombre}.png")
    ruta.unlink()


def _junto_a_la_foto(carpeta, zapatillas, vistas, fotos, modelo):
    """Las dos zapatillas colocadas como en cada foto, al lado de la foto."""
    al_maniqui = modelo.ASIENTO.al_maniqui
    origen = al_maniqui(np.zeros((1, 3)))[0]
    ejes = (al_maniqui(np.eye(3)) - origen).T
    derecha, ruta = zapatillas["calzado_der"], carpeta / "_foto.png"
    for foto, (desde, hasta) in enumerate(modelo.FRANJAS):
        a, b = (
            next(vistas[n] for n, donde in modelo.TOMA.vistas.items() if donde == (foto, reflejada))
            for reflejada in (False, True)
        )
        mundo = ejes @ a.giro.T
        # La izquierda no se mueve; la derecha va donde estaba respecto a ella en la foto.
        lleva = mundo @ b.giro @ ejes.T
        m = np.eye(4)
        m[:3, :3] = lleva * [-1, 1, 1]
        m[:3, 3] = mundo @ (b.traslacion - a.traslacion) - lleva @ origen + origen
        derecha.matrix_world = Matrix(m.tolist())
        camara = Matrix(mundo.tolist()).to_4x4() @ Matrix.Diagonal((1, -1, -1, 1))
        camara.translation = (ejes @ a.posicion + origen).tolist()
        alto, ancho = fotos[foto].shape[:2]
        revision._disparar(ruta, camara, a.focal / alto, (ancho // 2, alto // 2))
        rehecha = leer(ruta)
        original = fotos[foto].reshape(alto // 2, 2, ancho // 2, 2, 3).mean((1, 3))
        franja = np.s_[int(alto * desde / 2) : int(alto * hasta / 2)]
        guardar(np.concatenate([original[franja], rehecha[franja]], 1), carpeta / f"foto-{foto + 1}.png")
    ruta.unlink()
    derecha.matrix_world = Matrix.Identity(4)


def todo(carpeta, ruta, maniqui, vistas, fotos, modelo):
    carpeta.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    zapatillas = importar(ruta)
    revision.iluminar()
    for luz in (o for o in bpy.data.objects if o.type == "LIGHT"):
        luz.location.z = 1.3
        luz.rotation_euler = (Vector((0, -0.05, 0.05)) - luz.location).to_track_quat("-Z", "Y").to_euler()
    _junto_a_la_foto(carpeta, zapatillas, vistas, fotos, modelo)

    derecha = zapatillas["calzado_der"]
    derecha.hide_render = True
    centro, uno = (modelo.ASIENTO.eje, -0.065, 0.045), (1000, 660)
    _hoja(carpeta, "sola", [
        (90, 8, centro, 0.21, uno), (-90, 8, centro, 0.21, uno), (0, 12, centro, 0.21, uno),
        (180, 12, centro, 0.21, uno), (45, 28, centro, 0.24, uno), (135, 28, centro, 0.24, uno),
        (-45, 28, centro, 0.24, uno), (0, 90, centro, 0.33, uno),
        (35, -35, centro, 0.24, uno), (0, -90, centro, 0.33, uno),
    ], 2)
    _hoja(carpeta, "de-cerca", [
        (90, 20, (0.18, -0.02, 0.05), 0.11, uno), (90, 25, (0.18, -0.15, 0.03), 0.11, uno),
        (0, 45, (0.128, -0.11, 0.07), 0.11, uno), (0, 60, (0.128, -0.19, 0.04), 0.11, uno),
        (180, 20, (0.128, 0.08, 0.05), 0.11, uno), (-80, 20, (0.09, -0.02, 0.05), 0.11, uno),
    ], 2)
    derecha.hide_render = False
    cuerpo = importar(maniqui)
    for nombre, o in cuerpo.items():
        o.hide_render = nombre.startswith(("cabeza", "anchor"))
    _hoja(carpeta, "en-el-maniqui", [
        *((g, 6, (0, -0.06, 0.12), 0.36, (900, 720)) for g in (0, 45, 90, 180, 270)),
        (0, 62, (0, -0.06, 0.05), 0.42, (900, 720)),
    ], 3)
