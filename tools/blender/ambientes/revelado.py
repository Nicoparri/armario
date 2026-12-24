"""Del panorama en bruto a la foto: balance de color, resplandor, filtro del cielo y la curva del visor."""

import numpy as np

from . import esfera, optica
from .esfera import LUMINANCIA

PENUMBRA = 0.06  # luminancia a la que el ajuste de las sombras ya solo hace la mitad
ZONA = 7  # grados: tamaño de lo que promedia el filtro del cielo
MARGEN = 1.2  # lo que un canal puede pasar del blanco, por mucha luz que le llegue
CLARO, BLANCO = 0.9, 0.96  # en luz lineal: desde dónde se rebajan los blancos y el más claro que se guarda


def ajuste(balance, saturacion):
    """Matriz que se aplica a la luz antes que nada.

    Como es lineal, el fondo, el suelo y lo que ilumina al avatar reciben la misma gradación.
    """
    gris = np.outer(np.ones(3), LUMINANCIA)
    return ((gris + saturacion * (np.eye(3) - gris)) @ np.diag(balance)).astype(np.float32)


class Revelador:
    """Pasa a la pantalla la foto desenfocada: suma el resplandor, pone los filtros y la curva del visor."""

    def __init__(self, panorama, sitio):
        """`panorama`, en pequeño, tiene ya la exposición y conserva todas sus luces."""
        self.sombras = sitio.sombras
        self.velo = optica.resplandor(panorama, sitio.resplandor)
        self.filtro = filtro_del_cielo(esfera.reducir(panorama, 4), *sitio.cielo)
        self.nitida = 1 - sitio.resplandor * sum(parte for _, parte in optica.VELO)

    def __call__(self, luz, u, v):
        """Color de 0 a 1 de unos puntos del panorama, dada la luz que llega de ellos."""
        luz = np.maximum(luz * self.nitida + esfera.muestrear(self.velo, u, v), 0)
        return a_pantalla(saturar(abrir_sombras(luz * esfera.muestrear(self.filtro, u, v), self.sombras)))


def filtro_del_cielo(imagen, codo, margen):
    """Cuánto se oscurece cada parte de la foto para que lo muy claro no se queme: 1 = nada.

    Hace de filtro degradado. Depende de lo claro que es todo alrededor y no de cada punto: así las nubes,
    las ramas y hasta el sol siguen destacando sobre lo que tienen al lado. No cambia nada donde la
    luminancia media no llega a `codo`; más allá, cuanto menor es `margen`, más aprieta.
    """
    claro = np.log(imagen @ LUMINANCIA + 0.01)[..., None]
    suma = optica.esparcir(
        np.concatenate([claro, np.ones_like(claro)], -1),
        lambda angulo: np.exp(-0.5 * (angulo / np.radians(ZONA)) ** 2),
        np.radians(3 * ZONA),
    )
    media = np.exp(suma[..., :1] / suma[..., 1:])
    sobra = np.maximum(media - codo, 0)
    return (media - sobra + margen * np.log1p(sobra / margen)) / media


def abrir_sombras(luz, ganancia):
    """Aclara y tiñe lo más oscuro de la foto; lo que ya tiene luz se queda igual.

    La curva del visor hunde los negros y con ellos la noche perdería el suelo y el cielo.
    """
    cuanto = 1 / (1 + (luz @ LUMINANCIA / PENUMBRA) ** 2)
    return luz * (1 + (np.asarray(ganancia, np.float32) - 1) * cuanto[..., None])


def saturar(luz):
    """Cada canal se llena por su cuenta, como en un sensor o en la película.

    Así el centro del sol y de las farolas sale blanco y su color queda alrededor. La curva del visor
    conserva el tono y los dejaría de un rosa pálido.
    """
    return np.where(luz > 1, 1 + MARGEN * (1 - np.exp((1 - luz) / MARGEN)), luz)


def neutral(c):
    """`NeutralToneMapping` de three (r187), con la exposición ya aplicada."""
    compresion, desaturacion = 0.8 - 0.04, 0.15
    x = c.min(-1, keepdims=True)
    c = c - np.where(x < 0.08, x - 6.25 * x * x, 0.04)
    pico = c.max(-1, keepdims=True)
    d = 1 - compresion
    nuevo = 1 - d * d / np.maximum(pico + d - compresion, d)
    g = 1 - 1 / (desaturacion * (pico - nuevo) + 1)
    comprimido = c * (nuevo / np.maximum(pico, compresion)) * (1 - g) + nuevo * g
    return np.where(pico < compresion, c, comprimido)


def a_srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def a_pantalla(luz):
    """De luz lineal a los valores de 0 a 1 que se guardan en la imagen.

    El blanco se queda en `BLANCO`: para poner las sombras el visor deshace la curva y, pegados a su
    tope, los fallos de la compresión de la imagen se convertirían en manchas de color.
    """
    foto = neutral(luz)
    pico = foto.max(-1, keepdims=True)
    rebajado = CLARO + (pico - CLARO) * (BLANCO - CLARO) / (1 - CLARO)
    return a_srgb(np.clip(foto * np.where(pico > CLARO, rebajado / np.maximum(pico, CLARO), 1), 0, 1))


def limar(foto):
    """Imagen de 8 bits con los bordes de los círculos suavizados: la curva los recorta y salen dientes.

    Mezcla cada píxel con sus vecinos. En lo demás no se nota, porque ya está desenfocado.
    """
    alto = len(foto)
    salida = np.empty(foto.shape, np.uint8)
    for i in range(0, alto, 256):
        filas = np.clip(np.arange(i - 1, min(i + 256, alto) + 1), 0, alto - 1)
        trozo = foto[filas].astype(np.float32)
        trozo = (trozo[:-2] + 2 * trozo[1:-1] + trozo[2:]) / 4
        trozo = (np.roll(trozo, 1, 1) + 2 * trozo + np.roll(trozo, -1, 1)) / 4
        salida[i : i + 256] = a_8_bits(trozo)
    return salida


def a_8_bits(foto):
    return (np.clip(foto, 0, 1) * 255 + 0.5).astype(np.uint8)
