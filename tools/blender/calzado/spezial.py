"""Adidas Handball Spezial: ante gris, bandas de piel crema y suela de goma en una pieza.

De las fotos salen la forma y las líneas de los paneles; las pieles, las costuras y los textos se
dibujan por código (`dibujo.py`).
"""

from types import SimpleNamespace

import numpy as np
from cabeza.escena import material
from cabeza.geometria import escalon
from cabeza.imagen import a_lineal, a_srgb, con_margen, guardar

from . import cordones, dibujo, horma, lengueta, patron, rotulos, tejidos
from .camaras import Toma, lazo
from .dibujo import Papel, alargar, curva
from .horma import COLUMNAS, FILAS, cerrar
from .lazada import Atado, atar, ojales
from .lengueta import Empeine, meter_bajo_los_ojales, prolongar, sombra_en_la_lengueta, subida
from .montaje import Asiento, Montaje, con_rugosidad, en_textura, repetir
from .paneles import MEDIA, Plano, calcar_linea, coser_borde, guardar_textura, sombra_de_los_cordones, sueltas

# El pie va casi pegado al talón, y la holgura queda en la punta.
ASIENTO = Asiento(eje=0.128, talon=0.0776, planta=0.011)
PLANTA = ASIENTO.planta
TOMA = Toma(
    largo=0.299,
    focal=1786.0,
    vistas={"exterior": (0, False), "interior": (0, True), "frente": (1, True), "talon": (1, False)},
    partida=[
        0.70, 0, 0.33, 0.95, 0, 0.55,
        0.16, 0.30, np.pi + 0.25, 0.12, 0.44, np.pi + 0.25, -0.13, 0.52, -np.pi / 2, 0.09, 0.15, np.pi / 2,
    ],
    curvas={
        "mordida": lazo([
            (3, 0, 43), (6, 14, 43), (14, 24, 42), (30, 31, 39), (60, 35, 34.5), (95, 37, 29), (132, 41, 24),
            (168, 46, 20), (204, 48, 21), (241, 43, 24), (266, 32, 28), (284, 17, 33), (293, 0, 37),
        ]),
        "suela": lazo([
            (0, 0, 5), (5, 20, 3), (20, 33, 0), (60, 38, 0), (95, 39, 0), (132, 43, 0), (168, 49, 0),
            (204, 52, 0), (240, 47, 1.5), (270, 32, 6), (288, 16, 12), (297, 0, 16),
        ]),
        "boca": lazo([
            (17, 0, 120), (20, 12, 118), (30, 23, 103), (45, 29, 88), (60, 32, 81), (77, 33, 81), (99, 31, 90),
            (121, 27, 104), (142, 22, 100), (168, 20, 89), (193, 18, 76), (215, 15, 66), (229, 8, 61), (233, 0, 60),
        ]),
    },
    margen_focal=0.01,
    apoyo=0.10,
)  # fmt: skip
COMPACTO = True
FRANJAS = ((0.25, 0.74), (0.32, 0.86))
A_LA_BOCA = [
    (0.030, 0.040), (0.060, 0.062), (0.095, 0.092), (0.130, 0.120),
    (0.165, 0.142), (0.200, 0.170), (0.235, 0.203), (0.265, 0.224),
]  # fmt: skip
ESQUINA = 0.112  # donde acaba el collar y empieza la pieza de los ojales, desde el talón
ESCALA = 6.1  # píxeles por milímetro del corte, para que quepa entero

# Colores sRGB con luz neutra. La luz de las fotos es cálida por un lado y fría por el otro.
GRIS = (0.590, 0.586, 0.594)
CREMA = (0.905, 0.880, 0.805)
GOMA = (0.325, 0.318, 0.322)
CORDON = (0.520, 0.518, 0.550)
FORRO = (0.395, 0.385, 0.425)
HILO_GRIS, HILO_CREMA = (0.680, 0.680, 0.690), (0.760, 0.715, 0.615)
DORADO = (0.640, 0.540, 0.300)
LONA, TINTA = (0.830, 0.845, 0.830), (0.165, 0.170, 0.185)


# --- Forma ---


