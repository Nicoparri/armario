"""Nike Court Vision Low: piel blanca, puntera de ante gris, ala azul marino y suela de goma caramelo.

De las fotos salen la forma, las líneas de las piezas y los agujeros; las pieles, las costuras y los
textos se dibujan por código (`dibujo.py`). La tapa azul del talón es una pieza aparte, con su grueso.
"""

from types import SimpleNamespace

import numpy as np
from cabeza.escena import material
from cabeza.geometria import escalon
from cabeza.imagen import a_lineal, a_srgb, con_margen, desenfocar, guardar

from . import cordones, dibujo, horma, lengueta, patron, rotulos, tejidos
from .camaras import Toma, lazo
from .dibujo import Papel, alargar, apartar
from .horma import COLUMNAS, FILAS, cerrar, normales_de
from .lazada import Atado, atar, ojales
from .lengueta import Empeine, meter_bajo_los_ojales, prolongar, sombra_en_la_lengueta, subida
from .montaje import Asiento, Montaje, aligerar, con_rugosidad, en_textura, repetir
from .paneles import MEDIA, Plano, calcar_linea, guardar_textura, sombra_de_los_cordones

ASIENTO = Asiento(eje=0.128, talon=0.0776, planta=0.014)
PLANTA = ASIENTO.planta
TOMA = Toma(
    largo=0.302,
    focal=1786.0,
    vistas={"exterior": (0, True), "interior": (0, False), "frente": (1, True), "talon": (1, False)},
    partida=[
        0.70, 0, 0.33, 0.95, 0, 0.55,
        -0.15, 0.30, -0.15, -0.10, 0.46, -0.10, -0.11, 0.52, -np.pi / 2, 0.09, 0.15, np.pi / 2,
    ],
    curvas={
        "mordida": lazo([
            (4, 0, 33), (6, 14, 33), (14, 27, 32.5), (30, 36, 31.5), (60, 41, 30), (95, 42, 28), (132, 45, 24.5),
            (168, 50, 23), (204, 51, 23), (241, 45, 25), (268, 33, 28), (288, 17, 30.5), (296, 0, 31),
        ]),
        "suela": lazo([
            (0, 0, 10), (4, 20, 6), (18, 34, 2), (50, 42, 0), (95, 43, 0), (132, 47, 0), (168, 53, 0),
            (204, 54, 0), (240, 49, 1.5), (270, 37, 5), (291, 19, 9), (300, 0, 13),
        ]),
        "boca": lazo([
            (9, 0, 107), (12, 15, 105), (20, 27, 97), (37, 35, 86), (57, 38, 85), (77, 37, 95), (98, 34, 114),
            (116, 29, 122), (138, 25, 111), (158, 22, 101), (179, 20, 90), (194, 19, 81), (204, 12, 75), (206, 0, 74),
        ]),
    },
    margen_focal=0.01,
    apoyo=0.10,
    margen=0.015,
)  # fmt: skip
COMPACTO = True
FRANJAS = ((0.25, 0.75), (0.27, 0.79))
A_LA_BOCA = [
    (0.030, 0.034), (0.060, 0.060), (0.095, 0.088), (0.130, 0.118),
    (0.165, 0.144), (0.200, 0.168), (0.235, 0.188), (0.265, 0.199),
]  # fmt: skip
CRESTA = 0.009, 0.107  # del borde de atrás: a cuánto queda del final de la suela y del suelo
ESQUINA = 0.113  # donde acaba el collar y empieza la pieza de los ojales, desde el talón
ESCALA = 6.2  # píxeles por milímetro del corte, para que quepa entero
GIRO = 20  # grados que se cierran los brazos del patrón, por lo mismo

# Colores sRGB con luz neutra: el flash de las fotos enfría el blanco y calienta la goma.
BLANCO = (0.905, 0.900, 0.880)
ANTE = (0.735, 0.718, 0.704)
AZUL = (0.105, 0.118, 0.205)
AZUL_TAPA = (0.085, 0.098, 0.180)
GOMA, GOMA_LABIO = (0.640, 0.492, 0.330), (0.705, 0.565, 0.405)
MALLA = (0.812, 0.802, 0.800)
RASO = (0.855, 0.845, 0.850)
HUESO = (0.900, 0.874, 0.810)
HERRETE = (0.070, 0.074, 0.115)
FONDO = (0.080, 0.110, 0.260)  # la plantilla
HILO, HILO_ANTE, HILO_AZUL = (0.810, 0.788, 0.735), (0.560, 0.540, 0.540), (0.165, 0.180, 0.290)
LETRA_TAPA = (0.200, 0.215, 0.225)


# --- Forma ---

CENTRO = np.array([0.060, 0.0, 0.040])  # desde donde se mira la lengüeta: más atrás, porque es más alta
EJE_DE_LA_PUNTERA = 0.145  # punto del centro que rodean las líneas de la puntera
# Altura de la puntera por el centro según lo que dista del talón, en milímetros. La de las fotos está hundida.
LOMO = [(205, 73), (216, 68.5), (231, 62.5), (243, 59), (257, 55), (271, 51.5), (283, 47.5), (292, 42)]


