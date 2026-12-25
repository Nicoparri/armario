"""Pelo: por dónde nace, cuánto abulta, hacia dónde cae y en qué mechones se reparte.

La línea y el contorno salen de las fotos; el largo, el rizo y el color, de `puntos.json`, y el flequillo, de la capa
`FLEQUILLO`. De la nuca no hay foto: acaba en dos puntas suaves y se desvanece en pelo corto pintado sobre la piel.
Cómo se dibuja y se forma cada mechón está en `mechones.py`.
"""

import math
from collections import namedtuple
from types import SimpleNamespace

import numpy as np
from esqueleto import a_la_app, de_la_app
from glb import Glb
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import mechones as mk
from .geometria import arbol_de, escalon, triangular
from .imagen import a_lineal
from .mechones import LLENOS, RALOS, SUELTOS, campo, punto, unitario

FRENTE = -0.075  # por delante de este plano manda el nacimiento del pelo de la frente
SOLAPE = 0.02  # el pelo de arriba baja un poco del borde de la gorra, para tapar la unión
CLARO = 0.15  # cuánto se oscurece el atlas, para que el tinte de cada vértice quepa entre 0 y 1
CUBIERTA = 0.2  # por debajo de esta parte del grosor no se distinguen mechones
BORDE = 0.012  # metros desde donde nace el pelo hasta donde empieza lo macizo: antes, la piel se ve entre pelos cortos
TOLERANCIA = 0.0004  # metros que se puede apartar un mechón de su curva, para gastar menos triángulos
GIRO = 30  # grados que dobla como mucho una tira en un cuadro: con más, un rizo acabaría en pico
REPARTO = 200  # de dónde parte el azar: con otro número, el mismo corte saldría peinado de otra forma
DOBLA = 0.010, 0.018  # metros en los que un mechón cambia de rumbo, y los que caen por la frente, que se ven enteros
TUMBA = 0.40  # parte de su largo que pueden separarse de la piel los que se cortan en el borde: si no, saldrían de punta

# Grosor del pelo donde no lo enseñan las fotos: hacia dónde mira la piel (de lado y hacia atrás), altura sobre
# los ojos y milímetros. Va pegado junto a las orejas y es cada vez más corto hacia la nuca.
GROSORES = (
    (1.0, 0.0, 0.050, 20), (1.0, 0.0, 0.036, 12), (1.0, 0.0, 0.018, 6), (1.0, 0.0, -0.010, 4),
    (0.8, 0.6, 0.034, 16), (0.8, 0.6, 0.014, 9), (0.8, 0.6, -0.012, 7), (0.8, 0.6, -0.040, 6),
    (0.55, 0.84, -0.035, 17), (0.55, 0.84, -0.055, 10), (0.55, 0.84, -0.075, 6),
    (0.0, 1.0, -0.018, 25), (0.0, 1.0, -0.035, 20), (0.0, 1.0, -0.050, 14), (0.0, 1.0, -0.065, 9), (0.0, 1.0, -0.080, 6),
)

# Capas de mechones, de dentro afuera. Las parejas van del borde del pelo, donde está recortado, a su interior.
# `largo`, `rizo` y `onda` son partes de lo que dice `puntos.json`; `alto`, del grosor del pelo; `salida`, grados.
Capa = namedtuple(
    "Capa", "separacion largo alto salida mechones angulos ancho radio rizo onda abre desvio columnas tramos"
)
CAPAS = {
    "interior": Capa(
        0.0120, (0.21, 0.83), 0.62, (10, 35), 2, (-0.6, 0.6), 1.5, (0.0009, 0.0024), (0.10, 0.48), (0.48, 0.92),
        0.0040, 0.35, [*LLENOS], 10,
    ),
    "exterior": Capa(
        0.0150, (0.22, 1.03), 0.86, (10, 45), 4, (-0.6, 0.6), 1.5, (0.0008, 0.0022), (0.10, 0.81), (0.48, 1.12),
        0.0055, 0.35, [*LLENOS, *RALOS], 15,
    ),
    "sueltos": Capa(
        0.0125, (0.24, 1.03), 0.95, (12, 50), 2, (0.0,), 2.0, (0.0009, 0.0026), (0.10, 0.95), (0.52, 1.20),
        0.0085, 0.50, [*SUELTOS], 14,
    ),
}
PARCHE = CAPAS["exterior"]._replace(mechones=1, ancho=1.9)  # para los huecos que dejan entre todas
# Los que caen sueltos por la frente: finos, ondulados y pegados a ella.
FLEQUILLO = Capa(
    0.0085, (1.25, 1.25), 0.50, (28, 28), 3, (-0.4, 0.4), 1.5, (0.0015, 0.0015), (0.80, 0.80), (0.95, 0.95),
    0.0045, 0.70, [*LLENOS, *RALOS], 16,
)


def tono_del_pelo(estilo):
    """Color lineal del pelo, casi gris: en la app los tonos muy oscuros ganan color y se vería anaranjado."""
    tono = a_lineal(np.array(estilo["color_base"]))
    return (tono + (tono.mean() - tono) * 0.66) * 1.15