def repasar(curvas):
    """Las curvas ajustadas, sin las ondas que dejan unas marcas de pocos píxeles."""
    mordida, suela, boca = (curvas[n].copy() for n in ("mordida", "suela", "boca"))
    for c, lado, alto in ((mordida, 3.0, 7.0), (suela, 3.0, 5.0), (boca, 1.0, 1.0)):
        c[:, :2], c[:, 2] = horma.alisar(c[:, :2], lado), horma.alisar(c[:, 2], alto)
    # La suela solo se levanta en la puntera.
    suela[:, 2] = np.where(suela[:, 0] < 0.235, 0, 0.010 * ((suela[:, 0] - 0.235) / 0.065) ** 2)
    # El talón es plano por arriba. En la foto el lado interior está abierto de usarla; puesta, se cierra.
    talon = boca[:, 0] < 0.050
    llano = boca[talon, 2].max() - 0.030 * escalon(np.abs(boca[talon, 1]), 0.015, 0.034)
    boca[talon, 2] = np.maximum(boca[talon, 2], llano)
    ancho = (boca[:, 1] - np.roll(boca[::-1], 1, 0)[:, 1]) / 2
    boca[:, 1] += (ancho - boca[:, 1]) * 0.8 * escalon(boca[:, 0], 0.03, 0.06)
    return {"mordida": mordida, "suela": suela, "boca": boca}


def dar_forma(marcas, vistas, curvas, puntos, pie):
    """Todas las superficies de la zapatilla izquierda, ya puesta en el pie."""
    curvas = repasar(curvas)
    fuera = ("contrafuerte", "u_", "esquina", "pico")  # caen en un borde, y del borde ya se ocupan las curvas
    puntos = {n: p for n, p in puntos.items() if "_bajo_" not in n and not n.startswith(fuera)}
    corte = horma.corte(curvas, puntos, A_LA_BOCA, (0.105, 0.130), punta=0.85, vuelta=0.9)
    puesto = horma.calzar(corte, pie)
    atras = np.flatnonzero(puesto[-1][:, 0] < ESQUINA)
    a, b = atras[atras < MEDIA].max(), atras[atras > MEDIA].min()
    collar, abertura = np.r_[np.arange(b - 8, COLUMNAS), np.arange(0, a + 9)], np.arange(a, b + 1)
    media = horma.cazoleta(curvas, corte[0])
    empeine = Empeine(pie, horma.arbol(cerrar(puesto)), 0.007)
    lengua, dorso = prolongar(*cordones.lengueta(
        empeine, horma.arbol(cerrar(puesto)), 3, 76, ([13, 17, 21, 25, 25, 23], [11, 17, 24, 28, 27, 24])
    ), empeine, horma.arbol(cerrar(puesto)), PLANTA)
    z = SimpleNamespace(
        corte=corte, puesto=puesto, media=media, piso=horma.piso(media[-1]), lengua=lengua, dorso=dorso,
        forro=horma.apartar(meter_bajo_los_ojales(puesto, collar, a, b, PLANTA), pie), esquinas=(a, b),
        canto=horma.canto(puesto, abertura, PLANTA - 0.0004), abertura=abertura,
        plantilla=cerrar(horma.plantilla(puesto[0], PLANTA - 0.0006, 0.001)),
    )
    z.escala = ESCALA
    z.uv = patron.desplegar(corte, ESCALA)
    z.cordones, z.herretes = atar(z, ATADO)
    z.lineas = {n: calcar_linea(q, vistas, z.corte) for n, q in sueltas(marcas["lineas"])}
    # La pieza alta del talón cierra en la costura de atrás. Por dentro es la de fuera reflejada, porque
    # en la foto ese lado se ve muy de canto.
    linea = z.lineas["talonera_ext"]
    alto = linea[-1, 2]
    atras = np.array([np.interp(alto, corte[:, 0, 2], corte[:, 0, eje]) for eje in range(3)])
    eje = atras[1]
    linea = np.r_[linea[np.abs(linea[:, 1] - eje) > 0.014], [atras]]
    z.lineas["talonera_ext"], z.lineas["talonera_int"] = linea, linea * [1, -1, 1] + [0, 2 * eje, 0]
    return z


def tocan_el_pie(z):
    """Piezas que el pie no puede atravesar."""
    return {
        "corte": cerrar(z.puesto), "suela": cerrar(z.media), "lengüeta": z.dorso, "forro": z.forro, "plantilla": z.plantilla,
    }


# --- Cordones ---

