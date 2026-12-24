"""Sudadera con capucha bajada: patrón, caída, textura, bolsillo y cordones."""

from dataclasses import replace
from itertools import chain, repeat

import numpy as np
from cabeza.geometria import escalon, normales
from mathutils.bvhtree import BVHTree

from .chandal import (
    GROSOR, LOSETA, a_plomo, agujerear, hebra, just_do_it, lisa, materiales, ojal, rematar,
)
from .fotos import Foto, en_metros
from .malla import acabar, nodo, sombra
from .patron import Panel, Patron, coser, curva, dentro, distancia_a, espejo
from .tela import Tejido, Tela, colocar, pasar_a, sobre
from .textura import Atlas, Lienzo

ESCALA = 1.04  # metros entre la cámara y la prenda
PASO = 0.0076  # lado de los triángulos de la prenda acabada: con más finos pasaría de 70 000
TEJIDO = Tejido(peso=0.32, estirado=900, doblez=1.6e-5, roce=0.3, grosor=0.005)

# Medio patrón en metros, con el cero a la altura del cuello en el hombro. Las proporciones son las
# de las fotos, pero las mangas salen dobladas en una y cortadas en la otra: no se pueden calcar.
# Van algo más cortas que las de verdad: con todo su largo, la tela se enrolla encima del puño.
CUELLO, PUNTA, AXILA = (0.118, 0.0), (0.255, -0.058), (0.2925, -0.305)
SISA = [AXILA, (0.264, -0.272), (0.246, -0.21), (0.243, -0.14), PUNTA]
ESCOTE = [CUELLO, (0.112, -0.045), (0.085, -0.082), (0.045, -0.101), (0.0, -0.105)]
ESCOTE_DETRAS = [CUELLO, (0.095, -0.013), (0.05, -0.021), (0.0, -0.023)]
UNION, BAJO = -0.640, -0.705  # costura del canalé de abajo y su borde
COSTADO = [(0.282, UNION), (0.290, -0.50), AXILA]
CANALE = 0.258  # mitad del ancho del canalé de abajo
# La manga abierta: x hacia la espalda desde la línea de arriba.
COPA = [(0.205, -0.140), (0.150, -0.118), (0.085, -0.048), (0.035, -0.007), (0.0, 0.0)]
BAJO_MANGA = [(0.122, -0.445), (0.165, -0.300), (0.205, -0.140)]
UNION_PUNO, PUNO = -0.445, -0.510
ANCHO_PUNO = 0.088
# Un lado de la capucha, x hacia la espalda desde el borde de la cara.
CUELLO_CAPUCHA = [(0.0, 0.0), (0.06, -0.012), (0.13, -0.016), (0.20, -0.006), (0.236, 0.010)]
NUCA = [
    (0.236, 0.010), (0.245, 0.06), (0.249, 0.13), (0.243, 0.20),
    (0.217, 0.268), (0.168, 0.315), (0.10, 0.338), (0.03, 0.345),
]
CARA = [(0.03, 0.345), (0.016, 0.25), (0.006, 0.12), (0.0, 0.03)]
OJAL = (0.014, 0.047)  # agujero del cordón
TIRA = 0.060  # mitad del ancho de la tira central
BORDADO = -0.180  # altura de su borde de arriba en el patrón
JARETA = 0.024  # ancho del dobladillo del borde de la cara
# Por dónde pasan los cordones en el delantero: como en la foto, se juntan en el hueco entre «Just» y «Do it».
CAIDA = {
    "izq": [(0.0225, -0.120), (0.0130, -0.160), (0.0085, -0.195), (0.0070, -0.218), (-0.0022, -0.262)],
    "der": [(-0.0225, -0.120), (-0.0150, -0.160), (-0.0112, -0.195), (-0.0080, -0.268), (-0.0115, -0.318)],
}

# Para las imágenes de revisión: `origen` es la altura a la que cae el punto cero del patrón y los
# detalles son (x, z, alto, grados) y, si se mira desde arriba, cuántos.
ENCUADRE = {
    "centro": 1.17, "alto": 0.96, "origen": 1.485,
    "detalles": [
        (0, 1.45, 0.4, 0), (0, 1.45, 0.4, 75), (0, 1.42, 0.4, 180), (0, 1.42, 0.4, 180, 50),
        (0, 1.25, 0.34, 0), (0, 0.98, 0.36, 25), (0.28, 0.98, 0.3, 40), (-0.28, 0.98, 0.3, -140),
    ],
    "cabeza": [(0, 1.48, 0.46, *giro) for giro in ((0,), (45,), (90,), (180,), (180, 50))],
}

