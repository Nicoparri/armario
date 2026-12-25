"""Sudadera de rugby AM1976: tres bandas de color, cuello de polo de sarga cruda y letras aplicadas en el pecho."""

import numpy as np

from . import cuellos, tramas
from .confeccion import LUZ, liso
from .corte import TIRA as ESCALA
from .felpa import Sudadera
from .fotos import Foto
from .patron import curva
from .rotulos import Estampado, renglon
from .sudaderas import LADOS, Hechura
from .tela import Tejido
from .tramas import Canale, Felpa, Sarga

PASO = 0.0080  # lado de los triángulos de la prenda acabada
ABERTURA = -0.198  # altura hasta la que baja la tapeta
BANDAS = (-0.255, -0.445)  # costuras entre los tres colores
MANGA = (-0.112, -0.282)  # y las de las mangas, que extendidas quedan bastante más arriba
PESPUNTES = (0.0016, 0.0118)  # las dos filas de encima del canalé
UNION, UNION_PUNO = -0.678, -0.440
SALTO = 0.0134  # hasta dónde llega el dibujo de esas dos filas
HECHURA = Hechura(
    cuello=(0.115, 0.0), punta=(0.258, -0.052), axila=(0.290, -0.300),
    escote=((0.108, -0.034), (0.082, -0.054), (0.045, -0.064), (0.0, -0.066)),
    union=UNION, bajo=-0.736, costado=((0.278, UNION), (0.287, -0.49)), canale=0.262, borde=0.788,
    union_puno=UNION_PUNO, puno=-0.505, ancho_puno=0.090, raja=ABERTURA,
    lineas={
        "delante": (*BANDAS, UNION + SALTO), "detras": (*BANDAS, UNION + SALTO), "manga": (*MANGA, UNION_PUNO + SALTO),
    },
    tejido=Tejido(peso=0.34, estirado=900, doblez=1.8e-5, roce=0.3, grosor=0.0050),
)
TEJIDO = HECHURA.tejido
MARINO = Felpa((29, 31, 46), (40, 43, 62), columna=0.0015, vuelta=0.0012, contraste=0.30)
CRUDO = Felpa((224, 214, 199), (236, 227, 213), columna=0.0015, vuelta=0.0012, contraste=0.16)
VERDE = Felpa((86, 101, 103), (102, 117, 119), columna=0.0015, vuelta=0.0012)
SARGA = Sarga((229, 220, 206), (240, 232, 219), (24, -24), 0.00008, 0.08)


def _color(panel, centro):
    """La banda de cada cara."""
    manga, puno = (np.char.startswith(panel.astype(str), k) for k in ("manga", "puno"))
    arriba, abajo = np.where(manga, MANGA[0], BANDAS[0]), np.where(manga, MANGA[1], BANDAS[1])
    y = np.where(puno, -1, centro[:, 1])
    return np.select([y > arriba, y > abajo], ["marino", "crudo"], "verde")


PRENDA = Sudadera(
    "rugby", HECHURA, PASO,
    {k: (t, Canale(t, 0.002, 0.0004, 0.30)) for k, t in (("verde", VERDE), ("crudo", CRUDO), ("marino", MARINO))},
    color=_color, hoja=("sencilla", "union", "pespunte", "centro"),
    tipos={"hombro": "centro", "sisa": "sencilla", "escote": "sencilla"}, filas=PESPUNTES,
    alcance={"union": (-0.0025, SALTO)}, semilla=21, abertura=0.046,
)
ENCUADRE = {
    "centro": 1.17, "alto": 0.96, "origen": 1.485,
    "detalles": [
        (0, 1.42, 0.30, 0), (0.02, 1.38, 0.15, -25), (0, 1.44, 0.34, 60), (0, 1.42, 0.4, 180), (0, 1.13, 0.34, 0),
        (0.10, 0.92, 0.26, 30), (0.28, 0.98, 0.3, 40),
    ],
    "cabeza": [(0, 1.48, 0.46, *giro) for giro in ((0,), (45,), (90,), (180,), (0, 40))],
}
# El filo de la hoja del cuello en el patrón: el pico, por el pecho hasta el hombro, y de ahí al centro de la espalda.
HOJA = {
    "delante": [(0.140, -0.012), (0.135, -0.048), (0.112, -0.090), (0.079, -0.126)],
    "detras": [(0.140, -0.012), (0.100, -0.040), (0.052, -0.051), (0.0, -0.054)],
}
TAPETA, BOTON = 0.027, -0.096
CENTRO = 0.0065  # lo que está ladeado el cuerpo en la foto respecto al cuello
AZUL, FILO = Sarga((35, 44, 76), (48, 58, 94), (20, 20), 0.00012, 0.16), (52, 64, 100)
ETIQUETA = (0.236, 0.259, -0.638, -0.613)

patron, simular, retocar = HECHURA.patron, HECHURA.simular, PRENDA.retocar


def trazos(marcas):
    """Las letras del pecho y la firma de debajo, en metros."""
    toma, suyas = Foto(marcas["delante"], ESCALA), marcas["delante"]
    toma.origen[0] += CENTRO
    return {
        "letras": [[toma.a_plano(c) for c in letra] for letra in suyas["letras"]],
        "firma": [curva(toma.a_plano(trazo), 0.0012) for trazo in suyas["firma"]],
    }