def unir(trozos):
    """Varios trozos de pelo en uno."""
    saltos = np.cumsum([0, *(len(t["v"]) for t in trozos)])
    todo = {k: np.concatenate([t[k] for t in trozos]) for k in trozos[0]}
    todo["cuadros"] = np.concatenate([t["cuadros"] + salto for t, salto in zip(trozos, saltos)])
    return SimpleNamespace(**todo)


class Nacimiento:
    """Por dónde nace el pelo, que es la línea marcada en la foto de perfil y la de la frente, y hacia dónde cae.

    `ojos` es la altura desde la que se mide todo y `frente`, lo que queda por encima la línea de la frente.
    """

    def __init__(self, malla, pixeles, camara, ojos, frente):
        self.ojos, self.frente, self.remolino = ojos, frente, np.array([0.010, 0.030, ojos + 0.087])
        arbol = BVHTree.FromPolygons(malla.v.tolist(), malla.triangulos.tolist())
        linea = np.array([self._en_la_cabeza(arbol, camara, p) for p in pixeles])[:, 1:]
        # Va de la nuca a la frente y sigue recta hacia delante, para medir también el flequillo.
        self.linea = np.r_[linea, [linea[-1] - [0.15, 0]]]

    @staticmethod
    def _en_la_cabeza(arbol, camara, pixel):
        origen, rayo = camara.posicion, camara.rayo(pixel)
        choque = arbol.ray_cast(Vector(origen), Vector(rayo))[0]
        if choque is None:
            return origen + rayo * ((-0.05 - origen[0]) / rayo[0])
        return np.array(choque)

    def de_perfil(self, p):
        """Distancia con signo a la línea de la foto, vista de lado: positiva donde hay pelo."""
        a, b = self.linea[:-1], self.linea[1:]
        q = p[..., None, 1:]
        t = np.clip(((q - a) * (b - a)).sum(-1) / ((b - a) ** 2).sum(-1), 0, 1)[..., None]
        d = np.linalg.norm(q - a - t * (b - a), axis=-1)
        k = d.argmin(-1)
        tramo, v = (b - a)[k], p[..., 1:] - a[k]
        lado = tramo[..., 1] * v[..., 0] - tramo[..., 0] * v[..., 1]
        return np.take_along_axis(d, k[..., None], -1)[..., 0] * np.sign(lado)

    def por_delante(self, p):
        """Distancia con signo al borde del pelo de la frente."""
        return p[..., 2] - self.ojos - self.frente + 0.012 * (p[..., 0] / 0.05) ** 2

    def por_detras(self, p):
        """La de los lados y la nuca, con sus dos puntas."""
        x = np.abs(p[..., 0])
        puntas = 0.007 * np.exp(-((x / 0.016) ** 2)) - 0.002 * np.exp(-(((x - 0.032) / 0.012) ** 2))
        return self.de_perfil(p) - escalon(p[..., 1], -0.005, 0.015) * puntas

    def __call__(self, p):
        """Distancia con signo al borde del pelo."""
        return np.where(p[..., 1] < FRENTE, self.por_delante(p), self.por_detras(p))

    def rumbo(self, p, n):
        """Hacia dónde cae el pelo: del remolino de la coronilla hacia fuera, y en la nuca, abajo y al centro."""
        d = p - self.remolino
        d = d - punto(d, n) * n
        r = np.linalg.norm(d, axis=-1, keepdims=True)
        radial = d / (r + 1e-6)
        giro = 0.9 * np.exp(-((r / 0.028) ** 2))
        radial = radial * np.cos(giro) + np.cross(n, radial) * np.sin(giro)
        x, y, z = p[..., :1], p[..., 1:2], p[..., 2:] - self.ojos
        atras = escalon(y, -0.035, 0.012)
        baja = escalon(r, 0.015, 0.065) * atras
        nuca = 1 - escalon(z, -0.045, 0.0)
        lado = escalon(np.abs(x), 0.035, 0.07)
        cae = np.concatenate([-x / 0.045 * 0.30 * nuca, 0.30 * lado, -np.ones_like(r)], -1)
        f = radial * (1 - 0.75 * baja) + cae * baja
        f = f + (1 - atras) * lado * (1 - escalon(z, 0.06, 0.10)) * [0, -0.15, -0.45]
        frente = escalon(-y, 0.080, 0.120) * (1 - lado * 0.5)
        # Sobre la frente cae hacia delante, y en las sienes, además, hacia abajo.
        f = f * (1 - 0.8 * frente) + frente * np.concatenate([x * 5, -np.ones_like(x), -0.45 - 0.8 * lado], -1)
        return unitario(f - punto(f, n) * n)


