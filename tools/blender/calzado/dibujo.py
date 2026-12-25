"""Textura dibujada por código sobre el patrón: piezas cosidas, cantos, pespuntes y letras.

Es la otra forma de vestir una zapatilla, además de llevar las fotos al patrón (`patron.pintar`): de
las fotos solo salen las líneas, y así no pasan ni su luz, ni las manchas, ni las arrugas.
"""

import numpy as np
from cabeza.geometria import escalon
from cabeza.imagen import desenfocar

from .patron import poligono


def curva(puntos, paso=2.0, suave=0.0):
    """Curva por unos puntos en píxeles, a pasos iguales. `suave`, en píxeles, borra los pequeños saltos."""
    p = np.asarray(puntos, float)
    p = np.r_[[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]]
    t = np.linspace(0, 1, 16, endpoint=False)[:, None]
    tramos = [
        0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)
        for a, b, c, d in zip(p, p[1:], p[2:], p[3:])
    ]
    q = np.r_[np.concatenate(tramos), p[-2:-1]]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    donde = np.linspace(0, s[-1], max(2, int(s[-1] / paso)) + 1)
    q = np.stack([np.interp(donde, s, eje) for eje in q.T], 1)
    if suave:
        # Las puntas no se mueven: la media se hace sobre la curva girada en sus extremos.
        k = min(int(3 * suave / paso) + 1, len(q) - 1)
        largo = np.r_[2 * q[0] - q[k:0:-1], q, 2 * q[-1] - q[-2 : -k - 2 : -1]]
        nucleo = np.exp(-0.5 * (np.arange(-k, k + 1) * paso / suave) ** 2)
        q = np.stack([np.convolve(eje, nucleo / nucleo.sum(), "valid") for eje in largo.T], 1)
    return q


def alargar(linea, antes, despues):
    """Prolonga una línea por sus dos extremos, en píxeles."""
    a, b = linea[0] - linea[min(6, len(linea) - 1)], linea[-1] - linea[max(-7, -len(linea))]
    return np.r_[[linea[0] + a / np.linalg.norm(a) * antes], linea, [linea[-1] + b / np.linalg.norm(b) * despues]]


