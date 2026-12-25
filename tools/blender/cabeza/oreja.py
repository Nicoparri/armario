"""La oreja de la foto de perfil: su contorno y sus pliegues, sobre la de la cara media, que por dentro es casi lisa.

En la foto se ve la derecha. La izquierda es su reflejo.
"""

import numpy as np

from .geometria import ESPEJO, aristas_de, escalon, normales, triangular

# Cada pliegue de `puntos.json`: cuánto sale o se hunde y la mitad de su ancho, en milímetros.
PLIEGUES = {
    "surco": (-3.4, 1.3),  # entre el borde y el antihélix
    "antihelix": (2.6, 1.7),
    "rama": (3.6, 1.8),  # la que sale del antihélix hacia delante, sobre lo que en la media es un solo hueco
    "fosa": (-2.2, 1.8),  # entre esa rama y la de arriba
    "concha": (-2.2, 1.6),  # su borde de arriba y de atrás
    "raiz": (3.0, 1.8),  # la del borde, que parte en dos la concha
    "fondo": (-1.5, 3.0),
    "antitrago": (2.0, 2.0),
    "escotadura": (-1.6, 1.6),
    "trago": (1.0, 2.4),
    "lobulo": (0.8, 2.2),
}
ORILLA = 4  # filas de vértices en las que se apagan junto a la cara
REPARTE = 6  # veces que cada pliegue se reparte con los vértices de al lado: si no, seguiría los cuadros de la malla
PEGADA = 0.20  # parte de lo que sobresale que se recoge hacia la cabeza
ALCANCE = 9.0  # milímetros hacia dentro en los que se reparte lo que se mueve el contorno
LOBULO = (2.2, 10.0)  # milímetros que suben los lados del lóbulo, para que de frente acabe redondo, y hasta qué altura


def de_la_oreja(malla):
    """Qué vértices son de las orejas: en la textura tienen su propio sitio, a los lados."""
    uv = np.zeros((malla.capas.shape[1], 2))
    uv[malla.cuadros[malla.pagina == 0]] = malla.uv[malla.pagina == 0]
    return (np.minimum(uv[:, 0], 1 - uv[:, 0]) < 0.092) & (uv[:, 1] > 0.45) & (uv[:, 1] < 0.69)


def _a_la_linea(p, linea):
    """Distancia de cada punto a una línea quebrada, y a qué altura de ella queda lo más cercano."""
    a, b = linea[:-1], linea[1:]
    t = np.clip(((p[:, None] - a) * (b - a)).sum(-1) / ((b - a) ** 2).sum(-1), 0, 1)
    d = np.linalg.norm(p[:, None] - a - t[..., None] * (b - a), axis=-1)
    k = d.argmin(1)
    largos = np.r_[0, np.cumsum(np.linalg.norm(b - a, axis=1))]
    return d[np.arange(len(p)), k], largos[k] + t[np.arange(len(p)), k] * np.diff(largos)[k]


def esculpir(malla, capa, camara, marcas):
    """Da a las dos orejas la forma de la foto. `marcas` son las de esa foto, y `malla.pareja`, el vértice opuesto."""
    v = malla.capas[capa]
    suya = np.flatnonzero(de_la_oreja(malla) & (v[:, 0] < 0))
    vecinos = _vecinos(malla, suya)
    suelta = _suelta(vecinos, len(suya))[:, None]
    p = v[suya]
    p = p + _recoger(p, v, malla, suya) * suelta
    p = p + _redondear(p, camara, np.array(marcas["oreja"], float)) * suelta
    p = p + _lobulo(p) * suelta
    v[suya] = p
    sube, hacia = _plegar(p, normales(v, triangular(malla.cuadros))[suya], camara, marcas["pliegues_oreja"])
    v[suya] = p + _repartir(sube * suelta[:, 0], vecinos)[:, None] * hacia
    v[malla.pareja[suya]] = v[suya] * ESPEJO


def _vecinos(malla, suya):
    """Las aristas que tocan la oreja, en los dos sentidos y por el puesto en ella. Lo que no es oreja es el último."""
    puesto = np.full(malla.capas.shape[1], len(suya))
    puesto[suya] = np.arange(len(suya))
    a, b = puesto[aristas_de(malla.cuadros)[0]].T
    dentro = np.minimum(a, b) < len(suya)
    return np.r_[a[dentro], b[dentro]], np.r_[b[dentro], a[dentro]]


def _suelta(vecinos, cuantos):
    """De 0, donde la oreja se une a la cara, a 1: si se moviera entera, ahí quedaría un escalón."""
    (a, b), filas = vecinos, np.full(cuantos + 1, ORILLA)
    filas[-1] = 0
    for _ in range(ORILLA):
        np.minimum.at(filas, a, filas[b] + 1)
    return escalon(filas[:-1], 0, ORILLA)