# En el maniquí.
ALTURA = 1.485  # a la que cae el cero del patrón
BORDE = 0.816  # la del borde de abajo
BRAZO = np.array([0.55, -0.835])  # hacia dónde baja, en x y z
ENCOGE = 0.8  # las mangas empiezan estrechas para no montarse sobre los costados
FINAL = 0.042  # de la muñeca al borde del puño: más cerca, su lado de abajo taparía el reloj
# Por dónde pasa la mano que baja la capucha, en y y z.
CAMINO = [(-0.11, 1.80), (-0.02, 1.835), (0.12, 1.79), (0.24, 1.66), (0.23, 1.55), (0.19, 1.47), (0.15, 1.475)]
AGARRE, ABERTURA = 0.23, 0.135  # largo de borde que coge a cada lado y radio con el que lo abre

CAPUCHA = ("capucha_izq", "capucha_der", "capucha_centro")
LADOS = ("izq", "der")


def largo(puntos):
    return float(np.linalg.norm(np.diff(curva(puntos, 0.002), axis=0), axis=1).sum())


def _torso(paso):
    """Delante y detrás, con su tira de canalé."""
    n = {k: max(2, round(largo(v) / paso)) for k, v in {
        "union": [(0, 0), (COSTADO[0][0], 0)], "costado": COSTADO, "sisa": SISA, "hombro": [CUELLO, PUNTA],
        "escote": ESCOTE, "lado": [(0, 0), (0, UNION - BAJO)],
    }.items()}
    # El escote de detrás se parte donde se cosen los lados de la capucha y la tira.
    detras = curva(ESCOTE_DETRAS, 0.001)
    resto = largo(ESCOTE_DETRAS) - TIRA
    corte = int(round(resto / largo(ESCOTE_DETRAS) * (len(detras) - 1)))
    escotes = {
        "delante": [("escote", curva(ESCOTE, tramos=n["escote"]))],
        "detras": [
            ("escote", curva(detras[: corte + 1], tramos=max(2, round(resto / paso)))),
            ("escote_centro", curva(detras[corte:], tramos=max(2, round(TIRA / paso)))),
        ],
    }
    paneles = {}
    for nombre, escote in escotes.items():
        medio = [
            ("union", curva([(0, UNION), COSTADO[0]], tramos=n["union"])),
            ("costado", curva(COSTADO, tramos=n["costado"])), ("sisa", curva(SISA, tramos=n["sisa"])),
            ("hombro", curva([PUNTA, CUELLO], tramos=n["hombro"])), *escote,
        ]
        tira = [
            ("bajo", curva([(0, BAJO), (CANALE, BAJO)], tramos=n["union"])),
            ("lado", curva([(CANALE, BAJO), (CANALE, UNION)], tramos=n["lado"])),
            ("union", curva([(CANALE, UNION), (0, UNION)], tramos=n["union"])),
        ]
        for panel, mitad in ((nombre, medio), (f"canale_{nombre}", tira)):
            contorno = [(f"{k}_izq", v) for k, v in mitad] + [(f"{k}_der", espejo(v)) for k, v in reversed(mitad)]
            paneles[panel] = Panel(contorno, detras=nombre == "detras")
    return paneles, n


def _manga(paso, n, detras):
    bajo = curva(BAJO_MANGA, paso)
    copa = curva(COPA, tramos=n["sisa"])
    union = curva([(-BAJO_MANGA[0][0], UNION_PUNO), (BAJO_MANGA[0][0], UNION_PUNO)], paso)
    contorno = [
        ("union", union), ("bajo_detras", bajo), ("copa_detras", copa), ("copa_delante", espejo(copa)),
        ("bajo_delante", espejo(bajo)),
    ]
    lado = curva([(ANCHO_PUNO, PUNO), (ANCHO_PUNO, UNION_PUNO)], paso)
    tira = [
        ("bajo", curva([(-ANCHO_PUNO, PUNO), (ANCHO_PUNO, PUNO)], tramos=len(union) - 1)), ("lado_detras", lado),
        ("union", curva([(ANCHO_PUNO, UNION_PUNO), (-ANCHO_PUNO, UNION_PUNO)], tramos=len(union) - 1)),
        ("lado_delante", espejo(lado)),
    ]
    return Panel(contorno, detras=detras), Panel(tira, detras=detras)


