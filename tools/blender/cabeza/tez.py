"""Color, brillo y relieve de la piel: un tono sano y parejo, con las zonas de cualquier cara, y encima lo que es de uno.

De las fotos salen los lunares, el vello, las cejas, los labios y parte de las diferencias de tono; no su luz. Todo se
suma en logaritmos del color lineal, donde oscurecer es restar. Los sitios de la cara van en centímetros de la media,
con la Y arriba y la Z delante.
"""

from types import SimpleNamespace

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from piel import MEDIA, oclusion

from . import escultura, vello
from .geometria import arbol_de, escalon, triangular
from .imagen import a_lineal, a_srgb, con_margen, desenfocar, muestrear
from .oreja import de_la_oreja
from .pelo import FRENTE
from .remallar import mas_cercano
from .relieve import MM, alturas, mapa_de_normales, ruido
from .textura import es_piel

NEUTRO = np.log([0.62, 0.39, 0.29])  # una piel clara sin la luz cálida de las fotos
HACIA_EL_NEUTRO = 0.50
# Sitio, radios y cuánto cambia el logaritmo de cada canal: la sangre se nota en unos sitios más que en otros.
ZONAS = (
    ((4.7, -0.3, 8.4), (2.5, 2.2, 3.2), (0.010, -0.075, -0.060)),  # mejillas
    ((0.0, -0.7, 12.4), (1.9, 1.3, 2.6), (0.010, -0.085, -0.070)),  # punta y aletas de la nariz
    ((0.0, 7.2, 10.0), (6.5, 2.8, 5.0), (0.020, 0.030, 0.005)),  # frente
    ((0.0, 3.6, 11.0), (0.9, 1.5, 1.6), (0.005, -0.030, -0.025)),  # entrecejo
    ((0.0, -5.0, 10.6), (4.4, 2.4, 3.6), (-0.035, -0.022, 0.002)),  # alrededor de la boca, con la sombra de la barba
    ((5.6, -5.4, 4.6), (2.8, 2.6, 4.2), (-0.040, -0.025, 0.000)),  # mandíbula
    ((3.0, 2.1, 9.3), (1.7, 0.7, 1.8), (-0.045, -0.075, -0.045)),  # ojeras
)
OREJA = (0.015, -0.100, -0.085)
ACLARA = (  # huecos en sombra, pero que la piel de al lado aclara: bajo el labio y entre la ceja y la nariz
    ((0.0, -4.95, 11.0), (2.1, 0.60, 1.8), 0.45), ((1.75, 4.35, 10.2), (1.0, 0.90, 1.9), 0.50),
)
COMISURA = ((2.45, -3.52, 10.2), (0.50, 0.30, 0.9), (-0.20, -0.34, -0.32))
MEJILLA_BAJA = ((4.9, -3.7, 7.0), (2.2, 1.9, 3.4), 1)  # donde el vello es escaso, las fotos dan manchas de color
# Dónde hay barba de unos días en cualquier cara, y cuánta: bigote, mosca, mentón, quijada y patillas.
BARBA = (
    ((1.05, -2.02, 11.6), (1.25, 0.50, 1.8), 0.84), ((2.25, -2.75, 10.4), (0.62, 0.70, 1.6), 0.56),
    ((0.0, -4.95, 11.2), (0.62, 0.42, 1.6), 0.50), ((0.0, -6.7, 10.7), (1.9, 0.95, 2.6), 0.34),
    ((3.3, -6.7, 8.2), (2.0, 1.0, 2.6), 0.24), ((5.4, -5.6, 5.2), (1.7, 1.3, 2.8), 0.20), ((6.6, -3.2, 2.8), (1.2, 2.2, 1.6), 0.20),
    # Y el filo de abajo, del mentón a la quijada, donde es más cerrada.
    ((0.0, -7.90, 9.7), (1.8, 0.58, 1.6), 1.00), ((1.9, -7.60, 9.2), (1.3, 0.62, 1.6), 0.76),
    ((3.3, -6.95, 8.3), (1.3, 0.62, 1.8), 0.46), ((4.7, -6.15, 6.6), (1.2, 0.65, 1.9), 0.28),
)
POROS = (  # sitio, radios y cuánto se notan
    ((0.0, -0.3, 12.2), (2.0, 1.8, 2.8), 0.75), ((2.8, -0.2, 9.8), (2.0, 1.8, 2.4), 0.60),
    ((0.0, 5.6, 11.0), (3.4, 2.2, 3.0), 0.30), ((0.0, -6.0, 10.8), (1.9, 1.5, 2.4), 0.45),
)
GRASA = (  # sitio, radios y lo que baja la rugosidad: la frente, la nariz y el mentón brillan más
    ((0.0, 5.8, 11.0), (3.2, 2.4, 3.0), 0.075), ((0.0, 0.6, 12.0), (1.4, 2.4, 3.0), 0.105),
    ((0.0, -6.2, 10.6), (1.8, 1.3, 2.4), 0.045), ((4.8, 0.9, 8.4), (1.8, 1.2, 2.6), 0.050),
)
LABIO_ARRIBA, LABIO_ABAJO = np.log([0.520, 0.190, 0.177]), np.log([0.595, 0.171, 0.181])
CANTO_DE_ARRIBA, CANTO_DE_ABAJO = np.log([0.155, 0.062, 0.047]), np.log([0.54, 0.255, 0.215])  # el de arriba, en sombra
LAGRIMAL = np.log([0.600, 0.250, 0.210])  # la carnosidad de la esquina del ojo
HONDO = np.log([0.070, 0.022, 0.018])  # dentro de los oídos y los párpados, y al fondo de la nariz
FOSA = np.log([0.44, 0.150, 0.115])  # la piel de dentro de la nariz, junto al borde: rosada, no negra