def _recoger(p, v, malla, suya):
    """Lo que sobresale se mide desde el plano de la piel de alrededor."""
    es = np.zeros(len(v), bool)
    es[suya] = True
    mixtos = malla.cuadros[es[malla.cuadros].any(1) & ~es[malla.cuadros].all(1)]
    orilla = v[np.setdiff1d(mixtos, suya)]
    plano = np.linalg.lstsq(np.c_[orilla[:, 1:], np.ones(len(orilla))], orilla[:, 0], rcond=None)[0]
    sale = np.maximum(np.c_[p[:, 1:], np.ones(len(p))] @ plano - p[:, 0], 0)
    return np.c_[sale * PEGADA, np.zeros((len(p), 2))]


def _redondear(p, camara, contorno, pasos=72):
    """Lleva el borde de la malla al contorno marcado, cada vez menos hacia dentro."""
    u, lejos = camara.proyectar(p)
    mm = np.median(lejos) / camara.focal * 1000
    largos = np.r_[0, np.cumsum(np.linalg.norm(np.diff(contorno, axis=0), axis=1))]
    s = np.linspace(0, largos[-1], pasos)
    linea = np.stack([np.interp(s, largos, contorno[:, i]) for i in (0, 1)], 1)
    for _ in range(6):
        linea[1:-1] = (linea[:-2] + 2 * linea[1:-1] + linea[2:]) / 4
    sigue = np.gradient(linea, axis=0)
    fuera = np.c_[sigue[:, 1], -sigue[:, 0]] / np.linalg.norm(sigue, axis=1, keepdims=True)
    if ((linea - linea.mean(0)) * fuera).sum() < 0:
        fuera = -fuera
    falta = np.zeros(pasos)
    for i in range(pasos):
        d = u - linea[i]
        junto = np.abs(d @ np.array([-fuera[i, 1], fuera[i, 0]])) < 1.2 / mm
        falta[i] = -(d[junto] @ fuera[i]).max() if junto.any() else 0
    falta = np.clip(falta * mm, -3, 3) * np.minimum(1, np.minimum(np.arange(pasos), np.arange(pasos)[::-1]) / 6)
    for _ in range(12):
        falta[1:-1] = (falta[:-2] + 2 * falta[1:-1] + falta[2:]) / 4
    d, donde = _a_la_linea(u, linea)
    i = np.interp(donde, np.r_[0, np.cumsum(np.linalg.norm(np.diff(linea, axis=0), axis=1))], np.arange(pasos))
    cuanto = np.interp(i, np.arange(pasos), falta) * (1 - escalon(d * mm, 0.5, ALCANCE)) / 1000
    hacia = np.stack([np.interp(i, np.arange(pasos), fuera[:, k]) for k in (0, 1)], 1)
    return (np.c_[hacia, np.zeros(len(p))] * cuanto[:, None]) @ camara.giro


def _lobulo(p):
    """Lo que suben los dos lados del lóbulo respecto al medio, que en la cara media acaba en plano."""
    alto, abajo = (p[:, 2] - p[:, 2].min()) * 1000, np.abs(p[:, 0])
    dentro, fuera = np.percentile(abajo[alto < 3], [2, 98])
    t = np.clip((abajo - dentro) / (fuera - dentro), 0, 1)
    sube = LOBULO[0] / 1000 * (2 * (t - 0.6)) ** 2 * (1 - escalon(alto, 0.5, LOBULO[1]))
    return sube[:, None] * [0, 0, 1]


def _plegar(p, n, camara, lineas):
    """Cuánto sube cada vértice de la cara de fuera por las líneas que tiene cerca, y hacia dónde: la cámara."""
    u, lejos = camara.proyectar(p)
    mm = np.median(lejos) / camara.focal * 1000
    hacia = camara.posicion - p.mean(0)
    hacia /= np.linalg.norm(hacia)
    alto = sum(
        cuanto * np.exp(-((_a_la_linea(u, np.array(lineas[nombre], float))[0] * mm / ancho) ** 2))
        for nombre, (cuanto, ancho) in PLIEGUES.items()
    )
    return alto * escalon(n @ hacia, 0.05, 0.40) / 1000, hacia


def _repartir(valor, vecinos):
    """La media de cada vértice con sus vecinos, varias veces."""
    (a, b), valor = vecinos, np.r_[valor, 0]
    cuantos = np.maximum(np.bincount(a, minlength=len(valor)), 1)
    for _ in range(REPARTE):
        valor = (valor + np.bincount(a, valor[b], len(valor)) / cuantos) / 2
        valor[-1] = 0
    return valor[:-1]
