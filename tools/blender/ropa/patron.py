"""Patrones: contornos planos que se triangulan y se cosen entre sí."""

from dataclasses import dataclass, field

import numpy as np
from mathutils.geometry import delaunay_2d_cdt


def curva(puntos, paso=None, tramos=None):
    """Curva suave por los puntos, repartida en trozos iguales. Las esquinas se respetan."""
    p = np.asarray(puntos, float)
    t = np.linspace(0, 1, 40, endpoint=False)[:, None]
    tramo = np.diff(p, axis=0)
    largos = np.maximum(np.linalg.norm(tramo, axis=1, keepdims=True), 1e-9)
    tramo = tramo / largos
    antes, despues = np.r_[tramo[:1], tramo], np.r_[tramo, tramo[-1:]]
    media = antes + despues
    media /= np.maximum(np.linalg.norm(media, axis=1, keepdims=True), 1e-9)
    esquina = (antes * despues).sum(1) < 0.45
    llega, sale = media.copy(), media.copy()
    llega[esquina], sale[esquina] = antes[esquina], despues[esquina]
    finos = []
    for i, largo in enumerate(largos[:, 0]):
        b, c, m0, m1 = p[i], p[i + 1], sale[i] * largo, llega[i + 1] * largo
        finos.append(
            (2 * t**3 - 3 * t**2 + 1) * b + (t**3 - 2 * t**2 + t) * m0
            + (3 * t**2 - 2 * t**3) * c + (t**3 - t**2) * m1
        )
    finos = np.r_[np.concatenate(finos), p[-1:]]
    recorrido = np.r_[0, np.cumsum(np.linalg.norm(np.diff(finos, axis=0), axis=1))]
    tramos = tramos or max(1, round(recorrido[-1] / paso))
    s = np.linspace(0, recorrido[-1], tramos + 1)
    return np.stack([np.interp(s, recorrido, finos[:, i]) for i in range(2)], 1)


def espejo(puntos):
    """El mismo tramo al otro lado del eje de la prenda, recorrido al revés."""
    return (np.asarray(puntos) * [-1, 1])[::-1]


def casar(linea, punto, final=False):
    """Lleva el principio de una línea, o su final, a un punto y reparte la diferencia a lo largo de ella."""
    parte = np.linspace(1, 0, len(linea))[:: -1 if final else 1, None] ** 2
    return linea + (punto - linea[-1 if final else 0]) * parte


def dentro(poligono, p):
    """Qué puntos caen dentro de un polígono."""
    poligono, p = np.asarray(poligono), np.asarray(p)
    x, y = p[..., 0], p[..., 1]
    cruces = np.zeros(x.shape, bool)
    for (x0, y0), (x1, y1) in zip(poligono, np.roll(poligono, -1, 0)):
        if y0 != y1:
            cruces ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return cruces


def distancia_a(linea, p):
    """Distancia de cada punto a una línea quebrada."""
    linea, p = np.asarray(linea, float), np.asarray(p)
    menor = np.full(p.shape[:-1], np.inf)
    for a, b in zip(linea[:-1], linea[1:]):
        d = b - a
        t = np.clip(((p - a) @ d) / max(d @ d, 1e-12), 0, 1)
        menor = np.minimum(menor, np.linalg.norm(p - a - t[..., None] * d, axis=-1))
    return menor


