"""Forma de la zapatilla izquierda, levantada sobre las curvas y los puntos sacados de las fotos.

Mismas coordenadas que `camaras.py`: (u, w, z) en metros. Las superficies son rejillas
(filas, columnas, 3) cuyas columnas dan la vuelta a la zapatilla: la 0 en el talón y la 80 en la
punta, pasando primero por el lado exterior.
"""

import numpy as np
from cabeza.geometria import escalon, normales, triangular
from mathutils.bvhtree import BVHTree

COLUMNAS = 160
FILAS = 26


def suavizar(p, sigma, eje=0, cerrada=True):
    """Gaussiana a lo largo de un eje, en número de puntos."""
    p = np.moveaxis(p, eje, 0)
    n = len(p)
    d = np.abs(np.arange(n)[:, None] - np.arange(n))
    d = np.minimum(d, n - d) if cerrada else d
    nucleo = np.exp(-0.5 * (d / sigma) ** 2)
    nucleo /= nucleo.sum(1, keepdims=True)
    return np.moveaxis(np.tensordot(nucleo, p, 1), 0, eje)


def alisar(p, sigma):
    """Como `suavizar`, pero devolviendo lo que se pierde de tamaño: quita ondas y respeta la forma."""
    liso = suavizar(p, sigma)
    return liso + suavizar(p - liso, sigma)


def cerrar(p):
    """Repite la primera columna al final."""
    return np.concatenate([p, p[:, :1]], 1)


def rejilla(filas, columnas):
    """Cuadros de una rejilla, con la cara hacia fuera cuando las filas suben."""
    i, j = np.mgrid[: filas - 1, : columnas - 1]
    a = i * columnas + j
    return np.stack([a, a + columnas, a + columnas + 1, a + 1], -1).reshape(-1, 4)


def normales_de(p):
    n = normales(p.reshape(-1, 3), triangular(rejilla(*p.shape[:2]))).reshape(p.shape)
    if np.allclose(p[:, 0], p[:, -1]):
        n[:, 0] = n[:, -1] = n[:, 0] + n[:, -1]
    return n / np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)


def _recorrido(curva):
    lazo = np.concatenate([curva, curva[:1]])
    return lazo, np.r_[0, np.cumsum(np.linalg.norm(np.diff(lazo, axis=0), axis=1))]


def _en(lazo, s, donde):
    return np.stack([np.interp(donde, s, eje) for eje in lazo.T], -1)


def _marca(lazo, s, u, exterior):
    """Longitud recorrida hasta donde una mitad de la curva alcanza una distancia al talón."""
    fino = np.linspace(0, s[-1], 2000)
    p = _en(lazo, s, fino)
    punta = p[:, 0].argmax()
    tramo = np.arange(punta) if exterior else np.arange(1999, punta, -1)
    return fino[tramo[np.argmax(p[tramo, 0] >= u)]]


# Puntos que se corresponden en dos anillos, por su distancia al talón.
A_LA_BOCA = [
    (0.030, 0.045), (0.055, 0.062), (0.090, 0.092), (0.140, 0.138), (0.185, 0.176), (0.215, 0.196), (0.250, 0.207),
]  # fmt: skip
A_LA_SUELA = [(u, u) for u in (0.030, 0.060, 0.100, 0.145, 0.190, 0.235, 0.265)]


