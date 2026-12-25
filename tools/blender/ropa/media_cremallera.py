"""Sudadera negra con media cremallera: felpa gruesa, cuello alto abierto y costuras de recubrimiento a la vista."""

from . import cuellos, tramas
from .confeccion import liso
from .corte import TIRA as ESCALA  # noqa: F401 (la pide revisar.py)
from .felpa import Sudadera
from .sudaderas import Hechura
from .tela import Tejido
from .tramas import Felpa

PASO = 0.0078  # lado de los triángulos de la prenda acabada
ABERTURA = -0.222  # altura hasta la que baja la cremallera
HECHURA = Hechura(
    cuello=(0.117, 0.0), punta=(0.263, -0.060), axila=(0.294, -0.300),
    sisa=((0.268, -0.266), (0.251, -0.205), (0.249, -0.138)),
    escote=((0.110, -0.036), (0.084, -0.061), (0.045, -0.073), (0.0, -0.075)),
    escote_detras=((0.095, -0.016), (0.05, -0.027), (0.0, -0.030)),
    union=-0.597, bajo=-0.682, costado=((0.284, -0.597), (0.290, -0.465)), canale=0.278, borde=0.836,
    union_puno=-0.440, puno=-0.512, ancho_puno=0.092, raja=ABERTURA,
    tejido=Tejido(peso=0.38, estirado=900, doblez=2.2e-5, roce=0.3, grosor=0.0055),
)
TEJIDO = HECHURA.tejido
# Con `base` se queda en un negro de 31: la tela lisa va oscura y solo los lomos y el hilo suben de ahí.
FELPA = Felpa((40, 39, 41), (58, 57, 59), columna=0.0015, vuelta=0.0012, relieve=0.00016, contraste=0.30)
PRENDA = Sudadera(
    "media_cremallera", HECHURA, PASO, {"": (FELPA, FELPA)}, hoja=("sencilla", "recubierta", "union", "pespunte"),
    tipos={"hombro": "recubierta", "sisa": "recubierta", "escote": "recubierta", "costado": "sencilla"},
    filas=(0.0018, 0.0070), alcance={"union": (-0.0025, 0.0088)}, pliegues=1.5, hondura=3.4, rugosidad=0.78, base=0.55,
    semilla=9, abertura=0.034,
)
ENCUADRE = {
    "centro": 1.17, "alto": 0.96, "origen": 1.485,
    "detalles": [
        (0, 1.42, 0.30, 0), (0, 1.365, 0.13, 20), (0, 1.44, 0.34, 60), (0, 1.42, 0.4, 180), (0.24, 1.30, 0.30, 30),
        (0, 0.95, 0.36, 25), (0.28, 0.98, 0.3, 40),
    ],
    "cabeza": [(0, 1.48, 0.46, *giro) for giro in ((0,), (45,), (90,), (180,), (0, 40))],
}

patron, simular, retocar = HECHURA.patron, HECHURA.simular, PRENDA.retocar


def trazos(marcas):
    """No lleva dibujos: todas sus medidas están en la hechura."""
    return {}


def montar(tejida, x, lineas, marcas, fotos, texturas):
    plata = liso("cremallera", (0.62, 0.61, 0.60), 0.30, 1.0)
    laminas = {"cinta": tramas.tela(tramas.Sarga((24, 24, 26), (34, 34, 36), (40, -40)))}

    def piezas(taller):
        sitio, _, vuelta = cuellos.alrededor(taller, HECHURA.contorno_escote, HECHURA.contorno_escote_detras)
        hechas, lados = cuellos.alto(taller, taller.telas["tela"], sitio, vuelta, PRENDA.campo, 0.072, 0.007, 0.0052, PRENDA.base)
        filos = [cuellos.seguir(*dos) for dos in zip(lados, cuellos.bordes(taller, HECHURA.escote[-1][1], ABERTURA))]
        return hechas + cuellos.cremallera(taller, filos, taller.telas, plata)

    cosidas = PRENDA.costuras()
    PRENDA.montar(tejida, x, texturas, cosidas, laminas, piezas, sombras=[("delante", [(0, ABERTURA), (0, -0.075)], 0.012, 0.2)])