def _capucha(paso, torso):
    """Dos lados y una tira en medio, que va de la nuca a la frente."""
    delante, detras = (len(dict(torso[k].contorno)["escote_izq"]) - 1 for k in ("delante", "detras"))
    centro = len(dict(torso["detras"].contorno)["escote_centro_izq"]) - 1
    # El borde del cuello se reparte como el escote al que va cosido.
    cuello = curva(CUELLO_CAPUCHA, 0.001)
    corte = round((len(cuello) - 1) * largo(ESCOTE) / (largo(ESCOTE) + largo(ESCOTE_DETRAS) - TIRA))
    nuca = curva(NUCA, paso)
    alto = largo(NUCA)
    subida = np.linspace(0, alto, len(nuca))
    lado = [
        ("cuello_delante", curva(cuello[: corte + 1], tramos=delante)),
        ("cuello_detras", curva(cuello[corte:], tramos=detras)),
        ("nuca", nuca), ("cara", curva(CARA, paso)), ("cruce", curva([CARA[-1], (0.0, 0.0)], tramos=2)),
    ]
    tira = [
        ("cuello_izq", curva([(0, 0), (TIRA, 0)], tramos=centro)),
        ("nuca_izq", np.c_[np.full(len(nuca), TIRA), subida]),
        ("cara_izq", curva([(TIRA, alto), (0, alto)], tramos=max(2, round(TIRA / paso)))),
    ]
    tira += [(f"{k[:-4]}_der", espejo(v)) for k, v in reversed(tira)]
    return {
        "capucha_izq": Panel(lado), "capucha_der": Panel(lado, detras=True), "capucha_centro": Panel(tira, detras=True),
    }


def patron(_, paso, con_capucha=True):
    """Los paneles de una sudadera de verdad, cosidos. Las tiras de canalé van recogidas."""
    paneles, n = _torso(paso)
    costuras = []
    for lado in LADOS:
        al_reves = lado == "izq"
        costuras += [(("delante", f"{k}_{lado}"), ("detras", f"{k}_{lado}")) for k in ("costado", "hombro")]
        costuras.append((("canale_delante", f"lado_{lado}"), ("canale_detras", f"lado_{lado}")))
        costuras += [((p, f"union_{lado}"), (f"canale_{p}", f"union_{lado}"), True) for p in ("delante", "detras")]
        manga, puno = f"manga_{lado}", f"puno_{lado}"
        paneles[manga], paneles[puno] = _manga(paso, n, detras=lado == "der")
        costuras += [
            (("delante", f"sisa_{lado}"), (manga, "copa_delante"), al_reves),
            (("detras", f"sisa_{lado}"), (manga, "copa_detras"), not al_reves),
            ((manga, "bajo_delante"), (manga, "bajo_detras"), True), ((manga, "union"), (puno, "union"), True),
            ((puno, "lado_delante"), (puno, "lado_detras"), True),
        ]
    if con_capucha:
        paneles |= _capucha(paso, paneles)
        for lado in LADOS:
            suya, al_reves = f"capucha_{lado}", lado == "izq"
            costuras += [
                (("delante", f"escote_{lado}"), (suya, "cuello_delante"), al_reves),
                (("detras", f"escote_{lado}"), (suya, "cuello_detras"), not al_reves),
                (("detras", f"escote_centro_{lado}"), ("capucha_centro", f"cuello_{lado}"), True),
                ((suya, "nuca"), ("capucha_centro", f"nuca_{lado}"), lado == "der"),
            ]
        costuras.append((("capucha_izq", "cruce"), ("capucha_der", "cruce")))
    cosido = coser(paneles, costuras, paso)
    cosido.guias = tuple(quien for (_, tramo), quien in cosido.tramos.items() if tramo != "cruce")
    return cosido


def en_brazo(p):
    """Lugar (x, z) de los puntos de la manga izquierda, plana y a lo largo del brazo."""
    baja, ancho = -p[:, 1], np.abs(p[:, 0])
    return np.c_[
        PUNTA[0] + baja * BRAZO[0] + ancho * ENCOGE * BRAZO[1],
        ALTURA + PUNTA[1] + baja * BRAZO[1] - ancho * ENCOGE * BRAZO[0],
    ]