def repasar(curvas):
    """Las curvas ajustadas, sin las ondas de las marcas y con el talón derecho.

    El de las fotos está vencido hacia delante de tanto usarlo; con el pie dentro, y nuevo, no lo está.
    """
    mordida, suela, boca = (curvas[n].copy() for n in ("mordida", "suela", "boca"))
    for c, lado, alto in ((mordida, 3.0, 7.0), (suela, 3.0, 5.0), (boca, 1.2, 1.4)):
        c[:, :2], c[:, 2] = horma.alisar(c[:, :2], lado), horma.alisar(c[:, 2], alto)
    u = suela[:, 0]
    suela[:, 2] = 0.011 * (np.maximum(u - 0.225, 0) / 0.075) ** 2 + 0.006 * (np.maximum(0.030 - u, 0) / 0.030) ** 2
    atras, alto = CRESTA
    vencido = boca[:, 0].min() - atras
    boca[:, 0] -= vencido * (1 - escalon(boca[:, 0], atras + vencido, 0.080))
    talon = boca[:, 0] < 0.045
    llano = alto - 0.028 * escalon(np.abs(boca[talon, 1] - boca[boca[:, 0].argmin(), 1]), 0.012, 0.036)
    boca[talon, 2] = np.maximum(boca[talon, 2], llano)
    return {"mordida": mordida, "suela": suela, "boca": boca}


def rellenar_la_puntera(puntos):
    """Sube los puntos de la puntera lo que al centro le falta para la altura de una sin pisar."""
    suyos = [n for n in puntos if n.startswith(("medio", "arco", "ante_punta"))]
    lomo = np.array(LOMO) / 1000
    eje = sorted((puntos[f"medio{i}"] for i in range(5)), key=lambda p: p[0])
    eje = np.array(eje)
    sube = {n: np.interp(puntos[n][0], *lomo.T) - np.interp(puntos[n][0], eje[:, 0], eje[:, 2]) for n in suyos}
    return {n: p + [0, 0, sube[n] * (1 - (p[1] / 0.055) ** 2)] if n in sube else p for n, p in puntos.items()}


def echar_hacia_delante(*caras, cuanto=0.007):
    """Separa de la pierna la punta de la lengüeta, para que los puños de un pantalón quepan por detrás."""
    alto = np.linspace(0, 1, len(caras[0]))[:, None]
    corre = cuanto * np.clip((alto - 0.72) / 0.28, 0, 1) ** 1.5
    return [p + corre[..., None] * [1, 0, 0] for p in caras]


# Caen en un borde, y del borde ya se ocupan las curvas.
EN_EL_BORDE = ("tapa", "cresta", "boca_base", "cuarto_alto", "cuarto_base", "contra_base", "ala_base", "u_centro")


def dar_forma(marcas, vistas, curvas, puntos, pie):
    """Todas las superficies de la zapatilla izquierda, ya puesta en el pie."""
    puntos = {n: p for n, p in puntos.items() if not n.startswith(EN_EL_BORDE)}
    hacer = lambda c, puntos: horma.corte(c, puntos, A_LA_BOCA, (0.100, 0.125), punta=1.3, vuelta=0.6)  # noqa: E731
    calco, curvas = hacer(curvas, puntos), repasar(curvas)
    corte = hacer(curvas, rellenar_la_puntera(puntos))
    puesto = horma.calzar(corte, pie)
    atras = np.flatnonzero(puesto[-1][:, 0] < ESQUINA)
    a, b = atras[atras < MEDIA].max(), atras[atras > MEDIA].min()
    collar, abertura = np.r_[np.arange(b - 9, COLUMNAS), np.arange(0, a + 10)], np.arange(a, b + 1)
    media = horma.cazoleta(curvas, corte[0])
    piel = horma.arbol(cerrar(puesto))
    empeine = Empeine(pie, piel, 0.006)
    lengua, dorso = prolongar(*echar_hacia_delante(*cordones.lengueta(
        empeine, piel, 8, 63, ([13, 20, 24, 26, 23, 18], [15, 21, 25, 28, 25, 20]), CENTRO, -7, 0.0074
    )), empeine, piel, PLANTA)
    z = SimpleNamespace(
        corte=corte, calco=calco, puesto=puesto, media=media, piso=horma.piso(media[-1]), lengua=lengua, dorso=dorso,
        forro=horma.apartar(meter_bajo_los_ojales(puesto, collar, a, b, PLANTA), pie, 0.0045), esquinas=(a, b),
        canto=horma.canto(puesto, abertura, PLANTA - 0.0004), abertura=abertura,
        plantilla=cerrar(horma.plantilla(puesto[0], PLANTA - 0.0006, 0.001)), tapa=hacer_tapa(puesto), escala=ESCALA,
    )
    z.uv = patron.juntar_brazos(patron.desplegar(corte, ESCALA), GIRO)
    z.cordones, z.herretes = atar(z, ATADO)
    z.lineas = {n: calcar_linea(q, vistas, calco) for n, q in marcas["lineas"].items()}
    igualar_los_lados(z.lineas, calco)
    z.agujeros, z.ventilacion = (calcar_linea(marcas[n], vistas, calco) for n in ("agujeros", "ventilacion"))
    z.agujeros = emparejar(z.agujeros)
    return z


