"""Sudadera Silbon con capucha: felpa petróleo, cordones planos blanco lila y frases impresas delante y detrás."""

import numpy as np

from . import tramas
from .confeccion import liso
from .corte import TIRA as ESCALA
from .felpa import LUZ, Sudadera, arandela, cinta_colgada
from .fotos import Foto
from .rotulos import Estampado, macizo, renglon
from .sudaderas import Hechura, colgando
from .tramas import Canale, Felpa

PASO = 0.0080  # lado de los triángulos de la prenda acabada
HECHURA = Hechura(
    capucha=True, union=-0.670, bajo=-0.732, costado=((0.282, -0.670), (0.290, -0.50)), canale=0.262, borde=0.790,
    lineas={"detras": (-0.443, -0.562)},
)
TEJIDO = HECHURA.tejido
FELPA = Felpa((68, 79, 82), (82, 94, 97))
PRENDA = Sudadera("silbon", HECHURA, PASO, {"": (FELPA, Canale(FELPA))}, semilla=4)
ENCUADRE = {
    "centro": 1.17, "alto": 0.96, "origen": 1.485,
    "detalles": [
        (0, 1.40, 0.34, 0), (0, 1.42, 0.4, 75), (0, 1.42, 0.4, 180, 40), (0.10, 1.29, 0.12, 0), (0, 1.0, 0.36, 180),
        (0, 0.98, 0.36, 25), (0.28, 0.98, 0.3, 40),
    ],
    "cabeza": [(0, 1.48, 0.46, *giro) for giro in ((0,), (45,), (90,), (180,), (180, 50))],
}

# Mitad del bolsillo canguro: el centro y la esquina de arriba, el final de la boca y el lado.
BOLSILLO = np.array([(0, -0.462), (0.144, -0.462), (0.184, -0.613), (0.166, -0.670)])
OJAL = (0.017, 0.047)  # el agujero de los cordones, en la capucha
CAIDA = {
    "izq": [(0.0225, -0.105), (0.0205, -0.140), (0.0155, -0.172), (0.0085, -0.200)],
    "der": [(-0.0255, -0.105), (-0.0290, -0.130), (-0.0315, -0.152), (-0.0330, -0.170)],
}
PIE = 0.0140  # centro del cuadrado cosido, desde donde empieza la punta doblada
TINTA, CORDON = (228, 226, 230), (222, 213, 222)
CURSIVA, RECTA = "LibreBodoni-BoldItalic.ttf", "LibreBodoni-Bold.ttf"
# Cada línea: el texto, su letra, de qué x a qué x ocupa y la altura de su pie.
PECHO = [
    ("Inspired by trends,", CURSIVA, -0.119, -0.042, -0.1760),
    ("driven by a passion.", CURSIVA, -0.119, -0.047, -0.1855),
]
MARCA = [("Silbon Brand", RECTA, 0.0905, 0.1455, -0.2010), ("Est. 2009", RECTA, 0.0990, 0.1375, -0.2115)]
# Los de detrás, algo menores que en la foto: con su tamaño, la capucha y el costado taparían el final.
NUCA = [("Inspired by trends, driven by a passion.", CURSIVA, -0.162, -0.004, -0.2000)]
# Entre las dos costuras de la espalda. La segunda línea entra y la tercera se queda a medio camino, como en la foto.
ESPALDA = [
    ("What you wear is the way you introduce yourself to the world,", CURSIVA, -0.112, 0.159, -0.4930),
    ("especially nowadays, when human contacts are so ephemeral.", CURSIVA, -0.066, 0.202, -0.5085),
    ("Fashion is an instant language.", CURSIVA, -0.092, 0.052, -0.5240),
]

patron, simular, retocar = HECHURA.patron, HECHURA.simular, PRENDA.retocar


def trazos(marcas):
    """La mariposa del pecho, en metros. Lo demás se ha medido en las fotos."""
    toma = Foto(marcas["delante"], ESCALA)
    return {"mariposa": [toma.a_plano(c) for c in marcas["delante"]["mariposa"]]}


