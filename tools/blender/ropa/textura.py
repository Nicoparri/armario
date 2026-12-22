"""Lienzo de la prenda: reparto de los paneles en la textura y dibujo sobre ellos."""

import numpy as np
from cabeza.geometria import dibujar
from cabeza.imagen import con_margen, desenfocar

from .patron import dentro


class Eje:
    """Reparto de un eje de un panel: las zonas con detalle reciben más píxeles."""

    def __init__(self, desde, hasta, zonas):
        self.x = np.linspace(desde, hasta, 800)
        densidad = np.ones(800)
        for a, b, veces in zonas:
            borde = 0.02
            sube = np.clip((self.x - a + borde) / borde, 0, 1) * np.clip((b + borde - self.x) / borde, 0, 1)
            densidad += (veces - 1) * sube * sube * (3 - 2 * sube)
        paso = self.x[1] - self.x[0]
        self.u = np.r_[0, np.cumsum((densidad[1:] + densidad[:-1]) / 2 * paso)]

    @property
    def largo(self):
        return self.u[-1]


class Atlas:
    """`filas` reparte los paneles, con la caja de cada uno (x0, x1, y0, y1). `zonas`, las de más detalle por eje."""

    MARGEN = 0.006

    def __init__(self, filas, zonas=None, tope=2048):
        self.ejes, self.sitio = {}, {}
        ancho = y = 0
        for fila in filas:
            x = alto = 0
            for k, (x0, x1, y0, y1) in fila.items():
                mas = (zonas or {}).get(k, {})
                m = self.MARGEN
                ejes = Eje(x0 - m, x1 + m, mas.get("x", ())), Eje(y0 - m, y1 + m, mas.get("y", ()))
                self.ejes[k], self.sitio[k] = ejes, (x, y)
                x, alto = x + ejes[0].largo, max(alto, ejes[1].largo)
            ancho, y = max(ancho, x), y + alto
        total = (ancho, y)
        self.escala = (tope - 4) / max(total)
        self.ancho, self.alto = (int(np.ceil(t * self.escala / 4)) * 4 for t in total)

    def pixeles(self, panel, plano):
        """Lugar de cada punto en la textura, en píxeles y con la fila 0 arriba."""
        (ex, ey), (x, y) = self.ejes[panel], self.sitio[panel]
        u = x + np.interp(plano[..., 0], ex.x, ex.u)
        v = y + ey.largo - np.interp(plano[..., 1], ey.x, ey.u)
        return np.stack([u, v], -1) * self.escala

    def uv(self, paneles, plano):
        salida = np.empty_like(plano)
        for k in self.ejes:
            suyos = paneles == k
            p = self.pixeles(k, plano[suyos])
            salida[suyos] = np.stack([p[..., 0] / self.ancho, 1 - p[..., 1] / self.alto], -1)
        return salida

    def lugar(self, panel):
        """Recorte de la textura que ocupa un panel, sus puntos en el plano y el tamaño del píxel."""
        (ex, ey), (x, y) = self.ejes[panel], self.sitio[panel]
        c = np.arange(int(x * self.escala), min(int((x + ex.largo) * self.escala) + 1, self.ancho))
        f = np.arange(int(y * self.escala), min(int((y + ey.largo) * self.escala) + 1, self.alto))
        px = np.interp((c + 0.5) / self.escala - x, ex.u, ex.x)
        py = np.interp(ey.largo - ((f + 0.5) / self.escala - y), ey.u, ey.x)
        puntos = np.stack(np.meshgrid(px, py), -1)
        return np.s_[f[0] : f[-1] + 1, c[0] : c[-1] + 1], puntos, 1 / self.escala

    def llevar(self, patron, valor):
        """Un valor por vértice, a toda la textura, a media resolución y ampliado."""
        ancho, alto = self.ancho // 2, self.alto // 2
        esquinas = np.empty((*patron.caras.shape, 2))
        for k in self.ejes:
            suyas = patron.panel == k
            esquinas[suyas] = self.pixeles(k, patron.plano[suyas]) / 2 - 0.5
        orden = np.arange(patron.caras.size).reshape(-1, 3)
        cual, pesos, _ = dibujar(esquinas.reshape(-1, 2), np.zeros(orden.size), orden, ancho, alto)
        lleno = cual >= 0
        imagen = np.ones((alto, ancho, 1), np.float32)
        imagen[lleno, 0] = (valor[patron.caras[cual[lleno]]] * pesos[lleno]).sum(1)
        return con_margen(imagen, lleno, 1.0).repeat(2, 0).repeat(2, 1)


