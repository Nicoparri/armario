"""Camiseta de entrenamiento: patrón, caída y textura."""

from dataclasses import replace

import numpy as np
from cabeza.geometria import escalon
from cabeza.imagen import a_lineal, a_srgb, guardar, leer

from . import tejido
from .fotos import Foto, en_metros
from .malla import acabar, material_de_tela, nodo, sombra
from .patron import Panel, casar, coser, curva, dentro, distancia_a, espejo
from .tela import Tejido, Tela, colocar, pasar_a
from .textura import Atlas, Lienzo, matizar

PASO = 0.006  # lado de los triángulos de la prenda acabada: más finos que los de la simulación
ESCALA = 0.8886  # metros entre la cámara y la prenda: la de una talla normal para el maniquí
# Punto elástico: si no cede, la tela queda como una caja en vez de caer en pliegues desde la axila.
TEJIDO = Tejido(peso=0.14, estirado=200, doblez=8e-6, roce=0.2, grosor=0.005, cede=0.05)
CINE = -2.0  # presión hacia el cuerpo: la prenda recién puesta se queda algo pegada a él
SOPLO = -14.0  # la misma, al principio: recoge el vuelo que sobra
GROSOR = 0.0013
DOBLADILLO = 0.021
LOSETA = 0.018  # metros que ocupa una repetición del tejido

# Colores con luz neutra, comparados con el blanco de la cama en las fotos.
NEGRO, ROJO, AZUL = (np.array(c) / 255 for c in ((51, 51, 55), (148, 17, 47), (24, 45, 118)))
PELUSA = (0.06, 0.06, 0.066), 0.45  # el brillo rasante del poliéster: sin él, el negro no tendría volumen
ESTAMPADO = np.array([240, 232, 223]) / 255

# Caja de cada estampado en metros sobre el patrón, giro que lo endereza y desplazamiento.
ESTAMPADOS = [
    ((-0.145, -0.050, -0.250, -0.200), 0, (0, 0)),
    ((0.070, 0.150, -0.268, -0.185), 0, (0, 0)),
    ((-0.150, 0.150, -0.368, -0.268), -1.7, (0.002, 0)),
]

# Para las imágenes de revisión. `origen` es la altura a la que cae el punto cero del patrón y los
# detalles son (x, z, alto, grados).
ENCUADRE = {
    "centro": 1.14, "alto": 0.92, "origen": 1.485,
    "detalles": [
        (0, 1.27, 0.34, 0), (0, 1.42, 0.34, 0), (0, 1.42, 0.34, 135), (0.12, 0.86, 0.3, 20), (0.25, 1.28, 0.34, 60)
    ],
}

COSIDOS = ("hombro", "bajo_manga", "costado")


def trazos(marcas):
    """Las líneas de la prenda en metros, con los retoques que pide el maniquí."""
    lineas = en_metros(marcas, ESCALA)
    # Lo que pasa de delante a la espalda se junta en el hombro y en la axila: entre las dos fotos baila un centímetro.
    sisa = lineas["sisa"]
    lineas["banda_detras"] = casar(lineas["banda_detras"], lineas["banda"][0])
    lineas["sisa_detras"] = casar(casar(lineas["sisa_detras"], sisa[0]), sisa[-1], final=True)
    cerca = curva(lineas["sisa_detras"], 0.001)
    cerca = cerca[np.linalg.norm(cerca - lineas["canesu"][0], axis=1).argmin()]
    lineas["canesu_detras"] = casar(lineas["canesu"], cerca)
    # La franja de color, cerrada por el lado que no es costura: el hombro y el cuello.
    lineas["franja"] = np.r_[[[0.086, 0.006], [0.19, -0.035]], lineas["banda"]]
    lineas["franja_detras"] = np.r_[
        [[0.0, 0.006], [0.086, 0.012], [0.19, -0.028]], lineas["banda_detras"], [[0.0, -0.054]]
    ]
    # Algo más de vuelo en la manga: el brazo del maniquí es más ancho que ella en plano.
    lineas["puno"][1:] += np.linspace(0, 1, len(lineas["puno"]) - 1)[:, None] * [0.012, -0.022]
    lineas["bajo_manga"][:-1] += np.linspace(1, 0.2, len(lineas["bajo_manga"]) - 1)[:, None] * [0.012, -0.022]
    return lineas


