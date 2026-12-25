"""Piel de la cabeza: qué hay en cada píxel de la textura y lo que aportan las tres fotos, sin su luz."""

import numpy as np

from .escultura import CARA, FIEL
from .geometria import dibujar, escalon, triangular
from .imagen import a_lineal, desenfocar, muestrear

OCLUSION = 4  # las sombras de visibilidad de las fotos se calculan a un cuarto de resolución


class Texeles:
    """Una de las dos páginas de la textura: la cara o la nuca con el cuello.

    Todo lo que va por píxel se guarda solo para los que ocupa la malla, en una fila; `imagen` lo devuelve a su sitio.
    """

    def __init__(self, malla, pagina, lado):
        suyos = malla.pagina == pagina
        self.pagina, self.lado, cuadros, uv = pagina, lado, malla.cuadros[suyos], malla.uv[suyos].reshape(-1, 2)
        esquinas = triangular(np.arange(len(uv)).reshape(-1, 4))
        xy = np.c_[uv[:, 0], 1 - uv[:, 1]] * lado - 0.5
        cual, pesos, _ = dibujar(xy, np.zeros(len(xy)), esquinas, lado, lado)
        self.dentro = cual >= 0
        self.fila, self.columna = (x.astype(np.int32) for x in np.nonzero(self.dentro))
        triangulos = triangular(cuadros)
        self.triangulo = cual[self.dentro]
        self.vertices, self.pesos = triangulos[self.triangulo].astype(np.int32), pesos[self.dentro]
        self._medir(malla.capas[CARA], triangulos, xy[esquinas])

    def _medir(self, v, triangulos, xy):
        """Cuánto avanza la piel, en metros, con cada píxel hacia la derecha y hacia abajo, y al revés."""
        lados = np.stack([xy[:, 1] - xy[:, 0], xy[:, 2] - xy[:, 0]], -1)
        p = v[triangulos]
        suyos = np.stack([p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]], -1)
        plano = np.abs(np.linalg.det(lados)) < 1e-9
        lados[plano], suyos[plano] = np.eye(2), 0
        avanza = suyos @ np.linalg.inv(lados)
        mide = avanza.transpose(0, 2, 1) @ avanza + 1e-14 * np.eye(2)
        self.avanza = avanza.astype(np.float32)
        self.en_pixeles = (np.linalg.inv(mide) @ avanza.transpose(0, 2, 1)).astype(np.float32)

    def __len__(self):
        return len(self.fila)

    def de(self, valores):
        """De un valor por vértice a uno por píxel."""
        sale = np.zeros((len(self), *valores.shape[1:]), np.float32)
        for k in range(3):
            peso = self.pesos[:, k]
            sale += valores[self.vertices[:, k]].astype(np.float32) * (peso[:, None] if valores.ndim > 1 else peso)
        return sale

    def direccion(self, valores):
        n = self.de(valores)
        return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)

    def imagen(self, valores, fondo=0.0):
        sale = np.full((self.lado, self.lado, *valores.shape[1:]), fondo, np.float32)
        sale[self.dentro] = valores
        return sale

    def suavizar(self, valores, radio, peso=None):
        """Media de alrededor, en píxeles y ponderada; de radio 6 en adelante, a un cuarto de resolución."""
        peso = np.ones(len(self), np.float32) if peso is None else peso.astype(np.float32)
        una = valores.ndim == 1
        valores = valores[:, None] if una else valores
        capas, menos = self.imagen(np.c_[valores * peso[:, None], peso]), 4 if radio >= 6 else 1
        if menos > 1:
            capas = capas.reshape(self.lado // menos, menos, self.lado // menos, menos, -1).mean((1, 3))
        capas = desenfocar(capas, radio / menos)
        if menos > 1:
            capas = muestrear(capas, (self.columna + 0.5) / menos - 0.5, (self.fila + 0.5) / menos - 0.5)
        else:
            capas = capas[self.dentro]
        sale = (capas[:, :-1] / np.maximum(capas[:, -1:], 1e-6)).astype(np.float32)
        return sale[:, 0] if una else sale

    def en_el_poligono(self, vuelta):
        """1 en los píxeles que caen dentro de un polígono dado en coordenadas de textura."""
        p = np.c_[vuelta[:, 0], 1 - vuelta[:, 1]] * self.lado - 0.5
        x, y = self.columna.astype(np.float32), self.fila.astype(np.float32)
        cerca = (x > p[:, 0].min()) & (x < p[:, 0].max()) & (y > p[:, 1].min()) & (y < p[:, 1].max())
        x, y, dentro = x[cerca], y[cerca], np.zeros(cerca.sum(), bool)
        for a, b in zip(p, np.roll(p, -1, 0)):
            cruza = (a[1] > y) != (b[1] > y)
            dentro ^= cruza & (x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1] + 1e-12) + a[0])
        sale = np.zeros(len(self), np.float32)
        sale[cerca] = dentro
        return sale