def _pecho(lineas):
    todo = np.concatenate([np.concatenate(letra) for letra in lineas["letras"]] + lineas["firma"])
    pecho = Estampado.en("delante", CRUDO, todo.min(0), todo.max(0), 3000, relieve=True)
    for letra in lineas["letras"]:
        pecho.aplicar(letra, AZUL, FILO)
    for trazo in lineas["firma"]:
        pecho.bordar(trazo, (34, 42, 72))
    return pecho


def _hoja(ancho=0.46, alto=0.074):
    """La hoja del cuello, de un pico al otro, con el pespunte a medio centímetro de su borde."""
    hoja = tramas.Lamina(SARGA, ancho, alto, 1792, 288)
    x, y = hoja.x, hoja.y
    borde = np.minimum(np.minimum(x, ancho - x), y)
    hoja.arrugar(borde, x + y, 0.0008, 0.0050, 0.00010, 4)
    hoja.pespunte(borde - 0.0055, np.where(y < np.minimum(x, ancho - x), x, y))
    return hoja


def _etiqueta():
    """Tela cruda con dos renglones tejidos, cosida por sus cuatro lados."""
    x0, x1, y0, y1 = ETIQUETA
    lamina = tramas.Lamina(Sarga((226, 219, 203), (206, 198, 182), (40, 0), 0.00005, 0.05), x1 - x0, y1 - y0, 368, 400)
    puesta = Estampado("delante", ETIQUETA, lamina)
    for texto, a, b, y in (("AM.76", 0.0065, 0.0165, 0.0150), ("ORIGINAL", 0.0035, 0.0195, 0.0075)):
        puntos, caras = renglon(texto, "LibreBodoni-Bold.ttf", x0 + a, x0 + b, y0 + y)
        puesta.imprimir(puntos, caras, (74, 78, 84))
    return lamina


def _costuras():
    cosidas = PRENDA.costuras()
    for panel in ("delante", "detras"):
        for y in BANDAS:
            cosidas.poner("sencilla", panel, [(-0.296, y), (0.296, y)], ambos=False)
    for lado in LADOS:
        for y in MANGA:
            cosidas.poner("sencilla", f"manga_{lado}", [(-0.21, y), (0.21, y)], ambos=False)
    # La tapeta, en el lado izquierdo de quien la lleva: su pespunte y la caja que la cierra por abajo.
    caja = [(TAPETA, -0.062), (TAPETA, ABERTURA - 0.012)]
    cosidas.poner("pespunte", "delante", caja, ambos=False)
    for y in (ABERTURA - 0.0015, ABERTURA - 0.012):
        cosidas.poner("pespunte", "delante", [(-0.001, y), (TAPETA, y)], ambos=False)
    return cosidas


def montar(tejida, x, lineas, marcas, fotos, texturas):
    laminas = {"sarga": tramas.tela(SARGA), "hoja": _hoja(), "etiqueta": _etiqueta()}
    nacar, hilo = liso("nacar", rugosidad=0.22), liso("hilo", (0.55, 0.52, 0.46), 0.8)

    def piezas(taller):
        telas = taller.telas
        sitio, _, vuelta = cuellos.alrededor(taller, HECHURA.contorno_escote, HECHURA.contorno_escote_detras)
        borde, normal, _ = cuellos.alrededor(taller, HOJA["delante"], HOJA["detras"])
        hechas, pie = cuellos.polo(taller, telas["sarga"], telas["hoja"], sitio, vuelta, borde + normal * 0.004, PRENDA.campo)
        izquierdo, derecho = cuellos.bordes(taller, HECHURA.escote[-1][1], ABERTURA + 0.002)
        # Por dentro, la vista cruda del lado izquierdo; en el derecho, la tapeta de debajo, que asoma con su botón.
        hechas += cuellos.tira(taller, telas["sarga"], izquierdo, -TAPETA, 0.0012, 0.0036, 1)[0]
        filo = cuellos.seguir(pie[1], derecho)  # sube con el pie del cuello, como en una camisa
        filo.append(np.full(filo[0].shape, LUZ))
        debajo, v, n = cuellos.tira(taller, telas["sarga"], filo, -0.008, TAPETA, 0.0036, -1, LUZ * 0.94, campo=PRENDA.campo)
        hechas += debajo
        alturas = np.linspace(HECHURA.escote[-1][1], ABERTURA + 0.002, len(derecho[0]))
        fila = len(v) - len(alturas) + int(np.argmin(np.abs(alturas - BOTON)))
        en = (v[fila, 3:5].mean(0), cuellos.unidad(n[fila, 3] * np.sign(-n[fila, 3, 1])), np.full(3, LUZ))
        tonos = np.array([[0.62, 0.60, 0.55], [0.34, 0.35, 0.35]])
        hechas += taller.boton(nacar, hilo, None, None, 0.0068, tonos, 0.0024, semilla=2, en=en)
        x0, x1, y0, y1 = ETIQUETA
        hechas.append(taller.estampa(telas["etiqueta"], "delante", lambda p, _: p, (x0, x1), (y0, y1), 0.0010, 0.0012))
        return hechas

    PRENDA.montar(
        tejida, x, texturas, _costuras(), laminas, piezas, {"pecho": _pecho(lineas)},
        [("delante", [(0, ABERTURA), (0, -0.066)], 0.010, 0.18), ("delante", HOJA["delante"], 0.009, 0.22),
         ("detras", HOJA["detras"], 0.009, 0.22), ("detras", np.array(HOJA["detras"]) * [-1, 1], 0.009, 0.22),
         ("delante", np.array(HOJA["delante"]) * [-1, 1], 0.009, 0.22)],
    )