def igualar_los_lados(lineas, corte):
    """El modelo es simétrico: el lado de fuera, medio tapado en las fotos, se copia del otro, y lo que cruza la
    puntera de un lado a otro se promedia con su reflejo.
    """
    piel = horma.arbol(cerrar(corte))
    for nombre in ("swoosh", "contra", "cuarto"):
        for resto in ("", "_abajo") if nombre == "swoosh" else ("",):
            puntos = []
            for p in lineas[f"{nombre}_int{resto}"] * [1, -1, 1]:
                sitio = piel.ray_cast((p[0], 0.2, p[2]), (0, -1, 0))[0]
                puntos.append(p if sitio is None or sitio[1] < 0.004 else sitio)
            lineas[f"{nombre}_ext{resto}"] = np.array(puntos)
    giros = np.radians(np.linspace(89, -89, 90))
    for nombre in ("ala", "ante", "arco"):
        p = lineas[nombre]
        giro = np.arctan2(p[:, 1], p[:, 0] - EJE_DE_LA_PUNTERA)
        orden = giro.argsort()
        lado = min(giro.max(), -giro.min())
        suyos = giros[np.abs(giros) <= lado]
        media = np.stack([np.interp(suyos, giro[orden], eje[orden]) for eje in p.T], 1)
        media = (media + media[::-1] * [1, -1, 1]) / 2
        # La media se hace sobre la curva girada en sus extremos, para que no se acorte.
        larga = np.r_[2 * media[0] - media[6:0:-1], media, 2 * media[-1] - media[-2:-8:-1]]
        media = horma.suavizar(larga, 1.6, cerrada=False)[6:-6]
        lineas[nombre] = np.array([piel.find_nearest(q.tolist())[0] for q in media])


def emparejar(puntos, cerca=0.011):
    """Los agujeros de un lado y del otro, puestos a la misma altura."""
    reflejo, quedan = puntos * [1, -1, 1], []
    lejos = np.linalg.norm(puntos[:, None] - reflejo, axis=2).min(1)
    for p in puntos[lejos.argsort()]:  # primero los que se ven en los dos lados
        lejos = np.linalg.norm(reflejo - p, axis=1)
        j = lejos.argmin()
        media = (p + reflejo[j]) / 2 if lejos[j] < cerca else p
        if abs(media[1]) < 0.0025:
            media = media * [1, 0, 1]
        quedan += [media, media * [1, -1, 1]]
    unicos = []
    for p in quedan:
        if all(np.linalg.norm(p - q) > 0.0046 for q in unicos):
            unicos.append(p)
    return np.array(unicos)


def tocan_el_pie(z):
    """Piezas que el pie no puede atravesar."""
    return {
        "corte": cerrar(z.puesto), "suela": cerrar(z.media), "lengüeta": z.dorso, "forro": z.forro, "plantilla": z.plantilla,
    }


# --- Tapa del talón ---

# Su costado, de abajo arriba: a cuánto queda del final del corte y del suelo, en milímetros.
COSTADO = np.array([(3.0, 63.0), (4.6, 69.0), (9.0, 78.5), (14.0, 86.0), (20.0, 91.5)])
ALTO_TAPA = 0.1015  # por el centro
GRUESO_TAPA = 0.0014


def _anillo(corte, alto):
    """Vuelta del corte por el talón a una altura: puntos de fuera adentro pasando por atrás, y su longitud."""
    vuelta = corte[:, np.r_[np.arange(34, -1, -1), np.arange(COLUMNAS - 1, COLUMNAS - 35, -1)]]
    p = np.array([[np.interp(alto, fila[:, 2], fila[:, eje]) for eje in (0, 1)] for fila in vuelta.transpose(1, 0, 2)])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    return np.c_[p, np.full(len(p), alto)], s - s[p[:, 0].argmin()]