class Peinado:
    """`piezas` son mi cabeza y el cuello del maniquí, en el que se apoya el pelo de la nuca."""

    def __init__(self, nacimiento, piezas, orejas, marcas, camaras):
        self.nace, self.orejas, self.estilo = nacimiento, orejas, marcas["peinado"]
        self.ojos, self.rumbo, self.remolino = ojos, *_ = nacimiento.ojos, nacimiento.rumbo, nacimiento.remolino
        self._apoyar(piezas)
        self.piel = mk.Apoyo(self.v, triangular(self.cuadros), [-0.135, -0.225, ojos - 0.125], [0.135, 0.11, ojos + 0.195])
        self.viento, self.fase, self.sentido, self.vuelo = (
            campo(21, 0.055), campo(22, 0.045, 2), campo(23, 0.050), campo(24, 0.045)
        )
        self._medir_grosores(marcas, camaras)
        self._medir_silueta()

    # --- la cabeza -------------------------------------------------------------------------

    def _apoyar(self, piezas):
        """La piel sin orejas ni cara: en ellas no se apoya el pelo."""
        self.v, self.n = piezas.v, piezas.n
        cuadros = piezas.cuadros[np.isin(piezas.zona, ["cabeza", "cuello"])]
        usados, arbol = np.unique(cuadros), arbol_de(self.orejas)
        oreja = np.zeros(len(self.v), bool)
        oreja[usados] = [arbol.find(p)[2] < 0.0045 for p in self.v[usados]]
        y, z = self.v[cuadros][..., 1], self.v[cuadros][..., 2]
        fuera = (y.max(1) < -0.10) & (z.min(1) < self.ojos + 0.03)
        self.cuadros = cuadros[~oreja[cuadros].any(1) & ~fuera]

    def _medir_grosores(self, marcas, camaras):
        """Grosor del pelo en el contorno de las fotos, según hacia dónde mira la piel y su altura."""

        def contorno(foto, eje, donde):
            origen, rayos = camaras[foto].posicion, np.array([camaras[foto].rayo(p) for p in marcas[foto]["pelo"]])
            return origen + rayos * ((donde - origen[eje]) / rayos[:, eje])[:, None]

        perfil, frente = contorno("perfil", 0, 0.0), contorno("frente", 1, -0.03)
        # Por debajo mandan la postura del cuello y las orejas.
        frente = frente[(np.abs(frente[:, 0]) > 0.08) & (frente[:, 2] > self.ojos + 0.055)]
        visto = np.r_[perfil[perfil[:, 2] > self.ojos], frente]
        d, n = self.piel(visto)
        otros = np.array([(s * x, y, 0, z, g / 1000) for x, y, z, g in GROSORES for s in ((1, -1) if x else (1,))])
        self.rasgos = np.r_[np.c_[n, visto[:, 2] - self.ojos], otros[:, :4]] / [1, 1, 1, 0.055]
        self.grosores = np.r_[d, otros[:, 4]]

    def _medir_silueta(self):
        """Hasta dónde llegan la cara y las orejas a cada altura: alturas y anchos."""
        delante = np.r_[self.v[(self.v[:, 1] < -0.03) & (np.abs(self.v[:, 0]) < 0.1)], self.orejas]
        alturas = np.arange(self.orejas[:, 2].min() - 0.05, self.orejas[:, 2].max(), 0.002)
        cerca = np.abs(delante[:, 2] - alturas[:, None]) < 0.003
        self.silueta = alturas, (np.abs(delante[:, 0]) * cerca).max(1)

    def pisa_la_oreja(self, puntos):
        """Si un mechón pasa por delante de la oreja o asoma por fuera de ella."""
        if np.abs(puntos[:, 0]).max() < 0.055:
            return False
        orejas = self.orejas[self.orejas[:, 0] * puntos[0, 0] > 0]
        d = puntos[:, None] - orejas[None]
        por_fuera = np.abs(puntos[:, None, 0]) > np.abs(orejas[None, :, 0]) - 0.001
        delante = por_fuera & ((d[..., 1:] ** 2).sum(-1) < 0.003**2)
        # Lo que se viera de frente junto a la oreja o por debajo de ella parecería flotar.
        ancho = np.interp(puntos[:, 2], *self.silueta, left=np.inf, right=np.inf)
        margen = np.interp(puntos[:, 2] - self.orejas[:, 2].min(), [-0.008, 0.004], [-0.001, 0.003])
        asoma = np.abs(puntos[:, 0]) > ancho - margen
        return bool(delante.any() or asoma.any())

    def parece_un_peine(self, puntos, sueltos):
        """Mechones de punta: se ven como rayas paralelas."""
        sigue = np.diff(puntos, axis=1)
        sube = punto(unitario(sigue), self.piel(puntos[:, 1:])[1])[..., 0]
        if not sueltos:
            return sube[:, len(sube[0]) // 2 :].mean(1) > 0.8
        return (np.linalg.norm(sigue, axis=-1) * (sube > 0.75)).sum(1) > 0.008

    def lejos_de_la_oreja(self, p, distancia):
        libre = np.ones(len(p), bool)
        for i in np.flatnonzero((np.abs(p[:, 0]) > 0.06) & (p[:, 2] < self.ojos + 0.035)):
            libre[i] = ((self.orejas - p[i]) ** 2).sum(1).min() > distancia**2
        return libre

    def sobre_la_gorra(self, p):
        """Altura sobre el borde de una gorra, que baja de la frente a la nuca."""
        borde = np.interp(p[..., 1], [-0.13, 0.10], [self.ojos + 0.045, self.ojos - 0.005])
        return p[..., 2] - borde

    # --- el peinado ------------------------------------------------------------------------

    def largura(self, p, dentro):
        """De 0, en el borde recortado, a 1. Encima de la frente y de las sienes el pelo es largo desde donde nace."""
        return np.maximum(escalon(dentro, 0.0, 0.036), escalon(-p[..., 1], 0.036, 0.060))

    def altura(self, p, dentro=None):
        """Hasta dónde llega el pelo sobre la piel."""
        dentro = self.nace(p) if dentro is None else dentro
        rasgo = np.concatenate([self.piel(p)[1], (p[..., 2:] - self.ojos) / 0.055], -1)
        w = 1 / (((rasgo[..., None, :] - self.rasgos) ** 2).sum(-1) + 0.02) ** 2
        return (w @ self.grosores) / w.sum(-1) * (0.18 + 0.82 * self.largura(p, dentro))

    def alto_de_la_cubierta(self, p, dentro):
        return 0.0006 + CUBIERTA * self.altura(p, dentro) * escalon(dentro, 0.004, 0.022)

    def zona(self, p, dentro, margen=0.0):
        """Dónde nacen los mechones."""
        return (dentro > np.where(p[..., 1] < FRENTE, 0, 0.002) - margen) & self.lejos_de_la_oreja(p, 0.004)

    def coronilla(self, p):
        """1 en el centro del remolino. Allí los mechones salen a todos lados y se cruzan: si no, quedaría un hueco."""
        return np.exp(-(((p - self.remolino) ** 2).sum(-1)) / 0.026**2)

    @staticmethod
    def de_lado(p):
        """1 de las orejas a la frente: allí el pelo cae sobre un degradado, y se vería lo que se quedara en el borde."""
        return escalon(-p[..., 1], 0.020, 0.040)

    # --- mechones --------------------------------------------------------------------------

    def _sembrar(self, vale, cuantos, azar):
        """Puntos al azar en los triángulos cuyo centro `vale`, y su distancia al borde del pelo."""
        t = triangular(self.cuadros)
        a, b, c = (self.v[t[:, i]] for i in range(3))
        centros = (a + b + c) / 3
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1) * vale(centros, self.nace(centros))
        t, u = azar.choice(len(area), cuantos, p=area / area.sum()), azar.random((cuantos, 2))
        u = np.where(u.sum(1, keepdims=True) > 1, 1 - u, u)
        p = a[t] + (b - a)[t] * u[:, :1] + (c - a)[t] * u[:, 1:]
        return p, self.nace(p)

    def raices(self, separacion, azar):
        """Sitios donde nacen los mechones, más juntos hacia el borde, donde son más finos."""
        p, dentro = self._sembrar(lambda p, d: self.zona(p, d, 0.004), 18_000, azar)
        # Algo adentro: los del mismo borde se quedarían en muñones pegados a la piel. Y de las orejas a la nuca, bajo la
        # cubierta: más abajo se vería de dónde sale cada mechón.
        adentro = 0.007 + (BORDE - 0.007) * escalon(p[:, 1], -0.060, -0.045)
        vale = self.zona(p, dentro) & (dentro > adentro)
        p, dentro = p[vale], dentro[vale]
        radio = separacion * (0.55 + 0.45 * self.largura(p, dentro)) * (1 - 0.4 * self.coronilla(p))
        i = mk.repartir(p, radio, azar)
        return p[i], dentro[i]

    def del_flequillo(self, separacion, azar):
        """Raíces de los mechones que caen por la frente: un poco más atrás de donde empieza el pelo."""
        def franja(p, dentro):
            return (dentro > 0.007) & (dentro < 0.030) & (p[:, 1] < -0.10) & (np.abs(p[:, 0]) < 0.062)

        p, dentro = self._sembrar(franja, 6000, azar)
        vale = franja(p, dentro)
        i = mk.repartir(p[vale], np.full(vale.sum(), separacion), azar)
        return p[vale][i], dentro[vale][i]

    def huecos(self, trozos, azar):
        """Raíces para tapar los sitios por los que no pasa ningún mechón, donde se vería la cubierta."""
        pelo = unir(trozos)
        arbol = BVHTree.FromPolygons(pelo.v.tolist(), pelo.cuadros.tolist())
        p, dentro = self._sembrar(lambda p, d: self.zona(p, d) & (d > np.where(p[:, 1] < -0.10, 0.004, 0.012)), 5000, azar)
        _, n = self.piel(p)
        sale, libre = p + n * self.alto_de_la_cubierta(p, dentro)[:, None], np.zeros(len(p))
        for _ in range(5):
            rayos = unitario(n + azar.normal(0, 0.35, p.shape))
            libre += [arbol.ray_cast(a, b, 0.06)[0] is None for a, b in zip(sale.tolist(), rayos.tolist())]
        p, n = p[libre >= 3], n[libre >= 3]
        i = mk.repartir(p, np.full(len(p), 0.007), azar)
        raiz = p[i] - self.rumbo(p[i], n[i]) * 0.010
        d, n = self.piel(raiz)
        raiz = raiz - n * d[:, None]
        return raiz, self.nace(raiz)

    def guias(self, raiz, largo, alto, salida, desvio, punta, dobla, pasos=24):
        """Recorre todos los mechones a la vez, de la raíz a la punta, a la altura que les toca."""
        _, n = self.piel(raiz)
        c, s = np.cos(desvio)[:, None], np.sin(desvio)[:, None]

        def rumbo(p, n):
            f = self.rumbo(p, n)
            return f * c + np.cross(n, f) * s

        T = unitario(rumbo(raiz, n) * np.cos(salida)[:, None] + n * np.sin(salida)[:, None])
        p, paso = raiz, (largo / pasos)[:, None]
        puntos, fuera = [p], [n]
        for u in np.arange(1, pasos + 1) / pasos:
            d, n = self.piel(p)
            meta = alto * self.altura(p) * mk.tramo(u, [0.0, 0.8, 1.0, 1.0]) * (1 + (punta - 1) * escalon(u, 0.5, 1.0))
            quiere = unitario(rumbo(p, n) + n * np.clip((meta - d) / 0.012, -1.0, 1.3)[:, None])
            T = unitario(T + (quiere - T) * np.minimum(1, paso / dobla))
            p = p + T * paso
            puntos.append(p)
            fuera.append(self.piel(p)[1])
        return np.stack(puntos, 1), np.stack(fuera, 1)

    def recortar(self, puntos, cada_uno, suelto):
        """Parte de cada guía que se puede usar sin que cuelgue por debajo del borde del pelo.

        Cada mechón acaba a una altura, y los vecinos, a alturas parecidas: cortados todos en el borde, este
        sería una línea. `cada_uno` es lo que se aparta de sus vecinos.
        """
        y = puntos[:, 0, 1]
        donde = [-0.15, -0.10, -0.07, -0.045, -0.01, 0.02]
        menos = np.interp(y, donde, [-0.007, -0.004, 0.002, 0.004, 0.012, 0.022])
        mas = np.interp(y, donde, [0.016, 0.012, 0.008, 0.003, 0.005, 0.010])
        cual = np.clip(0.5 + 0.34 * self.fase(puntos[:, 0])[:, 1] + cada_uno, 0, 1)
        cuelga = -self.nace.de_perfil(puntos) > (-menos + (menos + mas * suelto) * cual)[:, None]
        cuelga &= np.arange(puntos.shape[1]) >= np.where(y < -0.085, 9, 4)[:, None]  # sin muñones
        return np.where(cuelga.any(1), cuelga.argmax(1), puntos.shape[1] - 1) / (puntos.shape[1] - 1)

    def capa(self, c, semilla, donde=None):
        """Los mechones de una capa. Nacen en las raíces de `donde` o, si no se dicen, repartidos por la cabeza."""
        e, azar, sueltos = self.estilo, np.random.default_rng(semilla), c.columnas[0] in SUELTOS
        raiz, dentro = donde or self.raices(c.separacion, azar)
        C, lleno, grueso = len(raiz), self.largura(raiz, dentro), self.altura(raiz, dentro)
        entre = lambda par: np.interp(lleno, [0, 1], par)  # noqa: E731
        metros = entre(c.largo) * e["largo"] * azar.uniform(0.82, 1.15, C)
        alto = c.alto * azar.uniform(0.88, 1.10, C)
        desvio = c.desvio * self.viento(raiz)[:, 0] + azar.normal(0, 0.15, C) + azar.normal(0, 1.5, C) * self.coronilla(raiz)
        salida = np.radians(entre(c.salida)) + azar.normal(0, 0.1, C)
        # Por detrás, a la altura de las orejas, algunas puntas se vuelven hacia fuera.
        z = raiz[:, 2] - self.ojos
        vuelan = escalon(raiz[:, 1], -0.01, 0.02) * escalon(z, -0.055, -0.03) * (1 - escalon(z, 0.0, 0.03))
        punta = azar.uniform(0.6, 1.25, C) + 0.9 * vuelan * np.clip(self.vuelo(raiz)[:, 0], 0, 1.2)
        cada_uno, suelto = azar.normal(0, 0.18, C), 1.7 if c is FLEQUILLO else 1.4 if sueltos else 1.0
        for ultima in (False, True):
            puntos, fuera = self.guias(raiz, metros, alto, salida, desvio, punta, DOBLA[c is FLEQUILLO])
            parte = self.recortar(puntos, cada_uno, suelto)
            if not ultima:
                usado = np.linspace(0, 1, puntos.shape[1]) <= parte[:, None]
                separa = np.where(usado, self.piel(puntos)[0], 1e-6).max(1)
                tumba = np.where(parte < 1, np.minimum(1, TUMBA * metros * parte / separa), 1)
                alto, salida = alto * tumba, salida * tumba

        g = np.repeat(np.arange(C), c.mechones)
        M, junto = len(g), c.abre * (0.4 + 0.6 * lleno)[g]
        eje = mk.ondular(puntos, fuera, dict(
            guia=g, a=azar.normal(0, 1, M) * junto, b=azar.normal(0, 0.5, M) * junto,
            parte=parte[g] * azar.uniform(0.80, 1.0, M), metros=metros[g],
            fase=(math.pi * self.fase(raiz)[:, 0])[g] + azar.normal(0, 0.45, M),
            sentido=np.where(self.sentido(raiz)[:, 0] + azar.normal(0, 0.5, C) > 0, 1, -1)[g],
            # Con menos tramos por vuelta, el rizo saldría anguloso.
            onda=np.maximum(
                (entre(c.onda) * e["onda"][0] * azar.uniform(0.8, 1.2, C))[g] * azar.uniform(0.92, 1.08, M),
                6.5 * (metros * parte)[g] / c.tramos,
            ),
            rizo=(entre(c.rizo) * e["rizo"][1] * azar.uniform(0.6, 1.2, C) * np.clip(grueso / 0.03, 0.3, 1.2))[g]
            * azar.uniform(0.8, 1.2, M),
        ), c.tramos)
        d, n = self.piel(eje)
        # Nunca por debajo de la piel; y sobre la frente y las sienes, con sitio para el ancho de las tiras.
        delante = escalon(-raiz[:, 1], 0.065, 0.090)
        minimo = np.minimum(0.004, 0.12 * alto * grueso) + 0.0022 * delante
        minimo = minimo[g, None] * np.minimum(1, np.linspace(0, 5, c.tramos + 1))
        eje = eje + n * np.maximum(minimo - d, 0)[..., None]
        for _ in range(2):
            eje[:, 1:-1] = (eje[:, :-2] + 2 * eje[:, 1:-1] + eje[:, 2:]) / 4
        eje = mk.afinar(eje)
        # Los cortos de delante, más finos y acabados en punta: si no, parecerían brochas.
        corto = delante * (1 - np.clip(metros * parte / 0.030, 0.60, 1))
        radio = (entre(c.radio) * (1 - corto))[g] * azar.uniform(0.75, 1.25, M)
        t = mk.tiras(eje, self.piel(eje)[1], radio, c.angulos, c.ancho, c.columnas, azar)
        if not sueltos:
            afila = azar.random(len(t["mechon"])) < 0.5 * delante[g][t["mechon"]]
            t["columna"] = np.where(afila, azar.choice([*RALOS], len(afila)), t["columna"])
        # Fuera los que se doblan sobre sí mismos, los que se quedan en nada y los que pisan las orejas.
        sigue, basta = np.diff(eje, axis=1), 0.006 + 0.008 * self.de_lado(raiz)
        recto = punto(unitario(sigue[:, :-3]), unitario(sigue[:, 3:]))[..., 0].min(1) > 0.35
        vale = (recto & (np.linalg.norm(sigue, axis=-1).sum(1) > basta[g]))[t["mechon"]]
        vale &= [not self.pisa_la_oreja(p) for p in t["centro"]]
        vale &= ~self.parece_un_peine(t["centro"], sueltos)
        # En el borde de la frente y de las sienes, a los que van de lado se les vería la raíz.
        va, borde = eje[:, -1] - eje[:, 0], (raiz[:, 1] < -0.055) & (dentro < 0.022)
        de_lado = np.abs(punto(va, unitario(np.cross(self.piel(raiz)[1], [0, 0, 1]))[g]))[:, 0]
        vale &= (~borde[g] | (de_lado < -1.2 * va[:, 2]))[t["mechon"]]
        brillo = azar.lognormal(0, 0.17, M)[t["mechon"]] * azar.lognormal(0, 0.10, len(vale))
        t = {k: x[vale] for k, x in t.items()}

        # En los pelos sueltos y en los que caen por la frente se ven las esquinas.
        cerca = delante[g][t["mechon"]]
        fina = (0.6 if sueltos else 1) * (1 - 0.65 * cerca)
        s, trozo = np.linspace(0, 1, eje.shape[1]), mk.malla_de_tiras(t, azar, TOLERANCIA * fina, GIRO * (1 - 0.5 * cerca))
        # Lo que aún se hunda, fuera de la piel: a medio enterrar se verían trozos sueltos.
        d, n = self.piel(trozo["v"])
        libre = 0.0012 * np.tile(np.repeat(escalon(s, 0.05, 0.25), 2), len(t["mechon"]))
        trozo["v"] += n * np.maximum(libre - d, 0)[:, None]
        tapada, tira = self.sobre_la_gorra(raiz[g][t["mechon"]]) > -SOLAPE, trozo.pop("tira")
        return trozo | {
            # Más oscuro en la raíz y más claro en la punta, que ha visto más sol.
            "brillo": np.repeat(brillo[vale][:, None] * (0.6 + 0.4 * escalon(s, 0, 0.35)) * (1 + 0.25 * s**2), 2, 1).ravel(),
            "tapada": tapada[tira], "orden": self.piel(t["centro"])[0].mean(1)[tira], "fijo": np.zeros(len(tira), bool),
        }

    # --- lo de debajo ----------------------------------------------------------------------

    def _lamina(self, v, n, lado, uv, cuadros, brillo, tapada, orden):
        """Un trozo de superficie con los mismos datos que las tiras."""
        C = len(cuadros)
        return {
            "v": v, "n": n, "lado": lado, "uv": uv, "area": np.zeros(len(v)), "cuadros": cuadros,
            "brillo": np.full(len(v), brillo), "tapada": np.full(C, tapada), "orden": np.full(C, orden),
            "fijo": np.ones(C, bool),
        }

    def cubierta(self, tapada, azar):
        """El pelo que hay entre la piel y los mechones: cada cuadro lleva un trozo del dibujo, según cae.

        La parte que se queda al ponerse una gorra se aplasta contra la cabeza donde esta empieza.
        """
        dentro, sobre = self.nace(self.v), self.sobre_la_gorra(self.v)
        vale = self.zona(self.v, dentro) & (dentro > BORDE)
        medio = sobre[self.cuadros].mean(1)
        cuadros = self.cuadros[vale[self.cuadros].all(1) & ((medio > -SOLAPE - 0.012) if tapada else (medio < 0.01))]
        alto = self.alto_de_la_cubierta(self.v, dentro)
        if not tapada:
            alto = alto * (0.1 + 0.9 * escalon(-sobre, 0.002, SOLAPE + 0.01))
        p, n = (self.v + self.n * alto[:, None])[cuadros], self.n[cuadros]
        centro, m = p.mean(1), unitario(n.mean(1))
        f = self.rumbo(self.v[cuadros].mean(1), m)
        lado, d = np.cross(m, f), p - centro[:, None]
        x, y = (d * lado[:, None]).sum(-1) / 0.012, (d * f[:, None]).sum(-1) / 0.050
        columna, sitio = azar.choice(LLENOS, len(p))[:, None], azar.uniform(0.2, 0.55, len(p))[:, None]
        uv = np.stack([(columna + 0.5 + np.clip(x, -0.2, 0.2)) / mk.COLUMNAS, 1 - (sitio + y) * mk.LARGO / mk.ALTO], -1)
        return self._lamina(
            p.reshape(-1, 3), n.reshape(-1, 3), np.repeat(lado, 4, 0), uv.reshape(-1, 2),
            np.arange(len(p) * 4).reshape(-1, 4), 0.42, tapada, -1.0,
        )

    def _en_el_dibujo(self, p, dentro=None):
        """Sitio de un punto en el dibujo de la nuca: su giro alrededor del cuello y su distancia al borde."""
        giro = np.arctan2(p[..., 0], p[..., 1] + 0.045) / math.radians(210)
        return 0.5 + giro, np.clip((0.018 - (self.nace(p) if dentro is None else dentro)) / 0.036, 0.02, 0.99)

    def degradado(self):
        """La piel del borde de atrás, apenas levantada: lleva pintado el pelo más corto."""
        dentro = self.nace(self.v)
        vale = (self.v[:, 1] > -0.046) & (dentro < 0.030)
        cuadros = self.cuadros[vale[self.cuadros].all(1) & (dentro[self.cuadros].max(1) > -0.018)]
        usados, cuadros = np.unique(cuadros, return_inverse=True)
        v, n = self.v[usados], self.n[usados]
        x, y = self._en_el_dibujo(v, dentro[usados])
        filas = mk.NUCA.stop - mk.NUCA.start
        uv = np.c_[x, 1 - (mk.NUCA.start + y * filas) / mk.ALTO]
        lado = np.cross(n, self.rumbo(v, n))
        return self._lamina(v + n * 0.0004, n, lado, uv, cuadros.reshape(-1, 4), 0.5, False, -2.0)

    def atlas(self):
        """Color y opacidad de los mechones y, debajo, del pelo corto de la nuca, cada vez más ralo."""
        color, opaco = mk.atlas()
        azar, (alto, ancho) = np.random.default_rng(5), opaco[mk.NUCA].shape
        p, dentro = self._sembrar(lambda _, d: np.abs(d) < 0.022, 46_000, azar)
        queda = (azar.random(len(p)) < 0.006 + 0.994 * escalon(dentro, -0.013, 0.008) ** 2) & (p[:, 1] > -0.055)
        p, dentro = p[queda], dentro[queda]
        _, n = self.piel(p)
        f, gira = self.rumbo(p, n), azar.normal(0, 0.30, (len(p), 1))
        f = f * np.cos(gira) + np.cross(n, f) * np.sin(gira)
        largo = azar.uniform(0.0030, 0.0065, len(p)) * (0.6 + 0.6 * escalon(dentro, -0.012, 0.006))
        curva = np.cross(n, f) * azar.normal(0, 0.35, (len(p), 1))
        s = np.linspace(0, 1, 5)[None, :, None]
        linea = p[:, None] + (f[:, None] * s + curva[:, None] * s**2) * largo[:, None, None]
        d, m = self.piel(linea)
        x, y = self._en_el_dibujo(linea - m * d[..., None])
        pelos = np.zeros((alto, ancho), np.float32)
        mk.trazar(
            pelos, x * ancho - 0.5, y * alto - 0.5, azar.uniform(0.30, 0.65, len(p)),
            azar.uniform(0.5, 1.0, len(p)) * (0.35 + 0.6 * escalon(dentro, -0.010, 0.004)),
        )
        d = 0.018 - (np.arange(alto) + 0.5) / alto * 0.036
        sombra = 0.35 * escalon(d, -0.009, 0.006) + 0.65 * escalon(d, 0.003, 0.016)
        # La app pinta macizo lo que pasa de 0.6: de los pelillos, tan finos, solo saldrían puntos negros.
        techo = 0.57 + 0.43 * escalon(d, BORDE - 0.001, BORDE + 0.004)
        opaco[mk.NUCA] = np.minimum(1 - (1 - pelos) * (1 - sombra[:, None]), techo[:, None])
        opaco[mk.NUCA.stop - 4 :] = 0
        color[mk.NUCA] = (0.40 + 0.25 * pelos)[..., None]
        return color * CLARO, opaco

    # --- todo junto ------------------------------------------------------------------------

    def peinar(self):
        """Todo el pelo, con la luz que llega a cada punto y sin lo que no se vería."""
        azar = np.random.default_rng(3)
        capas = [self.capa(c, REPARTO + i + 1) for i, c in enumerate(CAPAS.values())]
        capas.append(self.capa(PARCHE, REPARTO + 9, self.huecos(capas[:2], azar)))
        capas.append(self.capa(FLEQUILLO, REPARTO + 10, self.del_flequillo(FLEQUILLO.separacion, azar)))
        p = unir([self.degradado(), self.cubierta(False, azar), self.cubierta(True, azar), *capas])
        luz = mk.luz_entre_el_pelo(p.v, p.area, p.n, self.piel)
        p.tinte = (p.brillo * (0.19 + 0.81 * luz**0.8))[:, None] * tono_del_pelo(self.estilo) * 2.6 / CLARO
        p.luz = np.clip(luz * 1.6, 0, 1)
        hondo = self.piel(p.v)[0] - self.alto_de_la_cubierta(p.v, self.nace(p.v))
        hondo, medio = hondo[p.cuadros].max(1), p.v[p.cuadros].mean(1)
        ve = p.fijo | (luz[p.cuadros].max(1) > 0.02) & (hondo > -0.001)
        # Delante, el borde se ve por debajo: allí se notaría una tira cortada, aunque no le dé la luz.
        ve |= (medio[:, 1] < -0.06) & (self.nace(medio) < 0.024) & (hondo > -0.004)
        # De dentro afuera: así se mezclan bien las puntas transparentes.
        orden = np.flatnonzero(ve)[np.argsort(p.orden[ve], kind="stable")]
        p.cuadros, p.tapada = p.cuadros[orden], p.tapada[orden]
        return p