def apartar(linea, cuanto):
    """La misma línea, corrida hacia su izquierda (en la imagen, hacia su derecha si es negativo)."""
    t = np.gradient(linea, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    return linea + np.c_[t[:, 1], -t[:, 0]] * cuanto


class Papel:
    """Color lineal, altura en milímetros y rugosidad de cada píxel, a una escala en píxeles por milímetro."""

    def __init__(self, alto, ancho, escala, color, rugosidad):
        self.escala = escala
        self.color = np.empty((alto, ancho, 3), np.float32)
        self.color[:] = color
        self.alto = np.zeros((alto, ancho), np.float32)
        self.rugosidad = np.full((alto, ancho), rugosidad, np.float32)

    def trozo(self, filas, columnas, escala=None):
        """Una ventana de este papel: lo que se dibuje en ella queda en el grande."""
        otro = object.__new__(Papel)
        otro.escala = escala or self.escala
        otro.color, otro.alto = self.color[filas, columnas], self.alto[filas, columnas]
        otro.rugosidad = self.rugosidad[filas, columnas]
        return otro

    def ventana(self, puntos, margen, escala=None):
        """El trozo que rodea a unos puntos, y el píxel de su esquina."""
        a = np.maximum(np.floor(np.min(puntos, 0) - margen).astype(int), 0)
        b = np.ceil(np.max(puntos, 0) + margen).astype(int)
        return self.trozo(slice(a[1], b[1]), slice(a[0], b[0]), escala), a

    @property
    def forma(self):
        return self.alto.shape

    def a_lo_largo(self, linea, margen):
        """Milímetros a una línea, hasta `margen`, y los recorridos por ella en el punto más cercano."""
        linea = np.asarray(linea, float)
        lejos, recorrido = np.full(self.forma, np.inf, np.float32), np.zeros(self.forma, np.float32)
        hecho, m = 0.0, margen * self.escala + 1
        for a, b in zip(linea[:-1], linea[1:]):
            d, largo = b - a, np.linalg.norm(b - a)
            if largo < 1e-6:
                continue
            x0, y0 = np.maximum(np.floor(np.minimum(a, b) - m).astype(int), 0)
            x1, y1 = np.ceil(np.maximum(a, b) + m).astype(int) + 1
            zona = np.s_[y0 : max(y1, 0), x0 : max(x1, 0)]
            y, x = np.ogrid[y0 : y0 + lejos[zona].shape[0], x0 : x0 + lejos[zona].shape[1]]
            t = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / largo**2, 0, 1)
            cerca = np.hypot(x - a[0] - t * d[0], y - a[1] - t * d[1]).astype(np.float32)
            gana = cerca < lejos[zona]
            lejos[zona][gana] = cerca[gana]
            recorrido[zona][gana] = (hecho + t * largo)[gana]
            hecho += largo
        lejos /= self.escala
        lejos[lejos > margen] = np.inf
        return lejos, recorrido / self.escala

    def cubrir(self, borde, zig=(), diente=1.15, paso=2.4):
        """Cuánto cubre cada píxel una pieza y a cuántos milímetros queda su canto por dentro.

        `zig` son los tramos del borde cortados con tijera dentada; cada uno sale igual a los dos
        lados de la línea.
        """
        dentro = poligono(borde, self.forma)
        lejos, _ = self.a_lo_largo(np.r_[borde, borde[:1]], 8)
        hondo = np.where(dentro, 1, -1) * np.minimum(lejos, 8)
        for linea in zig:
            d, s = self.a_lo_largo(linea, 6)
            suyo = d <= np.abs(hondo) + 0.02
            sierra = np.abs((s / paso) % 1 * 2 - 1) - 0.5
            hondo = np.where(suyo, hondo + sierra * diente, hondo)
        return np.clip(hondo * self.escala + 0.5, 0, 1).astype(np.float32), hondo.astype(np.float32)

    def pegar(self, cubre, hondo, tela, grosor, sombra=0.42):
        """Pone una pieza encima de lo que hay: su tela, su canto redondeado y la sombra que da."""
        color, alto, rugosidad = tela
        fuera = np.clip(-hondo, 0, 8)
        self.color *= 1 - (sombra * np.exp(-fuera / 0.55) * (1 - cubre) * (hondo > -7))[..., None]
        base = desenfocar(self.alto, self.escala * 1.5)
        canto = grosor * escalon(hondo, -0.05, 0.55)
        self.alto[:] = self.alto * (1 - cubre) + (base + canto + alto) * cubre
        # El corte de la piel se ve más oscuro en el mismo borde.
        filo = 1 - 0.20 * np.exp(-((np.maximum(hondo, 0) / 0.28) ** 2))
        self.color[:] = self.color * (1 - cubre[..., None]) + color * (filo * cubre)[..., None]
        self.rugosidad[:] = self.rugosidad * (1 - cubre) + rugosidad * cubre

    def surco(self, linea, hondo, ancho, sombra=0.3, donde=1):
        d, _ = self.a_lo_largo(linea, ancho * 3)
        perfil = np.where(np.isfinite(d), np.exp(-((np.minimum(d, 99) / ancho) ** 2)), 0).astype(np.float32) * donde
        self.alto -= hondo * perfil
        self.color *= 1 - (sombra * perfil)[..., None]

    def coser(self, linea, hilo, largo=2.1, hueco=0.75, grueso=0.62, donde=1, hunde=0.35):
        """Pespunte: puntadas abombadas que se hunden en la piel, con su agujero en cada extremo."""
        d, s = self.a_lo_largo(linea, 2.2)
        cerca = np.isfinite(d)
        d, s = d[cerca], s[cerca]
        visto = np.broadcast_to(donde, self.forma)[cerca]
        a = np.abs((s + hueco / 2) % (largo + hueco) - (largo + hueco) / 2)
        fuera = np.hypot(np.maximum(a - largo / 2 + grueso / 2, 0), d)
        px = 0.5 / self.escala
        puntada = (1 - escalon(fuera, grueso / 2 - px, grueso / 2 + px)) * visto
        bulto = np.sqrt(np.clip(1 - (fuera / (grueso / 2)) ** 2, 0, 1)) * visto
        agujero = np.exp(-((np.hypot(np.maximum((largo + hueco) / 2 - a, 0), d) / 0.32) ** 2)) * visto
        lecho = np.exp(-((d / 0.55) ** 2)) * visto
        self.alto[cerca] += -hunde * lecho + 0.42 * bulto - 0.35 * agujero
        c = self.color[cerca] * (1 - 0.16 * lecho - 0.24 * agujero * (1 - puntada))[:, None]
        torcido = 0.88 + 0.12 * np.cos((s * 1.0 + d * 1.6) / 0.42 * 2 * np.pi)
        self.color[cerca] = c * (1 - puntada[:, None]) + hilo * (torcido * (0.72 + 0.28 * bulto) * puntada)[:, None]

    def rotular(self, tinta, origen, avance, sube, color=None, alto=0.0, rugosidad=None, desgaste=0.0):
        """Estampa un dibujo de `rotulos`: su origen y lo que ocupa una unidad a lo ancho y a lo alto, en píxeles."""
        base = np.linalg.inv(np.c_[avance, sube])
        y, x = np.mgrid[: self.forma[0], : self.forma[1]]
        u, v = (base[i, 0] * (x - origen[0]) + base[i, 1] * (y - origen[1]) for i in (0, 1))
        cubre = np.clip(tinta(u, v) * np.linalg.norm(sube) + 0.5, 0, 1).astype(np.float32)
        if desgaste:
            ruido = desenfocar(np.random.default_rng(8).normal(size=self.forma).astype(np.float32), 1)
            cubre = cubre * (1 - desgaste * escalon(ruido / ruido.std(), 0.4, 1.4))
        if color is not None:
            self.color[:] = self.color * (1 - cubre[..., None]) + np.asarray(color, np.float32) * cubre[..., None]
        if rugosidad is not None:
            self.rugosidad[:] = self.rugosidad * (1 - cubre) + rugosidad * cubre
        self.alto += alto * cubre
        return cubre