def tumbar(cosido):
    """Lugar (x, z) de cada vértice con la prenda plana sobre el cuerpo y si va delante o detrás."""
    plano, panel = cosido.por_vertice()
    lugar, signo = plano * [0.94, 1] + [0, ALTURA], np.zeros(len(plano))
    for nombre in np.unique(panel):
        suyos = panel == nombre
        if nombre.startswith(("manga", "puno")):
            lado = 1 if nombre.endswith("izq") else -1
            lugar[suyos] = en_brazo(plano[suyos]) * [lado, 1]
            signo[suyos] = np.clip(plano[suyos, 0] / 0.02, -1, 1)
        else:
            signo[suyos] = -1 if nombre.endswith("delante") else 1
    # Las costuras de los lados van en el plano medio.
    for (nombre, tramo), quien in cosido.tramos.items():
        if tramo.startswith(("costado", "hombro", "lado", "sisa")) and not nombre.startswith("puno"):
            signo[quien] = 0
    return lugar, signo


def al_borde(panel, p):
    """Distancia de cada punto al borde de la cara de la capucha; lejos si es de otro panel."""
    cara = np.array(CARA[::-1])
    lejos = np.where(np.isin(panel, CAPUCHA[:2]), p[:, 0] - np.interp(p[:, 1], cara[:, 1], cara[:, 0]), np.inf)
    return np.where(panel == "capucha_centro", largo(NUCA) - p[:, 1], lejos)


def rigidez(panel, p):
    """El canalé cede a lo ancho y es más grueso; la capucha es doble y su borde, aún más tieso.

    Las mangas se doblan peor y se estiran mejor: así caen en pliegues anchos y no en rollos.
    """
    canale = np.char.startswith(panel.astype(str), "canale") | np.char.startswith(panel.astype(str), "puno")
    manga, cuerpo = np.char.startswith(panel.astype(str), "manga"), np.isin(panel, ("delante", "detras"))
    estira = np.select([canale, manga], [0.5, 0.13], 1.0)
    dobla = np.select([canale, manga, np.isin(panel, CAPUCHA)], [6.0, 3.5, 2.0], 1.0)
    # Junto al canalé de abajo la costura es gruesa y la tela no puede arrugarse en pequeño.
    dobla = dobla + np.where(cuerpo, 2 * np.exp(-np.maximum(p[:, 1] - UNION, 0) / 0.025), 0)
    return estira, np.where(al_borde(panel, p) < JARETA, 4.0, dobla)


def sujetar(cosido, probador):
    """Los elásticos no resbalan: el canalé se queda en la cadera y los puños, en la muñeca."""
    alto = cosido.por_vertice()[0][:, 1]
    fijos = []
    for tira, arriba, abajo, borde in (("canale", UNION, BAJO, BORDE), ("puno", UNION_PUNO, PUNO, FINAL)):
        for cual in ("delante", "detras") if tira == "canale" else LADOS:
            suyos = np.unique(cosido.caras[cosido.panel == f"{tira}_{cual}"])
            fijos.append((suyos, cual, borde + np.clip(alto[suyos], abajo, arriba) - abajo))

    def ligar(x):
        for quien, cual, cuanto in fijos:
            origen, eje = np.zeros(3), np.array([0.0, 0, 1])
            if cual in LADOS:
                origen = probador.lugar(f"mano_{cual}")
                eje = probador.lugar(f"antebrazo_{cual}") - origen
                eje /= np.linalg.norm(eje)
            x[quien] += 0.03 * (cuanto - (x[quien] - origen) @ eje)[:, None] * eje

    return ligar


def vestir(probador, paso=0.022):
    """La sudadera sin capucha, puesta sobre el cuerpo."""
    cosido = patron(None, paso, con_capucha=False)
    lugar, signo = tumbar(cosido)
    x = colocar(cosido, lugar, probador.campo, signo)
    tela = Tela(cosido, x, TEJIDO, probador.campo, rigidez=rigidez)
    ligar = sujetar(cosido, probador)
    tela.simular(1000, 0.001, freno=10, gravedad=0.2, hinchar=True, presion=12, velocidad=1.0, ligar=ligar)
    tela.simular(900, 0.0015, freno=3, ligar=ligar)
    return cosido, tela.x