LAZADA = {
    # Cae por delante del bajo del pantalón, para no meterse en él.
    "lazo_ext": [
        (0, 3, 1), (-2, 10, 3), (-3, 20, 2), (-4, 30, -4), (-4, 37, -12), (1, 41, -19), (8, 38, -21),
        (9, 29, -15), (6, 19, -6), (2, 10, 0), (0, 3, 0.5),
    ],
    "lazo_int": [
        (0, -3, 1), (5, -12, 3), (11, -24, 2), (19, -35, -5), (27, -43, -14), (34, -46, -22), (38, -40, -22),
        (34, -30, -13), (25, -18, -4), (12, -8, 0), (2, -3, 0.5),
    ],
    "cabo_ext": [(2, 4, 1), (10, 12, 0), (21, 21, -5), (32, 29, -13), (43, 36, -22), (53, 42, -31)],
    "cabo_int": [(1, -4, 1.5), (-2, -16, 2), (-3, -28, -3), (-1, -38, -13), (4, -45, -25), (11, -49, -38)],
}  # fmt: skip
ATADO = Atado(
    plano={"radio": 0.0031, "aplastado": 0.42, "lados": 8},
    lazada=LAZADA,
    filas=7,
    primero=20.0,
    ultimo=12.0,
    metido=(6.8,) * 6 + (6.0,),  # arriba la pieza es más estrecha
    barras=True,
)


# --- Dibujo del corte ---

SOMBRA = 0.58  # la que da el canto de una pieza de ante sobre otra igual: sin ella apenas se distinguen


def pintar_corte(papel, z, uv):
    plano = Plano(z, uv, ESCALA)
    forma, k = papel.forma, ESCALA
    gris, crema = a_lineal(np.array(GRIS)), a_lineal(np.array(CREMA))
    ante = lambda semilla, tono=1.0: dibujo.ante(forma, gris * tono, semilla, escala=k)  # noqa: E731
    cuero = dibujo.piel(forma, crema, escala=k, arruga=0.25)
    cuero_blando = dibujo.piel(forma, crema, 14, k)
    papel.color[:], papel.alto[:], papel.rugosidad[:] = ante(1, 0.97)
    a, b = z.esquinas

    # Acolchado del collar: el ante abomba entre el borde y su costura.
    for lado, desde, hasta in (("ext", a, 0), ("int", b, COLUMNAS)):
        linea = plano.linea(f"acolchado_{lado}", lado, 6)
        borde = plano.orilla(-1, desde, hasta, 0)
        d, _ = papel.a_lo_largo(linea, 12)
        e, _ = papel.a_lo_largo(borde, 22)
        bulto = np.where(np.isfinite(d) & np.isfinite(e), np.minimum(d, 12) / (np.minimum(d, 12) + np.minimum(e, 22) + 1e-3), 0)
        papel.alto += 2.2 * np.sin(np.pi * np.clip(bulto, 0, 1)) * (patron.poligono(np.r_[linea, borde[::-1]], forma))
        papel.surco(linea, 0.7, 0.9, 0.28)
        coser_borde(papel, linea, 0.001, GRIS, 0.6)

    # Pieza del talón: del canto de delante a la costura de atrás, bajo la piel crema.
    for lado, seam in (("ext", 0), ("int", COLUMNAS)):
        linea = plano.linea(f"contrafuerte_{lado}", lado, 4)
        columna = plano.columna(0, linea[-1])
        linea = alargar(linea, 9 * k, 7 * k)
        pieza = np.r_[linea, plano.orilla(0, columna, seam, 8), plano.atras(seam, 7)]
        cubre, hondo = papel.cubrir(pieza)
        papel.pegar(cubre, hondo, ante(21 if lado == "ext" else 22, 1.02), 1.1, SOMBRA)
        coser_borde(papel, linea, 2.0 if lado == "ext" else -2.0, HILO_GRIS, cubre)

    # Puntera en T: rodea la punta y su lengua sube bajo los ojales.
    ext, inte = plano.linea("puntera_ext", "ext", 5), plano.linea("puntera_int", "int", 5)
    ce, ci = plano.columna(0, ext[0]), plano.columna(0, inte[0])
    pieza = np.r_[alargar(ext, 5 * k, 12 * k), alargar(inte, 5 * k, 12 * k)[::-1], plano.orilla(0, ci, ce, 8)]
    cubre, hondo = papel.cubrir(pieza)
    papel.pegar(cubre, hondo, ante(3, 1.03), 1.2, SOMBRA)
    for linea, signo in ((ext, 1), (inte, -1)):
        coser_borde(papel, linea, 1.9 * signo, HILO_GRIS, cubre, 2.6)

    # Las tres bandas, dentadas por los dos lados.
    for n in (1, 2, 3):
        for lado in ("ext", "int"):
            lados = [alargar(plano.linea(f"banda_{n}_{lado}_{c}", lado, 5), 13 * k, 8 * k) for c in ("del", "tras")]
            cubre, hondo = papel.cubrir(np.r_[lados[0], lados[1][::-1]], lados)
            papel.pegar(cubre, hondo, cuero, 1.25)
            for linea, signo in zip(lados, (1, -1) if lado == "ext" else (-1, 1)):
                coser_borde(papel, linea, 2.3 * signo, HILO_CREMA, cubre)

    # Pieza de los ojales.
    linea = plano.linea("ojales", None, 7)
    pieza = np.r_[linea, plano.orilla(-1, b, a, 9)]
    cubre, hondo = papel.cubrir(pieza, [linea], paso=2.2, diente=1.0)
    papel.pegar(cubre, hondo, ante(4, 1.05), 1.35, SOMBRA)
    coser_borde(papel, linea, -2.1, HILO_GRIS, cubre)
    papel.coser(plano.orilla(-1, a + 2, b - 2, -3.0), a_lineal(np.array(HILO_GRIS)), donde=cubre)
    for arco in ("arco_1", "arco_2"):
        papel.coser(plano.linea(arco, None, 4), a_lineal(np.array(HILO_GRIS)), donde=cubre)

    # Ribete crema del collar y pieza alta del talón, de piel.
    for lado, desde, seam in (("ext", a, 0), ("int", b, COLUMNAS)):
        borde = plano.orilla(-1, desde, seam, -3.6)
        cubre, hondo = papel.cubrir(np.r_[alargar(borde, 0, 9 * k), plano.orilla(-1, seam, desde, 8)])
        papel.pegar(cubre, hondo, cuero, 1.0)
        # El borde sigue a la altura del talón por la costura de atrás.
        linea = plano.linea(f"talonera_{lado}", lado, 4)
        columna = plano.columna(-1, linea[0])
        larga = alargar(linea, 6 * k, 9 * k)
        cubre, hondo = papel.cubrir(np.r_[larga, plano.atras(seam, 9)[-6:], plano.orilla(-1, seam, columna, 10)])
        papel.pegar(cubre, hondo, cuero_blando, 1.4)
        coser_borde(papel, linea, 1.9 if lado == "ext" else -1.9, HILO_CREMA, cubre)

    # Sombra de contacto junto al labio de la suela.
    d, _ = papel.a_lo_largo(uv[0], 5)
    papel.color *= 1 - (0.35 * np.exp(-np.minimum(d, 9) / 1.3))[..., None]
    patron.agujerear(papel.color, papel.alto, ojales(z, ATADO)[0].reshape(-1, 2), k, 0.62)
    papel.color *= sombra_de_los_cordones(z, uv)


