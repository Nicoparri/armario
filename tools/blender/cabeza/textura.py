"""Textura de la piel: proyecta las tres fotos, iguala la luz, las mezcla y rellena lo que falta."""

import numpy as np
from mathutils.kdtree import KDTree

from .geometria import dibujar, escalon
from .imagen import a_lineal, a_srgb, desenfocar, muestrear
from .malla import es_interior

LADO = 2048
ESPEJO = np.array([-1, 1, 1])
OCLUSION = 4  # las sombras de visibilidad se calculan a un cuarto de resolución


class Texeles:
    """Punto de la cabeza y normal que corresponden a cada píxel de la textura."""

    def __init__(self, malla, lado=LADO):
        self.lado = lado
        xy = np.c_[malla.uv[:, 0], 1 - malla.uv[:, 1]] * lado - 0.5
        cual, pesos, _ = dibujar(xy, np.zeros(len(xy)), malla.esquinas, lado, lado)
        self.dentro = cual >= 0
        self.triangulo = cual[self.dentro]
        vertices, w = malla.triangulos[self.triangulo], pesos[self.dentro][..., None]
        self.p = (malla.v[vertices] * w).sum(1)
        n = (malla.n[vertices] * w).sum(1)
        self.n = n / np.linalg.norm(n, axis=1, keepdims=True)

    def imagen(self, valores):
        sale = np.zeros((self.lado, self.lado, *valores.shape[1:]), np.float32)
        sale[self.dentro] = valores
        return sale

    def suavizar(self, valores, peso, radio):
        """Media ponderada en la textura, calculada a un cuarto de resolución."""
        capas = self.imagen(np.c_[valores * peso[:, None], peso])
        capas = capas.reshape(self.lado // 4, 4, self.lado // 4, 4, -1).mean((1, 3))
        fila, columna = np.nonzero(self.dentro)
        capas = desenfocar(capas, radio / 4)
        capas = muestrear(capas, (columna + 0.5) / 4 - 0.5, (fila + 0.5) / 4 - 0.5)
        return capas[:, :-1] / np.maximum(capas[:, -1:], 1e-6)


class Vista:
    """Lo que una foto aporta a cada texel, tal cual o reflejada para el lado que no se ve."""

    def __init__(self, camara, foto, fondo, texeles, reflejada, margen):
        espejo = ESPEJO if reflejada else 1
        p, self.n = texeles.p * espejo, texeles.n * espejo
        pixel, z = camara.proyectar(p)
        mirada = camara.posicion - p
        mirada /= np.linalg.norm(mirada, axis=1, keepdims=True)
        self.coseno = np.clip((mirada * self.n).sum(1), 0, 1)
        alto, ancho = fondo.shape
        i = np.clip((pixel / OCLUSION).round().astype(int), 0, [ancho - 1, alto - 1])
        dentro = (pixel > 2).all(1) & (pixel < np.array(camara.tamano) - 3).all(1)
        self.visible = dentro & (self.coseno > 0) & (z < fondo[i[:, 1], i[:, 0]] + margen)
        self.color = a_lineal(muestrear(foto, pixel[:, 0], pixel[:, 1])).astype(np.float32)


def fondo_de(camara, v, triangulos):
    pixel, z = camara.proyectar(v)
    ancho, alto = camara.tamano
    return dibujar(pixel / OCLUSION, z, triangulos, ancho // OCLUSION + 1, alto // OCLUSION + 1)[2]


def _armonicos(n):
    x, y, z = n.T
    uno = np.ones_like(x)
    return np.stack([uno, x, y, z, x * y, y * z, z * x, x * x - y * y, 3 * z * z - 1], 1)


def quitar_luz(vistas, muestras):
    """Resta la mitad de la luz de cada foto e iguala el tono de todas al de la primera."""
    azar = np.random.default_rng(0)
    objetivo = None
    for vista, zona in zip(vistas, muestras):
        medio = np.median(np.log(vista.color[zona]), 0)
        objetivo = medio if objetivo is None else objetivo
        base = _armonicos(vista.n)
        brillo = np.log(vista.color[zona].mean(1))
        i = azar.choice(len(brillo), min(60_000, len(brillo)), replace=False)
        a = base[zona][i]
        freno = np.diag(np.r_[0, np.full(8, 900.0)])
        luz = base @ np.linalg.solve(a.T @ a + freno, a.T @ (brillo[i] - brillo.mean()))
        luz = np.clip(luz - np.median(luz[zona]), -0.7, 0.7)
        vista.color *= np.exp(-0.5 * luz)[:, None] * np.exp(np.clip(objetivo - medio, -0.5, 0.5))


def mezclar(vistas, pesos, texeles):
    """El tono se funde despacio y el detalle sale de la mejor foto. Devuelve logaritmos."""
    pesos = np.array(pesos, np.float32)
    afilados = pesos**5
    afilados /= np.maximum(afilados.sum(0), 1e-20)
    hay = pesos > 1e-4
    unos = np.ones(pesos.shape[1], np.float32)
    suaves = np.array([texeles.suavizar(w[:, None], unos, 14)[:, 0] * h for w, h in zip(pesos, hay)])
    suaves /= np.maximum(suaves.sum(0), 1e-9)
    total = np.zeros_like(texeles.p)
    for vista, detalle, tono, h in zip(vistas, afilados, suaves, hay):
        color = np.log(np.maximum(vista.color, 1e-3))
        fondo = texeles.suavizar(color, h.astype(np.float32), 18)
        total += tono[:, None] * fondo + detalle[:, None] * (color - fondo)
    return total, pesos.sum(0) > 1e-4


def es_piel(color, minimo=0.10):
    r, g, b = color.T
    return (color.mean(1) > minimo) & (r > g * 1.15) & (g > b * 1.02)


class Piel:
    """Color de la piel en la textura, junto con el tono medio y el color del pelo."""

    def __init__(self, malla, camaras, fotos, zona_oreja, referencias, corte):
        self.texeles = t = Texeles(malla)
        self.referencias = referencias
        self.oreja = zona_oreja[malla.triangulos[t.triangulo]].mean(1) > 0.5
        self.interior = np.tile(es_interior(malla), 2)[t.triangulo]
        x, y, z = t.p.T
        ojos = referencias["ojo_int_der"][2]
        vistas = []
        for nombre, camara in camaras.items():
            fondo = fondo_de(camara, malla.v, malla.triangulos)
            for reflejada in (False, True):
                vista = Vista(camara, fotos[nombre], fondo, t, reflejada, 0.004)
                vista.visible &= (vista.coseno > 0.12) & ~self.interior
                vistas.append(vista)

        cara = (y < -0.06) & (z < ojos + 0.045) & ~self.oreja & ~self.interior
        quitar_luz(vistas, [v.visible & cara & es_piel(v.color) & (v.coseno > 0.4) for v in vistas])
        self.color, self.hay = mezclar(vistas, self._pesos(vistas, x, y, z, ojos), t)
        self._rellenar(corte)

    def _pesos(self, vistas, x, y, z, ojos):
        """El frente manda en los rasgos; el perfil, en las orejas; lo reflejado, solo donde falta."""
        rasgos = (1 - escalon(np.abs(x), 0.050, 0.066)) * (1 - escalon(y, -0.10, -0.075))
        rasgos = rasgos * (z < ojos + 0.2)
        lateral = 1 + 2 * escalon(y, -0.07, -0.03)
        zonas = [
            1 + 30 * rasgos,
            0.002,
            np.where(x < 0.01, 0.7, 0.014),
            np.where(-x < 0.01, 0.7, 0.014),
            np.where(x < -0.02, lateral, 0),
            np.where(-x < -0.02, lateral, 0),
        ]
        pesos = []
        for i, (vista, zona) in enumerate(zip(vistas, zonas)):
            c = vista.coseno
            w = vista.visible * escalon(c, 0.25, 0.6) * c**2 * zona
            en_oreja = vista.visible * np.clip(c, 0.05, 1) if i >= 4 else 0
            pesos.append(np.where(self.oreja, en_oreja, w))
        return pesos

    def _rellenar(self, corte):
        t, r = self.texeles, self.referencias
        x, y, z = t.p.T
        ojos, oreja = r["ojo_int_der"][2], r["oreja_arriba_der"]
        azar = np.random.default_rng(1)
        visto = self.hay
        # El borde de lo que ve cada foto es poco fiable: se descarta.
        seguro = t.imagen(visto[:, None].astype(np.float32))[..., 0] > 0
        for _ in range(3):
            for eje in (0, 1):
                seguro = seguro & np.roll(seguro, 1, eje) & np.roll(seguro, -1, eje)
        hay = seguro[t.dentro]

        color = np.exp(self.color)
        brillo, piel = color.mean(1), es_piel(color, 0.12)
        self.tono = np.median(color[hay & piel & (z < ojos - 0.02) & (y < -0.05) & (np.abs(x) > 0.03)], 0)
        self.pelo = np.median(color[hay & ~piel & (brillo < 0.06) & (z > ojos + 0.03)], 0)

        # Piel que falta: la más cercana. En la oreja no se copia el pelo que la tapa.
        nuca = r["oreja_lobulo_der"][2] - 0.012
        cuero = (((y > oreja[1]) & (z > nuca)) | (z > ojos + 0.075)) & ~self.oreja
        tras_la_oreja = (np.abs(y - oreja[1] - 0.012) < 0.022) & (z < oreja[2] - 0.012) & (z > nuca)
        cuero &= ~tras_la_oreja
        # Con margen, porque alrededor de cada pelo queda su sombra.
        pelos = (hay & self.oreja & (~piel | (brillo < 0.09))).astype(float)
        cerca = t.suavizar(pelos[:, None], self.oreja.astype(float), 6)[:, 0] > 0.15
        tapada = self.oreja & (cerca | ~piel | ~hay)
        hay &= ~tapada
        self._copiar(~hay & ~cuero & ~tapada, hay & (piel | (z > ojos + 0.03)), azar)
        self._copiar(tapada, self.oreja & hay & piel & (brillo > 0.14), azar)
        bajo_pelo = ~hay & cuero
        self.color[bajo_pelo] = np.log(self.pelo) + azar.normal(0, 0.12, (bajo_pelo.sum(), 1))

        # Huecos oscuros: cuencas, boca, fosas nasales y unión de los labios.
        cuenca = (np.abs(z - ojos) < 0.02)[:, None]
        interior = np.log(np.where(cuenca, [0.34, 0.25, 0.23], [0.05, 0.012, 0.01]))
        self.color[self.interior] = interior[self.interior]
        nariz = (np.abs(x) < 0.02) & (np.abs(z - r["subnasal"][2]) < 0.02)
        self.color[~visto & ~cuero & nariz] -= 1.1
        labios = (np.abs(x) < 0.034) & (np.abs(z - r["boca_centro"][2]) < 0.012)
        labios &= ~visto & (y < r["boca_der"][1] + 0.03)
        hondo = escalon(y[labios] - r["boca_centro"][1], 0.002, 0.010)
        self.color[labios] = np.log([0.42, 0.135, 0.12]) - 2.2 * hondo[:, None]

        # Junto al cuello, el tono uniforme que la app da al maniquí.
        punto, normal, _ = corte
        altura = (t.p - punto) @ (np.asarray(normal) / np.linalg.norm(normal))
        liso = ((1 - escalon(altura, 0.0005, 0.009)) * ~cuero)[:, None]
        self.color = self.color * (1 - liso) + np.log(self.tono) * liso

    def _copiar(self, destino, fuente, azar, vecinos=6):
        p = self.texeles.p
        i = np.flatnonzero(fuente)
        i = azar.choice(i, min(len(i), 40_000), replace=False)
        arbol = KDTree(len(i))
        for j in i:
            arbol.insert(p[j], int(j))
        arbol.balance()
        celdas, cual = np.unique(np.round(p[destino] * 1000), axis=0, return_inverse=True)
        colores = np.empty((len(celdas), 3))
        for k, celda in enumerate(celdas / 1000):
            cercanos = arbol.find_n(celda, vecinos)
            w = np.array([1 / (d + 0.001) for _, _, d in cercanos])
            colores[k] = w @ self.color[[j for _, j, _ in cercanos]] / w.sum()
        self.color[destino] = colores[cual.ravel()]

    def imagen(self):
        return con_margen(self.texeles, a_srgb(np.exp(self.color)), a_srgb(self.tono))


def con_margen(texeles, color, fondo, pasos=10):
    """Extiende los bordes para que no asome el fondo al reducir la textura."""
    imagen, lleno = texeles.imagen(color), texeles.dentro.copy()
    for _ in range(pasos):
        for salto, eje in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
            nuevo = np.roll(lleno, salto, eje) & ~lleno
            imagen[nuevo] = np.roll(imagen, salto, eje)[nuevo]
            lleno |= nuevo
    imagen[~lleno] = fondo
    return imagen