@dataclass
class Panel:
    """Una pieza de tela. `contorno` va en orden contrario al reloj, visto por delante."""

    contorno: list  # (nombre del tramo, puntos)
    pliegues: list = field(default_factory=list)  # líneas de lado a lado que siguen las aristas
    detras: bool = False  # su cara de fuera es la que no se ve en el plano

    def triangular(self, paso):
        borde, indices = [], {}
        for nombre, puntos in self.contorno:
            indices[nombre] = np.arange(len(borde), len(borde) + len(puntos))
            borde.extend(puntos[:-1])
        n = len(borde)
        indices = {k: i % n for k, i in indices.items()}
        borde = np.array(borde)
        fijos, aristas = [borde], [(i, (i + 1) % n) for i in range(n)]
        vuelta = np.r_[borde, borde[:1]]
        pliegues = [linea[dentro(borde, linea) & (distancia_a(vuelta, linea) > paso * 0.5)] for linea in self.pliegues]
        for linea in pliegues:
            k = sum(map(len, fijos))
            fijos.append(linea)
            # Sus extremos se atan al vértice más cercano del contorno.
            inicio, final = (int(np.linalg.norm(borde - linea[e], axis=1).argmin()) for e in (0, -1))
            cual = [inicio, *range(k, k + len(linea)), final]
            aristas += list(zip(cual[:-1], cual[1:]))
        fijos = np.concatenate(fijos)

        # Red de triángulos equiláteros, simétrica respecto al eje.
        alto = paso * np.sqrt(3) / 2
        filas = np.arange(np.floor(borde[:, 1].min() / alto), np.ceil(borde[:, 1].max() / alto) + 1)
        mitad = np.ceil(np.abs(borde[:, 0]).max() / paso) + 1
        columnas = np.arange(-mitad, mitad + 1)
        red = np.array([((c + 0.5 * (f % 2)) * paso, f * alto) for f in filas for c in columnas])
        red = red[dentro(borde, red)]
        red = red[distancia_a(vuelta, red) > paso * 0.62]
        for linea in pliegues:
            red = red[distancia_a(linea, red) > paso * 0.62]
        sueltos = len(fijos)
        puntos = np.r_[fijos, red]
        for repaso in range(6):
            v, _, caras, origen, *_ = delaunay_2d_cdt(puntos.tolist(), aristas, [list(range(n))], 1, 1e-7)
            v, caras = np.array(v), np.array(caras)
            de = np.array([min(o) if o else -1 for o in origen])
            if (de < 0).any() or len(set(de)) != len(de):
                raise SystemExit("El patrón se cruza consigo mismo")
            caras = de[caras]
            if repaso == 5:
                break
            suma, cuenta = np.zeros_like(puntos), np.zeros(len(puntos))
            for i in range(3):
                for j in (1, 2):
                    np.add.at(suma, caras[:, i], puntos[caras[:, (i + j) % 3]])
                    np.add.at(cuenta, caras[:, i], 1)
            puntos[sueltos:] = (suma / np.maximum(cuenta, 1)[:, None])[sueltos:]
        a, b, c = (puntos[caras[:, i]] for i in range(3))
        area = (b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]
        al_reves = (area < 0) != self.detras
        caras[al_reves] = caras[al_reves][:, ::-1]
        usados = np.unique(caras)
        nuevo = np.full(len(puntos), -1)
        nuevo[usados] = np.arange(len(usados))
        return puntos[usados], nuevo[caras], {k: nuevo[i] for k, i in indices.items()}


@dataclass
class Patron:
    """Paneles ya cosidos. Un vértice de costura es uno solo; su lugar en el plano, uno por panel."""

    caras: np.ndarray  # (m, 3) vértices cosidos
    plano: np.ndarray  # (m, 3, 2) lugar de cada esquina en su panel
    panel: np.ndarray  # (m,) nombre del panel
    tramos: dict  # (panel, tramo): vértices en orden
    total: int
    reposo: np.ndarray = None  # (m, 3, 2) forma sin tensión, si no es la del plano
    guias: tuple = ()  # costuras que `malla.suavizar` solo alisa a lo largo

    def __post_init__(self):
        if self.reposo is None:
            self.reposo = self.plano

    def por_vertice(self):
        """Un lugar en el plano y un panel por vértice; en las costuras, los del primer panel."""
        plano, panel = np.zeros((self.total, 2)), np.empty(self.total, self.panel.dtype)
        for c in range(len(self.caras) - 1, -1, -1):
            plano[self.caras[c]], panel[self.caras[c]] = self.plano[c], self.panel[c]
        return plano, panel


def coser(paneles, costuras, paso):
    """`costuras` son parejas de (panel, tramo). Con un tercer valor cierto, el segundo se recorre al revés."""
    piezas = {k: p.triangular(paso) for k, p in paneles.items()}
    inicio, total = {}, 0
    for k, (v, _, _) in piezas.items():
        inicio[k], total = total, total + len(v)
    padre = np.arange(total)

    def raiz(i):
        while padre[i] != i:
            i = padre[i]
        return i

    for (pa, ta), (pb, tb), *al_reves in costuras:
        ia, ib = piezas[pa][2][ta] + inicio[pa], piezas[pb][2][tb] + inicio[pb]
        ib = ib[::-1] if any(al_reves) else ib
        if len(ia) != len(ib):
            raise SystemExit(f"Las costuras {pa}/{ta} y {pb}/{tb} no tienen los mismos puntos")
        for a, b in zip(ia, ib):
            a, b = sorted((raiz(a), raiz(b)))
            padre[b] = a
    raices = np.array([raiz(i) for i in range(total)])
    unicos, de = np.unique(raices, return_inverse=True)
    return Patron(
        np.concatenate([de[c + inicio[k]] for k, (_, c, _) in piezas.items()]),
        np.concatenate([v[c] for v, c, _ in piezas.values()]),
        np.concatenate([np.full(len(c), k) for k, (_, c, _) in piezas.items()]),
        {(k, t): de[i + inicio[k]] for k, (_, _, tramos) in piezas.items() for t, i in tramos.items()},
        len(unicos),
    )
