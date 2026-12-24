"""Pantalón de chándal: patrón, caída, textura y cordones."""

import numpy as np
from cabeza.geometria import escalon

from .chandal import GROSOR, LOSETA, agujerear, cordon, fruncir, just_do_it, lisa, materiales, rematar
from .fotos import Calco, Foto, en_metros
from .malla import acabar, nodo, sombra
from .patron import Panel, coser, curva, espejo
from .tejido import CANALES
from .tela import Tejido, Tela, aristas_de, colocar, pasar_a
from .textura import Atlas, Lienzo

PASO = 0.0065  # lado de los triángulos de la prenda acabada: más finos que los de la simulación
ESCALA = 1.13  # metros entre la cámara y la prenda: la cinturilla queda ajustada al maniquí
# El punto de la felpa cede en diagonal: sin eso se quiebra en bultos, como el papel.
TEJIDO = Tejido(peso=0.32, estirado=120, doblez=2e-4, roce=0.1, grosor=0.0075, cede=0.04)
ALTURA = 1.062  # borde de arriba de la cinturilla
TOBILLO = 0.112  # borde de abajo de los puños
CIERRE = np.radians(6.5)  # en la foto las piernas están más abiertas que las del maniquí
LARGO = 0.91  # la escala sale de la cintura: con el largo tal cual, la tela se amontona en el tobillo
SOBRA = 0.078  # lo que se acorta el costado, que si no se abomba en rollos
# Lo que se ensancha la pernera a cada altura del patrón. El maniquí tiene más muslo y más gemelo que las
# medidas de la foto: donde la tela aprieta no baja y lo que sobra se amontona encima.
ANCHO = {
    "costado": [(-0.97, 0.003), (-0.92, 0.006), (-0.836, 0.009), (-0.75, 0.013), (-0.667, 0.017), (-0.583, 0.015),
                (-0.5, 0.002), (-0.415, -0.015), (-0.3, -0.009), (-0.2, 0.0)],
    "entrepierna": [(-0.98, 0.0), (-0.9, -0.010), (-0.6, -0.010), (-0.42, 0.0)],
}
CINTURILLA = 0.044  # alto
RODILLA = -0.52  # altura en el patrón
PUNO, BAJO = -0.988, -1.040  # alturas de la costura de los puños y de su borde en el patrón
INCLINA, SUBE = 0.3, 0.006  # parte que conservan de su inclinación al caer y lo que suben para no tocar la lengüeta
# Para las imágenes de revisión. `origen` es la altura a la que cae el punto cero del patrón y los
# detalles son (x, z, alto, grados).
ENCUADRE = {
    "centro": 0.57, "alto": 1.12, "origen": ALTURA + 0.012,
    "detalles": [
        (0, 0.99, 0.34, 0), (0.12, 0.80, 0.26, 15), (0.05, 0.95, 0.34, 50), (0, 0.97, 0.36, 180), (0.1, 0.15, 0.3, 40)
    ],
}


def arriba(x, detras=False):
    """Borde de la cinturilla en el plano: más bajo por delante que por detrás."""
    return (0.0 if detras else -0.012) + (0.030 if detras else 0.042) * (np.abs(x) / 0.19) ** 2


OJAL = np.array([0.0235, arriba(0.0235) - 0.030])  # agujeros por los que salen los cordones


def _pernera(x, y):
    y = y - 0.030 * (np.minimum(x, 0.19) / 0.19) ** 2 * escalon(y, -0.36, -0.04)
    # Empiezan a juntarse cerca del tiro: más arriba, la tela de los dos lados se montaría.
    junta = (y + 0.20) * np.tan(CIERRE) * escalon(-y, 0.30, 0.62)
    return x + junta, y * LARGO + SOBRA * escalon(x, 0.10, 0.23) * escalon(-y, 0.12, 0.60)


def cerrar(p):
    """Forma de la prenda puesta: las perneras más juntas y la cinturilla recta."""
    x, y = np.abs(p[..., 0]), p[..., 1]
    nueva_x, nueva_y = _pernera(x, y)
    # El puño sigue la inclinación de su costura sin deformarse.
    (ax, bx), (ay, by) = _pernera(np.array([0.18, 0.29]), np.array([PUNO, PUNO]))
    largo = np.hypot(bx - ax, by - ay)
    ux, uy, dx, dy = (bx - ax) / largo, (by - ay) / largo, x - 0.18, y - PUNO
    en_puno = y < PUNO - 1e-6
    nueva_x = np.where(en_puno, ax + dx * ux - dy * uy, nueva_x)
    nueva_y = np.where(en_puno, ay + dx * uy + dy * ux, nueva_y)
    return np.stack([np.sign(p[..., 0]) * nueva_x, nueva_y], -1)