# --- Dibujo de la suela ---

RANURA = 10.5  # milímetros del labio a la ranura que lo separa de la pared
RECUADRO = (0.030, 0.084, 6.0, 13.5)  # del talón hacia delante, en metros; a cuánto del suelo y su alto, en milímetros


def _marco(uv, media, tira):
    """Esquina de abajo del recuadro, y lo que mide un milímetro a lo ancho y a lo alto, en píxeles de la tira."""
    u, abajo = media[-1, :, 0], uv[-1]
    mitad = np.arange(len(u)) < len(u) * 0.62 if tira == 0 else np.arange(len(u)) > len(u) * 0.38
    en = lambda donde: abajo[mitad][np.abs(u[mitad] - donde).argmin()]  # noqa: E731
    p, q = en(RECUADRO[1]), en(RECUADRO[0])
    largo = np.linalg.norm(q - p)
    ex = (q - p) / largo
    ey = np.array([ex[1], -ex[0]])
    return p + ey * RECUADRO[2] * patron.ESCALA_M, ex * patron.ESCALA_M, ey * patron.ESCALA_M, largo / patron.ESCALA_M


def _letrero_de_la_suela(papel, marco, espejo):
    """Recuadro en relieve con «adidas» y el trébol. Con `espejo` se escribe al revés, para la zapatilla reflejada."""
    origen, ex, ey, largo = marco
    papel, esquina = papel.ventana([origen + ex * a + ey * b for a in (0, largo) for b in (0, RECUADRO[3])], 8, patron.ESCALA_M)
    origen = origen - esquina
    if espejo:
        origen, ex = origen + ex * largo, -ex
    alto = RECUADRO[3]
    caja = lambda u, v: np.minimum(np.minimum(u, largo - u), np.minimum(v, alto - v))  # noqa: E731
    goma = a_lineal(np.array(GOMA))
    papel.alto -= papel.alto * papel.rotular(caja, origen, ex, ey, goma * 0.86)
    papel.rotular(lambda u, v: 0.5 - np.abs(caja(u, v) - 0.6), origen, ex, ey, goma * 1.12, 0.45)
    letra, sitio = (largo - 14.6) / rotulos.ANCHO_ADIDAS, origen + ex * 3.4 + ey * 3.2
    papel.rotular(rotulos.adidas, sitio, ex * letra, ey * letra, goma * 1.18, 0.55, 0.5)
    papel.rotular(rotulos.trebol, sitio + ex * (rotulos.ANCHO_ADIDAS * letra + 1.8), ex * 7.4, ey * 7.4, goma * 1.18, 0.55, 0.5)


