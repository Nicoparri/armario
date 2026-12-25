"""Letras y dibujos impresos o bordados: de una fuente libre o de un contorno a la lámina de tela en la que van.

Las fuentes están en ropa/fuentes/, con su licencia. Todo va como se ve la prenda de frente: la x crece hacia la derecha
de quien la mira, también en la espalda.
"""

from dataclasses import dataclass
from pathlib import Path

import bpy
import numpy as np
from cabeza.geometria import dibujar, escalon
from cabeza.imagen import a_lineal
from mathutils.geometry import tessellate_polygon

from .tramas import PERIODO, Lamina

FUENTES = Path(__file__).resolve().parent / "fuentes"
FINURA = 4  # muestras por píxel, a lo ancho y a lo alto, en el borde de las letras


def renglon(texto, fuente, desde, hasta, base):
    """Las letras de una línea, que ocupan de una x a otra con el pie a la altura `base`: puntos y triángulos."""
    letras = bpy.data.curves.new("rotulo", "FONT")
    letras.body, letras.resolution_u = texto, 8
    letras.font = bpy.data.fonts.load(str(FUENTES / fuente), check_existing=True)
    objeto = bpy.data.objects.new("rotulo", letras)
    malla = bpy.data.meshes.new_from_object(objeto)
    malla.calc_loop_triangles()
    p = np.array([v.co[:2] for v in malla.vertices])
    caras = np.array([t.vertices for t in malla.loop_triangles])
    for lista, cosa in ((bpy.data.objects, objeto), (bpy.data.curves, letras), (bpy.data.meshes, malla)):
        lista.remove(cosa)
    return (p - [p[:, 0].min(), 0]) * (hasta - desde) / np.ptp(p[:, 0]) + [desde, base], caras


def macizo(contornos):
    """El interior de un contorno; los que le siguen son sus huecos."""
    puntos = np.concatenate(contornos)
    return puntos, np.array(tessellate_polygon([[(*p, 0) for p in c] for c in contornos]))


