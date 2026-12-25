"""Piezas cosidas del corte: sus líneas, de las fotos al patrón, sus pespuntes y la sombra de los cordones."""

import numpy as np
from cabeza.geometria import arbol_de, dibujar, triangular
from cabeza.imagen import a_lineal, a_srgb, desenfocar, guardar

from . import cordones, horma, patron
from .dibujo import apartar, curva
from .horma import COLUMNAS, cerrar
from .montaje import aligerar

MEDIA = COLUMNAS // 2


# --- Líneas ---


def sueltas(lineas):
    """Las bandas llevan dos líneas; las demás piezas, una."""
    for nombre, trozos in lineas.items():
        if isinstance(trozos[0][0], str):
            yield nombre, trozos
        else:
            yield f"{nombre}_del", trozos[0]
            yield f"{nombre}_tras", trozos[1]


def calcar_linea(trozos, vistas, corte):
    piel = horma.arbol(cerrar(corte))
    return np.concatenate([
        cordones.calcar({vista: [[x, y, 0] for x, y in puntos]}, vistas, piel, 0.02) for vista, puntos in trozos
    ])


class Plano:
    """Pasa al patrón, en píxeles, lo que está en la superficie del corte."""

    def __init__(self, z, uv, escala):
        # Lo calcado de la foto se busca en el corte de la foto, que puede no ser el definitivo.
        self.lineas, self.uv, self.escala = z.lineas, uv, escala
        self.corte = cerrar(getattr(z, "calco", z.corte))

    def linea(self, nombre, lado=None, suave=0.0):
        """`lado` dice en qué mitad del patrón cae lo que está en el talón, por donde está abierto."""
        p = self.lineas[nombre] if isinstance(nombre, str) else nombre
        columnas = {None: slice(None), "ext": slice(0, MEDIA + 1), "int": slice(MEDIA, None)}[lado]
        corte = self.corte[:, columnas]
        return curva(patron.sitio_en_el_patron(p, corte, self.uv[:, columnas]), suave=suave)

    def orilla(self, fila, desde, hasta, vuela):
        """Borde del corte entre dos columnas, corrido hacia fuera (o hacia dentro, si es negativo) unos milímetros."""
        j = np.arange(desde, hasta + 1) if hasta >= desde else np.arange(desde, hasta - 1, -1)
        borde, vecina = self.uv[fila, j], self.uv[fila - 3 if fila else 3, j]
        fuera = (borde - vecina) / np.linalg.norm(borde - vecina, axis=1, keepdims=True)
        return borde + fuera * vuela * self.escala

    def atras(self, columna, vuela):
        """La costura de atrás, de abajo arriba, corrida hacia fuera."""
        vecina = self.uv[:, columna + (2 if columna == 0 else -2)]
        fuera = self.uv[:, columna] - vecina
        return self.uv[:, columna] + fuera / np.linalg.norm(fuera, axis=1, keepdims=True) * vuela * self.escala

    def columna(self, fila, punto):
        return int(np.linalg.norm(self.uv[fila] - punto, axis=1).argmin())


def coser_borde(papel, linea, dentro, hilo, donde, dobles=0.0):
    """Pespunte paralelo al canto de una pieza, por el lado de la pieza."""
    papel.coser(apartar(linea, dentro * papel.escala), a_lineal(np.array(hilo)), donde=donde)
    if dobles:
        papel.coser(apartar(linea, (dentro + np.sign(dentro) * dobles) * papel.escala), a_lineal(np.array(hilo)), donde=donde)


# --- Sombras ---


def a_los_cordones(z):
    ejes = np.concatenate([tubo[:, :-1].mean(1) for tubo, _ in z.cordones])
    return arbol_de(ejes.tolist())


def tapado(lejos, fuerza=0.5):
    """Lo que tapa un cordón a esos metros de su eje."""
    return 1 - fuerza * np.exp(-np.maximum(lejos - 0.0024, 0) / 0.0022)


def sombra_de_los_cordones(z, uv):
    """Sombra de contacto sobre el corte, a la cuarta parte de resolución."""
    lado, cordon = patron.LADO // 4, a_los_cordones(z)
    p = cerrar(z.puesto)
    t = triangular(horma.rejilla(*p.shape[:2]))
    cual, pesos, _ = dibujar(uv.reshape(-1, 2) / 4, np.zeros(p[..., 0].size), t, lado, lado)
    sombra = np.ones((lado, lado, 1), np.float32)
    for i, j in zip(*np.nonzero(cual >= 0)):
        lejos = cordon.find((p.reshape(-1, 3)[t[cual[i, j]]] * pesos[i, j][:, None]).sum(0))[2]
        if lejos < 0.014:
            sombra[i, j] = tapado(lejos)
    return patron.ampliar(desenfocar(sombra, 1))


def guardar_textura(papel, carpeta):
    escala = np.where(np.arange(patron.LADO) < patron.ORIGEN_M[0] - 4, papel.escala, patron.ESCALA_M)[:, None]
    guardar(a_srgb(papel.color), carpeta / "zapatilla.jpg")
    guardar(patron.relieve(papel.alto, escala), carpeta / "zapatilla-relieve.jpg")
    media = papel.rugosidad.reshape(patron.LADO // 4, 4, patron.LADO // 4, 4).mean((1, 3))
    guardar(np.repeat(media[..., None], 3, 2), carpeta / "zapatilla-rugosidad.jpg")
    aligerar(carpeta / "zapatilla.jpg", 74), aligerar(carpeta / "zapatilla-relieve.jpg", 62)