def patron(lineas, paso):
    """Dos paneles con la misma silueta: solo cambia el escote."""
    mitad = {k: lineas[k].copy() for k in (*COSIDOS, "puno", "bajo", "escote", "escote_detras")}
    for eje in ("bajo", "escote", "escote_detras"):
        mitad[eje][-1, 0] = 0
    cuello = mitad["hombro"][0]
    mitad["escote_detras"][0] = mitad["escote"][0] = cuello
    trozos = {k: curva(v, paso) for k, v in mitad.items()}

    def contorno(escote):
        # Contrario al reloj: bajo, costado, manga, hombro y escote, y de vuelta por el otro lado.
        ida = [("bajo", 1), ("costado", 1), ("bajo_manga", 1), ("puno", 1), ("hombro", 1), (escote, 0)]
        medio = [(k + "_izq", trozos[k][::-1] if vuelta else trozos[k]) for k, vuelta in ida]
        otro = [(k[:-4] + "_der", espejo(v)) for k, v in reversed(medio)]
        return medio + otro

    paneles = {"delante": Panel(contorno("escote")), "detras": Panel(contorno("escote_detras"), detras=True)}
    costuras = [
        (("delante", f"{k}_{l}"), ("detras", f"{k}_{l}")) for k in COSIDOS for l in ("izq", "der")
    ]
    cosido = coser(paneles, costuras, paso)
    cosido.guias = tuple(cosido.tramos.values())
    return cosido


def en_pose(plano, altura):
    """Baja las mangas hasta la inclinación de los brazos y pone la prenda a su altura."""
    lado = np.sign(plano[:, 0])
    x, y = np.abs(plano[:, 0]), plano[:, 1]
    giro = -np.radians(24) * escalon(x, 0.17, 0.30)
    dx, dy = x - 0.185, y + 0.055
    fuera = escalon(x, 0.17, 0.24)
    gx = 0.185 + dx * np.cos(giro) - dy * np.sin(giro)
    gy = -0.055 + dx * np.sin(giro) + dy * np.cos(giro)
    x, y = x + (gx - x) * fuera, y + (gy - y) * fuera
    return np.c_[x * lado, y + altura]


def refuerzos(lineas):
    """Los dobladillos son dobles y van pespunteados, y el hombro lleva una cinta: se doblan y se estiran menos.

    Los estampados son láminas pegadas: la tela no se pliega por ellos y se leen enteros.
    """
    puno, hombro = curva(lineas["puno"], 0.004), lineas["hombro"][lineas["hombro"][:, 0] < 0.24]
    lados = lineas["costado"], lineas["bajo_manga"]

    def rigidez(panel, p):
        lamina = np.zeros(len(p))
        for (x0, x1, y0, y1), *_ in ESTAMPADOS:
            hondo = np.minimum(np.minimum(p[:, 0] - x0, x1 - p[:, 0]), np.minimum(p[:, 1] - y0, y1 - p[:, 1]))
            lamina = np.maximum(lamina, escalon(hondo, -0.015, 0.01) * (panel == "delante"))
        p = np.c_[np.abs(p[:, 0]), p[:, 1]]
        cuello = np.hypot(p[:, 0] / 0.095, np.minimum(p[:, 1], 0) / 0.118) < 1.22
        bajo = (p[:, 1] < -0.715) | (distancia_a(puno, p) < DOBLADILLO)
        cinta = distancia_a(hombro, p) < 0.012
        lado = np.minimum(*(distancia_a(linea, p) for linea in lados)) < 0.010
        return 1 + 2.0 * cuello, 1 + 25.0 * np.maximum(cuello, cinta) + 6.0 * bajo + 12.0 * lado + 60.0 * lamina

    return rigidez


def escala(_, p):
    """El cuello va algo recogido para que asiente sobre los hombros."""
    r = np.hypot(p[:, 0] / 0.095, np.minimum(p[:, 1], 0) / 0.118)
    recoge = 1 - 0.07 * (1 - escalon(r, 1.05, 1.5))
    return np.stack([recoge, recoge], 1)


def asentar(cosida, tela):
    """Atrae el cuello hacia la nuca: el punto de verdad cede y ahí no queda tieso en el aire."""
    plano = cosida.por_vertice()[0]
    nuca = np.unique(cosida.caras[cosida.panel == "detras"])
    nuca = nuca[(np.abs(plano[nuca, 0]) < 0.11) & (plano[nuca, 1] > -0.06)]

    def ligar(x):
        d, n = tela.campo(x[nuca])
        x[nuca] -= 0.03 * np.maximum(d - TEJIDO.grosor - 0.002, 0)[:, None] * n

    return ligar


