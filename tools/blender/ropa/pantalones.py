"""Lo que comparten todos los pantalones: dos perneras que se cosen, la cinturilla, la caída y los nodos.

En el patrón la x va a lo ancho desde el centro y la y, hacia arriba. Delante y detrás son dos paneles con la misma
silueta, y cada uno lleva las dos perneras de una pieza: la costura del centro solo se dibuja.
"""

from dataclasses import dataclass

import numpy as np

from .malla import nodo
from .patron import Panel, coser, curva, espejo
from .tela import Tela, colocar, pasar_a

COSIDOS = ("cinturilla", "costado", "puno_fuera", "puno_dentro", "entrepierna")  # tramos que unen los dos paneles
ANCHO = 0.19  # a esta distancia del centro se dan las alturas de la cinturilla
CADERA = -0.366  # altura del patrón a la que acaba la zona de la cadera


@dataclass
class Cintura:
    """La cinturilla en el patrón: su alto y, por delante y por detrás, a qué altura está su borde en el centro y
    cuánto sube hacia los lados."""

    alto: float
    delante: tuple = (-0.012, 0.042)
    detras: tuple = (0.0, 0.030)

    def arriba(self, x, detras=False):
        """Borde de la cinturilla en el plano: más bajo por delante que por detrás."""
        centro, sube = self.detras if detras else self.delante
        return centro + sube * (np.abs(x) / ANCHO) ** 2

    def bajo(self, panel, p):
        """Distancia por debajo de la costura de la cinturilla; negativa dentro de ella."""
        return np.where(panel == "detras", self.arriba(p[:, 0], True), self.arriba(p[:, 0])) - self.alto - p[:, 1]


def partir(linea, y):
    """Corta una línea que baja por una altura: lo de encima y lo de debajo, con el punto en las dos."""
    i = int((linea[:, 1] < y).argmax())
    a, b = linea[i - 1], linea[i]
    corte = a + (b - a) * (y - a[1]) / (b[1] - a[1])
    return np.r_[linea[:i], [corte]], np.r_[[corte], linea[i:]]


def a_lo_ancho(lineas):
    """Función que da los bordes de dentro y de fuera de la pernera a cada altura del patrón."""
    dentro, fuera = (lineas[k][np.argsort(lineas[k][:, 1])].T for k in ("entrepierna", "costado"))
    return lambda y: (np.interp(y, *dentro[::-1]), np.interp(y, *fuera[::-1]))


def coser_perneras(tramos, cintura, ancho, paso, alturas=()):
    """Cose los dos paneles. `tramos` son las líneas de la mitad izquierda, de arriba abajo, con sus puntos.

    `ancho` es la mitad del borde de la cinturilla. `alturas` son (altura, desde qué x, hasta qué x) de otras líneas
    que cruzan cada pernera, como la costura de un puño, y necesitan vértices justo en ellas.
    """
    x = np.linspace(ancho, 0, 12)
    trozo = {k: curva(v, paso) for k, v in {**tramos, "cintura": np.c_[x, cintura.arriba(x)]}.items()}
    trozo["cintura_detras"] = curva(np.c_[x, cintura.arriba(x, True)], tramos=len(trozo["cintura"]) - 1)

    def pliegues(detras):
        x = np.linspace(-ancho - 0.01, ancho + 0.01, round((2 * ancho + 0.02) / paso) + 1)
        lineas = [np.c_[x, cintura.arriba(x, detras) - cintura.alto]]
        for y, desde, hasta in alturas:
            x = np.linspace(desde, hasta, round((hasta - desde) / paso) + 1)
            lineas += [np.c_[x, np.full(len(x), y)], np.c_[-x[::-1], np.full(len(x), y)]]
        return lineas

    def contorno(borde):
        # Contrario al reloj desde el tiro: pernera izquierda y, de vuelta, la derecha.
        medio = [(f"{k}_izq", trozo[k]) for k in ("entrepierna", "puno_dentro") if k in trozo]
        medio += [(f"{k}_izq", trozo[k][::-1]) for k in ("puno", "puno_fuera", "costado", "cinturilla") if k in trozo]
        medio.append((borde + "_izq", trozo[borde]))
        return medio + [(k[:-4] + "_der", espejo(v)) for k, v in reversed(medio)]

    paneles = {
        "delante": Panel(contorno("cintura"), pliegues(False)),
        "detras": Panel(contorno("cintura_detras"), pliegues(True), detras=True),
    }
    costuras = [
        (("delante", f"{k}_{l}"), ("detras", f"{k}_{l}")) for k in COSIDOS if k in trozo for l in ("izq", "der")
    ]
    return coser(paneles, costuras, paso)


def vestir(patron_de, lugar_de, ligar_de, tejido, probador, escala, rigidez, paso, asentar):
    """Lo hace caer primero en una malla basta y luego en una de lado `paso`. `asentar` son las dos últimas tandas.

    `patron_de(paso)` da el patrón, `lugar_de(patron)` dónde empieza cada vértice y `ligar_de(patron)`, lo que lo sujeta.
    Devuelve el patrón fino, su forma y cuánto tira de él cada hueso.
    """
    grueso = patron_de(0.024)
    tela = Tela(grueso, colocar(grueso, lugar_de(grueso), probador.campo), tejido, probador.campo, escala, rigidez)
    ligar = ligar_de(grueso)
    tela.simular(900, 0.001, freno=10, gravedad=0.2, hinchar=True, presion=5, ligar=ligar)
    tela.simular(1500, 0.0015, freno=2, ligar=ligar)
    pesos = probador.bajar_brazos(tela, pasos=20, freno=4, ligar=ligar)
    fino = patron_de(paso)
    tela = Tela(fino, pasar_a(fino, grueso, tela.x), tejido, probador.campo, escala, rigidez)
    ligar = ligar_de(fino)
    tela.simular(300, 0.0004, freno=20, gravedad=0.5, ligar=ligar)
    for pasos, freno in asentar:
        tela.simular(pasos, 0.0006, freno=freno, ligar=ligar)
    return fino, tela.x, pasar_a(fino, grueso, pesos)


def repartir(trozos, material_de, atlas, repetir, sueltas):
    """Los tres nodos. `sueltas` son las piezas añadidas, que van con la cadera, o un diccionario con las de cada uno."""
    if not isinstance(sueltas, dict):
        sueltas = {"cadera": sueltas}

    def zona(trozo):
        centro = trozo.plano.mean(1)
        return np.where(centro[:, 1] > CADERA, "cadera", np.where(centro[:, 0] > 0, "pernera_izq", "pernera_der"))

    for nombre in ("cadera", "pernera_izq", "pernera_der"):
        suyos = [t.solo(zona(t) == nombre) for t in trozos]
        nodo(f"prenda_{nombre}", suyos, material_de, atlas, repetir, sueltas.get(nombre, ()))
