"""Adidas Lightstrike: la forma y la textura salen de sus dos fotos."""

from types import SimpleNamespace

import numpy as np
from cabeza.escena import material
from cabeza.imagen import a_srgb, guardar

from . import cordones, horma, patron, tejidos
from .camaras import Toma, lazo
from .horma import cerrar
from .montaje import Asiento, Montaje, aligerar, en_textura, poner_cordones, repetir

ASIENTO = Asiento(eje=0.128, talon=0.0846, planta=0.021)
PLANTA = ASIENTO.planta
TOMA = Toma(
    largo=0.299,
    focal=2795.0,
    vistas={"exterior": (0, False), "interior": (0, True), "frente": (1, False), "talon": (1, True)},
    partida=[
        0.70, 0, 0.36, 0.87, 0, 0.5,
        0.16, 0.42, np.pi, 0.12, 0.62, np.pi, 0.08, 0.28, -np.pi / 2, -0.13, 0.2, np.pi / 2,
    ],
    curvas={
        "mordida": lazo([
            (6, 0, 58), (12, 15, 55), (30, 27, 50), (70, 38, 42), (140, 46, 36), (205, 53, 29),
            (250, 43, 33), (275, 28, 39), (287, 12, 41), (290, 0, 41),
        ]),
        "suela": lazo([
            (1, 0, 28), (6, 25, 20), (40, 42, 9), (90, 42, 5), (145, 48, 5), (205, 59, 5),
            (250, 45, 12), (280, 26, 24), (290, 12, 28), (293, 0, 28),
        ]),
        "boca": lazo([
            (25, 0, 105), (30, 13, 107), (53, 27, 99), (78, 35, 96), (106, 36, 108), (126, 29, 112),
            (141, 23, 104), (165, 20, 88), (185, 17, 76), (205, 14, 67), (222, 9, 61), (226, 0, 60),
        ]),
    },
)  # fmt: skip
COMPACTO = False
FRANJAS = ((0.20, 0.84), (0.20, 0.84))  # filas de cada foto en las que salen, para revisarlas
COLLAR = np.r_[np.arange(118, 160), np.arange(0, 42)]  # columnas que van forradas
ABERTURA = np.arange(40, 121)  # columnas del borde de los cordones
COSTURAS = [4, 8, 11]  # puntos calcados de la cinta de la lengüeta en los que va cosida


