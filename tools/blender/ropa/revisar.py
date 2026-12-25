"""Comprobación de una prenda ya exportada: distancia al cuerpo e imágenes de revisión."""

import math

import bpy
import numpy as np
import revision
from cabeza.imagen import guardar, leer
from cabeza.ojos import NODOS
from mathutils import Matrix

from .colision import importar, malla_de
from .fotos import Foto

GRADOS = (0, 45, 90, 180, 270)


def holgura(ruta, campo):
    """Lo más cerca que queda del cuerpo, también por dentro de cada triángulo. En metros."""
    v, t = malla_de(importar(ruta))
    pesos = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 0], [0, 1, 1], [1, 0, 1], [1, 1, 1]])
    pesos = pesos / pesos.sum(1, keepdims=True)
    return min(float(campo(np.einsum("k,nkj->nj", peso, v[t]))[0].min()) for peso in pesos)


def _escena(rutas, ocultas=(), maniqui=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if maniqui:
        for objeto in importar(maniqui):
            objeto.hide_render = objeto.name in ocultas
    for ruta in rutas:
        importar(ruta)
    revision.iluminar()


def _retratar(ruta, centro, alto, grados, sube=0):
    """Vista desde unos grados a la derecha del frente y otros por encima."""
    giro = Matrix.Rotation(math.radians(grados), 4, "Z") @ Matrix.Rotation(math.radians(90 - sube), 4, "X")
    lejos = max(alto * 4.5, 1.5)
    camara = Matrix.Translation(centro) @ giro @ Matrix.Translation((0, 0, lejos))
    revision._disparar(ruta, camara, lejos / alto, (640, 800))


def _serie(salida, vistas):
    """Una tira de vistas (centro, alto, grados y, si acaso, grados desde arriba), de izquierda a derecha."""
    rutas = [salida.with_name(f"_{salida.stem}{i}.png") for i in range(len(vistas))]
    for ruta, vista in zip(rutas, vistas):
        _retratar(ruta, *vista)
    revision._tira(rutas, salida)


def _junto_a_la_foto(salida, modulo, marcas, fotos, detras, lado=900):
    """La foto sin perspectiva y, a la misma escala, la prenda puesta."""
    alto, arriba = modulo.ENCUADRE["alto"], modulo.ENCUADRE["origen"] - modulo.ENCUADRE["centro"]
    u, v = np.meshgrid(np.linspace(-alto / 2, alto / 2, lado), np.linspace(alto / 2, -alto / 2, lado))
    plano = np.stack([-u if detras else u, v - arriba], -1)
    recta = Foto(marcas, modulo.ESCALA, detras).muestrear(leer(fotos / marcas["foto"]), plano)
    revision.retratar(salida, 180 if detras else 0, (0, 0, modulo.ENCUADRE["centro"]), alto, alto * 4.5, (lado, lado))
    guardar(np.concatenate([recta, leer(salida)], 1), salida)


def _cerca(vistas):
    return [((x, 0, z), *resto) for x, z, *resto in vistas]


def revisar(carpeta, prenda, modulo, marcas, fotos, maniqui, modelos, ocultas, cabeza, calzado=()):
    """`modelos` es la ruta de la prenda y las de las que lleva debajo. `ocultas`, las zonas de cada una.

    `cabeza` es la importada: si existe y la prenda lo pide en su encuadre, también se prueba con ella. Con cada
    modelo de `calzado` se retratan los bajos.
    """
    carpeta.mkdir(parents=True, exist_ok=True)
    encuadre = modulo.ENCUADRE
    enteras = [((0, 0, encuadre["centro"]), encuadre["alto"], g) for g in GRADOS]
    _escena(modelos[:1], ocultas[0], maniqui)
    _serie(carpeta / f"{prenda}.png", enteras)
    _serie(carpeta / f"{prenda}-detalles.png", _cerca(encuadre["detalles"]))
    for detras, lado in ((False, "delante"), (True, "detras")):
        _junto_a_la_foto(carpeta / f"{prenda}-foto-{lado}.png", modulo, marcas[lado], fotos, detras)
    todas = {zona for zonas in ocultas for zona in zonas}
    if "cabeza" in encuadre and cabeza.exists():
        _escena([*modelos, cabeza], todas | {"cabeza", *NODOS}, maniqui)
        _serie(carpeta / f"{prenda}-mi-cabeza.png", _cerca(encuadre["cabeza"]))
    for zapato in calzado:
        _escena([modelos[0], zapato], (*ocultas[0], "pie_izq", "pie_der"), maniqui)
        _serie(carpeta / f"{prenda}-con-{zapato.stem}.png", [((0, 0, 0.16), 0.42, g) for g in (0, 40, 90, 180)])
    if modelos[1:]:
        _escena(modelos, todas, maniqui)
        _serie(carpeta / f"{prenda}-conjunto.png", [((0, 0, 0.86), 1.85, g) for g in GRADOS])
        _serie(carpeta / f"{prenda}-conjunto-bajo.png", [((0, 0, 0.88), 0.5, g) for g in GRADOS])