def pintar_suela(papel, uv):
    """Labio liso con muescas, ranura y pared granulada."""
    forma, k = papel.forma, papel.escala
    y0 = uv[0, :, 1].min()
    orden = uv[-1, :, 0].argsort()
    fondo = np.interp(np.arange(forma[1]), uv[-1, orden, 0], uv[-1, orden, 1])
    y, x = np.mgrid[: forma[0], : forma[1]]
    y, x, hasta = (y - y0) / k, x / k, (fondo - y) / k
    azar = np.random.default_rng(6).normal(size=forma).astype(np.float32)
    bultos = dibujo.grano(forma, 1.45 * k)
    pared = escalon(y, RANURA + 0.9, RANURA + 1.6) * escalon(hasta, 0.8, 1.8)
    muesca = escalon(np.abs((x / 2.5) % 1 * 2 - 1), 0.25, 0.65) * escalon(y, RANURA - 3.0, RANURA - 2.4) * (y < RANURA)
    ranura = np.exp(-(((y - RANURA) / 0.42) ** 2))
    papel.alto[:] = 0.42 * bultos * pared - 0.35 * muesca - 0.9 * ranura + 0.004 * azar
    tono = 1 + 0.02 * azar + pared * (0.30 * bultos - 0.16) - 0.45 * ranura - 0.16 * muesca - 0.40 * np.exp(-np.maximum(y, 0) / 1.1)
    papel.color[:] = a_lineal(np.array(GOMA)) * np.clip(tono, 0.2, 2)[..., None]
    papel.rugosidad[:] = 0.62 + 0.10 * pared


# --- Textos: la derecha es la izquierda reflejada y necesita los suyos escritos al revés ---


def mudar(papel, uv, dentro, sitio):
    """Copia un rectángulo de la rejilla en un hueco de la textura. Devuelve sus filas y columnas, su lugar y lo que se mueve."""
    filas, columnas = (np.flatnonzero(dentro.any(eje)) for eje in (1, 0))
    filas, columnas = (slice(max(q[0] - 2, 0), q[-1] + 3) for q in (filas, columnas))
    trozo = uv[filas, columnas]
    a, b = trozo.min((0, 1)).astype(int) - 3, trozo.max((0, 1)).astype(int) + 4
    sitio = np.array(sitio)
    libre = np.s_[sitio[1] : sitio[1] + b[1] - a[1], sitio[0] : sitio[0] + b[0] - a[0]]
    for capa in (papel.color, papel.alto, papel.rugosidad):
        capa[libre] = capa[a[1] : b[1], a[0] : b[0]].copy()
    return (filas, columnas), trozo + sitio - a, sitio - a, libre


def _cae_dentro(uv, esquinas, margen):
    a, b = np.min(esquinas, 0) - margen, np.max(esquinas, 0) + margen
    return ((uv > a) & (uv < b)).all(-1)


ALTO_SPEZIAL = 6.4  # milímetros


def _sitio_del_nombre(base):
    """Esquinas del rectángulo que ocupa el nombre, desde los extremos de su renglón."""
    p, q = base
    sube = np.array([(q - p)[1], -(q - p)[0]]) / np.linalg.norm(q - p) * ALTO_SPEZIAL * ESCALA
    return np.array([p, q, p + sube * 1.4, q + sube * 1.4])


