"""Lengüeta, tiradores de cinta y cordones, apoyados en el corte ya puesto en el pie."""

import numpy as np
from cabeza.geometria import escalon
from mathutils import Vector

from .horma import arbol, cerrar, normales_de, suavizar

CENTRO = np.array([0.100, 0.0, 0.045])  # punto del interior del pie desde el que se mira la lengüeta
GRUESO_CINTA = 0.0015
RADIO = 0.0025  # del cordón
OJAL = -4.5  # alto con el que se marcan los extremos que entran por un ojal


# --- Lengüeta ---

FILAS_L, MEDIA_L = 31, 11  # filas de abajo arriba; columnas a cada lado del centro
ARRIBA = 74  # grados hasta el borde de arriba


def _distancia(arbol, direcciones, desde_fuera, centro=CENTRO):
    """Distancia del centro a una superficie en cada dirección (infinito si no la hay)."""
    r = np.full(direcciones.shape[:2], np.inf)
    for i, j in np.ndindex(r.shape):
        d = Vector(direcciones[i, j])
        if desde_fuera:
            sitio = arbol.ray_cast(Vector(centro) + d * 0.3, -d)[0]
        else:
            sitio = arbol.ray_cast(Vector(centro), d)[0]
        if sitio is not None:
            r[i, j] = (sitio - Vector(centro)).length
    return r


ANCHOS = ([10, 15, 21, 27, 28, 27], [10, 18, 27, 36, 35, 32])  # grados a cada lado, de abajo arriba


def lengueta(pie, corte, desde=3, hasta=ARRIBA, anchos=ANCHOS, centro=CENTRO, esquinas=-4, grueso=0.0062):
    """Rejillas de fuera y de dentro. `desde` y `hasta` son los grados de sus dos extremos.

    `esquinas` son los que suben (o bajan) las del borde de arriba respecto a su centro.
    """
    t, s = np.linspace(0, 1, FILAS_L), np.linspace(1, -1, 2 * MEDIA_L + 1)
    alto = np.radians(desde + (hasta - desde) * t[:, None] + esquinas * np.abs(s) ** (6 if esquinas < 0 else 2) * escalon(t[:, None], 0.75, 1))
    paradas = [0, 0.15, 0.35, 0.6, 0.8, 1]
    exterior, interior = (np.interp(t, paradas, g) for g in anchos)
    lado = np.radians(np.where(s > 0, exterior[:, None], interior[:, None])) * s
    d = np.stack([np.cos(lado) * np.cos(alto), np.sin(lado), np.cos(lado) * np.sin(alto)], -1)
    piel = _distancia(pie, d, True, centro)
    for _ in range(2):  # suave, pero sin meterse nunca en el pie
        piel = np.maximum(piel, suavizar(suavizar(piel, 1.2, 0, cerrada=False), 1.0, 1, cerrada=False))
    tope = _distancia(corte, d, False, centro) - 0.0012
    canto = escalon(np.maximum(np.abs(s) * np.ones_like(t[:, None]), t[:, None]), 0.90, 1.0)
    dentro = piel + 0.0013
    fuera = piel + grueso - 0.0026 * canto
    for _ in range(3):
        fuera = np.minimum(fuera, tope)
        fuera = suavizar(suavizar(fuera, 0.8, 0, cerrada=False), 0.8, 1, cerrada=False)
    fuera = np.maximum(np.minimum(fuera, tope), dentro + 0.0004)
    return centro + d * fuera[..., None], centro + d * dentro[..., None]


def contorno(p):
    """Borde libre de la lengüeta: sube por un lado, cruza por arriba y baja por el otro."""
    return np.concatenate([p[:, 0], p[-1, 1:], p[-2::-1, -1]])


# --- Cintas ---


def repartir(puntos, paso):
    """Curva suave por unos puntos (Catmull-Rom), muestreada a pasos iguales."""
    p = np.asarray(puntos, float)
    p = np.r_[[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]]
    t = np.linspace(0, 1, 24, endpoint=False)[:, None]
    tramos = [
        0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)
        for a, b, c, d in zip(p, p[1:], p[2:], p[3:])
    ]
    fina = np.r_[np.concatenate(tramos), p[-2:-1]]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(fina[:, :3], axis=0), axis=1))]
    donde = np.linspace(0, s[-1], max(2, int(round(s[-1] / paso))) + 1)
    return np.stack([np.interp(donde, s, eje) for eje in fina.T], 1)