def comunes(malla, n, corte, maniqui, globos, piel_del_cuerpo):
    """Lo que hace falta saber de cada vértice para pintar las dos páginas.

    `maniqui` son las piezas de su cabeza y su cuello, y `globos`, los centros de los ojos con su radio.
    """
    v, punto, normal = malla.capas[escultura.CARA], np.asarray(corte[0]), np.asarray(corte[1]) / np.linalg.norm(corte[1])
    altura = (v - punto) @ normal
    oreja = de_la_oreja(malla)
    paginas = [np.unique(malla.cuadros[malla.pagina == p]) for p in (0, 1)]
    costura = arbol_de(v[np.intersect1d(*paginas)])

    # La luz que llega, con el cuello del maniquí debajo y los ojos en su sitio.
    cuello = maniqui.cuadros[maniqui.zona == "cuello"]
    bola, caras = _bola()
    trozos = [(v, malla.cuadros, n), (maniqui.v, cuello, maniqui.n)]
    trozos += [(centro + bola * radio, caras, bola) for centro, radio in globos]
    saltos = np.cumsum([0, *(len(t[0]) for t in trozos)])
    todos, cuadros, normales = zip(*trozos)
    luz = oclusion(
        np.concatenate(todos), np.concatenate([c + s for c, s in zip(cuadros, saltos)]), np.concatenate(normales),
        rayos=48, alcance=0.09, cuantos=len(v),
    )

    # La piel del maniquí junto al corte, para que no se vea la unión.
    suyos = np.isin(maniqui.zona, ["cabeza", "cuello"])
    cerca, cuadros, esquinas = np.flatnonzero(altura < 0.05), maniqui.cuadros[suyos], maniqui.uv[suyos].reshape(-1, 2)
    cual, pesos = mas_cercano(v[cerca], maniqui.v, triangular(cuadros))
    sitio = (esquinas[triangular(np.arange(len(esquinas)).reshape(-1, 4))[cual]] * pesos[..., None]).sum(1)
    suave, lado = desenfocar(a_lineal(piel_del_cuerpo).astype(np.float32), 6) / MEDIA, len(piel_del_cuerpo)
    cuerpo = np.zeros((len(v), 3))
    cuerpo[cerca] = np.log(np.maximum(muestrear(suave, sitio[:, 0] * lado - 0.5, (1 - sitio[:, 1]) * lado - 0.5), 1e-3))
    return SimpleNamespace(
        n=n, luz=luz, altura=altura, cuerpo=cuerpo, oreja=oreja.astype(np.float32), grosor=_grosor(v, malla.cuadros, n, oreja),
        costura=np.array([costura.find(p)[2] for p in v]),
    )


