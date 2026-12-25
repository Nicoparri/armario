"""Sudadera con capucha del chándal gris: textura, bordado, bolsillo y cordones."""

from dataclasses import replace

import numpy as np

from .chandal import GROSOR, LOSETA, agujerear, hebra, just_do_it, lisa, materiales, ojal, rematar
from .fotos import Foto, en_metros
from .malla import acabar, nodo, sombra
from .patron import Patron, curva
from .sudaderas import (
    CAPUCHA, CARA, CUELLO_CAPUCHA, JARETA, LADOS, NUCA, TIRA, Hechura, bajo_el_bolsillo, colgando, completar, largo,
)
from .textura import Atlas, Lienzo

ESCALA = 1.04  # metros entre la cámara y la prenda
PASO = 0.0076  # lado de los triángulos de la prenda acabada: con más finos pasaría de 70 000
HECHURA = Hechura(capucha=True)
TEJIDO = HECHURA.tejido
OJAL = (0.014, 0.047)  # agujero del cordón
BORDADO = -0.180  # altura de su borde de arriba en el patrón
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

patron, simular = HECHURA.patron, HECHURA.simular


def trazos(marcas):
    """Medio bolsillo en metros sobre el patrón."""
    lineas = en_metros(marcas, ESCALA)
    # En la foto está algo ladeado: vale la media de sus dos mitades.
    lineas["bolsillo"] = (lineas["bolsillo"] + lineas["bolsillo_der"]) / 2
    lineas["bolsillo"][0] = 0, lineas["bolsillo"][1, 1]
    lineas["bolsillo"][:, 1] += HECHURA.union - lineas["bolsillo"][-1, 1]
    return lineas


def seguir(entera):
    """La misma prenda con cada canalé a continuación de lo que recoge, que es como va en la textura."""
    seguido = entera.panel.astype("U16")
    for tira, tela in {"canale": "", "puno": "manga"}.items():
        for lado in ("_delante", "_detras", "_izq", "_der"):
            seguido[seguido == tira + lado] = (tela + lado).lstrip("_")
    return replace(entera, panel=seguido)


def pintar(atlas, lineas, marcas, fotos):
    """Felpa lisa con las costuras, el bordado y los pespuntes del bolsillo y la capucha."""
    imagen = lisa(atlas)
    for panel, escote in (("delante", HECHURA.contorno_escote), ("detras", HECHURA.contorno_escote_detras)):
        lienzo = Lienzo(atlas, panel, imagen)
        escote, sisa = curva(escote, 0.004), curva(HECHURA.contorno_sisa, 0.004)
        lienzo.costura(curva([HECHURA.cuello, HECHURA.punta], 0.01), 0.32)
        lienzo.costura(np.array([HECHURA.cuello, HECHURA.punta]) - [0, 0.008], 0.1, 0.16, 0)
        lienzo.costura(escote, 0.36)
        lienzo.costura(escote - [0, 0.0065], 0.1, 0.16, 0)
        lienzo.costura(sisa, 0.36)
        lienzo.costura(sisa - [0.0065, 0], 0.1, 0.16, 0)
        lienzo.costura(curva(HECHURA.contorno_costado, 0.01), 0.24)
        rematar(lienzo, HECHURA.union)
    entero = Lienzo(atlas, "delante", imagen, espejo=False)
    toma = Foto(marcas["delante"], ESCALA)
    toma.origen[1] += toma.a_plano(marcas["delante"]["bordado"])[:, 1].max() - BORDADO
    just_do_it(entero, toma, marcas, fotos)
    for lado in LADOS:
        lienzo = Lienzo(atlas, f"manga_{lado}", imagen)
        lienzo.costura(curva(HECHURA.copa, 0.004), 0.36)
        lienzo.costura(curva(HECHURA.bajo_manga, 0.01), 0.24)
        rematar(lienzo, HECHURA.union_puno)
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
    piezas = []
    for lado, baja in CAIDA.items():
        camino, sitio, eje = colgando(entera, x, n, lado, OJAL, baja, 0.0027)
        piezas += ojal(tejidos, sitio, eje) + hebra(tejidos, np.r_[[sitio - eje * 0.004], camino])
    return piezas


def forrar(panel):
    """El nombre que lleva en la textura la cara de dentro: solo la capucha tiene la suya."""
    return np.char.replace(panel.astype("U16"), "capucha", "forro")


def montar(tejida, x, lineas, marcas, fotos, texturas):
    """Texturas, materiales y nodos de la prenda ya simulada."""
    entera, x, grosor = completar(tejida, x, lineas["bolsillo"], PASO, GROSOR)
    entera = seguir(entera)
    hombro, copa = HECHURA.axila[0], HECHURA.copa[0][0]
    torso, manga = (-hombro, hombro, HECHURA.bajo, 0.0), (-copa, copa, HECHURA.puno, 0.0)
    lado, tira = (0.0, 0.249, -0.016, 0.345), (-TIRA, TIRA, 0.0, largo(NUCA))
    ancho = lineas["bolsillo"][:, 0].max()
    basto = {"x": [(-0.1, 0.3, 0.5)], "y": [(-0.1, 0.6, 0.5)]}
    atlas = Atlas(
        [
            {"delante": torso, "detras": torso},
            {"manga_izq": manga, "manga_der": manga, "bolsillo": (-ancho, ancho, HECHURA.union, lineas["bolsillo"][0, 1])},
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
        canale = np.where(np.char.startswith(panel, "manga"), centro[:, 1] < HECHURA.union_puno, centro[:, 1] < HECHURA.union)
        return [tejidos["canale" if c else "felpa"] for c in canale]

    trozos = [t.solo(~bajo_el_bolsillo(lineas["bolsillo"], t)) for t in trozos]
    sueltas = cordones(tejidos, entera, x, trozos[0].n)
    for nombre in ("torso", "manga_izq", "manga_der"):
        suyos = [t.solo(np.where(np.char.startswith(t.panel, "manga"), t.panel, "torso") == nombre) for t in trozos]
        nodo(f"prenda_{nombre}", suyos, material_de, atlas, LOSETA, sueltas if nombre == "torso" else ())