class Vista:
    """Lo que una foto aporta a cada píxel, tal cual o reflejada para el lado que no se ve."""

    def __init__(self, camara, foto, fondo, p, n):
        self.n = n
        pixel, z = camara.proyectar(p)
        mirada = camara.posicion - p
        mirada /= np.linalg.norm(mirada, axis=1, keepdims=True)
        self.coseno = np.clip((mirada * n).sum(1), 0, 1).astype(np.float32)
        alto, ancho = fondo.shape
        i = np.clip((pixel / OCLUSION).round().astype(int), 0, [ancho - 1, alto - 1])
        dentro = (pixel > 2).all(1) & (pixel < np.array(camara.tamano) - 3).all(1)
        self.visible = dentro & (self.coseno > 0.12) & (z < fondo[i[:, 1], i[:, 0]] + 0.004)
        self.color = a_lineal(muestrear(foto, pixel[:, 0], pixel[:, 1])).astype(np.float32)


def _fondo_de(camara, v, triangulos):
    pixel, z = camara.proyectar(v)
    ancho, alto = camara.tamano
    return dibujar(pixel / OCLUSION, z, triangulos, ancho // OCLUSION + 1, alto // OCLUSION + 1)[2]


def _armonicos(n):
    x, y, z = n.T
    uno = np.ones_like(x)
    return np.stack([uno, x, y, z, x * y, y * z, z * x, x * x - y * y, 3 * z * z - 1], 1)


def _quitar_luz(vistas, muestras, cuanto=0.6):
    """Resta parte de la luz de cada foto e iguala el tono de todas al de la primera."""
    azar = np.random.default_rng(0)
    objetivo = None
    for vista, zona in zip(vistas, muestras):
        medio = np.median(np.log(vista.color[zona]), 0)
        objetivo = medio if objetivo is None else objetivo
        base = _armonicos(vista.n)
        brillo = np.log(vista.color[zona].mean(1))
        i = azar.choice(len(brillo), min(60_000, len(brillo)), replace=False)
        a = base[zona][i].astype(float)
        freno = np.diag(np.r_[0, np.full(8, 900.0)])
        luz = base @ np.linalg.solve(a.T @ a + freno, a.T @ (brillo[i] - brillo.mean())).astype(np.float32)
        luz = np.clip(luz - np.median(luz[zona]), -0.7, 0.7)
        vista.color *= np.exp(-cuanto * luz)[:, None] * np.exp(np.clip(objetivo - medio, -0.5, 0.5))


def es_piel(color, minimo=0.10):
    r, g, b = color.T
    return (color.mean(1) > minimo) & (r > g * 1.15) & (g > b * 1.02)


def de_las_fotos(t, malla, camaras, fotos, ojos):
    """Color de cada píxel según las fotos, en logaritmos, y si alguna lo ve.

    El frente manda en los rasgos y el perfil, en la oreja y la mandíbula; lo reflejado, solo donde falta. El tono se
    funde despacio entre unas y otras, y el detalle sale de la que mejor lo ve. `ojos` es su altura.
    """
    v, n, pareja = malla.capas[FIEL], malla.normales(FIEL), malla.pareja
    triangulos, (x, y, z) = triangular(malla.cuadros), t.de(v).T
    vistas, sitios = [], [(t.de(v), t.direccion(n)), (t.de(v[pareja]), t.direccion(n[pareja]))]
    for nombre, camara in camaras.items():
        fondo = _fondo_de(camara, v, triangulos)
        vistas += [Vista(camara, fotos[nombre], fondo, p, m) for p, m in sitios]
    cara = (y < -0.06) & (z < ojos + 0.045)
    _quitar_luz(vistas, [w.visible & cara & es_piel(w.color) & (w.coseno > 0.4) for w in vistas])
    rasgos = (1 - escalon(np.abs(x), 0.050, 0.066)) * (1 - escalon(y, -0.10, -0.075)) * (z < ojos + 0.2)
    lateral = 1 + 2 * escalon(y, -0.07, -0.03)
    zonas = (
        1 + 30 * rasgos, 0.002, np.where(x < 0.01, 0.7, 0.014), np.where(-x < 0.01, 0.7, 0.014),
        np.where(x < -0.02, lateral, 0), np.where(-x < -0.02, lateral, 0),
    )
    pesos = np.array([
        w.visible * escalon(w.coseno, 0.25, 0.6) * w.coseno**2 * zona for w, zona in zip(vistas, zonas)
    ], np.float32)
    hay = pesos > 1e-4
    afilados = pesos**5
    afilados /= np.maximum(afilados.sum(0), 1e-20)
    suaves = np.array([t.suavizar(w, 14) * h for w, h in zip(pesos, hay)])
    suaves /= np.maximum(suaves.sum(0), 1e-9)
    total = np.zeros((len(t), 3), np.float32)
    for w, detalle, tono, h in zip(vistas, afilados, suaves, hay):
        color = np.log(np.maximum(w.color, 1e-3))
        fondo = t.suavizar(color, 18, h)
        total += tono[:, None] * fondo + detalle[:, None] * (color - fondo)
    return total, hay.any(0)