def levantar(cosido, x):
    """Da lugar a los puntos de la capucha: subida alrededor de la cabeza y cosida al escote."""
    plano, panel = cosido.por_vertice()
    borde = {}
    for lado, signo in (("izq", 1), ("der", -1)):
        suya = f"capucha_{lado}"
        cuello = np.r_[cosido.tramos[suya, "cuello_delante"], cosido.tramos[suya, "cuello_detras"][1:]]
        abajo = curva(CUELLO_CAPUCHA, 0.002)
        sitio = np.linspace(0, 1, len(cuello)) * abajo[-1, 0]

        def subir(p, signo=signo, cuello=cuello, sitio=sitio, abajo=abajo):
            pegado = np.stack([np.interp(p[:, 0], sitio, x[cuello, i]) for i in range(3)], 1)
            alto = p[:, 1] - np.interp(p[:, 0], abajo[:, 0], abajo[:, 1])
            libre = np.c_[np.full(len(p), signo * 0.105), p[:, 0] * 0.9 - 0.13, np.full(len(p), ALTURA - 0.03)]
            suelto = escalon(alto, 0, 0.15)[:, None]
            return pegado * (1 - suelto) + libre * suelto + [0, 0, 1] * alto[:, None]

        suyos = (panel == suya) & np.isnan(x[:, 0])
        x[suyos] = subir(plano[suyos])
        borde[lado] = subir(curva(NUCA, 0.004))
    suyos = (panel == "capucha_centro") & np.isnan(x[:, 0])
    recorrido = np.linspace(0, largo(NUCA), len(borde["izq"]))
    izq, der = (np.stack([np.interp(plano[suyos, 1], recorrido, b[:, i]) for i in range(3)], 1) for b in borde.values())
    parte = (plano[suyos, :1] / TIRA + 1) / 2
    x[suyos] = der + (izq - der) * parte
    return x


def bajar(cosido, pasos=0):
    """Las manos que quitan la capucha: llevan su borde por encima de la cabeza y lo dejan a la espalda.

    Sin `pasos`, el borde ya está abajo y solo se queda donde estaba.
    """
    plano, panel = cosido.por_vertice()
    # Lo que se aleja cada punto del centro del borde, a lo largo de él.
    alto = TIRA + CARA[0][1] - plano[:, 1]
    lejos = np.where(panel == "capucha_centro", plano[:, 0], np.where(panel == "capucha_der", -alto, alto))
    mano = np.flatnonzero((al_borde(panel, plano) < 0.004) & (np.abs(lejos) < AGARRE))
    lejos = lejos[mano]
    giro, fuerza = lejos / ABERTURA, 1 - escalon(np.abs(lejos), 0.3 * AGARRE, AGARRE)[:, None]
    arco = ABERTURA * np.stack([np.sin(giro), np.cos(giro) - 1, 0.18 * (1 - np.cos(giro))], 1)
    camino = chain(curva(CAMINO, tramos=pasos), repeat(CAMINO[-1])) if pasos else repeat(CAMINO[-1])

    def ligar(x):
        x[mano] += 0.08 * fuerza * (arco + [0, *next(camino)] - x[mano])

    return ligar


def igualar(cosido):
    """Hace que los dos lados caigan igual: sin esto la capucha se arruga al azar por uno de ellos."""
    plano, panel = cosido.por_vertice()
    otro = np.array([k[:-3] + {"izq": "der", "der": "izq"}.get(k[-3:], k[-3:]) for k in panel])
    suelto = np.isin(np.char.partition(panel.astype(str), "_")[:, 0], ("manga", "puno")) | np.isin(panel, CAPUCHA[:2])
    clave = [(k, *np.round(p * 2e4).astype(int)) for k, p in zip(panel, plano + 0.0)]
    lugar = {k: i for i, k in enumerate(clave)}
    reflejo = np.where(suelto[:, None], plano, plano * [-1, 1]) + 0.0
    # Los de la costura de delante solo están en un lado: son su propia pareja.
    pareja = np.array([
        lugar.get((k, *np.round(p * 2e4).astype(int)), i) for i, (k, p) in enumerate(zip(otro, reflejo))
    ])

    def ligar(x):
        x[:] = (x + x[pareja] * [-1, 1, 1]) / 2

    return ligar


def encapuchar(basta, x, probador, paso=0.016):
    """Cose la capucha, la baja y la deja caer; después bajan los brazos."""
    cosido = patron(None, paso)
    tela = Tela(cosido, levantar(cosido, pasar_a(cosido, basta, x)), TEJIDO, probador.campo, rigidez=rigidez)
    sujeta = sujetar(cosido, probador)
    tela.simular(300, 0.001, freno=10, gravedad=0.3, ligar=sujeta)
    baja, iguala = bajar(cosido, 1400), igualar(cosido)

    def ligar(x):
        sujeta(x)
        baja(x)
        iguala(x)

    # Un poco de aire dentro: sin él, según cómo roce la cara al bajar, hace un bulto a cada lado del cuello.
    tela.simular(1400, 0.001, freno=3, ligar=ligar, presion=10)
    tela.simular(600, 0.0015, freno=3, gravedad=2, ligar=ligar, presion=10).simular(800, 0.0015, freno=3, ligar=ligar)
    pesos = probador.bajar_brazos(tela, freno=4, ligar=ligar)
    tela.simular(800, 0.0015, freno=3, ligar=ligar)
    return cosido, tela.x, pesos