def trazos(marcas):
    """Las líneas de la prenda en metros, con los retoques que pide el maniquí."""
    lineas = en_metros(marcas, ESCALA)
    for k, cuanto in ANCHO.items():
        lineas[k][:, 0] += np.interp(lineas[k][:, 1], *np.transpose(cuanto))
    # El borde del puño, a escuadra: en la foto está algo girado sobre la cama. Sus lados, rectos.
    for k, i in (("puno", slice(None)), ("costado", -1), ("entrepierna", 0)):
        lineas[k][i, 1] = BAJO
    lineas["costado"] = np.r_[partir(lineas["costado"], PUNO)[0], lineas["costado"][-1:]]
    lineas["entrepierna"] = np.r_[lineas["entrepierna"][:1], partir(lineas["entrepierna"][::-1], PUNO)[0][::-1]]
    return lineas


def partir(linea, y):
    """Corta una línea que baja por una altura: lo de encima y lo de debajo, con el punto en las dos."""
    i = int((linea[:, 1] < y).argmax())
    a, b = linea[i - 1], linea[i]
    corte = a + (b - a) * (y - a[1]) / (b[1] - a[1])
    return np.r_[linea[:i], [corte]], np.r_[[corte], linea[i:]]


def patron(lineas, paso):
    """Dos paneles con la misma silueta: por detrás la cinturilla sube algo más."""
    entrepierna = lineas["entrepierna"][::-1].copy()
    entrepierna[0, 0] = 0
    # Los lados se cortan en la costura del puño, para que haya vértices justo en ella.
    (costado, puno_fuera), (entrepierna, puno_dentro) = partir(lineas["costado"], PUNO), partir(entrepierna, PUNO)
    x = np.linspace(0.19, 0, 12)
    trozo = {k: curva(v, paso) for k, v in {
        "cinturilla": [[0.19, arriba(0.19)], [0.192, arriba(0.19) - CINTURILLA], costado[1]],
        "costado": costado[1:], "puno_fuera": puno_fuera, "puno": lineas["puno"],
        "puno_dentro": puno_dentro, "entrepierna": entrepierna, "cintura": np.c_[x, arriba(x)],
    }.items()}
    trozo["cintura_detras"] = curva(np.c_[x, arriba(x, True)], tramos=len(trozo["cintura"]) - 1)

    def pliegues(detras):
        x = np.linspace(-0.2, 0.2, round(0.4 / paso) + 1)
        puno = np.linspace(0.14, 0.33, round(0.19 / paso) + 1)
        return [
            np.c_[x, arriba(x, detras) - CINTURILLA],
            np.c_[puno, np.full(len(puno), PUNO)], np.c_[-puno[::-1], np.full(len(puno), PUNO)],
        ]

    def contorno(cintura):
        # Contrario al reloj desde el tiro: pernera izquierda y, de vuelta, la derecha.
        medio = [
            ("entrepierna_izq", trozo["entrepierna"]), ("puno_dentro_izq", trozo["puno_dentro"]),
            *((f"{k}_izq", trozo[k][::-1]) for k in ("puno", "puno_fuera", "costado", "cinturilla")),
            (cintura + "_izq", trozo[cintura]),
        ]
        return medio + [(k[:-4] + "_der", espejo(v)) for k, v in reversed(medio)]

    paneles = {
        "delante": Panel(contorno("cintura"), pliegues(False)),
        "detras": Panel(contorno("cintura_detras"), pliegues(True), detras=True),
    }
    costuras = [
        (("delante", f"{k}_{l}"), ("detras", f"{k}_{l}"))
        for k in ("cinturilla", "costado", "puno_fuera", "puno_dentro", "entrepierna") for l in ("izq", "der")
    ]
    cosido = coser(paneles, costuras, paso)
    cosido.reposo = cerrar(cosido.plano)
    # Solo en las perneras: un milímetro más o menos en la cadera cambia los pliegues de lo que va encima.
    alto, aristas = cosido.por_vertice()[0][:, 1], aristas_de(cosido.caras)[0]
    lados = [linea[alto[linea] < RODILLA] for linea in cosido.tramos.values()]
    # La costura del puño no une dos paneles: va por dentro de cada uno.
    cosido.guias = (*lados, *aristas[(np.abs(alto - PUNO) < 1e-4)[aristas].all(1)])
    return cosido