def simular(lineas, probador, paso=0.009):
    grueso, rigidez = patron(lineas, 0.024), refuerzos(lineas)
    x = colocar(grueso, en_pose(grueso.por_vertice()[0], ENCUADRE["origen"]), probador.campo)
    tela = Tela(grueso, x, TEJIDO, probador.campo, escala, rigidez)
    tela.simular(1300, 0.001, freno=10, gravedad=0.2, hinchar=True, presion=14, velocidad=0.8)
    ligar = asentar(grueso, tela)
    tela.simular(800, 0.0015, freno=4, presion=(SOPLO, CINE), ligar=ligar)
    tela.simular(1100, 0.0015, freno=2, presion=(CINE, CINE), ligar=ligar)
    # Con la malla basta, la manga y el costado no cabrían juntos bajo el brazo.
    medio = patron(lineas, 0.015)
    tela = Tela(medio, pasar_a(medio, grueso, tela.x), TEJIDO, probador.campo, escala, rigidez)
    ligar = asentar(medio, tela)
    tela.simular(300, 0.0008, freno=15, presion=(CINE, CINE), ligar=ligar)
    # Va más pegada que una sudadera: con el bajo más suelto, el pantalón asomaría por el centro al adelantar un pie.
    pesos = probador.bajar_brazos(tela, cruce=0.06, freno=4, presion=(CINE, CINE), ligar=ligar)
    tela.simular(800, 0.0012, freno=2, presion=(CINE, CINE), ligar=ligar)
    fino = patron(lineas, paso)
    tela = Tela(fino, pasar_a(fino, medio, tela.x), TEJIDO, probador.campo, escala, rigidez)
    ligar = asentar(fino, tela)
    tela.simular(300, 0.0004, freno=20, gravedad=0.5, ligar=ligar)
    tela.simular(1600, 0.0006, freno=2, presion=(CINE, CINE), ligar=ligar)
    tela.simular(400, 0.0006, freno=15, presion=(CINE, CINE), ligar=ligar)
    return fino, tela.x, pasar_a(fino, medio, pesos)


def limpia(foto, toma, p):
    """Los estampados sobre negro: de 0, la tela, a 1, la tinta clara."""
    claro = toma.muestrear(foto, p).mean(-1)
    return np.clip((claro - 0.17) / (0.77 - 0.17), 0, 1)


def redondear(foto, toma, centro):
    """Contorno del círculo del patrocinador, que la tela deformaba en la foto: centro y radios."""
    angulos, radios = np.linspace(-np.pi, np.pi, 181), np.linspace(0.037, 0.050, 130)
    rayo = np.stack([np.cos(angulos), np.sin(angulos)], -1)
    for _ in range(4):
        tinta = limpia(foto, toma, centro + rayo[:, None] * radios[:, None])
        borde = radios[(tinta < 0.5).argmax(1)]
        centro = centro + (rayo * borde[:, None])[:-1].mean(0)
    ventana = np.hanning(17)[1:-1]
    vecinos = np.r_[borde[-8:-1], borde, borde[1:8]]
    return centro, angulos, np.convolve(vecinos, ventana / ventana.sum(), "valid")


def estampar(lienzo, foto, toma):
    """Pone cada estampado recto y en su sitio: (caja en la foto, giro, desplazamiento)."""
    circulo, angulos, radios = redondear(foto, toma, np.array([-0.084, -0.315]))
    for (x0, x1, y0, y1), giro, salto in ESTAMPADOS:
        caja = np.array([[x0, y0], [x1, y1]])
        filas, columnas = (
            np.flatnonzero((eje > a - 0.004) & (eje < b + 0.004))
            for eje, (a, b) in ((lienzo.puntos[:, 0, 1], (y0, y1)), (lienzo.puntos[0, :, 0], (x0, x1)))
        )
        zona = np.s_[filas[0] : filas[-1] + 1, columnas[0] : columnas[-1] + 1]
        c, s = np.cos(np.radians(giro)), np.sin(np.radians(giro))
        p = (lienzo.puntos[zona] - salto - caja.mean(0)) @ np.array([[c, s], [-s, c]]) + caja.mean(0)
        dentro_ = ((p > caja[0]) & (p < caja[1])).all(-1)
        d = p - circulo
        lejos = np.linalg.norm(d, axis=-1)
        factor = np.interp(np.arctan2(d[..., 1], d[..., 0]), angulos, radios) / radios.mean()
        p = np.where((lejos < radios.mean() * 1.12)[..., None], circulo + d * factor[..., None], p)
        lienzo.capa[zona] += a_lineal(ESTAMPADO) * (a_lineal(limpia(foto, toma, p)) * dentro_)[..., None]