def simular(_, probador, paso=0.009):
    basta, x, pesos = encapuchar(*vestir(probador), probador)
    fino = patron(None, paso)
    tela = Tela(fino, pasar_a(fino, basta, x), TEJIDO, probador.campo, rigidez=rigidez)
    sujeta, baja = sujetar(fino, probador), bajar(fino)

    def ligar(x):
        sujeta(x)
        baja(x)

    tela.simular(300, 0.0004, freno=20, gravedad=0.5, ligar=ligar)
    tela.simular(1300, 0.0007, freno=2, ligar=ligar).simular(400, 0.0007, freno=15, ligar=ligar)
    return fino, tela.x, pasar_a(fino, basta, pesos)


def trazos(marcas):
    """Medio bolsillo en metros sobre el patrón."""
    lineas = en_metros(marcas, ESCALA)
    # En la foto está algo ladeado: vale la media de sus dos mitades.
    lineas["bolsillo"] = (lineas["bolsillo"] + lineas["bolsillo_der"]) / 2
    lineas["bolsillo"][0] = 0, lineas["bolsillo"][1, 1]
    lineas["bolsillo"][:, 1] += UNION - lineas["bolsillo"][-1, 1]
    return lineas


def bolsillo(tejida, x, lineas):
    """El bolsillo canguro: una pieza sobre el delantero, cosida salvo por las dos bocas.

    Devuelve sus puntos, sus caras y su lugar en el plano.
    """
    arriba, boca, lado = lineas["bolsillo"][:2], lineas["bolsillo"][1:3], curva(lineas["bolsillo"][2:], PASO)
    medio = [("lado", lado[::-1]), ("boca", curva(boca, PASO)[::-1]), ("arriba", curva(arriba, PASO)[::-1])]
    bajo = curva([-lado[-1] * [1, -1], lado[-1]], PASO)
    contorno = [("bajo", bajo)] + [(f"{k}_izq", v) for k, v in medio]
    contorno += [(f"{k}_der", espejo(v)) for k, v in reversed(medio)]
    plano, caras, _ = Panel(contorno).triangular(PASO)
    p = np.c_[np.abs(plano[:, 0]), plano[:, 1]]
    cosido = np.minimum(distancia_a(arriba, p), np.minimum(distancia_a(lado, p), plano[:, 1] - UNION))
    alto = 0.0018 + 0.0035 * escalon(cosido, 0, 0.018) + 0.006 * escalon(cosido, 0, 0.09)
    n = sobre(tejida, normales(x, tejida.caras), "delante", plano)
    n *= alto[:, None] / np.linalg.norm(n, axis=1, keepdims=True)
    return sobre(tejida, x, "delante", plano) + n, caras, plano


def caber(x, caras, grosor):
    """Adelgaza la tela donde se dobla sobre sí misma, para que la cara de dentro no asome por la de fuera."""
    tela, n = BVHTree.FromPolygons(x.tolist(), caras.tolist()), normales(x, caras)
    hueco = [tela.ray_cast(p - 5e-4 * d, -d, 0.03)[3] for p, d in zip(x, n)]
    cabe = np.array([np.inf if h is None else 0.4 * h for h in hueco])
    por_cara = cabe[caras].min(1)
    for i in range(3):
        np.minimum.at(cabe, caras[:, i], por_cara)
    return np.minimum(grosor, cabe)


def completar(tejida, x, lineas):
    """Añade el bolsillo y el volumen de la jareta. Devuelve la prenda, sus puntos y su grosor en cada uno."""
    plano, panel = tejida.por_vertice()
    borde = al_borde(panel, plano)
    x = x + normales(x, tejida.caras) * (0.0035 * np.sin(np.pi * np.clip(borde / JARETA, 0, 1)) ** 0.7)[:, None]
    doble = np.where(np.isin(panel, CAPUCHA), escalon(plano[:, 1], 0, 0.03), 0)
    grosor = caber(x, tejida.caras, GROSOR + 0.0015 * doble)
    suyos, caras, en_plano = bolsillo(tejida, x, lineas)
    # En la textura, el canalé va a continuación de lo que recoge.
    seguido = tejida.panel.astype("U16")
    for tira, tela in {"canale": "", "puno": "manga"}.items():
        for lado in ("_delante", "_detras", "_izq", "_der"):
            seguido[seguido == tira + lado] = (tela + lado).lstrip("_")
    entera = Patron(
        np.r_[tejida.caras, caras + tejida.total], np.r_[tejida.plano, en_plano[caras]],
        np.r_[seguido, np.full(len(caras), "bolsillo")], {}, tejida.total + len(suyos),
    )
    return entera, np.r_[x, suyos], np.r_[grosor, np.full(len(suyos), GROSOR)]