def bajo_la_cinturilla(panel, p):
    """Distancia por debajo de la costura de la cinturilla; negativa dentro de ella."""
    return np.where(panel == "detras", arriba(p[:, 0], True), arriba(p[:, 0])) - CINTURILLA - p[:, 1]


def holgado(panel, p):
    """Donde el pantalón hace pliegues al usarlo, de 0 a 1: detrás de la rodilla y alrededor del tiro."""
    x, y = np.abs(p[:, 0]), p[:, 1]
    rodilla = np.exp(-(((y + 0.615) / 0.055) ** 2)) * (panel == "detras")
    return rodilla, np.exp(-(((y + 0.30) / 0.10) ** 2) - (np.maximum(x - 0.03, 0) / 0.10) ** 2)


def rigidez(panel, p):
    """La cinturilla y los puños son dobles, pero de punto elástico. Donde hay pliegues, la tela está cedida."""
    doble = (bajo_la_cinturilla(panel, p) < 0) | (p[:, 1] < PUNO)
    # Junto al puño la costura es gruesa y la tela no puede arrugarse en pequeño.
    costura = np.exp(-np.maximum(p[:, 1] - PUNO, 0) / 0.03)
    rodilla, tiro = holgado(panel, p)
    cedida = (1 - 0.6 * rodilla) * (1 - 0.9 * tiro)
    return np.where(doble, 0.6, 1), (1 + np.where(doble, 7.0, 5.0 * costura)) * cedida


def escala(panel, p):
    """La tela que llega a la cinturilla y a los puños va fruncida: sobra ancho. En los pliegues también sobra."""
    cintura, tobillo = bajo_la_cinturilla(panel, p), p[:, 1] - PUNO
    ancho = 1 + 0.16 * np.exp(-np.maximum(cintura, 0) / 0.05) * (cintura > 0)
    ancho += 0.05 * np.exp(-np.maximum(tobillo, 0) / 0.05) * (tobillo > 0)
    rodilla, tiro = holgado(panel, p)
    return np.stack([ancho - 0.04 * (cintura <= 0) - 0.12 * (tobillo <= 0) + 0.10 * tiro, 1 + 0.10 * rodilla], 1)


def a_lo_ancho(lineas):
    """Función que da los bordes de dentro y de fuera de la pernera a cada altura del patrón."""
    dentro, fuera = (lineas[k][np.argsort(lineas[k][:, 1])].T for k in ("entrepierna", "costado"))
    return lambda y: (np.interp(y, *dentro[::-1]), np.interp(y, *fuera[::-1]))


def nivelar(cosido, x, lineas):
    """Deja en un plano la costura de cada puño y su borde, como un anillo que rodea la pierna.

    Delante y detrás llegan inclinados a las costuras de los lados y ahí harían un pico. La tela de encima acompaña
    a la costura: cada punto sube o baja lo mismo que el que tiene debajo.
    """
    plano, panel = cosido.por_vertice()
    ancho, alto = np.abs(plano[:, 0]), plano[:, 1]
    dentro, fuera = a_lo_ancho(lineas)(alto)
    parte, sube = (ancho - dentro) / (fuera - dentro), np.zeros((2, len(x)))
    for cual, altura in enumerate((PUNO, BAJO)):
        for lado in (-1, 1):
            suya = plano[:, 0] * lado > 0
            anillo = np.flatnonzero((np.abs(alto - altura) < 1e-4) & suya)
            z, lugar = x[anillo, 2], x[anillo, :2] - x[anillo, :2].mean(0)
            salto = SUBE + z.mean() - z + INCLINA * lugar @ np.linalg.lstsq(lugar, z - z.mean(), rcond=None)[0]
            for cara in ("delante", "detras"):
                # Los de las costuras son de los dos paneles.
                k = np.flatnonzero((panel[anillo] == cara) | (np.abs(parte[anillo] - 0.5) > 0.499))
                k = k[np.argsort(parte[anillo[k]])]
                quien = suya & (panel == cara)
                sube[cual, quien] = np.interp(parte[quien], parte[anillo[k]], salto[k])
    baja = np.clip((PUNO - alto) / (PUNO - BAJO), 0, 1)
    sube = (sube[0] * (1 - baja) + sube[1] * baja) * escalon(-alto, -PUNO - 0.16, -PUNO - 0.02)
    return x + sube[:, None] * [0, 0, 1]