@dataclass
class Estampado:
    """Un trozo de tela con algo dibujado: sustituye a la lisa en las caras que caen enteras dentro de su caja.

    `caja` son sus x y sus alturas, como se ve. Empieza en un múltiplo de la loseta para que las dos telas casen. Con
    `relieve` lleva el suyo, como un bordado; si no, sigue el de la tela.
    """

    panel: str
    caja: tuple
    lamina: Lamina = None
    relieve: bool = False

    @classmethod
    def en(cls, panel, trama, menor, mayor, por_metro, relieve=False):
        """El que encierra dos esquinas, con sitio alrededor para que ninguna cara a medias se quede sin dibujo."""
        x0, y0 = (np.floor((np.asarray(menor) - 0.009) / PERIODO) * PERIODO).tolist()
        x1, y1 = (np.ceil((np.asarray(mayor) + 0.009) / PERIODO) * PERIODO).tolist()
        ancho, alto = x1 - x0, y1 - y0
        lamina = Lamina(trama, ancho, alto, round(ancho * por_metro), round(alto * por_metro))
        return cls(panel, (x0, x1, y0, y1), lamina, relieve)

    def lugar(self, plano):
        """Lugar en la lámina de unos puntos del patrón, de 0 a 1."""
        x0, x1, y0, y1 = self.caja
        x = plano[..., 0] * (-1 if self.panel == "detras" else 1)
        return np.stack([(x - x0) / (x1 - x0), (plano[..., 1] - y0) / (y1 - y0)], -1)

    def tiene(self, panel, plano):
        uv = self.lugar(plano)
        return (panel == self.panel) & ((uv >= 0) & (uv <= 1)).all((1, 2))

    def cubre(self, puntos, caras):
        """Qué parte de cada píxel tapa un dibujo."""
        filas, columnas = self.lamina.h.shape
        x0, x1, y0, y1 = self.caja
        xy = np.c_[(puntos[:, 0] - x0) / (x1 - x0) * columnas, (y1 - puntos[:, 1]) / (y1 - y0) * filas] * FINURA - 0.5
        cual = dibujar(xy, np.zeros(len(xy)), caras, columnas * FINURA, filas * FINURA)[0]
        lleno = (np.reshape(cual, (filas, FINURA, columnas, FINURA)) >= 0).mean((1, 3))
        return lleno

    def imprimir(self, puntos, caras, color):
        """Tinta puesta sobre la tela: tapa el color, pero deja ver el punto, y en el fondo de los surcos falta."""
        lamina = self.lamina
        hondo = escalon(lamina.h, *np.percentile(lamina.h, (2, 45)))
        cubre = (self.cubre(puntos, caras) * (0.80 + 0.20 * hondo))[..., None]
        tinta = a_lineal(np.array(color) / 255) * (0.86 + 0.14 * hondo)[..., None]
        lamina.color += (tinta - lamina.color) * cubre

    # --- Bordados. Solo en los que llevan su propio relieve.

    def _cerca(self, linea, margen):
        """Los píxeles que quedan a menos de `margen` de una línea, con su distancia a ella y el camino recorrido."""
        lamina, (x0, _, y0, _) = self.lamina, self.caja
        linea = np.asarray(linea, float)
        a, b = linea.min(0) - margen - [x0, y0], linea.max(0) + margen - [x0, y0]
        columnas = np.flatnonzero((lamina.x[0] > a[0]) & (lamina.x[0] < b[0]))
        filas = np.flatnonzero((lamina.y[:, 0] > a[1]) & (lamina.y[:, 0] < b[1]))
        zona = np.s_[filas[0] : filas[-1] + 1, columnas[0] : columnas[-1] + 1]
        p = np.stack([lamina.x[zona] + x0, lamina.y[zona] + y0], -1)
        lejos, s = np.full(p.shape[:2], np.inf), np.zeros(p.shape[:2])
        hecho = 0
        for q, r in zip(linea[:-1], linea[1:]):
            largo = max(np.linalg.norm(r - q), 1e-9)
            t = np.clip((p - q) @ (r - q) / largo**2, 0, 1)
            d = np.linalg.norm(p - q - t[..., None] * (r - q), axis=-1)
            s, lejos, hecho = np.where(d < lejos, hecho + t * largo, s), np.minimum(d, lejos), hecho + largo
        return zona, lejos, s

    def aplicar(self, contornos, tela, borde, ancho=0.0026, alto=0.0011):
        """Una letra recortada de otra `tela` y cosida por su contorno con una cadeneta de hilo `borde` (sRGB)."""
        lamina = self.lamina
        dentro = self.cubre(*macizo(contornos))
        h, color = tela(lamina.x, lamina.y)
        lamina.h += dentro * (alto + h - lamina.h)
        lamina.color += (color - lamina.color) * dentro[..., None]
        hilo = a_lineal(np.array(borde) / 255)
        for contorno in contornos:
            zona, lejos, s = self._cerca(np.r_[contorno, contorno[:1]], 0.006)
            t = np.clip(lejos / (ancho / 2), 0, 1.2)
            cubre = np.clip((1.06 - t) / 0.12, 0, 1)
            # Cada eslabón son dos hebras que se abren y se cierran sobre el siguiente.
            eslabon = (s / 0.0021 + 0.30 * t) % 1
            hebra = 0.5 + 0.5 * np.cos(2 * np.pi * (eslabon - 0.5))
            lomo = np.sqrt(np.clip(1 - t**2, 0, 1)) * (0.62 + 0.38 * hebra)
            sombra = np.exp(-((np.maximum(lejos - ancho / 2, 0) / 0.0011) ** 2)) * (1 - cubre)
            lamina.color[zona] *= (1 - 0.38 * sombra)[..., None]
            lamina.color[zona] += (hilo * (0.50 + 0.62 * lomo)[..., None] - lamina.color[zona]) * cubre[..., None]
            lamina.h[zona] = np.maximum(lamina.h[zona], cubre * (alto * 0.75 + 0.0011 * lomo))

    def bordar(self, linea, hilo, ancho=0.0019, alto=0.0009):
        """Un trazo de letra ligada: hebras muy juntas que lo cruzan en diagonal."""
        lamina, tinta = self.lamina, a_lineal(np.array(hilo) / 255)
        zona, lejos, s = self._cerca(linea, 0.005)
        t = np.clip(lejos / (ancho / 2), 0, 1.3)
        cubre = np.clip((1.08 - t) / 0.16, 0, 1)
        hebra = 0.5 + 0.5 * np.cos(2 * np.pi * (s / 0.00055 + 0.5 * t))
        lomo = np.sqrt(np.clip(1 - t**2, 0, 1)) * (0.72 + 0.28 * hebra)
        sombra = np.exp(-((np.maximum(lejos - ancho / 2, 0) / 0.0008) ** 2)) * (1 - cubre)
        lamina.color[zona] *= (1 - 0.30 * sombra)[..., None]
        lamina.color[zona] += (tinta * (0.5 + 0.6 * lomo)[..., None] - lamina.color[zona]) * cubre[..., None]
        lamina.h[zona] = np.maximum(lamina.h[zona], cubre * alto * (0.3 + 0.7 * lomo))