def pintar(atlas, lineas, marcas, fotos):
    """Felpa lisa con las costuras, el bordado y los pespuntes del bolsillo y la capucha."""
    imagen = lisa(atlas)
    for panel, escote in (("delante", ESCOTE), ("detras", ESCOTE_DETRAS)):
        lienzo = Lienzo(atlas, panel, imagen)
        escote, sisa = curva(escote, 0.004), curva(SISA, 0.004)
        lienzo.costura(curva([CUELLO, PUNTA], 0.01), 0.32)
        lienzo.costura(np.array([CUELLO, PUNTA]) - [0, 0.008], 0.1, 0.16, 0)
        lienzo.costura(escote, 0.36)
        lienzo.costura(escote - [0, 0.0065], 0.1, 0.16, 0)
        lienzo.costura(sisa, 0.36)
        lienzo.costura(sisa - [0.0065, 0], 0.1, 0.16, 0)
        lienzo.costura(curva(COSTADO, 0.01), 0.24)
        rematar(lienzo, UNION)
    entero = Lienzo(atlas, "delante", imagen, espejo=False)
    toma = Foto(marcas["delante"], ESCALA)
    toma.origen[1] += toma.a_plano(marcas["delante"]["bordado"])[:, 1].max() - BORDADO
    just_do_it(entero, toma, marcas, fotos)
    for lado in LADOS:
        lienzo = Lienzo(atlas, f"manga_{lado}", imagen)
        lienzo.costura(curva(COPA, 0.004), 0.36)
        lienzo.costura(curva(BAJO_MANGA, 0.01), 0.24)
        rematar(lienzo, UNION_PUNO)
        for tela in ("capucha", "forro"):
            lienzo = Lienzo(atlas, f"{tela}_{lado}", imagen)
            cara, nuca = curva(CARA, 0.006), curva(NUCA, 0.006)
            lienzo.costura(cara + [JARETA, 0], 0.3, 0.16, 0.005)
            lienzo.costura(nuca, 0.32)
            lienzo.costura(nuca - [0.0065, 0], 0.1, 0.16, 0)
            lienzo.costura(curva(CUELLO_CAPUCHA, 0.006), 0.36)
            agujerear(lienzo, OJAL)
    lienzo.costura([CARA[-1], (0.010, 0.012), (0.016, -0.004)], 0.32)
    alto = largo(NUCA)
    for tela in ("capucha_centro", "forro_centro"):
        lienzo = Lienzo(atlas, tela, imagen)
        lienzo.costura([[TIRA, 0], [TIRA, alto]], 0.32)
        lienzo.costura([[TIRA - 0.0065, 0], [TIRA - 0.0065, alto - JARETA]], 0.1, 0.16, 0)
        lienzo.costura([[0, alto - JARETA], [TIRA, alto - JARETA]], 0.3, 0.16, 0.005)
        lienzo.costura([[0, 0], [TIRA, 0]], 0.36)
    lienzo, contorno = Lienzo(atlas, "bolsillo", imagen), lineas["bolsillo"]
    for baja in (0.003, 0.0085):
        lienzo.costura(contorno[:2] - [0, baja], 0.12, 0.2, 0)
        lienzo.costura(curva(contorno[2:], 0.004) - [baja, 0], 0.12, 0.2, 0)
    normal = np.array([contorno[2, 1] - contorno[1, 1], contorno[1, 0] - contorno[2, 0]])
    for dentro_ in (0.024, 0.030):
        lienzo.costura(contorno[1:3] + normal / np.linalg.norm(normal) * dentro_, 0.12, 0.2, 0)
    return imagen