def _grosor(v, cuadros, n, donde, alcance=0.02):
    """Metros de carne que hay detrás de los vértices pedidos; en los demás, `alcance`."""
    arbol, sale = BVHTree.FromPolygons(v.tolist(), cuadros.tolist()), np.full(len(v), alcance)
    for i in np.flatnonzero(donde):
        lejos = arbol.ray_cast(Vector(v[i] - n[i] * 0.0004), Vector(-n[i]), alcance)[3]
        sale[i] = alcance if lejos is None else lejos
    return sale


def _bola(gajos=32, anillos=16):
    a, b = np.meshgrid(np.linspace(0, np.pi, anillos + 1), np.linspace(0, 2 * np.pi, gajos + 1))
    v = np.stack([np.sin(a) * np.cos(b), np.sin(a) * np.sin(b), np.cos(a)], -1).reshape(-1, 3)
    i = (np.arange(gajos)[:, None] * (anillos + 1) + np.arange(anillos)).ravel()
    return v, i[:, None] + [0, 1, anillos + 2, anillos + 1]


def en_centimetros(lugar):
    """De metros con la Z arriba a los de la cara media, con los dos lados en uno."""
    return np.stack([np.abs(lugar[:, 0]), lugar[:, 2], -lugar[:, 1]], 1).astype(np.float32) * 100


def _bultos(cm, zonas):
    """Suma de manchas suaves."""
    sale = 0
    for sitio, radios, cuanto in zonas:
        d = ((cm - np.array(sitio, np.float32)) / np.array(radios, np.float32)) ** 2
        peso = np.exp(-d.sum(1))
        sale = sale + (peso[:, None] * np.array(cuanto, np.float32) if np.ndim(cuanto) else peso * cuanto)
    return sale


def _mezclar(color, otro, cuanto):
    color += (otro - color) * cuanto[:, None]


def tono_de_las_fotos(foto, hay, lugar):
    """Logaritmo del color medio de la piel en las mejillas y la frente."""
    cm = en_centimetros(lugar)
    zona = hay & es_piel(np.exp(foto)) & (_bultos(cm, [ZONAS[0][:2] + (1,), ((0, 5, 11), (3, 1.6, 3), 1)]) > 0.4)
    return np.median(foto[zona], 0)