def cinta(centro, ancho, lados, paso=0.0025):
    """Cinta plana con grueso: rejilla (longitud, contorno). `lados` es la dirección del ancho en cada punto."""
    eje = repartir(np.c_[centro, lados], paso)
    eje, lado = eje[:, :3], eje[:, 3:]
    tangente = np.gradient(eje, axis=0)
    tangente /= np.linalg.norm(tangente, axis=1, keepdims=True)
    lado = lado - (lado * tangente).sum(1, keepdims=True) * tangente
    lado /= np.linalg.norm(lado, axis=1, keepdims=True)
    n = np.cross(tangente, lado)
    vuelta = [(a, 0.5) for a in (-0.5, -0.17, 0.17, 0.5)] + [(a, -0.5) for a in (0.5, 0.17, -0.17, -0.5)]
    return np.stack([eje + lado * a * ancho + n * b * GRUESO_CINTA for a, b in vuelta], 1)


def con_cabos(p):
    """Cinta cerrada por las dos puntas, que quedan a la vista en los bucles."""
    principio, final = (np.broadcast_to(fila[:-1].mean(0), fila.shape) for fila in (p[0], p[-1]))
    return np.concatenate([principio[None], p, final[None]])


# --- Cordones ---


def tubo(eje, normal, radio=RADIO, aplastado=0.78, lados=6, punta=False):
    """Tubo algo aplastado contra la superficie. Devuelve la rejilla y la longitud recorrida."""
    t = np.gradient(eje, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    n = np.zeros_like(eje)
    n[0] = normal[0]
    for i in range(1, len(eje)):  # el giro se arrastra para que la trama no se retuerza
        n[i] = 0.75 * n[i - 1] + 0.25 * normal[i]
        n[i] -= (n[i] @ t[i]) * t[i]
        n[i] /= np.linalg.norm(n[i])
    b = np.cross(t, n)
    a = np.arange(lados + 1) / lados * 2 * np.pi
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(eje, axis=0), axis=1))]
    grosor = np.full(len(eje), radio)
    if punta:  # herrete: el cabo termina más fino y cerrado
        grosor *= 1 - 0.28 * escalon(s, s[-1] - 0.016, s[-1] - 0.013)
        grosor[-1] = radio * 0.05
    return (
        eje[:, None]
        + (n[:, None] * np.cos(a)[:, None] * aplastado + b[:, None] * np.sin(a)[:, None]) * grosor[:, None, None],
        s,
    )


def cordon(puntos, arbol, punta=False, paso=0.0038, **forma):
    eje = suavizar(repartir(puntos, paso), 0.8, cerrada=False)
    normal = np.array([arbol.find_nearest(Vector(p))[1] for p in eje])
    return tubo(eje, normal, punta=punta, **forma)


# --- Todo lo que va por encima, trazado sobre las fotos ---


def _lo_mas_cerca(arbol, desde, rayo, roce):
    """Punto de la superficie más cercano a un rayo que pasa rozándola."""
    cerca = min((arbol.find_nearest(desde + rayo * d) for d in np.arange(0.15, 0.9, 0.002)), key=lambda r: r[3])
    return cerca[:2] if cerca[3] < roce else (None, None)


def calcar(trazo, vistas, arbol, roce=0):
    """Puntos 3D de un trazo hecho sobre las fotos.

    Cada punto es (x, y, alto): el píxel y a cuántos milímetros de la superficie queda.
    Con `roce`, los que caen fuera de la silueta por menos de esos metros van a su borde.
    """
    puntos = []
    for vista, marcas in trazo.items():
        camara = vistas[vista]
        for x, y, alto in marcas:
            rayo = Vector(camara.giro.T @ np.r_[(np.array([x, y]) - camara.centro) / camara.focal, 1]).normalized()
            sitio, normal, _, _ = arbol.ray_cast(Vector(camara.posicion), rayo)
            if sitio is None and roce:
                sitio, normal = _lo_mas_cerca(arbol, Vector(camara.posicion), rayo, roce)
            if sitio is None:
                raise ValueError(f"El trazo se sale de la zapatilla en {vista} ({x}, {y})")
            # Hacia fuera se va por el propio rayo, para que el punto siga cayendo en su píxel; en los
            # ojales, recto hacia dentro.
            hacia = normal if alto < 0 else -rayo / max(0.45, -rayo.dot(normal))
            puntos.append(np.array(sitio + hacia * alto / 1000))
    return np.array(puntos)


def nudo(sitio, delante, arriba):
    """Vuelta del cordón que abraza el centro de la lazada."""
    a = np.linspace(0, 2 * np.pi, 15)[:-1]
    lado = np.cross(delante, arriba)
    aros = []
    for corre, ladea, alto in ((-0.0012, 0.10, 0.0046), (0.0016, -0.22, 0.0042)):
        anillo = (
            sitio + lado * corre
            + np.outer(np.cos(a) * 0.0056, delante + lado * ladea)
            + np.outer(np.sin(a) * alto, arriba)
        )
        anillo = np.r_[anillo, anillo[:2]]
        aros.append(tubo(anillo, anillo - sitio, RADIO * 0.9))
    return aros


