"""Mechones de pelo: su dibujo, su forma y la luz que les llega.

Un mechón son unas cuantas tiras alrededor de una línea ondulada, como las tejas de un canalón: así tiene
cuerpo desde cualquier lado. Aquí no se sabe nada del peinado, que está en `pelo.py`.
"""

import math

import numpy as np
from mathutils.bvhtree import BVHTree

from .geometria import escalon

ANCHO, ALTO, COLUMNAS = 2048, 1024, 32
LARGO = 632  # filas del atlas que ocupan los mechones, de la raíz a la punta
NUCA = np.s_[656:1008]  # y las del pelo corto de la nuca; alrededor queda un hueco para que no se mezclen
LLENOS, RALOS, SUELTOS = range(0, 16), range(16, 24), range(24, 32)


def unitario(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def punto(a, b):
    return (a * b).sum(-1, keepdims=True)


def tramo(t, valores):
    """Interpolación suave entre valores repartidos a distancias iguales de 0 a 1."""
    x, v = np.linspace(0, 1, len(valores)), np.asarray(valores)
    i = np.clip(np.searchsorted(x, t, "right") - 1, 0, len(v) - 2)
    return v[i] + (v[i + 1] - v[i]) * escalon(t, x[i], x[i + 1])


def campo(semilla, onda, salidas=1):
    """Ruido que cambia despacio, en unos `onda` metros: los mechones vecinos se parecen."""
    azar = np.random.default_rng(semilla)
    w = azar.normal(0, 2 * math.pi / onda / 1.7, (6, salidas, 3))
    fase = azar.uniform(0, 2 * math.pi, (6, salidas))
    return lambda p: np.sin(np.einsum("...c,ijc->...ij", p, w) + fase).sum(-2) / math.sqrt(3)


class Apoyo:
    """La piel sobre la que descansa el pelo: distancia con signo y normal en cualquier punto.

    Se calcula una vez en una rejilla: después se lee deprisa en miles de puntos a la vez.
    """

    def __init__(self, v, triangulos, minimo, maximo, paso=0.005):
        self.minimo, self.paso = np.asarray(minimo), paso
        self.forma = np.ceil((np.asarray(maximo) - minimo) / paso).astype(int) + 1
        arbol = BVHTree.FromPolygons(v.tolist(), triangulos.tolist())
        a, b, c = (v[triangulos[:, i]] for i in range(3))
        caras = unitario(np.cross(b - a, c - a))
        puntos = np.stack(np.meshgrid(*map(np.arange, self.forma), indexing="ij"), -1) * paso + minimo
        self.valores = np.empty((*self.forma, 4), np.float32)
        for i in np.ndindex(*self.forma):
            cerca, _, cual, lejos = arbol.find_nearest(puntos[i].tolist())
            d = puntos[i] - cerca
            signo = 1 if d @ caras[cual] >= 0 else -1
            self.valores[i] = signo * lejos, *(d / lejos * signo if lejos > 1e-5 else caras[cual])

    def __call__(self, p):
        q = (p - self.minimo) / self.paso
        i = np.clip(np.floor(q).astype(int), 0, self.forma - 2)
        f = np.clip(q - i, 0, 1)
        x = 0
        for esquina in np.ndindex(2, 2, 2):
            peso = np.prod(np.where(esquina, f, 1 - f), axis=-1, keepdims=True)
            x = x + peso * self.valores[tuple(np.moveaxis(i + esquina, -1, 0))]
        return x[..., 0], unitario(x[..., 1:])


def repartir(puntos, radios, azar):
    """Números de unos puntos que no se acercan entre sí más que su radio."""
    elegidos, sitios = [], np.empty_like(puntos)
    for i in azar.permutation(len(puntos)):
        d = sitios[: len(elegidos)] - puntos[i]
        if not len(d) or np.einsum("ij,ij->i", d, d).min() > radios[i] ** 2:
            sitios[len(elegidos)] = puntos[i]
            elegidos.append(i)
    return np.array(elegidos)


# --- dibujo ------------------------------------------------------------------------------------

def _hebras(azar, tipo, w, t):
    """Pelos de una columna: hondura, centro en cada fila, recorrido, grosor, tono y calidez."""
    haces, por_haz, abre, grueso, corta, escapan = {
        "lleno": (6, 8, 0.27, 1.35, 0.72, 7), "ralo": (5, 4, 0.30, 1.25, 0.55, 7), "suelto": (6, 1, 0.38, 1.1, 0.5, 0),
    }[tipo]
    llegadas = azar.uniform(0.25, 0.75, 3 if tipo == "lleno" else 5)
    for _ in range(escapan):
        # Pelos que se apartan: sin ellos, el borde del mechón sería una línea.
        lado, sale, corre = azar.choice([-1, 1]), azar.uniform(0.15, 0.34), azar.uniform(0.02, 0.16)
        x = 0.5 + lado * np.clip(sale + corre * np.sin(azar.uniform(0, 3) + azar.uniform(2, 6) * t), 0, 0.46)
        nace = azar.uniform(0, 0.4)
        yield 1.0, x * w, (t - nace) / azar.uniform(0.35, 1 - nace), 0.95, azar.lognormal(0, 0.3), azar.normal()
    for h in range(haces):
        sale = 0.5 + abre * ((h + 0.5) / haces * 2 - 1) + azar.normal(0, 0.03)
        llega, acaba = azar.choice(llegadas) + azar.normal(0, 0.05), azar.uniform(corta, 1.0)
        tono, hondo, calor = azar.lognormal(0, 0.20), azar.random(), azar.normal()
        fase, vueltas, onda = azar.uniform(0, 6.3), azar.uniform(0.7, 1.7), azar.uniform(0.015, 0.05)
        for _ in range(por_haz):
            nace, fin = azar.uniform(0, 0.08), acaba * azar.uniform(0.78, 1.0)
            aparte = azar.normal(0, 0.055 if por_haz > 1 else 0) * (1 - 0.7 * escalon(t, 0.3, 1.0))
            x = sale + (llega - sale) * escalon(t, 0.1, 1.05) * 0.8 + aparte
            x = x + onda * np.sin(fase + 6.283 * vueltas * t) * t
            x = x + azar.normal(0, 0.02) * np.sin(azar.uniform(0, 6.3) + azar.uniform(5, 12) * t)
            yield (
                hondo * 0.5 + azar.random() * 0.5, x * w, (t - nace) / (fin - nace),
                grueso * azar.uniform(0.75, 1.25), tono * azar.lognormal(0, 0.34), calor + azar.normal(0, 0.7),
            )


def _columna(azar, tipo, w, alto):
    """Un mechón visto de cara, de la raíz (arriba) a la punta: luz, calidez y opacidad."""
    t = (np.arange(alto) + 0.5) / alto
    luz, calor, opaco = (np.zeros((alto, w), np.float32) for _ in range(3))
    luz += 0.5
    x = np.arange(w) + 0.5
    for hondo, centro, u, grueso, tono, calidez in sorted(_hebras(azar, tipo, w, t), key=lambda h: h[0]):
        en, u = (u > 0) & (u < 1), np.clip(u, 0, 1)
        radio = (grueso * (1.15 - 0.75 * u**2))[:, None]
        d = np.abs(x - centro[:, None])
        m = np.clip(radio + 0.5 - d, 0, 1) * (en * np.minimum(1, (1 - u) / 0.15) * np.minimum(1, u / 0.04))[:, None]
        # Los de debajo, más oscuros; y cada pelo, más claro en el centro que en los bordes.
        brillo = tono * (0.30 + 0.85 * hondo) * (1 - 0.35 * np.clip(d / (radio + 0.5), 0, 1) ** 2)
        brillo = brillo * (1 + 0.14 * np.sin(azar.uniform(0, 6.3) + azar.uniform(6, 16) * t))[:, None]
        luz, calor = luz + (brillo - luz) * m, calor + (calidez - calor) * m
        opaco = 1 - (1 - opaco) * (1 - m)
    return luz, calor, opaco


def atlas(semilla=7):
    """Los mechones dibujados, uno por columna: color, relativo al del pelo, y opacidad."""
    azar, w = np.random.default_rng(semilla), ANCHO // COLUMNAS
    luz, calor, opaco = (np.zeros((ALTO, ANCHO), np.float32) for _ in range(3))
    for tipo, columnas in (("lleno", LLENOS), ("ralo", RALOS), ("suelto", SUELTOS)):
        for columna in columnas:
            hueco = np.s_[:LARGO, columna * w : (columna + 1) * w]
            luz[hueco], calor[hueco], opaco[hueco] = _columna(azar, tipo, w, LARGO)
    return luz[..., None] * (1 + np.array([0.07, 0.0, -0.06]) * np.clip(calor, -1.5, 1.5)[..., None]), opaco


def trazar(dibujo, x, y, grueso, fuerza, pasos=96):
    """Pelos sueltos, uno por fila de `x` e `y` (en píxeles), que se afinan hacia la punta, sobre una imagen."""
    u = np.linspace(0, 1, pasos)
    entre = np.maximum(1 - np.abs(u * (x.shape[1] - 1) - np.arange(x.shape[1])[:, None]), 0)
    x, y = (x @ entre).ravel(), (y @ entre).ravel()
    radio = (grueso[:, None] * (1 - 0.6 * u)).ravel()
    fuerza = (fuerza[:, None] * np.minimum(1, (1 - u) / 0.3) * np.minimum(1, u / 0.1 + 0.3)).ravel()
    alto, ancho = dibujo.shape
    fila, columna = np.floor(y).astype(int), np.floor(x).astype(int)
    for a, b in np.ndindex(4, 4):
        i, j = fila + a - 1, columna + b - 1
        en = (i >= 0) & (i < alto) & (j >= 0) & (j < ancho)
        m = np.clip(radio + 0.5 - np.hypot(y - i, x - j), 0, 1) * fuerza
        np.maximum.at(dibujo.reshape(-1), (i * ancho + j)[en], m[en].astype(dibujo.dtype))


# --- forma -------------------------------------------------------------------------------------

def ondular(puntos, fuera, m, tramos):
    """Eje de cada mechón: su guía, con una onda alrededor.

    `m` lleva, por mechón: guia, a y b (sitio alrededor de la guía), parte (de la guía que recorre), metros,
    fase, sentido, onda y rizo.
    """
    g, s = m["guia"][:, None], np.linspace(0, 1, tramos + 1)
    x = m["parte"][:, None] * s * (puntos.shape[1] - 1)
    i = np.minimum(x.astype(int), puntos.shape[1] - 2)
    f = (x - i)[..., None]
    base, U = (c[g, i] * (1 - f) + c[g, i + 1] * f for c in (puntos, fuera))
    T = unitario(np.gradient(base, axis=1))
    U = unitario(U - punto(U, T) * T)
    W = np.cross(T, U)
    junta = tramo(s, [1.0, 0.95, 0.70, 0.45])
    vuelta = m["fase"][:, None] + (m["sentido"] * 2 * math.pi * m["metros"] * m["parte"] / m["onda"])[:, None] * s
    radio = m["rizo"][:, None] * tramo(s, [0.0, 0.55, 0.95, 1.15])
    lado = m["a"][:, None] * junta + radio * (np.cos(vuelta) - np.cos(m["fase"])[:, None] * (1 - s))
    alto = m["b"][:, None] * junta + 0.62 * radio * (np.sin(vuelta) - np.sin(m["fase"])[:, None] * (1 - s))
    return base + W * lado[..., None] + U * alto[..., None]


def afinar(eje):
    """Un punto más en medio de cada tramo, sobre la curva suave que pasa por los que hay."""
    antes = np.concatenate([2 * eje[:, :1] - eje[:, 1:2], eje, 2 * eje[:, -1:] - eje[:, -2:-1]], 1)
    medio = (9 * (antes[:, 1:-2] + antes[:, 2:-1]) - antes[:, :-3] - antes[:, 3:]) / 16
    sale = np.empty((len(eje), 2 * eje.shape[1] - 1, 3))
    sale[:, ::2], sale[:, 1::2] = eje, medio
    return sale


def _marco(eje, normal):
    """Direcciones de cada mechón: hacia dónde sigue y cuál es su cara de fuera, sin giros bruscos."""
    T = unitario(np.gradient(eje, axis=1))
    U = np.empty_like(eje)
    U[:, 0] = unitario(normal[:, 0] - punto(normal[:, 0], T[:, 0]) * T[:, 0] + 1e-4)
    for k in range(1, eje.shape[1]):
        U[:, k] = U[:, k - 1] * 0.6 + normal[:, k]
        U[:, k] = unitario(U[:, k] - punto(U[:, k], T[:, k]) * T[:, k])
    return T, U


def tiras(eje, normal, radio, angulos, ancho, columnas, azar):
    """Las tiras que rodean cada mechón: centro, medio ancho, dirección del ancho y columna del atlas."""
    M, K = eje.shape[:2]
    T, U = _marco(eje, normal)
    W, s = np.cross(T, U), np.linspace(0, 1, K)
    cual = np.repeat(np.arange(M), len(angulos))
    giro = np.tile(angulos, M)[:, None] + azar.normal(0, 0.2, (len(cual), 1)) + azar.normal(0, 0.4, (len(cual), 1)) * s
    grueso = radio[cual, None] * tramo(s, [0.50, 1.0, 0.80, 0.22])
    rad = U[cual] * np.cos(giro)[..., None] + W[cual] * np.sin(giro)[..., None]
    lado = W[cual] * np.cos(giro)[..., None] - U[cual] * np.sin(giro)[..., None]
    # Hacia la punta, cada tira se va un poco por su lado.
    va = W[cual, :1] * azar.normal(0, 0.6, (len(cual), 1, 1)) + U[cual, :1] * azar.normal(0, 0.35, (len(cual), 1, 1))
    return {
        "centro": eje[cual] + rad * 0.75 * grueso[..., None] + va * (radio[cual, None] * s**2)[..., None],
        "medio": grueso * ancho * azar.uniform(0.85, 1.15, (len(cual), 1)),
        "lado": lado, "rad": rad, "cabeza": normal[cual], "mechon": cual, "columna": azar.choice(columnas, len(cual)),
    }


def _pasos_justos(bordes, tolerancia, giro):
    """Reparte cada tira en los menos cuadros posibles, sin apartarse más de `tolerancia` de su forma ni doblar en uno
    más de `giro` grados.

    `bordes` son los dos vértices de cada paso. Devuelve, por cuadro, su tira y los pasos entre los que va.
    """
    M, K = bordes.shape[:2]
    rumbo = unitario(np.gradient(bordes.mean(2), axis=1))
    coste, desde = np.full((M, K), np.inf), np.zeros((M, K), int)
    coste[:, 0] = 0
    for j in range(1, K):
        for i in range(j):
            u = (np.arange(i + 1, j) - i)[:, None, None] / (j - i)
            va = bordes[:, j : j + 1] - bordes[:, i : i + 1]
            d = bordes[:, i + 1 : j] - bordes[:, i : i + 1] - va * u
            # A lo largo del pelo casi no se nota.
            d = d - 0.6 * punto(d, unitario(va)) * unitario(va)
            lejos = np.linalg.norm(d, axis=-1).max((1, 2), initial=0) / tolerancia
            sigue = (rumbo[:, i] * rumbo[:, j]).sum(-1) > np.cos(np.radians(giro))
            c = coste[:, i] + np.where((lejos <= 1) & sigue | (j == i + 1), 1 + 0.01 * lejos, np.inf)
            mejor = c < coste[:, j]
            coste[mejor, j], desde[mejor, j] = c[mejor], i
    salen, m, j = [], np.arange(M), np.full(M, K - 1)
    while len(m):
        i = desde[m, j]
        salen.append(np.c_[m, i, j])
        m, j = m[i > 0], i[i > 0]
    salen = np.concatenate(salen)
    return salen[np.lexsort((salen[:, 1], salen[:, 0]))].T


def malla_de_tiras(t, azar, tolerancia, giro):
    """Dos vértices por cada paso de una tira: posición, normal, dirección del ancho, sitio en el atlas y área.

    `tolerancia` y `giro` van por tira: son los de `_pasos_justos`.
    """
    M, K = t["centro"].shape[:2]
    borde = t["lado"] * t["medio"][..., None]
    # La normal gira de un borde al otro, como si el mechón fuera redondo.
    n = unitario(t["cabeza"] * 0.6 + t["rad"] * 0.4)
    x = np.array([0.03, 0.97])
    x = (t["columna"][:, None] + np.where(azar.random((M, 1)) < 0.5, x, x[::-1])) / COLUMNAS
    fila = 1 - (4 + (LARGO - 8) * np.linspace(0, 1, K)) / ALTO
    largo = np.linalg.norm(np.diff(t["centro"], axis=1, prepend=t["centro"][:, :1]), axis=2)
    bordes = np.stack([t["centro"] - borde, t["centro"] + borde], 2)
    tira, desde, hasta = _pasos_justos(bordes, tolerancia, giro)
    a, b = (2 * (K * tira + paso) for paso in (desde, hasta))
    return {
        "v": bordes.reshape(-1, 3),
        "n": np.stack([unitario(n - t["lado"] * 0.4), unitario(n + t["lado"] * 0.4)], 2).reshape(-1, 3),
        "lado": np.repeat(t["lado"], 2, axis=1).reshape(-1, 3),
        "uv": np.stack(np.broadcast_arrays(x[:, None], fila[None, :, None]), -1).reshape(-1, 2),
        "area": np.repeat(largo * t["medio"], 2, axis=1).ravel(),
        "cuadros": np.stack([a, a + 1, b + 1, b], 1), "tira": tira,
    }


# --- luz ---------------------------------------------------------------------------------------

def luz_entre_el_pelo(v, area, normales, piel, paso=0.003, rayos=20, alcance=0.042, tapa=0.38):
    """Cuánta luz llega a cada punto entre los demás mechones: de 0, tapado del todo, a 1.

    `area` es el trozo de pelo que hay en cada punto. La luz de arriba cuenta más que la de abajo.
    """
    minimo = v.min(0) - 3 * paso
    forma = np.ceil((v.max(0) - minimo) / paso).astype(int) + 4
    denso = np.zeros(forma, np.float32)
    q = (v - minimo) / paso
    i = np.floor(q).astype(int)
    for esquina in np.ndindex(2, 2, 2):
        peso = np.prod(np.where(esquina, q - i, 1 - q + i), axis=1) * area
        np.add.at(denso, tuple((i + esquina).T), peso)
    denso *= tapa / paso**3
    celdas = np.stack(np.meshgrid(*map(np.arange, forma), indexing="ij"), -1) * paso + minimo
    denso[piel(celdas)[0] < 0.0005] = 3000  # dentro de la cabeza no entra
    k = np.arange(rayos) + 0.5
    alto, giro = 1 - 2 * k / rayos, k * math.pi * (3 - math.sqrt(5))
    hacia = np.c_[np.sqrt(1 - alto**2) * np.cos(giro), np.sqrt(1 - alto**2) * np.sin(giro), alto]
    luz, total = np.zeros(len(v)), np.zeros(len(v))
    for d in hacia:
        peso = (0.45 + 0.55 * escalon(d[2], -0.6, 0.7)) * np.maximum(normales @ d + 0.25, 0)
        fondo = np.zeros(len(v))
        for r in np.arange(1, int(alcance / paso) + 1) * paso:
            j = np.round((v + d * r - minimo) / paso).astype(int)
            en = ((j >= 0) & (j < forma)).all(1)
            fondo[en] += denso[tuple(j[en].T)] * paso
        luz += peso * np.exp(-fondo)
        total += peso
    return luz / np.maximum(total, 1e-6)