def _spezial(papel, base, espejo):
    """El nombre y el trébol en dorado, junto a la última banda."""
    papel, esquina = papel.ventana(_sitio_del_nombre(base), 30)
    p, q = base - esquina
    largo = np.linalg.norm(q - p)
    ex = (q - p) / largo
    ey = np.array([ex[1], -ex[0]])
    h = ALTO_SPEZIAL * ESCALA
    ancho = (largo - 1.35 * h * rotulos.ANCHO_TREBOL) / rotulos.ANCHO_SPEZIAL
    trebol = p + ex * (largo - 1.2 * h * rotulos.ANCHO_TREBOL)
    letras, eje = (p + ex * ancho * rotulos.ANCHO_SPEZIAL, -ex) if espejo else (p, ex)
    oro = {"color": a_lineal(np.array(DORADO)), "alto": 0.03, "rugosidad": 0.42, "desgaste": 0.10}
    papel.rotular(rotulos.spezial, letras, eje * ancho, ey * h, **oro)
    papel.rotular(rotulos.trebol, trebol - ey * 0.1 * h, ex * h * 1.2, ey * h * 1.2, **oro)


HUECOS = ((8, 1340), (8, 8), (1570, 545))  # sitios libres del patrón: las dos suelas y el nombre


def pintar(z):
    """La textura entera y dónde cae en ella cada pieza de cada zapatilla."""
    uv = z.uv
    media = cerrar(z.media)
    tiras = patron.tiras(z.media)
    papel = Papel(patron.LADO, patron.LADO, ESCALA, a_lineal(np.array(GRIS)), 0.95)
    pintar_corte(papel, z, uv)
    mudadas = {}
    for tira, (suya, y0) in enumerate(zip(tiras, patron.ORIGEN_M)):
        filas = slice(y0 - 3, min(int(suya[..., 1].max()) + 8, patron.LADO))
        trozo = papel.trozo(filas, slice(None), patron.ESCALA_M)
        pintar_suela(trozo, suya - [0, filas.start])
        columnas = slice(0, MEDIA + 1) if tira == 0 else slice(MEDIA, None)
        marco = _marco(suya, media[:, columnas], tira)
        origen, ex, ey, largo = marco
        esquinas = [origen, origen + ex * largo, origen + ey * RECUADRO[3], origen + ex * largo + ey * RECUADRO[3]]
        copia = mudar(papel, suya, _cae_dentro(suya, esquinas, 6), HUECOS[tira])
        # La tira interior está dibujada al revés de como se ve: ahí es la izquierda la que lleva el texto en espejo.
        for lado, mueve in ((1, np.zeros(2)), (-1, copia[2])):
            _letrero_de_la_suela(papel, (origen + mueve, ex, ey, largo), (lado < 0) != (tira == 1))
        mudadas[tira] = copia
    base = Plano(z, uv, ESCALA).linea("letrero", "ext")[[0, -1]]
    copia = mudar(papel, uv, _cae_dentro(uv, _sitio_del_nombre(base), 5), HUECOS[2])
    _spezial(papel, base, False)
    _spezial(papel, base + copia[2], True)
    mudadas["corte"] = copia

    pintado = np.zeros(papel.forma, bool)
    for rejas in (uv, *tiras):
        borde = np.r_[rejas[0], rejas[1:, -1], rejas[-1, ::-1][1:], rejas[::-1, 0][1:]]
        pintado |= patron.poligono(borde, papel.forma)
    for _, _, _, libre in mudadas.values():
        if pintado[libre].any():
            raise SystemExit("La copia de un texto pisa otra parte de la textura: hay que moverla en HUECOS")
        pintado[libre] = True
    papel.color = con_margen(papel.color, pintado, a_lineal(np.array(GRIS)))
    papel.alto[~pintado] = 0
    return papel, uv, tiras, mudadas


# --- Materiales ---


def hacer_materiales(papel, z, carpeta):
    guardar_textura(papel, carpeta)
    m = {"zapatilla": con_rugosidad(
        material("zapatilla", carpeta / "zapatilla.jpg", relieve=carpeta / "zapatilla-relieve.jpg", brillo=0.35),
        carpeta / "zapatilla-rugosidad.jpg",
    )}
    for nombre, (c, h, escala), rugosidad in (
        ("cordon", tejidos.cordon_plano(CORDON), 0.88), ("sarga", tejidos.sarga(FORRO), 0.92),
        ("piel", tejidos.piel_lisa(CREMA), 0.56), ("piso", tejidos.piso(GOMA), 0.68),
        ("plantilla", tejidos.plantilla(LONA, TINTA), 0.92), ("lengueta", pintar_lengueta(z), 0.95),
    ):
        guardar(a_srgb(c), carpeta / f"{nombre}.jpg")
        guardar(patron.relieve(h, escala), carpeta / f"{nombre}-relieve.jpg")
        m[nombre] = material(nombre, carpeta / f"{nombre}.jpg", relieve=carpeta / f"{nombre}-relieve.jpg",
                             rugosidad=rugosidad, brillo=0.3)
    m["herrete"] = material("herrete", color=a_lineal(np.array((0.40, 0.395, 0.42))), rugosidad=0.35, brillo=0.5)
    return m


