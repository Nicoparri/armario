"""Separa del panorama el sol o los focos principales, que en la app son luces con sombra propia.

De cada una se guarda la irradiancia que da y se recorta del entorno solo lo que sobresale de lo que
tiene alrededor. Así, entorno y luces juntos iluminan lo mismo que el panorama entero.
"""

import numpy as np

from . import esfera, optica


def mas_fuerte(imagen, radio):
    """Dirección en la que un círculo de `radio` grados reúne más luz."""
    luz = (imagen @ esfera.LUMINANCIA)[..., None]
    a = np.radians(radio)
    suma = optica.esparcir(luz, lambda angulo: (angulo < a).astype(np.float32), a)[..., 0]
    j, i = np.unravel_index(suma.argmax(), suma.shape)
    return esfera.direccion(esfera.azimutes(suma.shape[1])[i], esfera.elevaciones(suma.shape[0])[j])


def sacar(imagen, centro, radio):
    """Quita la luz que hay a menos de `radio` grados de `centro`. Cambia `imagen` y devuelve la luz.

    Lo que queda en su lugar es, como mucho, tan claro como el anillo de alrededor.
    """
    alto, ancho = imagen.shape[:2]
    a = np.radians(radio)
    d = esfera.direcciones(alto, ancho)
    angulo = np.arccos(np.clip(d @ np.asarray(centro, np.float32), -1, 1))
    anillo, dentro = (angulo >= a) & (angulo < 1.5 * a), angulo < a
    tope = np.median(imagen[anillo], 0)
    sobra = np.maximum(imagen[dentro] - tope, 0).astype(np.float64)
    sobra *= np.broadcast_to(esfera.angulos_solidos(alto, ancho)[:, None], (alto, ancho))[dentro][:, None]
    imagen[dentro] = np.minimum(imagen[dentro], tope)
    # Vector de luz de cada canal: su producto por una normal es la irradiancia de esa cara.
    vector = d[dentro].T.astype(np.float64) @ sobra
    direccion = vector @ esfera.LUMINANCIA
    direccion /= np.linalg.norm(direccion)
    desvio = np.arccos(np.clip(d[dentro] @ direccion, -1, 1))
    peso = sobra @ esfera.LUMINANCIA
    return {
        "direccion": direccion,
        "color": direccion @ vector,
        # Radio de un disco uniforme igual de disperso.
        "radio": np.sqrt(2 * (desvio**2 * peso).sum() / peso.sum()),
    }


def entorno(panorama):
    """El panorama a la cuarta parte. Un filtro triangular evita que una farola se pierda entre dos píxeles."""
    alto, ancho = panorama.shape[:2]
    pesos = esfera.angulos_solidos(alto, ancho)[:, None, None]
    suma = esfera.reducir((panorama * pesos).astype(np.float32), 2)
    suma = (np.roll(suma, 1, 1) + 2 * suma + np.roll(suma, -1, 1)) / 4
    borde = np.concatenate([suma[:1], suma, suma[-1:]])
    suma = esfera.reducir((borde[:-2] + 2 * borde[1:-1] + borde[2:]) / 4, 2)
    return suma / esfera.reducir(np.broadcast_to(pesos, (alto, ancho, 1)).astype(np.float32), 4)


def aportacion(luz, normal):
    """Irradiancia que da una luz a una superficie."""
    return luz["color"] * max(float(luz["direccion"] @ np.asarray(normal, float)), 0)