def _corresponder(abajo, arriba, parejas):
    """Reparte las columnas en el primer anillo y busca su pareja en el segundo."""
    (la, sa), (lb, sb) = _recorrido(abajo), _recorrido(arriba)
    punta = [s[np.argmax(l[:, 0])] for l, s in ((la, sa), (lb, sb))]
    a, b = [0.0], [0.0]
    for exterior, orden in ((True, parejas), (False, parejas[::-1])):
        for ua, ub in orden:
            a.append(_marca(la, sa, ua, exterior)), b.append(_marca(lb, sb, ub, exterior))
        if exterior:
            a.append(punta[0]), b.append(punta[1])
    a.append(sa[-1]), b.append(sb[-1])
    donde = np.r_[
        np.linspace(0, punta[0], COLUMNAS // 2, endpoint=False),
        np.linspace(punta[0], sa[-1], COLUMNAS // 2, endpoint=False),
    ]
    escala = sb[-1] / sa[-1]
    # Se redondean las esquinas de la correspondencia.
    desvio = suavizar(np.interp(donde, a, b) - donde * escala, 3)
    return _en(la, sa, donde), _en(lb, sb, (desvio + donde * escala) % sb[-1])


def hacia_fuera(anillo):
    """Normal horizontal de un anillo, hacia fuera de la zapatilla."""
    t = np.roll(anillo, -1, 0) - np.roll(anillo, 1, 0)
    n = np.c_[-t[:, 1], t[:, 0], np.zeros(len(t))]
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    return n * np.sign((n * (anillo - anillo.mean(0))).sum())


def tirar(p, puntos, metas, quietos, alcance=0.030, rigidez=0.05):
    """Mueve con suavidad una superficie para que unos puntos suyos lleguen a otros sitios."""
    puntos, metas = np.r_[puntos, quietos], np.r_[metas, quietos]

    def nucleo(a, b):
        d = np.linalg.norm(a[:, None] - b[None], axis=2) / alcance
        return np.exp(-d) * (1 + d)

    pesos = np.linalg.solve(nucleo(puntos, puntos) + rigidez * np.eye(len(puntos)), metas - puntos)
    return p + (nucleo(p.reshape(-1, 3), puntos) @ pesos).reshape(p.shape)


FUERA_DEL_CORTE = ("punta", "trasera", "puntera", "lengueta", "collar")


def corte(curvas, puntos, parejas=A_LA_BOCA, collar=(0.125, 0.155), punta=1.25, vuelta=0.0):
    """Exterior del corte, de la mediasuela a la boca.

    `collar` es dónde acaba el collar, desde el talón; `punta`, cuánto sube la puntera antes de
    tenderse; y `vuelta`, cuánto se mete hacia dentro el borde acolchado del talón al llegar arriba.
    """
    abajo, arriba = _corresponder(suavizar(curvas["mordida"], 1.2), suavizar(curvas["boca"], 1.0), parejas)
    abajo, arriba = suavizar(abajo, 1.2), suavizar(arriba, 1.0)
    fuera = hacia_fuera(abajo)
    hueco = np.linalg.norm(arriba - abajo, axis=1, keepdims=True)
    delante = escalon(abajo[:, :1], 0.20, 0.27)  # la puntera sube más vertical y luego se tiende
    al_salir = fuera * (0.10 + 0.05 * delante) + [0, 0, 1]
    llano = (arriba - abajo) * [1, 1, 0]
    llano /= np.maximum(np.linalg.norm(llano, axis=1, keepdims=True), 1e-6)
    collar = 1 - escalon(arriba[:, :1], *collar)
    talon = vuelta * (1 - escalon(arriba[:, :1], 0.030, 0.065))
    al_llegar = llano * (1 - 0.7 * collar * (1 - talon)) + [0, 0, 1] * (0.45 + 0.55 * collar) * (1 - 0.75 * talon)
    al_llegar /= np.linalg.norm(al_llegar, axis=1, keepdims=True)
    v = np.linspace(0, 1, FILAS)[:, None, None]
    h = [2 * v**3 - 3 * v**2 + 1, v**3 - 2 * v**2 + v, 3 * v**2 - 2 * v**3, v**3 - v**2]
    p = h[0] * abajo + h[1] * al_salir * hueco * (1 + (punta - 1) * delante) + h[2] * arriba + h[3] * al_llegar * hueco

    metas = np.array([x for n, x in puntos.items() if not n.startswith(FUERA_DEL_CORTE)])
    quietos = np.r_[p[0, ::3], p[-1, ::3]]
    for _ in range(3):
        d = np.linalg.norm(p.reshape(-1, 1, 3) - metas, axis=2)
        p = tirar(p, p.reshape(-1, 3)[d.argmin(0)], metas, quietos)
    return p


PERFIL = [  # mediasuela, de arriba abajo: avance hacia la suela, altura que baja y cuánto abomba
    (0.00, 0.00, 0.0), (0.02, -0.01, 0.35), (0.06, 0.01, 0.62), (0.13, 0.05, 0.80), (0.22, 0.13, 0.92),
    (0.33, 0.24, 1.0), (0.45, 0.37, 1.0), (0.57, 0.51, 0.92), (0.69, 0.65, 0.76), (0.81, 0.79, 0.52),
    (0.92, 0.91, 0.25), (1.00, 1.00, 0.0),
]  # fmt: skip


def mediasuela(curvas, borde):
    """Costado blanco, del borde del corte a la suela."""
    _, suela = _corresponder(suavizar(curvas["mordida"], 1.2), suavizar(curvas["suela"], 0.7), A_LA_SUELA)
    suela = suavizar(suela, 0.8)
    u, w = borde[:, :1], borde[:, 1:2]
    puente = np.exp(-(((u - 0.12) / 0.05) ** 2))
    talon = 1 - escalon(u, 0.02, 0.09)
    delante = escalon(u, 0.15, 0.20) * np.where(w < 0, 0.33, 0.55)
    panza = (0.0026 + 0.0014 * talon + 0.0012 * puente) * (1 - delante) * hacia_fuera(borde)
    return np.array([
        borde + (suela - borde) * [avance, avance, baja] + panza * abomba for avance, baja, abomba in PERFIL
    ])


LABIO = [(-1.4, 0.2), (0.1, 0.8), (1.2, 1.0), (2.1, 0.7), (2.6, -0.1)]  # milímetros hacia fuera y hacia arriba
PARED = (0.08, 0.30, 0.55, 0.80, 0.94, 1.0)


def cazoleta(curvas, borde):
    """Suela de una pieza que abraza el corte: un labio que lo tapa por abajo y la pared hasta el suelo."""
    _, suela = _corresponder(suavizar(curvas["mordida"], 1.2), suavizar(curvas["suela"], 0.7), A_LA_SUELA)
    fuera, suela = suavizar(hacia_fuera(borde), 1.5), suavizar(suela, 1.2)
    fuera /= np.linalg.norm(fuera, axis=1, keepdims=True)
    filas = [borde + fuera * a / 1000 + [0, 0, b / 1000] for a, b in LABIO]
    # En las fotos, abajo la suela se ve casi de canto: lo que se separa del corte se limita a lo que es posible.
    vuela = np.clip(((suela - borde) * fuera).sum(1), 0.0015, 0.0042)
    pie = borde + fuera * suavizar(vuela, 4)[:, None]
    pie[:, 2] = np.maximum(suela[:, 2], 0)
    for t in PARED:
        fila = filas[len(LABIO) - 1] * (1 - t) + pie * t
        filas.append(fila + fuera * (0.0007 * np.sin(np.pi * t) - 0.0010 * escalon(t, 0.84, 1.0)))
    return np.array(filas)


def piso(borde):
    """Cara de abajo de una suela lisa, del canto redondeado hacia el centro."""
    fuera = suavizar(hacia_fuera(borde), 1.5)
    u = np.clip(borde[:, 0], 0.04, 0.25)
    filas = [borde, borde - fuera * 0.0012 - [0, 0, 0.0009], borde - fuera * 0.0035 - [0, 0, 0.0013]]
    lados = (borde[: COLUMNAS // 2 + 1], borde[: COLUMNAS // 2 - 1 : -1])
    altura = np.mean([np.interp(u, p[:, 0], p[:, 2]) for p in lados], 0) - 0.0013
    eje = np.c_[u, np.full(COLUMNAS, 0.002), altura]
    return np.array(filas + [filas[-1] * (1 - t) + eje * t for t in (0.35, 0.7, 1.0)])


# --- Piezas que no salen en la textura de las fotos ---

GOMA = 0.0032  # grueso de la suela oscura sin los tacos
TACO = 0.0018


def suela(borde):
    """Suela oscura con tacos, del borde de la mediasuela hacia el centro."""
    fuera = hacia_fuera(borde)
    taco = np.where(np.arange(COLUMNAS) % 5 < 3, TACO, 0)[:, None] * [0, 0, 1]
    abajo = [0, 0, GOMA]
    # El centro es uno solo: su altura es la media de los dos lados a la misma distancia del talón.
    u = np.clip(borde[:, 0], 0.04, 0.25)
    lados = (borde[: COLUMNAS // 2 + 1], borde[: COLUMNAS // 2 - 1 : -1])
    altura = np.mean([np.interp(u, p[:, 0], p[:, 2]) for p in lados], 0) - GOMA
    eje = np.c_[u, np.full(COLUMNAS, 0.004), altura]
    filas = [
        borde - fuera * 0.0002,
        borde + fuera * 0.0007 - [0, 0, 0.0006],
        borde + fuera * 0.0005 - abajo,
        borde - fuera * 0.0006 - abajo - taco,
        borde - fuera * 0.0090 - abajo - taco,
        borde - fuera * 0.0100 - abajo,
    ]
    filas += [filas[-1] * (1 - t) + eje * t for t in (0.45, 1.0)]
    return np.array(filas)


def puntera(media, corte_, altura):
    """Refuerzo de goma que sube por la punta. `altura` da, por columna, la fila del corte a la que llega."""
    camino = np.concatenate([media[::-1], corte_[1:]])  # de la suela hacia arriba
    n = normales_de(cerrar(camino))[:, :-1]
    borde = len(media) - 1
    columnas = np.flatnonzero(altura > -borde)
    fino = np.linspace(columnas[0] - 1, columnas[-1] + 1, 2 * len(columnas) + 1)
    limite = np.interp(fino, np.arange(COLUMNAS), np.maximum(altura, -borde) + borde)
    t = np.r_[0, 0, np.linspace(0, 1, 11), 1, 1]
    grueso = np.r_[-0.0030, -0.0012, np.full(11, 0.0013), 0.0008, -0.0008]
    filas = []
    for tt, g in zip(t, grueso):
        fila, j = limite * tt, np.clip(fino, 0, COLUMNAS - 1)
        a, b = np.floor(fila).astype(int), np.floor(j).astype(int)
        c, d = np.minimum(a + 1, len(camino) - 1), np.minimum(b + 1, COLUMNAS - 1)
        fa, fb = (fila - a)[:, None], (j - b)[:, None]
        mezcla = lambda x: (  # noqa: E731
            (x[a, b] * (1 - fa) + x[c, b] * fa) * (1 - fb) + (x[a, d] * (1 - fa) + x[c, d] * fa) * fb
        )
        # En los extremos el refuerzo se afina hasta fundirse con la suela.
        fuerza = escalon(limite, 0, 6)[:, None]
        filas.append(mezcla(camino) + mezcla(n) * (g if g < 0 else g * (0.3 + 0.7 * fuerza)))
    p = np.array(filas)
    p[0] = p[2] - [0, 0, 0.0032]
    p[1] = p[2] - [0, 0, 0.0020]
    return p


ACOLCHADO = [(0.0015, 0.0004), (0.0034, -0.0006), (0.0052, -0.0030), (0.0064, -0.0070), (0.0068, -0.0130)]


def forro(corte_, columnas, plantilla):
    """Vuelta acolchada del collar y forro interior hasta la plantilla."""
    n = normales_de(cerrar(corte_))[:, :-1]
    fuera = suavizar(hacia_fuera(corte_[-1]), 2)
    borde = corte_[-1]
    filas = [borde] + [borde - fuera * dentro + [0, 0, sube] for dentro, sube in ACOLCHADO]
    for fila in range(FILAS - 9, 0, -5):
        p = corte_[fila] - n[fila] * 0.0060
        filas.append(np.c_[p[:, :2], np.maximum(np.minimum(p[:, 2], filas[-1][:, 2] - 0.002), plantilla)])
    ultima = filas[-1].copy()
    ultima[:, 2] = plantilla
    filas.append(ultima)
    return np.array(filas)[:, columnas]


def canto(corte_, columnas, plantilla):
    """Borde doblado de la abertura de los cordones y su revés, que se ve por los lados de la lengüeta."""
    n = normales_de(cerrar(corte_))[:, :-1]
    borde, antes = corte_[-1], corte_[-4]
    entra = borde - antes
    entra /= np.linalg.norm(entra, axis=1, keepdims=True)
    filas = [
        borde,
        borde + entra * 0.0007 - n[-1] * 0.0006,
        borde + entra * 0.0004 - n[-1] * 0.0017,
        *(corte_[fila] - n[fila] * 0.0022 for fila in (-4, -12, 2)),
    ]
    filas.append(filas[-1] * [1, 1, 0] + [0, 0, plantilla])
    return np.array(filas)[:, columnas]


def plantilla(borde, altura, metida=0.004):
    """Suelo interior, un poco metido bajo el forro."""
    p = borde[::2] - hacia_fuera(borde)[::2] * metida
    eje = np.c_[np.clip(p[:, 0], 0.045, 0.24), np.full(len(p), 0.003)]
    filas = [np.c_[p[:, :2] + (eje - p[:, :2]) * t, np.full(len(p), altura)] for t in (0, 0.5, 1)]
    return np.array(filas)


def arbol(*rejillas):
    v, q, n = [], [], 0
    for p in rejillas:
        q += (rejilla(*p.shape[:2]) + n).tolist()
        v += p.reshape(-1, 3).tolist()
        n = len(v)
    return BVHTree.FromPolygons(v, q)


def _hasta_el_pie(p, pie):
    """Distancia al pie de cada punto, negativa si está dentro, y la dirección que sale de él."""
    libre, sale = np.empty(p.shape[:2]), np.empty(p.shape)
    for i in np.ndindex(libre.shape):
        sitio, normal, _, d = pie.find_nearest(p[i].tolist())
        libre[i] = d if np.dot(p[i] - np.array(sitio), np.array(normal)) > 0 else -d
        sale[i] = normal
    return libre, sale


def apartar(p, pie, holgura=0.0012):
    """Saca del pie los puntos del forro que se le meten, como si el acolchado cediera."""
    libre, sale = _hasta_el_pie(p, pie)
    return p + sale * np.maximum(holgura - libre, 0)[..., None]


def calzar(corte_, pie, holgura=0.0042):
    """Ensancha el corte donde el pie del maniquí lo tocaría, como lo haría un pie de verdad."""
    n = normales_de(cerrar(corte_))[:, :-1]
    libre, _ = _hasta_el_pie(corte_, pie)
    libre[0] = holgura
    falta = np.clip(holgura - libre, 0, 0.012)
    for _ in range(4):  # el tirón se reparte alrededor sin perder lo que hace falta
        falta = np.maximum(falta, suavizar(suavizar(falta, 3, 1), 1.6, 0, cerrada=False))
    falta = suavizar(suavizar(falta, 1.5, 1), 1.0, 0, cerrada=False)
    falta *= escalon(np.arange(FILAS), 0, 4)[:, None]
    return corte_ + n * falta[..., None]