def pintar_lengueta(z):
    """Ante con pespunte y la etiqueta cosida cerca del borde de arriba."""
    ancho, alto = np.linalg.norm(np.ptp(z.lengua[-6], axis=0)) * 1000, subida(z.lengua)[1] * 1000
    k = 5.0
    forma = int(alto * k), int(ancho * k)
    papel = Papel(*forma, k, 0, 0.95)
    papel.color[:], papel.alto[:], papel.rugosidad[:] = dibujo.ante(forma, a_lineal(np.array(GRIS)) * 0.88, 9, escala=k)
    m = 3.4 * k
    borde = [(m, forma[0]), (m, m * 2.2), (m * 2.2, m), (forma[1] - m * 2.2, m), (forma[1] - m, m * 2.2), (forma[1] - m, forma[0])]
    papel.coser(curva(borde, suave=4), a_lineal(np.array(HILO_GRIS)))
    # Etiqueta de raso: se lee de frente.
    w, h, blanco = 30.0, 17.0, a_lineal(np.array((0.80, 0.80, 0.83)))
    origen = np.array([(ancho - w) / 2, 9.0 + h]) * k
    ex, ey = np.array([k, 0.0]), np.array([0, -k])
    caja = lambda u, v: np.minimum(np.minimum(u, w - u), np.minimum(v, h - v))  # noqa: E731
    papel.rotular(caja, origen, ex, ey, a_lineal(np.array(FORRO)) * 0.9, 0.35, 0.6)
    papel.rotular(lambda u, v: 0.22 - np.abs(caja(u, v) - 1.3), origen, ex, ey, blanco)
    papel.rotular(rotulos.adidas, origen + ex * 3.2 + ey * 8.6, ex * 2.6, ey * 3.4, blanco)
    papel.rotular(rotulos.spezial, origen + ex * 3.2 + ey * 3.0, ex * 4.2, ey * 3.6, blanco)
    papel.rotular(rotulos.trebol, origen + ex * 19.2 + ey * 4.2, ex * 7.2, ey * 7.8, blanco)
    sombra = sombra_en_la_lengueta(z, forma)
    # La etiqueta se lee de frente en las dos: la sombra de cada una va como su textura.
    papel.color *= np.minimum(sombra, sombra[:, ::-1])
    return papel.color, papel.alto, k


# --- Piezas ---


def poner_con_copia(montaje, nombre, p, uv, copia, vistas, reves=False, columnas=slice(None)):
    """La izquierda usa la textura tal cual; la derecha, en un rectángulo de la rejilla, la copia con el texto en espejo.

    `vistas` son las filas que se dibujan: donde la forma es suave no hacen falta todas.
    """
    (filas, suyas), lugar = copia[0], copia[1]
    desde, vistas = columnas.start or 0, np.asarray(vistas)
    hasta = desde + uv.shape[1]
    normal = np.zeros((*p.shape[:2], 2))
    normal[:, desde:hasta] = en_textura(uv)
    a, b = desde + suyas.start, desde + suyas.start + lugar.shape[1]
    con = normal.copy()
    con[filas, a:b] = en_textura(lugar)
    dentro = (vistas >= filas.start) & (vistas < filas.start + lugar.shape[0])
    i, j = np.flatnonzero(dentro)[[0, -1]]
    for lado, suya, tramo, cuales in (
        (1, normal, vistas, slice(desde, hasta)), (-1, normal, vistas, slice(desde, a + 1)),
        (-1, normal, vistas, slice(b - 1, hasta)), (-1, normal, vistas[: i + 1], slice(a, b)),
        (-1, normal, vistas[j:], slice(a, b)), (-1, con, vistas[i : j + 1], slice(a, b)),
    ):
        if len(tramo) > 1:
            montaje.poner(nombre, p, suya, reves, lado, tramo, cuales)


VISTA = 14  # primera fila de la lengüeta que ya no está bajo la puntera