def cordones(tejidos, entera, x, n):
    """Salen de los ojales de la capucha y bajan apoyados en el pecho, uno más largo."""
    piezas, tela = [], BVHTree.FromPolygons(x.tolist(), entera.caras.tolist())
    for lado, baja in CAIDA.items():
        sitio, eje = (sobre(entera, a, f"capucha_{lado}", [OJAL])[0] for a in (x, n))
        pasa = np.r_[[sitio - [0, 0, 0.004]], sobre(entera, x, "delante", baja)]
        ancho, alto = curva(pasa[:, [0, 2]], tramos=50).T
        toca = [tela.ray_cast((a, -1, z), (0, 1, 0)) for a, z in zip(ancho, alto)]
        # A su radio de la tela, también donde está inclinada.
        fuera = np.array([p.y - 0.0027 / max(abs(hacia.y), 0.5) for p, hacia, *_ in toca])
        camino = np.c_[ancho, a_plomo(fuera), alto]
        piezas += ojal(tejidos, sitio, eje) + hebra(tejidos, np.r_[[sitio - eje * 0.004], camino])
    return piezas


def forrar(panel):
    """El nombre que lleva en la textura la cara de dentro: solo la capucha tiene la suya."""
    return np.char.replace(panel.astype("U16"), "capucha", "forro")


def montar(tejida, x, lineas, marcas, fotos, texturas):
    """Texturas, materiales y nodos de la prenda ya simulada."""
    entera, x, grosor = completar(tejida, x, lineas)
    torso, manga = (-AXILA[0], AXILA[0], BAJO, 0.0), (-COPA[0][0], COPA[0][0], PUNO, 0.0)
    lado, tira = (0.0, 0.249, -0.016, 0.345), (-TIRA, TIRA, 0.0, largo(NUCA))
    ancho = lineas["bolsillo"][:, 0].max()
    basto = {"x": [(-0.1, 0.3, 0.5)], "y": [(-0.1, 0.6, 0.5)]}
    atlas = Atlas(
        [
            {"delante": torso, "detras": torso},
            {"manga_izq": manga, "manga_der": manga, "bolsillo": (-ancho, ancho, UNION, lineas["bolsillo"][0, 1])},
            {"capucha_izq": lado, "capucha_der": lado, "capucha_centro": tira,
             "forro_izq": lado, "forro_der": lado, "forro_centro": tira},
        ],
        {"delante": {"x": [(-0.14, 0.14, 2.2)], "y": [(BORDADO - 0.16, BORDADO, 2.2)]},
         "forro_izq": basto, "forro_der": basto, "forro_centro": basto},
    )
    trozos = acabar(entera, x, grosor, dict.fromkeys(np.unique(entera.panel), 0.02) | dict.fromkeys(CAPUCHA, np.inf))
    # Por dentro, la capucha se ve y lleva su propia luz; el resto queda en sombra.
    dentro_ = trozos.pop()
    suya = np.isin(dentro_.panel, CAPUCHA)
    trozos += [dentro_.solo(~suya), replace(dentro_.solo(suya), panel=forrar(dentro_.panel[suya]), dentro=False)]
    # El forro recibe otra luz que la cara de fuera.
    suyo, del_reves = np.isin(entera.panel, CAPUCHA), entera.caras[:, ::-1]
    dos_caras = Patron(
        np.r_[entera.caras, del_reves[suyo] + entera.total], np.r_[entera.plano, entera.plano[suyo, ::-1]],
        np.r_[entera.panel, forrar(entera.panel[suyo])], {}, 2 * entera.total,
    )
    luz = atlas.llevar(dos_caras, np.r_[sombra(x, entera.caras), sombra(x, del_reves)])
    color = pintar(atlas, lineas, marcas, fotos) * luz
    tejidos = materiales("sudadera", color, texturas)

    def material_de(panel, centro):
        canale = np.where(np.char.startswith(panel, "manga"), centro[:, 1] < UNION_PUNO, centro[:, 1] < UNION)
        return [tejidos["canale" if c else "felpa"] for c in canale]

    # Bajo el bolsillo solo hace falta la tela que se ve por las bocas.
    contorno = lineas["bolsillo"]
    silueta = np.r_[contorno, espejo(contorno)]

    def tapada(trozo):
        p = trozo.plano.mean(1)
        cerca = distancia_a(contorno[1:3], np.c_[np.abs(p[:, 0]), p[:, 1]])
        return (trozo.panel == "delante") & dentro(silueta, p) & (cerca > 0.04) & (
            distancia_a(np.r_[silueta, silueta[:1]], p) > 0.012
        )

    trozos = [t.solo(~tapada(t)) for t in trozos]
    sueltas = cordones(tejidos, entera, x, trozos[0].n)
    for nombre in ("torso", "manga_izq", "manga_der"):
        suyos = [t.solo(np.where(np.char.startswith(t.panel, "manga"), t.panel, "torso") == nombre) for t in trozos]
        nodo(f"prenda_{nombre}", suyos, material_de, atlas, LOSETA, sueltas if nombre == "torso" else ())