def simular(lineas, probador, paso=0.009):
    def ligar_de(cosido):
        plano, panel = cosido.por_vertice()
        fijos = []
        for cuales, altura in (
            (bajo_la_cinturilla(panel, plano) < -CINTURILLA + 0.002, ALTURA),
            (plano[:, 1] < BAJO + 0.002, TOBILLO),
            (np.abs(plano[:, 1] - PUNO) < 0.002, TOBILLO + PUNO - BAJO),
        ):
            fijos.append((np.flatnonzero(cuales), altura))

        def ligar(x):
            # Los elásticos no resbalan: la cinturilla y los puños se quedan a su altura.
            for quien, altura in fijos:
                x[quien, 2] += 0.03 * (altura - x[quien, 2])

        return ligar

    grueso = patron(lineas, 0.024)
    lugar = cerrar(grueso.por_vertice()[0]) + [0, ENCUADRE["origen"]]
    tela = Tela(grueso, colocar(grueso, lugar, probador.campo), TEJIDO, probador.campo, escala, rigidez)
    ligar = ligar_de(grueso)
    tela.simular(900, 0.001, freno=10, gravedad=0.2, hinchar=True, presion=5, ligar=ligar)
    tela.simular(1500, 0.0015, freno=2, ligar=ligar)
    pesos = probador.bajar_brazos(tela, pasos=20, freno=4, ligar=ligar)
    fino = patron(lineas, paso)
    tela = Tela(fino, pasar_a(fino, grueso, tela.x), TEJIDO, probador.campo, escala, rigidez)
    ligar = ligar_de(fino)
    tela.simular(300, 0.0004, freno=20, gravedad=0.5, ligar=ligar)
    tela.simular(1600, 0.0006, freno=2, ligar=ligar).simular(400, 0.0006, freno=15, ligar=ligar)
    return fino, nivelar(fino, tela.x, lineas), pasar_a(fino, grueso, pesos)


def solapa(lienzo, esquinas):
    """El bolsillo de atrás: una tira cosida por arriba y por los lados, con la boca por debajo."""
    t = np.linspace(0, 1, 20)[:, None]
    sube, baja = (a + (b - a) * t for a, b in (esquinas[:2], esquinas[:1:-1]))
    # Puesto, va paralelo a la cinturilla, que en el patrón está curvada.
    sube, baja = (linea + [0, 1] * (linea[:, :1] / 0.19) ** 2 * 0.027 for linea in (sube, baja))
    lienzo.rellenar(np.r_[sube, baja[::-1]], lienzo.capa * 1.06)
    lienzo.costura(np.r_[baja[:1], sube, baja[-1:]], 0.5, 0.25, 0.005)
    for cae, hondo in ((0, 0.6), (0.0012, 0.45), (0.0026, 0.2)):
        lienzo.costura(baja - [0, cae], hondo)