def poner_lengueta(m, z):
    lengueta.poner(m, z, "sarga", tejidos.LADO_SARGA)
    for cara, reves in dentar(z.lengua[VISTA:], z.dorso[VISTA:]):
        m.poner("lengueta", cara, np.stack(np.meshgrid(np.linspace(0, 1, cara.shape[1]), [0.02, 0.05]), -1), reves=reves)


def dentar(lengua, dorso, diente=0.0011, sale=0.0010, grueso=0.0011):
    """Canto dentado de la capa de ante de la lengüeta: una lámina fina que sobresale en picos."""
    borde, atras = cordones.contorno(lengua), cordones.contorno(dorso)
    dentro = np.concatenate([lengua[:, 2], lengua[-3, 1:], lengua[-2::-1, -3]])[: len(borde)]
    fuera = borde - dentro
    fuera /= np.maximum(np.linalg.norm(fuera, axis=1, keepdims=True), 1e-9)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(borde, axis=0), axis=1))]
    donde = np.linspace(0, s[-1], int(s[-1] / 0.0013) // 2 * 2 + 1)
    en = lambda a: np.stack([np.interp(donde, s, eje) for eje in a.T], 1)  # noqa: E731
    borde, fuera, hondo = en(borde), en(cordones.suavizar(fuera, 1.0, cerrada=False)), en(atras - borde)
    hondo /= np.maximum(np.linalg.norm(hondo, axis=1, keepdims=True), 1e-9)
    # En los dos extremos, junto al collar, va muriendo hasta quedar al ras.
    vuela = escalon(np.minimum(donde, s[-1] - donde), 0.001, 0.010)
    pico = borde + fuera * ((sale + diente * (np.arange(len(donde)) % 2)) * vuela - 0.0008 * (1 - vuela))[:, None]
    base = borde - fuera * 0.0016
    arriba, abajo = np.stack([base - hondo * 0.0002, pico]), np.stack([base, pico]) + hondo * grueso
    return (arriba, False), (abajo, True), (np.stack([arriba[1], abajo[1]]), False)


GIRO_PLANTILLA = np.radians(32)


def poner_plantilla(m, z):
    c, s = np.cos(GIRO_PLANTILLA), np.sin(GIRO_PLANTILLA)
    for lado in (1, -1):
        u, v = z.plantilla[..., 0] * 1000, z.plantilla[..., 1] * 1000 * lado
        uv = np.stack([(c * u + s * v) / tejidos.RENGLON, (-s * u + c * v) / (2 * tejidos.ALTO_RENGLON)], -1)
        m.poner("plantilla", z.plantilla, uv, lado=lado)


DE_PIEL = 8  # filas del forro que son de piel; por debajo, sarga


def vestir(marcas, vistas, fotos, z, carpeta):
    """Texturas y piezas de la zapatilla, listas para montar las dos."""
    papel, uv, tiras, mudadas = pintar(z)
    m = Montaje(hacer_materiales(papel, z, carpeta), ASIENTO)
    poner_con_copia(m, "zapatilla", cerrar(z.puesto), uv, mudadas["corte"], np.r_[0, np.arange(1, FILAS, 2)])
    for tira, columnas in enumerate((slice(0, MEDIA + 1), slice(MEDIA, COLUMNAS + 1))):
        poner_con_copia(m, "zapatilla", cerrar(z.media), tiras[tira], mudadas[tira], range(len(z.media)), True, columnas)
    piso = cerrar(z.piso)
    m.poner("piso", piso, piso[..., :2] * 1000 / tejidos.LADO_PISO, reves=True)
    m.poner("piel", z.forro, repetir(z.forro, tejidos.LADO_PIEL), filas=slice(0, DE_PIEL))
    m.poner("sarga", z.forro, repetir(z.forro, tejidos.LADO_SARGA), filas=slice(DE_PIEL - 1, None))
    borde = np.repeat(en_textura(uv[-2:-1, z.abertura]), len(z.canto), 0)
    m.poner("zapatilla", z.canto, borde, filas=slice(0, 5))
    m.poner("sarga", z.canto, repetir(z.canto, tejidos.LADO_SARGA), filas=slice(4, None))
    poner_plantilla(m, z)
    poner_lengueta(m, z)
    for nombre, tubos in (("cordon", z.cordones), ("herrete", z.herretes)):
        for tubo, s in tubos:
            vuelta = np.linspace(0, 1, tubo.shape[1])
            lugar = np.stack(np.broadcast_arrays(s[:, None] * 1000 / tejidos.LADO_CORDON_PLANO, vuelta), -1)
            m.poner(nombre, tubo, lugar, reves=True)
    return m
