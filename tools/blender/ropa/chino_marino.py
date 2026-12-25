"""Pantalón chino azul marino: sarga, pierna recta, goma por detrás y un cordón plano que asoma por la cinturilla."""

import numpy as np

from . import tramas
from .confeccion import PLANA, liso
from .corte import TIRA, Corte, con_bolsillo, con_bragueta
from .pantalones import Cintura
from .tela import Tejido

PASO = 0.0072  # lado de los triángulos de la prenda acabada
ESCALA = TIRA
TEJIDO = Tejido(peso=0.27, estirado=300, doblez=9e-5, roce=0.15, grosor=0.0045, cede=0.012)
CORTE = Corte(
    Cintura(0.045, delante=(-0.006, 0.0171), detras=(0.012, 0.00245)), TEJIDO, bajo=-0.905,
    goma={"detras": 0.13}, ajuste=((0, 0.90), (0.4, 0.95), (1, 1)), bajos=(0.106, 0.092, 0.081), semilla=3,
)
ENCUADRE = {
    "centro": 0.57, "alto": 1.12, "origen": 1.027,
    "detalles": [
        (0, 0.95, 0.26, 0), (0.12, 0.90, 0.26, 40), (0, 0.95, 0.30, 180), (-0.06, 0.95, 0.15, 180),
        (0.1, 0.15, 0.3, 40),
    ],
}
SARGA = tramas.Sarga((37, 39, 55), (60, 62, 82))
# Lo cosido, por su x y su altura sobre la costura de la cinturilla. Los bolsillos, más al centro que en la foto: puesto,
# el pantalón da la vuelta al cuerpo.
J = [(0.041, 0), (0.041, -0.112), (0.030, -0.143), (0, -0.160)]
BOCA = [(0.145, 0), (0.168, -0.042), (0.195, -0.084), (0.222, -0.120), (0.2445, -0.150)]
OJAL, VIVO, RAJA, BOTON = (0.040, 0.150), 0.015, -0.073, 0.0185  # dónde va el de detrás, y su botón, más abajo
CUERNO = np.array([[0.15, 0.080, 0.035], [0.42, 0.32, 0.19]])  # los dos tonos del jaspeado
PLACA = (-0.119, -0.044)
# En la foto son el doble de largos: puestos, asomarían bajo las sudaderas.
CORDON = [
    [(0.036, 0.022), (0.029, 0.004), (0.021, -0.022), (0.025, -0.055), (0.038, -0.082), (0.041, -0.112)],
    [(-0.036, 0.022), (-0.029, 0.006), (-0.022, -0.012), (-0.023, -0.050), (-0.030, -0.085), (-0.027, -0.117)],
]

trazos, patron, simular, retocar = CORTE.trazos, CORTE.patron, CORTE.simular, CORTE.retocar


def montar(tejida, x, lineas, marcas, fotos, texturas):
    """Costuras, bolsillos, botones y cordones, y los nodos de la prenda."""
    en = CORTE.en
    cosidas = CORTE.costuras(lineas, lisa=("delante",), tapeta=en([(0, -0.158)])[0, 1])
    con_bragueta(cosidas, en(J))
    canto = -0.013  # la cinturilla cierra algo más allá del centro
    cosidas.poner("vuelta", "delante", en([(canto, 0), (canto, CORTE.cintura.alto)]), ambos=False)
    con_bolsillo(cosidas, "delante", en(BOCA), lineas["costado"])

    margen, abajo = 0.012, 0.012 + BOTON
    laminas = {
        "fruncido": tramas.fruncido(SARGA, CORTE.cintura.alto),
        "ojal": tramas.ojal(SARGA, OJAL[1] - OJAL[0], VIVO, margen, boton=BOTON),
    }
    cuerno, hilo, metal = liso("boton", rugosidad=0.28), liso("hilo", (0.05, 0.05, 0.07), 0.8), liso("placa", rugosidad=0.3, metal=1)

    def piezas(taller):
        alto, hechas = CORTE.cintura.alto, []
        for lado in (-1, 1):
            for panel, x, forma in (("delante", 0.090, {}), ("detras", 0.032, {}), ("detras", 0.196, PLANA)):
                arriba, bajo = en([(lado * x, alto - 0.001), (lado * x, -0.006)], panel == "detras")[:, 1]
                hechas += taller.trabilla(panel, lado * x, arriba, bajo, **forma)
            hechas.append(taller.estampa(
                taller.telas["ojal"], "detras", en, (lado * OJAL[0] - lado * margen, lado * OJAL[1] + lado * margen),
                (RAJA - VIVO / 2 - abajo, RAJA + VIVO / 2 + margen),
            ))
            centro = en([(lado * sum(OJAL) / 2, RAJA - BOTON)], True)[0]
            hechas += taller.boton(cuerno, hilo, "detras", centro, 0.0076, CUERNO, semilla=5 + lado)
        hechas += taller.boton(cuerno, hilo, "delante", en([(-0.001, alto / 2)])[0], 0.0098, CUERNO, 0.0030, semilla=1)
        x, y = PLACA
        hechas.append(taller.estampa(
            metal, "detras", en, (x - 0.0105, x + 0.0105), (y - 0.0024, y + 0.0024), 0.0014, 0.0005, brillo=0.5
        ))
        for camino in CORDON:
            hechas += taller.ojete("delante", en(camino[:1])[0])
            hechas += taller.colgar(taller.telas["cordon"], "delante", en(camino), 0.0044, 0.0019, (0.0064, 0.0044, 0.008), 1.6)
        return hechas

    sombras = [("delante", en(c), 0.006, 0.20) for c in CORDON]
    CORTE.montar("chino_marino", tejida, x, cosidas, SARGA, texturas, laminas, piezas, sombras)