def pintar(atlas, lineas, marcas, fotos):
    """Felpa lisa, sin las manchas ni las sombras de la foto, con las costuras y los detalles."""
    imagen = lisa(atlas)
    suave = {k: curva(v, 0.004) for k, v in lineas.items()}
    # El puño solo lleva una costura, la de dentro de la pierna.
    puno = suave["entrepierna"][suave["entrepierna"][:, 1] < PUNO + 0.002]
    x = np.linspace(0, 0.195, 40)
    for panel in ("delante", "detras"):
        detras = panel == "detras"
        lienzo, entero = Lienzo(atlas, panel, imagen), Lienzo(atlas, panel, imagen, espejo=False)
        fruncir(entero, lambda x, detras=detras: arriba(x, detras) - CINTURILLA, 0.205, 7 + detras)
        lienzo.costura(np.c_[x, arriba(x, detras) - CINTURILLA], 0.4, 0.25, 0.007)
        lienzo.costura(np.c_[x, arriba(x, detras) - CINTURILLA * 0.45], 0.22, 0.2, 0.0)
        lienzo.costura([[0.0, -0.03], [0.0, -0.4]], 0.4, 0.25, 0.007)
        rematar(lienzo, PUNO)
        lienzo.costura(puno, 0.3)
        if detras:
            solapa(entero, lineas["bolsillo_detras"] * [-1, 1])
            continue
        for nombre, dentro in (("costado", 0.016), ("entrepierna", -0.012)):
            linea = suave[nombre] - [dentro, 0]
            # Justo encima del puño el contorno se mete hacia él; la costura baja recta.
            final = linea[:, 1] < PUNO + 0.006
            linea[final, 0] = linea[~final][np.argmin(linea[~final, 1]), 0]
            visto = (linea[:, 1] < arriba(linea[:, 0]) - CINTURILLA) & (linea[:, 1] > PUNO)
            lienzo.costura(linea[visto], 0.35, 0.25, 0.006)
        agujerear(lienzo, OJAL)
        lienzo.costura(suave["bolsillo"], 0.55)
        lienzo.costura(suave["bolsillo"] - [0.012, 0.002], 0.2, 0.25, 0.004)
        # El de esta foto es demasiado pequeño para calcarlo: es el mismo de la sudadera.
        suyas = marcas["bordado_de"]["delante"]
        destino = Foto(marcas["delante"], ESCALA).a_plano(marcas["delante"]["bordado"])
        destino = destino - [0.015, 0]  # más adentro que en la foto: la tela da la vuelta al muslo y no se leería
        just_do_it(entero, Calco(Foto(suyas, 1), suyas["bordado"], destino), marcas["bordado_de"], fotos, 2)
    return imagen


def al_hilo(lineas):
    """Lugar en el tejido: las canaladuras del puño bajan paralelas a sus costuras y casan en ellas."""
    bordes, canal = a_lo_ancho(lineas), LOSETA / CANALES
    cuantas = round(-np.subtract(*bordes(PUNO)) / canal)

    def lugar(_, p):
        x, y = np.abs(p[..., 0]), p[..., 1]
        a, b = bordes(y)
        recto = (0.5 + cuantas * (x - a) / (b - a)) * canal
        en_puno = y.mean(1, keepdims=True) < PUNO
        return np.stack([np.sign(p[..., 0]) * np.where(en_puno, recto, x), y], -1) / LOSETA

    return lugar


def cordones(tejidos, tejida, x, n):
    """Los dos que cuelgan por delante, uno algo más largo. No asoman bajo lo que se lleve encima."""
    t, piezas = np.linspace(0, 1, 46), []
    for lado, largo, ondas in ((1, 0.145, 0.004), (-1, 0.162, -0.005)):
        plano = np.c_[lado * (OJAL[0] + 0.010 * t + ondas * np.sin(t * 5)), OJAL[1] - largo * t]
        piezas += cordon(tejidos, tejida, x, n, plano)
    return piezas


def montar(tejida, x, lineas, marcas, fotos, texturas):
    """Texturas, materiales y nodos de la prenda ya simulada."""
    caja = (-0.335, 0.335, lineas["puno"][:, 1].min() - 0.002, 0.034)
    atlas = Atlas(
        [{"delante": caja, "detras": caja}],
        {"delante": {"x": [(0.125, 0.235, 3)], "y": [(-0.308, -0.236, 3)]}},
    )
    color = pintar(atlas, lineas, marcas, fotos) * atlas.llevar(tejida, sombra(x, tejida.caras))
    tejidos = materiales("pantalon", color, texturas)

    def material_de(panel, centro):
        cual = np.where(bajo_la_cinturilla(panel, centro) < 0, "fruncido", "felpa")
        return [tejidos[c] for c in np.where(centro[:, 1] < PUNO, "canale", cual)]

    trozos = acabar(tejida, x, GROSOR, CINTURILLA + 0.012)  # las cintas son dobles: se ven por dentro

    def zona(trozo):
        centro = trozo.plano.mean(1)
        return np.where(centro[:, 1] > -0.366, "cadera", np.where(centro[:, 0] > 0, "pernera_izq", "pernera_der"))

    for nombre in ("cadera", "pernera_izq", "pernera_der"):
        suyos = [t.solo(zona(t) == nombre) for t in trozos]
        sueltas = cordones(tejidos, tejida, x, trozos[0].n) if nombre == "cadera" else ()
        nodo(f"prenda_{nombre}", suyos, material_de, atlas, al_hilo(lineas), sueltas)