# --- Pieles ---


def _ruido(azar, forma, radio):
    r = azar.normal(size=forma).astype(np.float32)
    if radio:
        r = desenfocar(r, radio)
    return (r - r.mean()) / r.std()


def ante(forma, color, semilla=1, fuerza=1.0, escala=6.6):
    """Pelo corto y mate: motas finas, y vetas claras y oscuras según hacia dónde está peinado."""
    azar = np.random.default_rng(semilla)
    k = escala / 6.6
    veta = np.tanh(_ruido(azar, forma, 30 * k) * 1.3)
    mancha = _ruido(azar, forma, 9 * k)
    # El pelo son motas alargadas, tumbadas hacia un lado en las vetas claras y hacia otro en las oscuras.
    fino, hacia = _ruido(azar, forma, 1), (veta[..., None] + 1) / 2
    peinado = [sum(np.roll(fino, (i * a, i * b), (0, 1)) for i in range(-2, 3)) for a, b in ((1, 1), (1, -1))]
    pelo = peinado[0] / peinado[0].std() * hacia[..., 0] + peinado[1] / peinado[1].std() * (1 - hacia[..., 0])
    mota = _ruido(azar, forma, max(1, 2 * k))
    # Entre los mechones queda sombra, y las puntas que se levantan son más claras.
    mechon = 0.6 * mota + 0.7 * pelo
    tono = 1 + fuerza * (
        0.070 * mechon - 0.050 * np.maximum(-mechon - 0.7, 0) + 0.040 * np.maximum(mechon - 0.9, 0) + 0.050 * veta + 0.016 * mancha
    )
    alto = fuerza * (0.040 * mechon + 0.02 * mancha)
    c = np.asarray(color, np.float32) * np.clip(tono, 0.45, 1.7)[..., None]
    return c.astype(np.float32), alto.astype(np.float32), np.full(forma, 0.97, np.float32)


def piel(forma, color, semilla=2, escala=6.6, arruga=1.0):
    """Piel lisa: poro muy fino y alguna arruga suave."""
    azar = np.random.default_rng(semilla)
    k = escala / 6.6
    poro = _ruido(azar, forma, max(1, 1.5 * k))
    # Las arrugas son las crestas de un ruido estirado.
    onda = _ruido(azar, forma, 9 * k)
    cresta = np.exp(-((onda / 0.16) ** 2)) * escalon(_ruido(azar, forma, 26 * k), 0.2, 1.2)
    tono = 1 + 0.010 * poro + 0.018 * _ruido(azar, forma, 30 * k) - 0.05 * arruga * cresta
    alto = 0.010 * poro - 0.07 * arruga * cresta
    return (
        (np.asarray(color, np.float32) * tono[..., None]).astype(np.float32), alto.astype(np.float32),
        (0.56 + 0.03 * poro).astype(np.float32),
    )


def grano(forma, paso, semilla=3):
    """Goma granulada: bultos redondeados e irregulares, de `paso` píxeles, entre 0 y 1."""
    azar = np.random.default_rng(semilla)
    filas, columnas = (int(np.ceil(n / paso)) + 2 for n in forma)
    sitio = azar.uniform(0.12, 0.88, (filas, columnas, 2))
    y, x = np.mgrid[: forma[0], : forma[1]] / paso
    i, j = y.astype(int), x.astype(int)
    cerca, segundo = (np.full(forma, 9.0, np.float32) for _ in range(2))
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            p, q = np.clip(i + a, 0, filas - 1), np.clip(j + b, 0, columnas - 1)
            d = np.hypot(p + sitio[p, q, 0] - y, q + sitio[p, q, 1] - x)
            segundo = np.where(d < cerca, cerca, np.minimum(segundo, d))
            cerca = np.minimum(cerca, d)
    return escalon(segundo - cerca, 0.03, 0.55).astype(np.float32)