def hacer_tapa(corte, filas=15, columnas=33):
    """La pieza azul: rejilla sobre el talón, separada de él su grueso y doblada por los cuatro bordes."""
    t = np.r_[0, 0, 0.02, np.linspace(0.07, 0.93, filas - 6), 0.98, 1, 1]
    s = np.r_[-1, -1, -0.98, np.linspace(-0.93, 0.93, columnas - 6), 0.98, 1, 1]
    borde = np.minimum(np.arange(filas), np.arange(filas)[::-1])[:, None]
    borde = np.minimum(borde, np.minimum(np.arange(columnas), np.arange(columnas)[::-1]))
    sale = np.choose(np.minimum(borde, 3), [-0.0004, GRUESO_TAPA * 0.72, GRUESO_TAPA, GRUESO_TAPA])
    p = np.empty((filas, columnas, 3))
    limite = [np.interp(t, np.linspace(0, 1, len(COSTADO)), COSTADO[:, eje]) / 1000 for eje in (0, 1)]
    for i, (hondo, alto) in enumerate(zip(*limite)):
        centro = COSTADO[0, 1] / 1000 + (ALTO_TAPA - COSTADO[0, 1] / 1000) * t[i]
        for j, donde in enumerate(s):
            anillo, largo = _anillo(corte, centro + (alto - centro) * abs(donde) ** 2.2)
            lado = largo < 0 if donde < 0 else largo >= 0
            fin = np.interp(anillo[:, 0].min() + hondo, *(a[lado][:: -1 if donde < 0 else 1] for a in (anillo[:, 0], np.abs(largo))))
            p[i, j] = [np.interp(np.sign(donde) * fin * abs(donde), largo, eje) for eje in anillo.T]
    n = -normales_de(corte_denso(p))
    # Acolchada: abomba un poco hacia el centro.
    bomba = 0.0010 * np.sin(np.pi * t[:, None]) ** 0.7 * (1 - s**4)
    return p + n * (sale + bomba)[..., None]


def corte_denso(p):
    """La misma rejilla con los bordes repetidos apenas abiertos, para que tengan normal."""
    q = p.copy()
    q[0], q[-1] = p[1] * 2 - p[2], p[-2] * 2 - p[-3]
    q[:, 0], q[:, -1] = q[:, 1] * 2 - q[:, 2], q[:, -2] * 2 - q[:, -3]
    return q


# --- Cordones ---

ATADO = Atado(
    plano={"radio": 0.0045, "aplastado": 0.27, "lados": 8},
    lazada={
        "lazo_ext": [
            (0, 3, 1), (4, 11, 2), (7, 22, 0), (9, 33, -7), (12, 41, -16), (17, 45, -24), (23, 41, -25),
            (23, 31, -18), (17, 20, -9), (8, 10, -1), (0, 3, 0.5),
        ],
        "lazo_int": [
            (0, -3, 1), (4, -12, 3), (8, -23, 2), (14, -34, -5), (21, -42, -14), (28, -45, -22), (32, -39, -22),
            (28, -29, -13), (20, -18, -4), (10, -8, 0), (2, -3, 0.5),
        ],
        "cabo_ext": [(2, 4, 1), (12, 12, 1), (25, 22, -2), (36, 32, -9), (45, 41, -18), (52, 48, -28)],
        "cabo_int": [(1, -4, 1.5), (1, -16, 2), (2, -28, -3), (5, -38, -13), (10, -45, -25), (16, -49, -38)],
    },
    filas=8,
    primero=18.0,
    ultimo=4.0,
    metido=(8.5, 7.0, 10.5, 7.2, 10.3, 7.2, 9.8, 10.0),  # van en zigzag
    vuelta=0.0040,
    recta=True,
)  # fmt: skip


# --- Dibujo del corte ---