def acabar(ruta, pelo, material="pelo"):
    """Escribe en los mechones lo que Blender solo sabe poner en todo el objeto, y aligera el archivo.

    Cada vértice lleva su tinte, la dirección que cruza los pelos, para que el brillo se estire como en un mechón, y la
    luz que le llega, que se lee en una imagen como si fuera otro mapa: el pelo enterrado no brilla.
    """
    archivo, arbol = Glb(ruta), arbol_de(pelo.v)
    gltf = archivo.json
    suyo = next(i for i, m in enumerate(gltf["materials"]) if m["name"] == material)
    for _, _, primitivas in archivo.nodos_con_malla():
        for primitiva in primitivas:
            if primitiva["material"] != suyo:
                continue
            datos = primitiva["attributes"]
            i = [arbol.find(p)[1] for p in de_la_app(archivo.leer(datos["POSITION"]).astype(float))]
            datos["COLOR_0"] = archivo.poner(np.round(np.clip(pelo.tinte[i], 0, 1) * 65535).astype(np.uint16), True)
            mapa = np.c_[0.02 + 0.96 * pelo.luz[i], np.full(len(i), 0.5)]
            datos["TEXCOORD_1"] = archivo.poner(np.round(mapa * 65535).astype(np.uint16), True)
            # Perpendicular a la normal, como pide el formato.
            n = archivo.leer(datos["NORMAL"])
            lado = a_la_app(pelo.lado[i])
            lado = np.c_[unitario(lado - punto(lado, n) * n), np.ones(len(i))]
            datos["TANGENT"] = archivo.poner(np.round(lado * 127).astype(np.int8), True)

    extras = gltf["materials"][suyo]["extensions"]
    extras["KHR_materials_specular"]["specularTexture"]["texCoord"] = 1
    # Un reflejo cálido que no aumenta de refilón: si no, los bordes se verían grises.
    extras["KHR_materials_specular"]["specularColorFactor"] = [6.0, 4.5, 3.4]
    extras["KHR_materials_anisotropy"] = {"anisotropyStrength": 0.7}
    gltf["extensionsUsed"] = sorted({*gltf["extensionsUsed"], "KHR_materials_anisotropy"})
    # Sin repetir la imagen: en sus bordes se mezclarían las raíces con el pelo de la nuca.
    gltf["samplers"].append({"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071})
    textura = gltf["materials"][suyo]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    gltf["textures"][textura]["sampler"] = len(gltf["samplers"]) - 1
    archivo.compactar()
    archivo.guardar(ruta)
