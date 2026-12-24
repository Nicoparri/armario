"""El sitio visto desde la cámara de la app, con las mismas cuentas que hace el telón del visor.

De cada píxel sale un rayo. Se corta con el suelo (y = 0) y con la envolvente, y el panorama se lee en la
dirección que va del punto de captura al primer corte. Todo en metros, con la marca del avatar en el origen.
"""

import numpy as np

from . import esfera

DISTANCIA, ALTURA, MIRA = 4.5, 1.06, 0.9  # vista inicial: lo lejos y lo alta que está la cámara y adónde apunta
FUNDIDO = (0.34, 0.49)  # entre estas distancias a la marca, en lados de `suelo.webp`, se pasa del suelo al fondo


def rayos(azimut, campo, ancho, alto):
    """Lugar de la cámara, girada `azimut` grados alrededor del avatar, y dirección en la que mira cada píxel.

    `campo` es el ángulo que se ve de arriba abajo, en grados.
    """
    giro, medio = np.radians(azimut), np.tan(np.radians(campo) / 2)
    camara = np.array([DISTANCIA * np.sin(giro), ALTURA, DISTANCIA * np.cos(giro)])
    frente = np.array([0, MIRA, 0]) - camara
    frente /= np.linalg.norm(frente)
    derecha = np.array([np.cos(giro), 0, -np.sin(giro)])
    arriba = np.cross(derecha, frente)
    x = ((np.arange(ancho) + 0.5) * 2 - ancho) / alto * medio
    y = (1 - (np.arange(alto) + 0.5) * 2 / alto) * medio
    d = frente + x[None, :, None] * derecha + y[:, None, None] * arriba
    return camara, d / np.linalg.norm(d, axis=-1, keepdims=True)


def salida(origen, d, captura, envolvente):
    """Distancia a la que cada rayo toca la envolvente desde dentro. El suelo va aparte."""
    if envolvente["tipo"] == "esfera":
        o = np.subtract(origen, captura)
        b = d @ o
        return np.sqrt(np.maximum(b * b - o @ o + envolvente["radio"] ** 2, 0)) - b
    with np.errstate(divide="ignore", invalid="ignore"):
        caras = np.where(d < 0, np.array(envolvente["min"]) - origen, np.array(envolvente["max"]) - origen) / d
    caras[..., 1] = np.where(d[..., 1] > 0, caras[..., 1], np.inf)
    return np.nanmin(caras, -1)


def leer_textura(imagen, u, v, repite):
    """Lectura bilineal, como la de la tarjeta gráfica. `repite`: la imagen da la vuelta de lado a lado."""
    alto, ancho = imagen.shape[:2]
    x, y = u * ancho - 0.5, np.clip(v * alto - 0.5, 0, alto - 1.001)
    x = x % ancho if repite else np.clip(x, 0, ancho - 1.001)
    i, j = x.astype(int), y.astype(int)
    fx, fy = (x - i)[..., None], (y - j)[..., None]
    k = (i + 1) % ancho
    arriba = imagen[j, i] * (1 - fx) + imagen[j, k] * fx
    abajo = imagen[j + 1, i] * (1 - fx) + imagen[j + 1, k] * fx
    return arriba * (1 - fy) + abajo * fy


def telon(fondo, suelo, datos, azimut, campo, ancho, alto):
    """Lo que pinta el visor detrás del avatar, a partir de los archivos que lee la app."""
    captura, lado = np.array(datos["captura"], float), datos["suelo"]["lado"]
    camara, d = rayos(azimut, campo, ancho, alto)
    pared = salida(camara, d, captura, datos["envolvente"])
    with np.errstate(divide="ignore"):
        piso = np.where(d[..., 1] < 0, -camara[1] / d[..., 1], np.inf)
    punto = camara + d * np.minimum(pared, piso)[..., None]
    imagen = leer_textura(fondo, *esfera.lugar(_hacia(punto, captura)), True)
    lejos = np.hypot(punto[..., 0], punto[..., 2]) / lado
    t = np.clip((lejos - FUNDIDO[0]) / (FUNDIDO[1] - FUNDIDO[0]), 0, 1)
    cerca = ((piso < pared) * (1 - t * t * (3 - 2 * t)))[..., None]
    return imagen * (1 - cerca) + cerca * leer_textura(suelo, punto[..., 0] / lado + 0.5, punto[..., 2] / lado + 0.5, False)


def salto(fondo, suelo, datos):
    """Niveles (de 0 a 255) que cambia de media el color donde el visor pasa de una textura a la otra."""
    lado = datos["suelo"]["lado"]
    giro, lejos = np.meshgrid(np.arange(720) / 720 * 2 * np.pi, np.linspace(*FUNDIDO, 48) * lado)
    x, z = lejos * np.sin(giro), lejos * np.cos(giro)
    hacia = _hacia(np.stack([x, np.zeros_like(x), z], -1), datos["captura"])
    cambio = leer_textura(suelo, x / lado + 0.5, z / lado + 0.5, False) - leer_textura(fondo, *esfera.lugar(hacia), True)
    # Por zonas de unos 20 cm: el grano fino, que solo tiene la textura del suelo, no es un salto.
    return 255 * np.abs(cambio.reshape(4, 12, 48, 15, 3).mean((1, 3))).mean()


def _hacia(punto, captura):
    d = punto - np.asarray(captura)
    return d / np.linalg.norm(d, axis=-1, keepdims=True)