def _estampados(mariposa):
    hechos = {}
    for nombre, panel, renglones, por_metro in (
        ("pecho", "delante", PECHO, 7200), ("marca", "delante", MARCA, 7800),
        ("nuca", "detras", NUCA, 7400), ("espalda", "detras", ESPALDA, 5600),
    ):
        dibujos = [renglon(*linea) for linea in renglones] + ([macizo(mariposa)] if nombre == "marca" else [])
        todos = np.concatenate([p for p, _ in dibujos])
        hechos[nombre] = Estampado.en(panel, FELPA, todos.min(0), todos.max(0), por_metro)
        for puntos, caras in dibujos:
            hechos[nombre].imprimir(puntos, caras, TINTA)
    return hechos


def _costuras():
    cosidas = PRENDA.costuras()
    for y in HECHURA.lineas["detras"]:
        ancho = np.interp(y, *np.transpose(HECHURA.contorno_costado)[::-1])
        cosidas.poner("centro", "detras", [(-ancho, y), (ancho, y)], ambos=False)
    for y, a, b in ((-0.050, -0.036, 0.030), (-0.092, -0.030, 0.036)):  # donde se sujeta la etiqueta por dentro
        cosidas.poner("pespunte", "detras", [(a, y), (b, y)], ambos=False)
    boca = BOLSILLO[2] - BOLSILLO[1]
    normal = np.array([boca[1], -boca[0]]) / np.linalg.norm(boca)  # hacia el centro
    cosidas.poner("doble", "bolsillo", [(-BOLSILLO[1, 0], BOLSILLO[0, 1]), (BOLSILLO[1, 0], BOLSILLO[0, 1])], 1, ambos=False)
    cosidas.poner("doble", "bolsillo", BOLSILLO[1:3] + normal * 0.0325)
    cosidas.poner("doble", "bolsillo", BOLSILLO[2:], 1)
    return cosidas


def _cordon():
    """La trama de los cordones y la de su punta, doblada y cosida con un cuadrado."""
    punto = Felpa(CORDON, (240, 234, 240), columna=0.0015, vuelta=0.0012, relieve=0.00022, contraste=0.34)
    cabo = tramas.Lamina(punto, tramas.PERIODO, tramas.PERIODO, 384, 384)
    lado = np.maximum(np.abs(cabo.x / tramas.PERIODO - 0.5) * 0.017 - 0.0048, np.abs(cabo.y - PIE) - 0.0056)
    cabo.pespunte(lado, np.where(np.abs(cabo.x / tramas.PERIODO - 0.5) * 0.017 > np.abs(cabo.y - PIE), cabo.y, cabo.x))
    cabo.color *= (1 - 0.18 * np.exp(-((lado / 0.0016) ** 2)))[..., None]
    return {"cordon": tramas.tela(punto), "cabo": cabo}


def montar(tejida, x, lineas, marcas, fotos, texturas):
    negro = liso("ojete", (0.012, 0.012, 0.013), 0.35, 0.6)

    def piezas(taller):
        hechas = []
        for lado, baja in CAIDA.items():
            camino, sitio, eje = colgando(taller.tejida, taller.x, taller.n, lado, OJAL, baja, 0.0022)
            camino = np.r_[[sitio - eje * 0.003, sitio + eje * 0.0018], camino[3:]]
            hechas += arandela(negro, sitio, eje, 0.0066, 0.0013)
            hechas += cinta_colgada(
                taller, camino, 0.0118, 0.0022, taller.telas["cordon"], (taller.telas["cabo"], 0.0142, 0.0156), LUZ,
            )
        return hechas

    sombras = [("delante", camino, 0.008, 0.22) for camino in CAIDA.values()]
    PRENDA.montar(
        tejida, x, texturas, _costuras(), _cordon(), piezas, _estampados(lineas["mariposa"]), sombras, BOLSILLO,
    )
