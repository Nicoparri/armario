"""Pantalón de punto beige: dos hilos en dientes diagonales, goma con cordón redondo y bajos vueltos hacia fuera."""

from . import tramas
from .confeccion import liso
from .corte import TIRA, Corte, con_bragueta
from .pantalones import Cintura
from .tela import Tejido

PASO = 0.0072  # lado de los triángulos de la prenda acabada
ESCALA = TIRA
TEJIDO = Tejido(peso=0.34, estirado=150, doblez=1.2e-4, roce=0.12, grosor=0.0050, cede=0.035)
CORTE = Corte(
    Cintura(0.042, delante=(-0.006, 0.0171), detras=(0.008, 0.0057)), TEJIDO, bajo=-0.905, eje=0.128, doblado=0.036,
    goma={"delante": 0.12, "detras": 0.12}, ajuste=((0, 0.90), (0.5, 0.97), (1, 1)),
    bajos=(0.105, 0.097, 0.090), semilla=14,
)
ENCUADRE = {
    "centro": 0.57, "alto": 1.12, "origen": 1.027,
    "detalles": [
        (0, 0.95, 0.26, 0), (0.12, 0.90, 0.26, 50), (0, 0.95, 0.30, 180), (0.1, 0.60, 0.10, 0), (0.1, 0.15, 0.3, 40),
    ],
}
PUNTO = tramas.Punto((193, 176, 155), (142, 116, 92), (163, 140, 116))
# Lo cosido, por su x y su altura sobre la costura de la cinturilla. Los bolsillos, más al centro que en la foto: puesto,
# el pantalón da la vuelta al cuerpo.
J = [(0.045, 0), (0.045, -0.130), (0.036, -0.154), (0, -0.166)]
BOCA = [(0.182, -0.006), (0.197, -0.055), (0.213, -0.110), (0.228, -0.162)]
OJAL, VIVO, RAJA = (0.044, 0.164), 0.012, -0.108
VUELTA = 0.040
# En la foto son el doble de largos: puestos, asomarían bajo las sudaderas.
CORDON = [
    [(-0.030, 0.021), (-0.012, 0.008), (0.012, -0.016), (0.026, -0.042), (0.031, -0.074), (0.029, -0.096)],
    [(0.030, 0.021), (0.024, -0.003), (0.014, -0.019), (0.001, -0.045), (-0.012, -0.078), (-0.021, -0.104)],
]
CRUCE = (0.014, -0.019)  # donde el segundo pasa por encima del primero

trazos, patron, simular, retocar = CORTE.trazos, CORTE.patron, CORTE.simular, CORTE.retocar


def montar(tejida, x, lineas, marcas, fotos, texturas):
    """Costuras, bolsillos, cordón y bajos vueltos, y los nodos de la prenda."""
    en, margen = CORTE.en, 0.010
    cosidas = CORTE.costuras(lineas, costado="sencilla", lisa=(), tapeta=en([(0, -0.164)])[0, 1])
    con_bragueta(cosidas, en(J))
    boca = en(BOCA)
    cosidas.poner("canto", "delante", boca, manda=True)
    trenza = tramas.Sarga((180, 161, 139), (180, 161, 139), (8, 12), 0.00025, 0.30)
    laminas = {
        "cordon": tramas.Lamina(trenza, tramas.PERIODO, tramas.PERIODO, 256, 256),
        "fruncido": tramas.fruncido(PUNTO, CORTE.cintura.alto, (0.021,)),
        "ojal": tramas.ojal(PUNTO, OJAL[1] - OJAL[0], VIVO, margen, None),
    }
    cabo = liso("herrete", (0.25, 0.175, 0.115), 0.5)

    def piezas(taller):
        hechas = []
        for lado in (-1, 1):
            hechas.append(taller.estampa(
                taller.telas["ojal"], "detras", en, (lado * OJAL[0] - lado * margen, lado * OJAL[1] + lado * margen),
                (RAJA - VIVO / 2 - margen, RAJA + VIVO / 2 + margen),
            ))
            for punta in (boca[0], boca[-1]):
                hechas.append(taller.presilla("delante", punta * [lado, 1], [1, 0.15], 0.009))
        for camino, salta in zip(CORDON, (None, en([CRUCE])[0])):
            hechas += taller.ojete("delante", en(camino[:1])[0])
            hechas += taller.colgar(
                taller.telas["cordon"], "delante", en(camino), 0.0045, 0.0040, (0.0062, 0.0056, 0.024), 1.05,
                cabo=cabo, salta=salta,
            )
        return {"cadera": hechas, **{
            f"pernera_{nombre}": [
                taller.vuelta(panel, lineas, lado, VUELTA) for panel in ("delante", "detras")
            ] for nombre, lado in (("izq", 1), ("der", -1))
        }}

    sombras = [("delante", en(c), 0.007, 0.30) for c in CORDON]
    CORTE.montar("punto", tejida, x, cosidas, PUNTO, texturas, laminas, piezas, sombras, rugosidad=0.95)