def hacer_materiales(color, alto, foto, marca_cordon, medida_lengua, carpeta):
    telas = {
        "cordon": (tejidos.cordon(foto, *marca_cordon), 0.85),
        "punto": (tejidos.punto(), 0.95),
        "cinta": (tejidos.cinta(), 0.7),
        "lengueta": (tejidos.lengueta(*medida_lengua), 0.6),
    }
    guardar(a_srgb(color), carpeta / "zapatilla.jpg")
    # El relieve va a la mitad: pesa la cuarta parte y no se nota.
    relieve = patron.relieve(alto).reshape(patron.LADO // 2, 2, patron.LADO // 2, 2, 3).mean((1, 3))
    guardar(relieve, carpeta / "zapatilla-relieve.jpg")
    aligerar(carpeta / "zapatilla.jpg"), aligerar(carpeta / "zapatilla-relieve.jpg")
    m = {"zapatilla": material("zapatilla", carpeta / "zapatilla.jpg", relieve=carpeta / "zapatilla-relieve.jpg",
                               rugosidad=0.8, brillo=0.35)}
    for nombre, ((c, h, escala), rugosidad) in telas.items():
        guardar(a_srgb(c), carpeta / f"{nombre}.jpg")
        guardar(patron.relieve(h, escala), carpeta / f"{nombre}-relieve.jpg")
        m[nombre] = material(nombre, carpeta / f"{nombre}.jpg", relieve=carpeta / f"{nombre}-relieve.jpg",
                             rugosidad=rugosidad, brillo=0.3)
    m["goma"] = material("goma", color=(0.082, 0.078, 0.088), rugosidad=0.62, brillo=0.4)
    m["hilo"] = material("hilo", color=(0.40, 0.38, 0.36), rugosidad=0.8, brillo=0.2)
    m["blanco"] = material("blanco", color=(0.78, 0.79, 0.76), rugosidad=0.6, brillo=0.4)
    m["plantilla"] = material("plantilla", color=(0.36, 0.35, 0.33), rugosidad=0.9, brillo=0.2)
    return m


def sobre_la_cinta(cinta, largo, ancho, alto=0.0004):
    """Puntos en la cara de fuera de una cinta, a unos milímetros de su principio y de su eje."""
    s = recorrido(cinta)
    fuera = cinta[:, 1] - cinta[:, 6]
    fuera /= np.linalg.norm(fuera, axis=1, keepdims=True)
    en = lambda a: np.stack([np.interp(largo, s, eje) for eje in a.T], -1)  # noqa: E731
    # A lo ancho lleva cuatro puntos, y puede ir curvada.
    sitios = np.array([-0.5, -0.17, 0.17, 0.5]) * np.linalg.norm(cinta[0, 3] - cinta[0, 0]) * 1000
    pesos = [np.interp(ancho, sitios, cual)[..., None] for cual in np.eye(4)]
    return sum(en(cinta[:, k]) * peso for k, peso in enumerate(pesos)) + en(fuera) * alto


# Las tres barras del logotipo, en milímetros: abajo izquierda y derecha, arriba izquierda y derecha.
LOGOTIPO = [
    ((-5.7, 0), (-1.2, 0), (-5.7, 0.7), (-2.3, 2.0)),
    ((-0.1, 0), (3.0, 0), (-2.2, 3.4), (1.0, 5.0)),
    ((4.0, 0), (7.0, 0), (0.6, 5.7), (3.4, 7.6)),
]


def poner_logotipo(montaje, tira, principio):
    """Barras en relieve en el bucle de la lengüeta. En la derecha no se reflejan."""
    for lado in (1, -1):
        for abajo_i, abajo_d, arriba_i, arriba_d in np.array(LOGOTIPO):
            t = np.linspace(0, 1, 5)[:, None]
            bordes = np.stack([abajo_d * (1 - t) + arriba_d * t, abajo_i * (1 - t) + arriba_i * t], 1)
            # Vistas de frente, la izquierda de quien mira es el lado interior de la zapatilla izquierda.
            p = sobre_la_cinta(tira, principio + bordes[..., 1], -bordes[..., 0] * lado)
            montaje.poner("blanco", p, reves=lado < 0, lado=lado)


def coser_cinta(montaje, cinta, costuras):
    """Puntadas en relieve entre dos puntos de una cinta, en milímetros a lo largo y a lo ancho."""
    for desde, hasta in np.array(costuras, float):
        largo = np.linalg.norm(hasta - desde)
        eje = (hasta - desde) / largo
        lado = np.array([-eje[1], eje[0]]) * 0.28
        for s in np.arange(0.3, largo - 1.8, 2.9):
            a, b = desde + eje * s, desde + eje * (s + 2.0)
            p = np.array([[a - lado, a + lado], [b - lado, b + lado]])
            montaje.poner("hilo", sobre_la_cinta(cinta, p[..., 0], p[..., 1], 0.0003))


def recorrido(cinta):
    """Milímetros desde el principio de una cinta hasta cada una de sus filas."""
    return np.r_[0, np.cumsum(np.linalg.norm(np.diff(cinta[:, 1:3].mean(1), axis=0), axis=1))] * 1000


def dar_forma(marcas, vistas, curvas, puntos, pie):
    """Todas las superficies de la zapatilla izquierda, ya puesta en el pie."""
    corte = horma.corte(curvas, puntos)
    puesto = horma.calzar(corte, pie)
    lengua, dorso = cordones.lengueta(pie, horma.arbol(cerrar(puesto)))
    tira, cosida = cordones.tira_de_la_lengueta(marcas["tira"], vistas, lengua)
    tramos, entradas = cordones.acordonar(marcas["cordones"], vistas, cerrar(puesto), lengua, tira)
    return SimpleNamespace(
        corte=corte, puesto=puesto, media=horma.mediasuela(curvas, corte[0]), lengua=lengua, dorso=dorso, tira=tira,
        cosida=cosida, tramos=tramos, entradas=entradas, tirador=cordones.tirador_del_talon(cerrar(puesto)),
        forro=horma.apartar(horma.forro(puesto, COLLAR, PLANTA - 0.0004), pie),
        canto=horma.canto(puesto, ABERTURA, PLANTA - 0.0004),
        plantilla=cerrar(horma.plantilla(puesto[0], PLANTA - 0.0006)),
    )


def poner_mediasuela(montaje, z, uv_ext, uv_int, con_rotulo, uv_rotulo):
    """La derecha usa en el rótulo la copia que se lee bien al reflejarla."""
    media, mitad = cerrar(z.media), horma.COLUMNAS // 2
    a, b, fin = con_rotulo.start, con_rotulo.stop, mitad + 1
    exterior, interior = np.zeros((2, *media.shape[:2], 2))
    exterior[:, :fin], interior[:, mitad:] = en_textura(uv_ext), en_textura(uv_int)
    rotulo = exterior.copy()
    rotulo[:, con_rotulo] = en_textura(uv_rotulo)
    for uv, lado, columnas in (
        (interior, None, slice(mitad, None)), (exterior, 1, slice(0, fin)),
        (exterior, -1, slice(0, a + 1)), (rotulo, -1, con_rotulo), (exterior, -1, slice(b - 1, fin)),
    ):
        montaje.poner("zapatilla", media, uv, reves=True, lado=lado, columnas=columnas)


def poner_corte(montaje, z, uv):
    # La forma es suave: con la mitad de las filas basta.
    montaje.poner("zapatilla", cerrar(z.puesto), en_textura(uv), filas=np.r_[0, np.arange(1, horma.FILAS, 2)])
    montaje.poner("punto", z.forro, repetir(z.forro, tejidos.LADO_PUNTO))
    # El revés de la abertura es del corte hasta donde se ve por los lados de la lengüeta; más abajo, forro.
    borde = np.repeat(en_textura(uv[-2:-1, ABERTURA]), len(z.canto), 0)
    montaje.poner("zapatilla", z.canto, borde, filas=slice(0, 5))
    montaje.poner("punto", z.canto, repetir(z.canto, tejidos.LADO_PUNTO), filas=slice(4, None))
    montaje.poner("plantilla", z.plantilla)


def poner_lengueta(montaje, z):
    filas, columnas = z.lengua.shape[:2]
    uv = np.stack(np.meshgrid(np.linspace(0, 1, columnas), np.linspace(0, 1, filas)), -1)
    alternas = slice(None, None, 2)
    montaje.poner("lengueta", z.lengua, uv)
    montaje.poner("lengueta", z.dorso, uv, reves=True, filas=alternas, columnas=alternas)
    canto = np.stack([cordones.contorno(p) for p in (z.dorso, z.lengua)])
    vuelta = cordones.contorno(uv)
    montaje.poner("lengueta", canto, np.stack([vuelta * 0.98 + 0.01, vuelta]))


def poner_cintas(montaje, z):
    for cinta in (z.tira, z.tirador):
        entera = cordones.con_cabos(cerrar(cinta))
        montaje.poner("cinta", entera, repetir(entera, tejidos.LADO_CINTA), reves=True)
    filas = [np.linalg.norm(z.tira.mean(1) - p, axis=1).argmin() for p in z.cosida[COSTURAS]]
    costuras = recorrido(z.tira)[filas]
    coser_cinta(montaje, z.tira, [((s, -6.8), (s, 6.8)) for s in costuras])
    coser_cinta(montaje, z.tirador, [((5, lado), (23, lado)) for lado in (-6.8, 6.8)])
    poner_logotipo(montaje, z.tira, costuras[-1] + 14)


def vestir(marcas, vistas, fotos, z, carpeta):
    """Texturas y piezas de la zapatilla, listas para montar las dos."""
    ojales = patron.sitio_en_el_patron(z.entradas, cerrar(z.puesto), patron.desplegar(z.corte))
    por_vista = {nombre: fotos[foto] for nombre, (foto, _) in TOMA.vistas.items()}
    color, alto, (uv, uv_ext, uv_int) = patron.pintar(marcas, vistas, por_vista, z.corte, z.media, ojales)
    rotulo = patron.rotulo_de_la_derecha(color, alto, uv_ext)
    lengua = np.array([np.ptp(z.lengua[-6], axis=0), np.ptp(z.lengua[:, cordones.MEDIA_L], axis=0)])
    m = Montaje(hacer_materiales(
        color, alto, fotos[1], marcas["trama_del_cordon"], np.linalg.norm(lengua, axis=1) * 1000, carpeta
    ), ASIENTO)
    poner_corte(m, z, uv)
    poner_mediasuela(m, z, uv_ext, uv_int, *rotulo)
    m.poner("goma", cerrar(horma.suela(z.media[-1])), reves=True)
    m.poner("goma", horma.puntera(z.media, z.puesto, patron.altura_de_la_puntera(marcas["puntera"], uv)))
    poner_lengueta(m, z)
    poner_cintas(m, z)
    poner_cordones(m, z.tramos)
    return m


def tocan_el_pie(z):
    """Piezas que el pie no puede atravesar."""
    return {
        "corte": cerrar(z.puesto), "mediasuela": cerrar(z.media), "lengüeta": z.dorso, "forro": z.forro,
        "plantilla": z.plantilla, "cinta de la lengüeta": cerrar(z.tira), "cinta del talón": cerrar(z.tirador),
    }
