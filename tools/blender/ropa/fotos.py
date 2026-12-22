"""Fotos de prendas extendidas: paso de los píxeles a metros sobre la cama."""

import numpy as np
from cabeza.imagen import muestrear


class Foto:
    """Foto de una prenda extendida en horizontal.

    La inclinación de la cámara sale de la gravedad que el móvil anota en la foto, así que la
    perspectiva se corrige sin necesidad de una regla. Lo único que falta es la escala.
    El plano de la prenda tiene el origen entre los dos puntos `simetria` más altos, la x hacia la
    izquierda de quien la lleva puesta y la y hacia arriba.
    """

    FOCAL = 2795  # 24 mm equivalentes, en píxeles de la foto original
    CENTRO = np.array([1134, 2016])

    def __init__(self, marcas, escala, detras=False):
        x, y, z = marcas["gravedad"]
        abajo = np.array([x, -y, -z])
        self.abajo = abajo / np.linalg.norm(abajo)
        derecha = np.array([1, 0, 0]) - self.abajo[0] * self.abajo
        self.derecha = derecha / np.linalg.norm(derecha)
        self.cerca = np.cross(self.abajo, self.derecha)
        self.escala, self.lado = escala, -1 if detras else 1
        self.giro, self.origen = np.eye(2), np.zeros(2)
        pares = np.array([self.a_plano(par) for par in marcas["simetria"]])
        eje = (pares[:, 1] - pares[:, 0]).sum(0) * self.lado
        eje /= np.linalg.norm(eje)
        self.giro = np.array([eje, [-eje[1], eje[0]]])
        self.origen = self.giro @ pares[0].mean(0)

    def a_plano(self, pixeles):
        rayo = np.c_[(np.asarray(pixeles, float) - self.CENTRO) / self.FOCAL, np.ones(len(pixeles))]
        punto = rayo / (rayo @ self.abajo)[:, None] * self.escala
        plano = np.c_[punto @ self.derecha * self.lado, -punto @ self.cerca]
        return plano @ self.giro.T - self.origen

    def a_pixeles(self, plano):
        plano = (np.asarray(plano) + self.origen) @ self.giro
        punto = (
            self.abajo * self.escala
            + plano[..., :1] * self.lado * self.derecha
            - plano[..., 1:] * self.cerca
        )
        return punto[..., :2] / punto[..., 2:] * self.FOCAL + self.CENTRO

    @staticmethod
    def leer(imagen, pixel):
        return muestrear(imagen, pixel[..., 0], pixel[..., 1])

    def muestrear(self, imagen, plano):
        return self.leer(imagen, self.a_pixeles(plano))


class Calco:
    """Un dibujo de la foto de otra prenda, llevado a esta sin deformarlo: solo cambia de tamaño y de giro."""

    def __init__(self, foto, esquinas, destino):
        """`esquinas` lo encierran, en píxeles de su foto, y `destino` es dónde caen en el patrón de esta."""
        self.foto = foto
        de, a = (np.asarray(p) @ [1, 1j] for p in (foto.a_plano(esquinas), destino))
        suelto = de - de.mean()
        self.giro = (suelto.conj() @ (a - a.mean())) / (np.abs(suelto) ** 2).sum()
        self.salto = a.mean() - self.giro * de.mean()

    def a_plano(self, pixeles):
        p = self.foto.a_plano(pixeles) @ [1, 1j] * self.giro + self.salto
        return np.stack([p.real, p.imag], -1)

    def muestrear(self, imagen, plano):
        p = (plano @ [1, 1j] - self.salto) / self.giro
        return self.foto.muestrear(imagen, np.stack([p.real, p.imag], -1))


def en_metros(marcas, escala):
    """Las marcas de las dos fotos en metros, pasadas a la mitad izquierda de la prenda (+x).

    Las de la foto de detrás llevan `_detras` al final del nombre.
    """
    lineas = {}
    for lado, final in (("delante", ""), ("detras", "_detras")):
        foto = Foto(marcas[lado], escala, lado == "detras")
        for nombre, puntos in marcas[lado].items():
            if nombre not in ("foto", "gravedad", "simetria"):
                lineas[nombre + final] = foto.a_plano(puntos)
                lineas[nombre + final][:, 0] = np.abs(lineas[nombre + final][:, 0])
    return lineas