def pintar(atlas, lineas, marcas, fotos):
    """Tela negra lisa con las franjas, las costuras y los estampados de la foto."""
    imagen = matizar(np.ones((atlas.alto, atlas.ancho, 3), np.float32) * a_lineal(NEGRO), 0.03)
    suave = {k: curva(v, 0.004) for k, v in lineas.items()}
    bajo = np.r_[suave["bajo"][:-1], [[0, suave["bajo"][-1, 1]]]] + [0, DOBLADILLO]
    puno = suave["puno"]
    puno = np.r_[puno[:1] * 5 - puno[1:2] * 4, puno, puno[-1:] * 5 - puno[-2:-1] * 4]  # cruza las costuras
    hacia = np.array([puno[-1, 1] - puno[0, 1], puno[0, 0] - puno[-1, 0]])
    puno = puno + hacia / np.linalg.norm(hacia) * DOBLADILLO
    for panel, final in (("delante", ""), ("detras", "_detras")):
        lienzo = Lienzo(atlas, panel, imagen)
        color = np.where(lienzo.puntos[..., :1] < 0, a_lineal(ROJO), a_lineal(AZUL))
        franja = lienzo.rellenar(suave["franja" + final], color)
        lienzo.costura(suave["banda" + final], 0.5)
        for linea in ("canesu", "sisa"):
            lienzo.costura(suave[linea + final], 0.5, tapada=franja)
        lienzo.costura(bajo, 0.45, 0.5)
        lienzo.costura(puno, 0.45, 0.5)
        if panel == "delante":
            lienzo.costura(suave["costura_manga"], 0.4)
            lienzo.costura(suave["vista_escote"], 0.35, 0.4, 0.002, tapada=franja)
            estampar(lienzo, leer(fotos / marcas["delante"]["foto"]), Foto(marcas["delante"], ESCALA))
    return imagen


def montar(tejida, x, lineas, marcas, fotos, texturas):
    """Texturas, materiales y nodos de la prenda ya simulada."""
    alto = lineas["bajo"][:, 1].min()
    caja = (-0.435, 0.435, alto - 0.002, 0.004)
    atlas = Atlas(
        [{"delante": caja}, {"detras": caja}], {"delante": {"x": [(-0.14, 0.14, 2.2)], "y": [(-0.36, -0.20, 2.2)]}}
    )
    color = pintar(atlas, lineas, marcas, fotos) * atlas.llevar(tejida, sombra(x, tejida.caras))
    guardar(a_srgb(color), texturas / "color.jpg")
    relieve, huecos = tejido.malla_deportiva(LOSETA)
    guardar(relieve, texturas / "relieve.jpg")
    guardar(tejido.sombrear(huecos, 0.6, 0.6), texturas / "sombras.jpg")
    tela = material_de_tela(
        "camiseta", texturas / "relieve.jpg", texturas / "color.jpg", fuerza=1.6, sombras=texturas / "sombras.jpg",
        pelusa=PELUSA,
    )

    manga = np.r_[curva(lineas["sisa"], tramos=30), [[0.5, -0.287], [0.5, 0.05], [0.225, 0.05]]]
    trozos = acabar(tejida, x, GROSOR, DOBLADILLO)
    # El cuello se ve por dentro y le llega la luz; el resto del dobladillo queda en sombra.
    vuelta = trozos.pop()
    cuello = (np.abs(vuelta.plano[..., 0]).max(1) < 0.13) & (vuelta.plano[..., 1].min(1) > -0.16)
    trozos += [vuelta.solo(~cuello), replace(vuelta.solo(cuello), dentro=False)]

    def zona(trozo):
        centro = trozo.plano.mean(1)
        fuera = dentro(manga, np.c_[np.abs(centro[:, 0]), centro[:, 1]])
        return np.where(fuera, np.where(centro[:, 0] > 0, "manga_izq", "manga_der"), "torso")

    for nombre in ("torso", "manga_izq", "manga_der"):
        suyos = [t.solo(zona(t) == nombre) for t in trozos]
        nodo(f"prenda_{nombre}", suyos, lambda panel, _: [tela] * len(panel), atlas, LOSETA)