def acordonar(marcas, vistas, corte, lengua, tira):
    """Un tubo por cada tramo del cordón y los puntos en los que entra por un ojal."""
    debajo = arbol(corte, lengua)
    encima = arbol(corte, lengua, cerrar(tira)[:, ::-1])
    tramos, entradas = [], []
    for grupo, apoyo in (("bajo_la_tira", debajo), ("sobre_la_tira", encima)):
        for t in marcas[grupo]:
            puntos = calcar(t["trazo"], vistas, apoyo)
            tramos.append(cordon(puntos, apoyo, punta=t.get("cabo", False)))
            # Los tramos que acaban bajo el borde de la abertura no tienen ojal.
            altos = [q[2] for marcas_ in t["trazo"].values() for q in marcas_]
            entradas += [puntos[i] for i in (0, -1) if altos[i] == OJAL]
    x, y, alto = marcas["nudo"]
    centro, abajo, al_lado = calcar({"frente": [(x, y, alto), (x, y + 30, alto), (x + 30, y, alto)]}, vistas, encima)
    delante = (abajo - centro) / np.linalg.norm(abajo - centro)
    arriba = np.cross(al_lado - centro, delante)
    arriba *= np.sign(arriba[2]) / np.linalg.norm(arriba)
    return tramos + nudo(centro, delante, arriba), entradas


ANCHO_TIRA = 0.0150
METIDA = 0.003  # lo que la cinta del talón se mete en la mediasuela


def tira_de_la_lengueta(marcas, vistas, lengua):
    """Cinta cosida por tres sitios sobre la lengüeta, con un bucle por encima, y los puntos calcados."""
    subida = calcar(marcas, vistas, arbol(lengua))
    cerca = np.linalg.norm(lengua[:, 3:-3].reshape(-1, 1, 3) - subida, axis=2).argmin(0)
    a_lo_ancho = (lengua[:, 6:] - lengua[:, :-6]).reshape(-1, 3)
    a_lo_ancho /= np.linalg.norm(a_lo_ancho, axis=1, keepdims=True)
    fila, k = cerca[-1] // (lengua.shape[1] - 6), cerca[-1] % (lengua.shape[1] - 6) + 3
    n = normales_de(lengua)[:, k]
    eje = lengua[-1, k] - lengua[-4, k]
    eje /= np.linalg.norm(eje)
    pegada = [lengua[f, k] + n[f] * 0.0016 for f in range(fila + 2, len(lengua) - 4, 2)]
    bucle = [(-0.007, 0.0050), (0.002, 0.0105), (0.0085, 0.0120), (0.0105, 0.0078), (0.0050, 0.0040), (-0.0020, 0.0012)]
    bucle = [lengua[-1, k] + eje * a + n[-3] * b for a, b in bucle]
    final = [*pegada, *bucle]
    return cinta(np.r_[subida, final], ANCHO_TIRA, a_lo_ancho[np.r_[cerca, np.full(len(final), cerca[-1])]]), subida


def _cenir(cinta_, corte):
    """Curva la cinta con el talón allí donde va cosida: plana, asomaría por encima de la mediasuela."""
    talon = corte[:, np.r_[-10:-1, 0:10]]  # la última columna es la primera repetida

    def fondo(y, z):
        x_, z_ = (np.array([np.interp(y, fila[:, 1], fila[:, eje]) for fila in talon]) for eje in (0, 2))
        return np.array([np.interp(*punto) for punto in zip(z, z_.T, x_.T)])

    eje = cinta_.mean(1)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(eje, axis=0), axis=1))]
    pegada = 1 - escalon(s, 0.016, 0.026)  # donde empieza el bucle vuelve a ser plana
    y, z = cinta_[..., 1].ravel(), cinta_[..., 2].ravel()
    hunde = fondo(y, z) - fondo(np.repeat(eje[:, 1], cinta_.shape[1]), z)
    return cinta_ + (hunde.reshape(cinta_.shape[:2]) * pegada[:, None])[..., None] * [1, 0, 0]


def tirador_del_talon(corte):
    """Cinta cosida al talón, con el bucle hacia atrás."""
    columna, n = corte[:, 0], normales_de(corte)[:, 0]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(columna, axis=0), axis=1))]

    def en(x, alto):
        sitio, normal = (np.array([np.interp(x, s, eje) for eje in a.T]) for a in (columna, n))
        return sitio + alto * normal

    base = [en(x, 0.0011) for x in np.linspace(0, 0.024, 9)]
    base[0] = base[0] - [0, 0, METIDA]
    bucle = [(-4.5, 3.5), (-13, 10), (-17, 18.5), (-13, 26.5), (-5.5, 29), (1.5, 24)]
    bucle = [en(0.024, 0) + [a / 1000, 0, b / 1000] for a, b in bucle]
    recta = cinta([*base, *bucle, en(0.033, 0.0012), en(0.026, 0.0024)], 0.0160, np.tile([0, 1, 0], (17, 1)))
    return _cenir(recta, corte)