class Tez:
    """Lo que se pinta en una página de la textura.

    `partes` es lo que da `comunes`: por vértice, `luz` (la que llega del ambiente), `cuerpo` (color del maniquí junto al
    corte, relativo al tono), `altura` (sobre el corte), `costura` (distancia a la otra página), `oreja`, `grosor` (el de las orejas) y `n` (normal).
    Además, `labios` (su borde en la textura), `nace` (el pelo) y tres colores en logaritmos: `tono`, `tono_foto` y `pelo`.
    """

    def __init__(self, t, malla, partes, foto=None, semilla=1):
        self.t, self.partes, self.azar = t, partes, np.random.default_rng(semilla)
        self.lugar = t.de(malla.capas[escultura.MEDIA])
        self.cm, self.p = en_centimetros(self.lugar), t.de(malla.capas[escultura.CARA])
        self.luz, self.altura = np.clip(t.de(partes.luz), 0, 1), t.de(partes.altura)
        self.luz += (1 - self.luz) * _bultos(self.cm, ACLARA)
        fila, self.arriba, hacia_la_nariz = t.de(malla.capas[escultura.OJO]).T
        self.pliega = 1 - escalon(hacia_la_nariz, 0.76, 0.93)  # el pliegue se pierde antes de llegar al lagrimal
        self.fila = np.clip(fila, 0, 12)
        self.lagrimal = escalon(hacia_la_nariz, 0.80, 0.90) * (1 - escalon(self.fila, 3.0, 4.6))
        self.oreja = t.de(partes.oreja)
        self.labio = self._labios()
        self.parpado = 1 - escalon(self.fila, 7.5, 11.5)
        self.cuello = 1 - escalon(self.altura, 0.003, 0.030)
        x, y, z = self.cm.T
        self.sien = escalon(x, 5.4, 6.6) * escalon(y, -2.2, -0.6) * escalon(z + 1.2 * np.maximum(y - 3.5, 0), 1.6, 2.6)
        self.sien *= 1 - escalon(t.suavizar(self.oreja, 6 * t.lado // 1024), 0.02, 0.25)

        self.color = self._base()
        self.pelos = np.zeros(len(t), np.float32)  # opacidad del pelo pintado, que apaga el brillo
        self.en_la_sien = np.zeros(len(t), np.float32)  # espesor del rapado, según las fotos
        self.fino = np.zeros(len(t), np.float32)  # detalle de las fotos, para el relieve
        if foto is not None:
            self._de_las_fotos(*foto)
        self._pintar_los_ojos()
        self._pintar_lo_hondo()
        self._pintar_el_pelo()
        _mezclar(self.color, partes.tono + t.de(partes.cuerpo), self.cuello)

    # --- piel ------------------------------------------------------------------------------------------

    def _labios(self):
        t = self.t
        if t.pagina != 0:
            return np.zeros(len(t), np.float32)
        dentro = t.suavizar(t.en_el_poligono(self.partes.labios), 6 * t.lado // 2048 + 1)
        return escalon(dentro + 0.07 * ruido(self.lugar, 1.4 * MM, 31) * (dentro > 0.02), 0.14, 0.86).astype(np.float32)

    def _base(self):
        """La piel de cualquiera, con mi tono: zonas, un moteado muy suave y los pliegues algo más oscuros."""
        color = np.tile(self.partes.tono.astype(np.float32), (len(self.t), 1))
        color += _bultos(self.cm, ZONAS) + self.oreja[:, None] * np.array(OREJA, np.float32)
        for celda, semilla, cuanto in ((11, 21, (0.012, 0.030, 0.030)), (3.4, 22, (0.007, 0.018, 0.018))):
            color += ruido(self.lugar, celda * MM, semilla)[:, None] * np.array(cuanto, np.float32)
        color -= (0.34 * (1 - self.luz) ** 1.3)[:, None] * np.array([0.55, 1.0, 1.0], np.float32)
        return color

    def _de_las_fotos(self, foto, hay):
        t, medio, rala = self.t, self.partes.tono_foto, _bultos(self.cm, [MEJILLA_BAJA])
        # Bajo el mentón y en el borde de lo que se ve, las fotos solo traen sombra.
        debajo = escalon(-t.direccion(self.partes.n)[:, 2], 0.25, 0.60) * (1 - escalon(self.cm[:, 1], -6.0, -5.0))
        lejos = escalon(t.de(self.partes.costura), 0.004, 0.020) * (1 - self.cuello) * (1 - debajo)
        lejos = lejos * escalon(t.suavizar(hay.astype(np.float32), 16), 0.55, 0.97)
        limpia = hay & (foto.mean(1) > medio.mean() - 0.42) & es_piel(np.exp(foto)) & (self.labio < 0.02) & (self.fila > 6)
        limpia &= self.oreja < 0.3
        cerca = escalon(t.suavizar(limpia.astype(np.float32), 26), 0.12, 0.45)[:, None]
        local = (t.suavizar(foto, 26, limpia) - medio) * cerca
        propio = np.where(hay[:, None], foto - medio - local, 0).astype(np.float32)
        tono, brillo = local - local.mean(1, keepdims=True), local.mean(1, keepdims=True)
        suave = (lejos * (1 - self.labio) * (1 - 0.7 * self.oreja) * (1 - 0.6 * self.parpado))[:, None]
        suave = suave * (1 - 0.8 * _bultos(self.cm, [((5.4, 2.5, 7.6), (1.6, 1.5, 2.8), 1)]))[:, None]  # sombra del pelo
        suave = suave * (1 - 0.6 * rala)[:, None]
        self.color += np.clip(0.42 * tono + 0.20 * brillo, -0.16, 0.16) * suave

        # Lo oscuro es pelo o un lunar; el resto son manchas y poros.
        self.cubre = np.clip(-propio.mean(1) / 1.15, 0, 1) * (self.labio < 0.5)
        ancho = t.suavizar(propio, 3, hay)
        self.fino = np.clip((propio - ancho).mean(1), -0.12, 0.12) * lejos * hay
        cejas = vello.Cejas(t, self.cubre * (self.fila > 8))
        self.barba = self._donde_hay_barba(hay)
        en_la_frente = escalon(self.cm[:, 1], 4.1, 4.6) * escalon(self.cm[:, 2], 6.0, 8.0)  # mechones sueltos
        self.fino *= 1 - en_la_frente * (1 - cejas.zona)  # y en el relieve serían surcos
        # A los lados de la nariz y en las ojeras se juntan trozos de varias fotos.
        x, y, _ = self.cm.T
        nariz = (1 - escalon(x, 1.9, 2.6)) * escalon(y, -2.2, -1.6) * (1 - escalon(y, 3.2, 4.4))
        ojera = np.minimum(_bultos(self.cm, [((2.6, 2.6, 9.6), (2.6, 1.7, 3.0), 1), ((5.4, 2.5, 7.6), (1.6, 1.5, 2.8), 1.2)]), 1.2)
        otros = 1 - np.maximum.reduce([
            en_la_frente, cejas.zona, 0.85 * self.oreja, 0.75 * self.parpado, self.labio, 0.75 * nariz, 0.70 * ojera, 0.65 * rala,
            self.sien,
            1 - escalon(y, -6.2, -5.2),  # más abajo solo hay fotos de refilón
            0.75 * _bultos(self.cm, [((0.0, -4.95, 11.2), (1.1, 0.60, 1.8), 1)]),  # la mosca, que sale borrosa
        ])
        self.sien *= lejos
        self.en_la_sien = t.suavizar(self.cubre * hay, 12)
        lunares = 0.075 * np.tanh(propio / 0.075)
        oscuro = escalon(-ancho.mean(1), 0.10, 0.20)[:, None]
        self.color += (lunares + (propio - lunares) * oscuro * 0.85) * (0.88 * otros * lejos)[:, None]

        self._pintar_los_labios(foto, hay)
        self._pintar_las_cejas(cejas, propio, lejos)
        self._pintar_la_barba()

    def _donde_hay_barba(self, hay):
        """Espesor del vello alrededor de la boca, por lo que oscurece la piel en las fotos."""
        x, y, z = self.cm.T
        zona = escalon(z, 6.0, 8.0) * (1 - escalon(y, -2.3, -1.9)) * (1 - escalon(x, 3.9, 5.0)) * hay
        zona = zona * escalon(self.t.suavizar(hay.astype(np.float32), 16), 0.7, 1.0) * escalon(y, -7.6, -6.6)
        zona = zona * (1 - self.labio) * (1 - self.t.suavizar(self.labio, 6) ** 0.5)
        espesor = self.t.imagen(self.t.suavizar(self.cubre * zona, 14))
        espesor = ((espesor + espesor[:, ::-1]) / 2)[self.t.dentro]  # más parejo que en las fotos
        siempre = _bultos(self.cm, BARBA) * (1 - 0.45 * np.exp(-((x / 0.30) ** 2)) * (y > -3))
        siempre = siempre * (1 - self.labio) * (1 - 0.8 * np.clip(self.t.suavizar(self.labio, 4) * 2, 0, 1))
        return np.clip(0.40 * escalon(espesor, 0.05, 0.34) * zona + siempre, 0, 1) * (1 - self.cuello)

    def _pintar_la_barba(self):
        """La sombra del pelo que asoma y, encima, los pelos: más claros que los de la cabeza."""
        sombra = self.t.suavizar(self.barba, 5)
        filo = escalon(-self.cm[:, 1], 6.9, 7.7)[:, None]  # el del mentón, donde es más oscura
        self.color += (sombra * (1 + 0.25 * ruido(self.lugar, 2.4 * MM, 34)))[:, None] * ([-0.18, -0.17, -0.13] + filo * [-0.24, -0.25, -0.22])
        pelos = vello.barba(self.t, self.barba, self.cm, self.azar)
        _mezclar(self.color, self.partes.pelo + [0.90, 0.47, 0.24] - filo * [0.40, 0.28, 0.18], 0.72 * pelos)
        self.pelos = np.maximum(self.pelos, 0.5 * pelos)

    def _pintar_los_labios(self, foto, hay):
        t, dentro = self.t, self.labio
        abajo = escalon(-self.cm[:, 1], 4.30, 4.55)[:, None]  # la línea en la que se tocan
        color = LABIO_ARRIBA + (LABIO_ABAJO - LABIO_ARRIBA) * abajo
        color = color - ((1 - self.luz) ** 1.4 * 0.75)[:, None] * [0.45, 1.0, 0.95]
        color = color + ruido(self.lugar, 2.2 * MM, 32)[:, None] * [0.015, 0.045, 0.04]
        visto = hay & (dentro > 0.6)
        suyo = foto - t.suavizar(foto, 12, visto)
        color = color + np.clip(suyo, -0.30, 0.22) * (0.45 * escalon(t.suavizar(visto.astype(np.float32), 14), 0.75, 1.0))[:, None]
        # Justo por fuera, un reborde algo más claro.
        borde = np.clip(t.suavizar(dentro, 9) * 2, 0, 1) * (1 - dentro)
        self.color += (0.055 * borde * (1 - abajo[:, 0]))[:, None]
        _mezclar(self.color, color.astype(np.float32), 0.94 * dentro)
        self.color += _bultos(self.cm, [COMISURA])

    def _pintar_las_cejas(self, donde, propio, lejos):
        """Debajo, la sombra de las raíces y lo que se ve en las fotos; encima, los pelos."""
        fondo = donde.espesor * lejos
        visto = 0.28 + 0.22 * escalon(donde.a_lo_largo, 0.0, 0.3)  # menos en el arranque, que sale borroso
        self.color += np.clip(propio, -1.6, 0.05) * (visto * donde.zona * lejos)[:, None]
        _mezclar(self.color, self.partes.pelo + [1.45, 1.05, 0.88], 0.25 * fondo)
        colores = [1.18, 0.80, 0.66], [0.66, 0.32, 0.20], [1.45, 1.06, 0.90]
        for pelos, tono in zip(vello.cejas(self.t, donde, self.lugar, self.azar), colores):
            _mezclar(self.color, self.partes.pelo + tono, pelos * lejos * 0.85)
            self.pelos = np.maximum(self.pelos, pelos * lejos)

    # --- lo demás --------------------------------------------------------------------------------------

    def _pintar_los_ojos(self):
        """Párpados sonrosados, el pliegue, el canto húmedo y la línea de las pestañas. Las filas son las de `Ict.parpado`."""
        f, arriba = self.fila, self.t.suavizar(self.arriba, 11 * self.t.lado // 1024)
        cerca = f < 11.9
        sobre = (1 - escalon(f, 6.5, 11.5)) * cerca
        self.color += (sobre * arriba)[:, None] * [-0.145, -0.245, -0.200] + (sobre * (1 - arriba))[:, None] * [-0.055, -0.120, -0.090]
        pliegue = np.exp(-(((f - 7) / 0.62) ** 2)) * arriba * self.pliega * cerca
        self.color += pliegue[:, None] * [-0.22, -0.34, -0.32]
        canto = escalon(f, 0.4, 1.4) * (1 - escalon(f, 3.3, 4.2)) * cerca
        _mezclar(self.color, CANTO_DE_ABAJO + (CANTO_DE_ARRIBA - CANTO_DE_ABAJO) * arriba[:, None], 0.82 * canto)
        raices = np.exp(-(((f - 4.4) / 0.50) ** 2)) * (0.50 * arriba + 0.12 * (1 - arriba)) * cerca
        _mezclar(self.color, self.partes.pelo + [0.60, 0.30, 0.16], raices * (0.85 + 0.15 * ruido(self.lugar, 0.8 * MM, 33)))
        _mezclar(self.color, HONDO + 1.0, (1 - escalon(f, 0.0, 0.9)) * cerca)
        _mezclar(self.color, LAGRIMAL + 0.10 * ruido(self.lugar, 0.7 * MM, 35)[:, None], 0.90 * self.lagrimal)

    def _pintar_lo_hondo(self):
        """El fondo de la nariz, de los oídos y de detrás de los labios."""
        x, y, z = self.cm.T
        nariz = (1 - escalon(x, 1.7, 2.2)) * escalon(y, -2.4, -2.0) * (1 - escalon(y, 0.0, 0.8)) * escalon(z, 9.5, 10.2)
        luz = self.t.suavizar(self.luz, 2)
        self.fosa = nariz * (1 - escalon(luz, 0.28, 0.68))
        _mezclar(self.color, FOSA, 0.85 * self.fosa)
        self.hondo = np.maximum(nariz * (1 - escalon(luz, 0.12, 0.30)), self.oreja * 0.8 * (1 - escalon(self.luz, 0.10, 0.36)))
        _mezclar(self.color, HONDO + 0.30 + 0.55 * nariz[:, None], self.hondo)

    def _pintar_el_pelo(self):
        """El cuero cabelludo, cada vez con menos pelo hacia el borde, donde está rapado, y a la sombra de los mechones."""
        t, nace, y = self.t, self.partes.nace, self.p[:, 1]
        delante = 1 - escalon(y, FRENTE - 0.012, FRENTE + 0.012)  # las dos líneas del pelo se juntan poco a poco
        d = nace.por_detras(self.p)
        d = d + (nace.por_delante(self.p) - d) * delante
        onda = 0.0035 * ruido(self.lugar, 7 * MM, 41) + 0.0015 * ruido(self.lugar, 2.5 * MM, 42)
        espesor = escalon(d + onda, -0.014 + 0.003 * delante, 0.007 - 0.004 * delante)
        self.color -= (0.30 * escalon(d, -0.034, -0.004) * delante)[:, None] * np.array([0.6, 1.0, 1.0], np.float32)  # sombra del flequillo
        espesor = espesor * (1 - self.oreja) * (1 - 0.8 * self.cuello * (d < 0.004))
        # En las sienes mandan las fotos, hasta donde los mechones las tapan.
        espesor += (escalon(self.en_la_sien, 0.08, 0.95) - espesor) * 0.6 * self.sien * (1 - escalon(d, 0.004, 0.014))
        self.espesor = np.clip(espesor, 0, 1).astype(np.float32)
        borde = self.espesor * (1 - escalon(self.espesor, 0.90, 0.99))
        pelos = vello.rapado(t, borde, self.partes.nace.rumbo(self.p, t.direccion(self.partes.n)), self.azar)
        _mezclar(self.color, self.partes.pelo + [0.10, -0.06, -0.14], 0.80 * self.espesor**1.8)
        _mezclar(self.color, self.partes.pelo + [0.0, -0.12, -0.2], 0.85 * pelos)
        self.pelos = np.maximum.reduce([self.pelos, pelos, self.espesor])
        self.tapado = escalon(d, 0.001, 0.013) * (1 - escalon(y, -0.045, -0.020))
        self.color -= 0.95 * self.tapado[:, None]

    # --- salida ----------------------------------------------------------------------------------------

    def rugosidad(self):
        mate = 0.505 - _bultos(self.cm, GRASA) + 0.030 * ruido(self.lugar, 2.6 * MM, 51)
        mate = mate - 0.05 * self.parpado
        for valor, donde in (
            (0.36, self.labio), (0.88, 0.95 * self.pelos), (0.95, self.hondo), (0.55, self.cuello),
            (0.30, (self.fila < 3.6) * escalon(self.fila, 0.3, 1.2)),
        ):
            mate = mate + (valor - mate) * donde
        return np.clip(mate, 0.05, 1)

    def relieve(self):
        poro = 0.22 + _bultos(self.cm, POROS)
        poro = poro * (1 - 0.8 * self.oreja) * (1 - self.pelos)
        altura = alturas(self.lugar, poro, self.labio, self.parpado * (self.fila > 4.5), 1 - self.cuello)
        altura += 0.10 * MM * self.fino * (1 - self.labio) + 0.045 * MM * self.pelos
        return mapa_de_normales(self.t, altura * (1 - self.hondo))

    def imagenes(self):
        """Color, normales y, en una imagen, la luz del ambiente (rojo), la rugosidad (verde) y lo que deja pasar la luz (azul)."""
        t = self.t
        luz = self.luz ** (1.4 - 0.7 * self.fosa)  # en la nariz, la carne deja pasar parte
        luz = np.clip(luz + (1 - luz) * np.maximum(self.cuello, 0.5 * self.lagrimal), 0, 1) * (1 - 0.6 * self.tapado)
        fino = self.oreja * (1 - escalon(t.suavizar(t.de(self.partes.grosor), 9 * t.lado // 1024), 0.003, 0.014))
        orm = np.stack([luz, self.rugosidad(), fino], 1)
        color = np.clip(a_srgb(np.exp(self.color)), 0, 1)
        return tuple(
            con_margen(t.imagen(x.astype(np.float32)), t.dentro, fondo, 14)
            for x, fondo in ((color, a_srgb(np.exp(self.partes.tono))), (self.relieve(), [0.5, 0.5, 1.0]), (orm, [1.0, 0.55, 0.0]))
        )