def _coser(papel, linea, dentro, hilo, cubre, dobles=0.0):
    """Pespunte a unos milímetros del canto, por el lado que ocupa la pieza."""
    k = papel.escala
    prueba = [apartar(linea, lado * 3 * k)[:: max(len(linea) // 40, 1)].round().astype(int) for lado in (1, -1)]
    dentro_de = [
        cubre[np.clip(q[:, 1], 0, papel.forma[0] - 1), np.clip(q[:, 0], 0, papel.forma[1] - 1)].mean() for q in prueba
    ]
    signo = 1 if dentro_de[0] > dentro_de[1] else -1
    for cuanto in (dentro, dentro + dobles) if dobles else (dentro,):
        papel.coser(apartar(linea, signo * cuanto * k), a_lineal(np.array(hilo)), 2.0, 0.65, 0.58, donde=cubre)


def perforar(papel, sitios, radio):
    """Agujeritos troquelados, con el canto hundido."""
    for cx, cy in sitios:
        r = int(4 * papel.escala)
        x0, y0 = int(cx) - r, int(cy) - r
        if x0 < 0 or y0 < 0:
            continue
        zona = np.s_[y0 : y0 + 2 * r + 1, x0 : x0 + 2 * r + 1]
        y, x = np.mgrid[zona]
        lejos = np.hypot(x - cx, y - cy) / papel.escala
        papel.color[zona] *= (0.13 + 0.87 * escalon(lejos, radio * 0.75, radio * 1.15))[..., None]
        papel.alto[zona] -= 0.8 * (1 - escalon(lejos, radio * 0.6, radio * 1.7))


def _malla(papel):
    """El punto del collar, a la escala del papel."""
    y, x = np.mgrid[: papel.forma[0], : papel.forma[1]] / papel.escala
    malla, hebra = tejidos.mallas(x / MALLA_ANCHA, y / MALLA_ALTA)
    tono = 0.52 + 0.60 * malla * (0.86 + 0.14 * hebra)
    color = a_lineal(np.array(MALLA)) * tono[..., None]
    return color.astype(np.float32), (0.35 * malla).astype(np.float32), np.full(papel.forma, 0.95, np.float32)


MALLA_ANCHA, MALLA_ALTA = 10 / 6, 10 / 9  # milímetros de cada punto


def pintar_corte(papel, z, uv):
    plano = Plano(z, uv, ESCALA)
    forma, k = papel.forma, ESCALA
    blanco = a_lineal(np.array(BLANCO))
    cuero = lambda semilla, arruga=0.15: dibujo.piel(forma, blanco, semilla, k, arruga)  # noqa: E731
    papel.color[:], papel.alto[:], papel.rugosidad[:] = cuero(2, 0.18)
    a, b = z.esquinas
    en_el_patron = lambda puntos: patron.sitio_en_el_patron(puntos, plano.corte, uv)  # noqa: E731
    perforar(papel, en_el_patron(z.agujeros), 0.85)

    # Ante de la puntera: rodea la punta y se mete bajo la pieza de los ojales.
    ala = alargar(plano.linea("ala", None, 12), 9 * k, 9 * k)
    ante = plano.linea("ante", None, 20)
    ce, ci = plano.columna(0, ala[0]), plano.columna(0, ala[-1])
    larga = alargar(ante, 14 * k, 14 * k)
    cubre, hondo = papel.cubrir(np.r_[larga, plano.orilla(0, ci + 6, ce - 6, 8)])
    papel.pegar(cubre, hondo, dibujo.ante(forma, a_lineal(np.array(ANTE)), 3, 1.15, k), 1.2, 0.5)
    _coser(papel, larga, 1.7, HILO_ANTE, cubre, 1.9)

    # Costado de atrás, del borde de la talonera a la pieza de los ojales.
    for lado, seam in (("ext", 0), ("int", COLUMNAS)):
        contra, cuarto = plano.linea(f"contra_{lado}", lado, 16), plano.linea(f"cuarto_{lado}", lado, 9)
        cb, cc, ct = plano.columna(0, contra[-1]), plano.columna(0, cuarto[-1]), plano.columna(-1, cuarto[0])
        pasa = 5 if lado == "ext" else -5
        cubre, hondo = papel.cubrir(np.r_[
            alargar(contra, 40 * k, 7 * k), plano.orilla(0, cb, cc + pasa, 8), alargar(cuarto, 8 * k, 7 * k)[::-1],
            plano.orilla(-1, ct + pasa, seam, 9), plano.atras(seam, 9)[:-8:-1],
        ])
        papel.pegar(cubre, hondo, cuero(4 if lado == "ext" else 5), 1.0)
        _coser(papel, alargar(contra, 30 * k, 7 * k), 1.6, HILO, cubre, 1.7)

    # Pieza de los ojales: del costado, por los dos lados, a la puntera.
    cuartos = [plano.linea(f"cuarto_{lado}", lado, 9) for lado in ("ext", "int")]
    c0, c1 = (plano.columna(0, linea[-1]) for linea in cuartos)
    cubre, hondo = papel.cubrir(np.r_[
        alargar(cuartos[0], 8 * k, 7 * k), plano.orilla(0, c0, ce, 8), alargar(ala, 7 * k, 7 * k),
        plano.orilla(0, ci, c1, 8), alargar(cuartos[1], 8 * k, 7 * k)[::-1],
        plano.orilla(-1, plano.columna(-1, cuartos[1][0]), plano.columna(-1, cuartos[0][0]), 9),
    ])
    papel.pegar(cubre, hondo, cuero(6), 1.25, 0.5)
    for linea in (ala, *cuartos):
        _coser(papel, linea, 1.5, HILO, cubre, 1.8)
    for lado in ("ext", "int"):
        papel.coser(plano.linea(f"puntada_{lado}", lado, 16), a_lineal(np.array(HILO)), 2.0, 0.8, 0.58)
    for vuela in (-1.8, -3.7):
        papel.coser(plano.orilla(-1, a + 2, b - 2, vuela), a_lineal(np.array(HILO)), 2.0, 0.65, 0.55, donde=cubre)
    papel.surco(alargar(plano.linea("costura", "int", 3), 0, 3 * k), 0.5, 0.35, 0.35, cubre)
    perforar(papel, en_el_patron(np.r_[z.ventilacion, z.ventilacion * [1, -1, 1]]), 0.7)

    # Pespunte que cierra la abertura por delante.
    papel.coser(plano.linea("arco", None, 16), a_lineal(np.array(HILO)), 2.0, 0.65, 0.55, donde=cubre)

    # El ala, cosida encima de todo. Se alisa por separado hasta el pico, que tiene que quedar vivo.
    azul = dibujo.piel(forma, a_lineal(np.array(AZUL)), 7, k, 0.1)
    for lado in ("ext", "int"):
        arriba, abajo = (plano.linea(f"swoosh_{lado}{resto}", lado, 22) for resto in ("", "_abajo"))
        linea = np.r_[alargar(arriba, 30 * k, 0), alargar(abajo, 0, 30 * k)]
        cubre, hondo = papel.cubrir(linea)
        papel.pegar(cubre, hondo, (*azul[:2], azul[2] - 0.10), 0.9, 0.45)
        _coser(papel, linea, 1.25, HILO_AZUL, cubre)

    # Vuelta de malla del collar, que remata el borde.
    malla = _malla(papel)
    for desde, hasta in ((a - 1, 0), (b + 1, COLUMNAS)):
        borde = plano.orilla(-1, desde, hasta, -4.6)
        cubre, hondo = papel.cubrir(np.r_[alargar(borde, 0, 9 * k), plano.orilla(-1, hasta, desde, 8)])
        papel.pegar(cubre, hondo, malla, 0.5, 0.5)

    # Sombra de contacto junto al labio de la suela.
    d, _ = papel.a_lo_largo(uv[0], 5)
    papel.color *= 1 - (0.33 * np.exp(-np.minimum(d, 9) / 1.1))[..., None]
    patron.agujerear(papel.color, papel.alto, ojales(z, ATADO)[0].reshape(-1, 2), k, 0.72)
    papel.color *= sombra_de_los_cordones(z, uv)


# --- Dibujo de la suela ---

RANURA = 5.6  # milímetros del borde de arriba a la ranura cosida del labio


def pintar_suela(papel, uv, u):
    """Labio liso, ranura con su costura, pared de grano muy fino y muescas junto al suelo. `u` es lo que dista del talón."""
    forma, k = papel.forma, papel.escala
    y0 = uv[0, :, 1].min()
    orden = uv[-1, :, 0].argsort()
    ancho = np.arange(forma[1])
    fondo, lejos = (np.interp(ancho, uv[-1, orden, 0], a[orden]) for a in (uv[-1, :, 1], u))
    y, x = np.mgrid[: forma[0], : forma[1]]
    y, x, hasta = (y - y0) / k, x / k, (fondo - y) / k
    azar = np.random.default_rng(6).normal(size=forma).astype(np.float32)
    bultos = desenfocar(azar, 1)
    bultos = bultos / bultos.std()
    labio = 1 - escalon(y, RANURA - 0.2, RANURA + 0.2)
    ranura = np.exp(-(((y - RANURA) / 0.42) ** 2))
    raya = np.exp(-(((hasta - 4.6) / 0.35) ** 2))
    puntada = (x % 3.4 < 2.6) * np.exp(-(((y - RANURA) / 0.30) ** 2))
    # Los tacos del suelo asoman por debajo en todo el centro.
    centro = escalon(lejos, 0.030, 0.040) * (1 - escalon(lejos, 0.225, 0.240))
    muesca = escalon(np.abs((x / 6.2) % 1 * 2 - 1), 0.55, 0.70) * (1 - escalon(hasta, 1.5, 2.1)) * centro
    papel.alto[:] = 0.030 * bultos * (1 - labio) - 0.8 * ranura + 0.35 * puntada - 0.30 * raya - 0.8 * muesca + 0.25 * labio
    tono = 1 + 0.012 * bultos * (1 - labio) - 0.42 * ranura + 0.20 * puntada - 0.16 * raya - 0.55 * muesca
    tono -= 0.34 * np.exp(-np.maximum(y, 0) / 0.8) + 0.10 * (1 - escalon(hasta, 0.0, 5.0))
    goma = [a_lineal(np.array(c)) for c in (GOMA, GOMA_LABIO)]
    papel.color[:] = (goma[0] * (1 - labio[..., None]) + goma[1] * labio[..., None]) * np.clip(tono, 0.2, 2)[..., None]
    papel.rugosidad[:] = 0.60 - 0.14 * labio


def pintar(z):
    """La textura entera y dónde cae en ella cada pieza."""
    media, tiras = cerrar(z.media), patron.tiras(z.media)
    papel = Papel(patron.LADO, patron.LADO, ESCALA, a_lineal(np.array(BLANCO)), 0.6)
    pintar_corte(papel, z, z.uv)
    for tira, (suya, y0) in enumerate(zip(tiras, patron.ORIGEN_M)):
        filas = slice(y0 - 3, min(int(suya[..., 1].max()) + 8, patron.LADO))
        columnas = slice(0, MEDIA + 1) if tira == 0 else slice(MEDIA, None)
        pintar_suela(papel.trozo(filas, slice(None), patron.ESCALA_M), suya - [0, filas.start], media[-1, columnas, 0])
    pintado = np.zeros(papel.forma, bool)
    for rejas in (z.uv, *tiras):
        borde = np.r_[rejas[0], rejas[1:, -1], rejas[-1, ::-1][1:], rejas[::-1, 0][1:]]
        pintado |= patron.poligono(borde, papel.forma)
    papel.color = con_margen(papel.color, pintado, a_lineal(np.array(BLANCO)))
    papel.alto[~pintado] = 0
    return papel, tiras


# --- Tapa y lengüeta ---


def pintar_tapa(z):
    """Piel azul con brillo, pespunte alrededor y «NIKE» grabado."""
    k = 9.0
    alto = np.linalg.norm(z.tapa[-1, 16] - z.tapa[0, 16]) * 1000
    ancho = np.linalg.norm(np.diff(z.tapa[len(z.tapa) // 2], axis=0), axis=1).sum() * 1000
    papel = Papel(int(alto * k), int(ancho * k), k, 0, 0.4)
    papel.color[:], papel.alto[:], rugosidad = dibujo.piel(papel.forma, a_lineal(np.array(AZUL_TAPA)), 9, k, 0.2)
    papel.rugosidad[:] = rugosidad - 0.20
    f, c = papel.forma
    m = 1.5 * k
    papel.coser(np.array([(m, m), (m, f - m), (c - m, f - m), (c - m, m)]), a_lineal(np.array(HILO_AZUL)), 2.0, 0.65, 0.55)
    letra, medida = {"ancho": 0.80, "grueso": 0.185, "hueco": 0.26}, 9.6 * k
    largo = rotulos.ancho_nike(*letra.values()) * medida
    papel.rotular(
        lambda u, v: rotulos.nike(u, v, **letra), ((c - largo) / 2, f * 0.58), (medida, 0), (0, -medida),
        a_lineal(np.array(LETRA_TAPA)), -0.45, 0.62,
    )  # fmt: skip
    return papel.color, papel.alto, k


LADO_LENGUA = 5.0  # píxeles por milímetro


def pintar_lengueta(z):
    """Malla acolchada, la etiqueta de raso con «NIKE» y el ala, y la presilla por la que pasa el cordón."""
    k = LADO_LENGUA
    ancho, alto = np.linalg.norm(np.ptp(z.lengua[-6], axis=0)) * 1000, subida(z.lengua)[1] * 1000
    papel = Papel(int(alto * k), int(ancho * k), k, 0, 0.95)
    papel.color[:], papel.alto[:], papel.rugosidad[:] = _malla(papel)
    y, x = np.mgrid[: papel.forma[0], : papel.forma[1]] / k
    azul, raso = a_lineal(np.array(AZUL)), a_lineal(np.array(RASO))
    # La etiqueta cubre la lengüeta por arriba, menos la malla de los lados.
    margen, hasta = 7.0, 31.0
    caja = np.minimum(np.minimum(x - margen, ancho - margen - x), hasta - y)
    trama = 0.5 + 0.5 * np.cos(2 * np.pi * (x + y) / 0.8)
    tela = (raso * (0.93 + 0.07 * trama)[..., None]).astype(np.float32), 0.03 * trama.astype(np.float32), np.full(papel.forma, 0.6, np.float32)
    papel.pegar(np.clip(caja * k + 0.5, 0, 1).astype(np.float32), np.clip(caja, -8, 8).astype(np.float32), tela, 0.35, 0.4)
    papel.coser(np.array([(margen * k + 5, (hasta - 1.4) * k), ((ancho - margen) * k - 5, (hasta - 1.4) * k)]), raso * 0.8)
    letra, medida = {"ancho": 0.50, "grueso": 0.19, "hueco": 0.045}, 8.2
    largo = rotulos.ancho_nike(*letra.values()) * medida
    izquierda = (ancho - largo - 0.22 * medida) / 2 * k
    papel.rotular(lambda u, v: rotulos.nike(u, v, **letra), (izquierda, 16.8 * k), (medida * k, 0),
                  (0.22 * medida * k, -medida * k), azul, 0.12, 0.55)
    medida = 7.4
    papel.rotular(rotulos.ala, ((ancho - rotulos.ANCHO_ALA * medida) / 2 * k + 6, 24.6 * k), (medida * k, 0), (0, -medida * k),
                  azul, 0.12, 0.55)
    sombra = sombra_en_la_lengueta(z, papel.forma)
    al_aire = 1 - escalon(y, hasta - 6, hasta + 6)  # por encima de los cordones le da la luz
    papel.color *= np.maximum(np.minimum(sombra, sombra[:, ::-1]), (0.55 + 0.35 * al_aire)[..., None])
    return papel.color, papel.alto, k


# --- Materiales y piezas ---


def pintar_piso():
    """La suela por abajo: círculos en los dos apoyos y tacos cortos por el borde. Ocupa 320 x 160 mm."""
    k = 2.4
    y, x = np.mgrid[:384, :768] / k
    centros = ((226 + 10, 80), (62, 80))
    lejos = np.minimum(*(np.hypot(x - cx, y - cy) for cx, cy in centros))
    onda = np.abs((lejos / 5.2) % 1 * 2 - 1)
    aros = escalon(onda, 0.35, 0.60)
    puente = np.exp(-(((x - 140) / 15) ** 4))
    taco = aros * (1 - puente) + 0.6 * puente
    return (a_lineal(np.array(GOMA)) * (0.70 + 0.32 * taco)[..., None]).astype(np.float32), (0.9 * taco).astype(np.float32), k


def hacer_materiales(papel, z, carpeta):
    guardar_textura(papel, carpeta)
    m = {"zapatilla": con_rugosidad(
        material("zapatilla", carpeta / "zapatilla.jpg", relieve=carpeta / "zapatilla-relieve.jpg", brillo=0.4),
        carpeta / "zapatilla-rugosidad.jpg",
    )}
    for nombre, (c, h, escala), rugosidad, brillo in (
        ("cordon", tejidos.trenza(HUESO), 0.90, 0.3), ("malla", tejidos.punto(MALLA, 6, 9, 0.50), 0.95, 0.3),
        ("tela", tejidos.sarga(FONDO), 0.92, 0.3), ("piso", pintar_piso(), 0.62, 0.3),
        ("lengueta", pintar_lengueta(z), 0.90, 0.3), ("tapa", pintar_tapa(z), 0.36, 0.5),
    ):
        guardar(a_srgb(c), carpeta / f"{nombre}.jpg")
        guardar(patron.relieve(h, escala), carpeta / f"{nombre}-relieve.jpg")
        if nombre in ("piso", "lengueta"):  # las dos grandes: a este tamaño no se nota
            aligerar(carpeta / f"{nombre}.jpg", 78), aligerar(carpeta / f"{nombre}-relieve.jpg", 68)
        m[nombre] = material(nombre, carpeta / f"{nombre}.jpg", relieve=carpeta / f"{nombre}-relieve.jpg",
                             rugosidad=rugosidad, brillo=brillo)
    m["herrete"] = material("herrete", color=a_lineal(np.array(HERRETE)), rugosidad=0.32, brillo=0.5)
    return m


def poner_tapa(m, z):
    filas, columnas = z.tapa.shape[:2]
    uv = np.stack(np.meshgrid(np.linspace(0, 1, columnas), np.linspace(0, 1, filas)), -1)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(z.tapa[filas // 2], axis=0), axis=1))]
    uv[..., 0] = s / s[-1]
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(z.tapa[:, columnas // 2], axis=0), axis=1))]
    uv[..., 1] = (t / t[-1])[:, None]
    for lado in (1, -1):
        # La rejilla va del exterior al interior: vista por detrás, en la izquierda, de izquierda a derecha.
        m.poner("tapa", z.tapa, uv if lado > 0 else uv * [-1, 1] + [1, 0], lado=lado, reves=True)


def vestir(marcas, vistas, fotos, z, carpeta):
    """Texturas y piezas de la zapatilla, listas para montar las dos."""
    papel, tiras = pintar(z)
    m = Montaje(hacer_materiales(papel, z, carpeta), ASIENTO)
    m.poner("zapatilla", cerrar(z.puesto), en_textura(z.uv), filas=np.r_[0, np.arange(1, FILAS, 2)])
    for tira, columnas in zip(tiras, (slice(0, MEDIA + 1), slice(MEDIA, COLUMNAS + 1))):
        completa = np.zeros((*cerrar(z.media).shape[:2], 2))
        completa[:, columnas] = en_textura(tira)
        m.poner("zapatilla", cerrar(z.media), completa, reves=True, columnas=columnas)
    piso = cerrar(z.piso)
    m.poner("piso", piso, (piso[..., :2] * 1000 + [0, 80]) / [320, 160], reves=True)
    m.poner("malla", z.forro, repetir(z.forro, tejidos.LADO_PUNTO))
    borde = np.repeat(en_textura(z.uv[-2:-1, z.abertura]), len(z.canto), 0)
    m.poner("zapatilla", z.canto, borde, filas=slice(0, 5))
    m.poner("malla", z.canto, repetir(z.canto, tejidos.LADO_PUNTO), filas=slice(4, None))
    m.poner("tela", z.plantilla, z.plantilla[..., :2] * 1000 / tejidos.LADO_SARGA)
    lengueta.poner(m, z, "malla", tejidos.LADO_PUNTO)
    poner_tapa(m, z)
    for nombre, tubos in (("cordon", z.cordones), ("herrete", z.herretes)):
        for tubo, s in tubos:
            vuelta = np.linspace(0, 1, tubo.shape[1])
            lugar = np.stack(np.broadcast_arrays(s[:, None] * 1000 / tejidos.LADO_CORDON_PLANO, vuelta), -1)
            m.poner(nombre, tubo, lugar, reves=True)
    return m
