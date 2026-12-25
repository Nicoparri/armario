"""Pantalón chino beige: sarga algo elástica, más ajustado, con pespuntes claros y la etiqueta cuadrada detrás."""

import numpy as np
from cabeza.geometria import escalon

from . import tramas
from .confeccion import PLANA, liso
from .corte import TIRA, Corte, con_bolsillo, con_bragueta
from .pantalones import Cintura
from .tela import Tejido

PASO = 0.0072  # lado de los triángulos de la prenda acabada
ESCALA = TIRA
TEJIDO = Tejido(peso=0.27, estirado=240, doblez=9e-5, roce=0.15, grosor=0.0045, cede=0.02)
CORTE = Corte(
    Cintura(0.042, delante=(-0.006, 0.0171), detras=(0.010, 0.00407)), TEJIDO, bajo=-0.905, eje=0.131, doblado=0.033,
    ajuste=((0, 0.90), (0.5, 0.97), (1, 1)), bajos=(0.103, 0.095, 0.088), semilla=8,
)
ENCUADRE = {
    "centro": 0.57, "alto": 1.12, "origen": 1.027,
    "detalles": [
        (0, 0.95, 0.26, 0), (0.12, 0.90, 0.26, 40), (0, 0.95, 0.30, 180), (-0.12, 0.93, 0.13, 180),
        (0.1, 0.15, 0.3, 40),
    ],
}
SARGA = tramas.Sarga((171, 156, 141), (212, 203, 187), ondas=(40, 14), relieve=0.00006)
# Lo cosido, por su x y su altura sobre la costura de la cinturilla. Los bolsillos van más al centro que en la foto: el
# pantalón puesto da la vuelta al cuerpo, y con sus medidas quedarían en los costados.
J = [(0.043, 0), (0.042, -0.140), (0.034, -0.156), (0, -0.166)]
BOCA = [(0.138, 0), (0.163, -0.045), (0.192, -0.092), (0.220, -0.134), (0.2445, -0.168)]
OJAL, VIVO, RAJA = (0.038, 0.166), 0.014, -0.075
PASTA = np.array([[0.20, 0.16, 0.125], [0.42, 0.35, 0.275]])  # los dos tonos del botón
ETIQUETA, LADO = (-0.146, -0.047), 0.028

trazos, patron, simular, retocar = CORTE.trazos, CORTE.patron, CORTE.simular, CORTE.retocar


def etiqueta():
    """Gris, con el borde fundido y dos trazos negros inclinados."""
    hoja = tramas.Lamina(tramas.Sarga((92, 92, 95), (40, 40, 42), (64, 0), 0.00003), LADO, LADO, 256, 256)
    x, y = hoja.x - LADO / 2, hoja.y - LADO / 2
    borde = escalon(np.maximum(np.abs(x), np.abs(y)), LADO / 2 - 0.0016, LADO / 2 - 0.0010)
    hoja.h += 0.0003 * borde
    hoja.color *= (1 - 0.72 * borde)[..., None]
    for centro, sube, largo in ((-0.0036, 0.0018, 0.0052), (0.0042, 0.0004, 0.0066)):
        cruza = np.abs(x - centro + 0.95 * (y - sube)) - 0.0024
        trazo = escalon(-np.maximum(cruza, np.abs(y - sube) - largo), -0.0001, 0.0001)
        hoja.h += 0.00025 * trazo
        hoja.color += (0.008 - hoja.color) * trazo[..., None]
    return hoja


def montar(tejida, x, lineas, marcas, fotos, texturas):
    """Costuras, bolsillos, botón y etiqueta, y los nodos de la prenda."""
    en, alto, margen = CORTE.en, CORTE.cintura.alto, 0.012
    cosidas = CORTE.costuras(lineas, entrepierna="lateral", tapeta=en([(0, -0.164)])[0, 1])
    con_bragueta(cosidas, en(J))
    canto = -0.012  # la cinturilla cierra algo más allá del centro
    cosidas.poner("vuelta", "delante", en([(canto, 0), (canto, alto)]), ambos=False)
    con_bolsillo(cosidas, "delante", en(BOCA), lineas["costado"])
    cosidas.poner("sencilla", "detras", en([(0.102, 0), (0.103, RAJA + VIVO / 2)], True))
    laminas = {"ojal": tramas.ojal(SARGA, OJAL[1] - OJAL[0], VIVO, margen, 0.0036), "etiqueta": etiqueta()}
    pasta, hilo = liso("boton", rugosidad=0.35), liso("hilo", (0.16, 0.13, 0.10), 0.8)

    def piezas(taller):
        hechas = []
        for lado in (-1, 1):
            for panel, x, forma in (("delante", 0.104, {}), ("detras", 0.041, {}), ("detras", 0.206, PLANA)):
                arriba, bajo = en([(lado * x, alto - 0.001), (lado * x, -0.007)], panel == "detras")[:, 1]
                hechas += taller.trabilla(panel, lado * x, arriba, bajo, **forma)
            hechas.append(taller.estampa(
                taller.telas["ojal"], "detras", en, (lado * OJAL[0] - lado * margen, lado * OJAL[1] + lado * margen),
                (RAJA - VIVO / 2 - margen, RAJA + VIVO / 2 + margen),
            ))
        hechas += taller.boton(pasta, hilo, "delante", en([(0.004, alto / 2)])[0], 0.0092, PASTA, 0.0030, semilla=1)
        x, y = ETIQUETA
        hechas.append(taller.estampa(
            taller.telas["etiqueta"], "detras", en, (x - LADO / 2, x + LADO / 2), (y - LADO / 2, y + LADO / 2),
            0.0014, 0.0005,
        ))
        return hechas

    CORTE.montar("chino_beige", tejida, x, cosidas, SARGA, texturas, laminas, piezas)