def matizar(imagen, fuerza):
    """Pequeñas diferencias de tono, para que la tela no parezca pintada."""
    azar = np.random.default_rng(1).normal(size=(*imagen.shape[:2], 1)).astype(np.float32)
    for radio, parte in ((1, 0.6), (9, 0.4)):
        mancha = desenfocar(azar, radio)
        imagen *= 1 + fuerza * parte * mancha / mancha.std()
    return imagen


class Lienzo:
    """Un panel de la textura, en color lineal, para pintar en metros sobre el patrón.

    Escribe directamente en `imagen`. Con `espejo` las dos mitades se pintan a la vez: `p` lleva
    la x sin signo.
    """

    def __init__(self, atlas, panel, imagen, espejo=True):
        self.hueco, self.puntos, self.pixel = atlas.lugar(panel)
        self.capa = imagen[self.hueco]
        self.p = np.stack([np.abs(self.puntos[..., 0]), self.puntos[..., 1]], -1) if espejo else self.puntos

    def caja(self, menor, mayor):
        """Recorte del panel entre dos esquinas."""
        filas = np.flatnonzero((self.p[:, 0, 1] >= menor[1]) & (self.p[:, 0, 1] <= mayor[1]))
        columnas = np.flatnonzero((self.p[0, :, 0] >= menor[0]) & (self.p[0, :, 0] <= mayor[0]))
        if not len(filas) or not len(columnas):
            return np.s_[:0, :0]
        return np.s_[filas[0] : filas[-1] + 1, columnas[0] : columnas[-1] + 1]

    def _a_lo_largo(self, linea, margen):
        """Distancia a una línea quebrada, hasta `margen`, y lo recorrido de ella en el punto más cercano."""
        linea, hecho = np.asarray(linea, float), 0
        mejor = np.full(self.p.shape[:2], np.inf, np.float32)
        recorrido = np.zeros(self.p.shape[:2], np.float32)
        for a, b in zip(linea[:-1], linea[1:]):
            zona = self.caja(np.minimum(a, b) - margen, np.maximum(a, b) + margen)
            p, d = self.p[zona], b - a
            largo = np.linalg.norm(d)
            t = np.clip(((p - a) @ d) / max(largo * largo, 1e-12), 0, 1)
            lejos = np.linalg.norm(p - a - t[..., None] * d, axis=-1)
            gana = lejos < mejor[zona]
            mejor[zona][gana], recorrido[zona][gana] = lejos[gana], hecho + t[gana] * largo
            hecho += largo
        return mejor, recorrido

    def rellenar(self, poligono, color):
        """Pinta dentro de un polígono, con el borde suavizado. Devuelve cuánto cubre cada píxel."""
        d, _ = self._a_lo_largo(np.r_[poligono, poligono[:1]], 0.003)
        lado = np.where(dentro(poligono, self.p), 1, -1)
        cubre = np.clip(0.5 + d * lado / self.pixel, 0, 1).astype(np.float32)
        self.capa[:] = self.capa * (1 - cubre[..., None]) + color * cubre[..., None]
        return cubre

    def costura(self, linea, hondo=0.5, puntada=0.0, separada=0.006, tapada=0):
        """Surco de una costura y, si se pide, un pespunte a cada lado."""
        d, recorrido = self._a_lo_largo(linea, 0.01)
        cerca = np.isfinite(d)
        d, recorrido, visto = d[cerca], recorrido[cerca], 1 - np.broadcast_to(tapada, d.shape)[cerca]
        factor = 1 - visto * hondo * np.exp(-((d / max(self.pixel, 0.0011)) ** 2))
        if puntada:
            fila = np.exp(-(((d - separada / 2) / max(self.pixel * 0.7, 0.0005)) ** 2))
            corte = np.clip((np.abs(recorrido % 0.0042 - 0.0021) - 0.0007) / self.pixel, -0.5, 0.5) + 0.5
            factor = factor * (1 + visto * puntada * fila * (2 * corte - 1))
        self.capa[cerca] *= factor[:, None]
