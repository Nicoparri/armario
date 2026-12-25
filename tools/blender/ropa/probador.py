"""El maniquí mientras se le viste: la ropa se cose con los brazos abiertos y cae con ellos al bajarlos."""

import numpy as np
from cabeza.geometria import arbol_de, escalon, normales
from esqueleto import CUAL, NOMBRES, PADRES, abrir_brazos, desde, mover

from .colision import Campo, horma_de, soldar, tapar
from .tela import aristas_de

TRAMOS = 20  # paradas de los brazos al bajar
VECINOS = 24  # puntos de la piel a los que sigue cada uno de la tela
MEZCLA = 0.03  # metros de tela en los que se funden los pesos de unos huesos con los de otros
CRUCE = 0.12  # y a cada lado del centro, en los que un bajo pasa de seguir una pierna a seguir la otra
SEPARADO, VUELO = (0.01, 0.03), 0.06  # lo que se separa del pantalón un bajo suelto, y la tela en la que se funde
SUELTA, HOLGURA = 0.775, 0.003  # altura hasta la que llega el tope, por debajo de todos los bajos, y lo que se aparta de él
CINTURA = 1.020  # por encima el tope está tapado: se mira el lugar que hay a esta altura
# Lo que la tela no acompaña de cada hueso, y con cuál va: el cuello de la prenda descansa en los hombros y no
# gira con la cabeza, y los puños no se doblan con la mano ni con el pie.
SUELTOS = [("cabeza", "columna_3", 1.0), ("cuello", "columna_3", 0.7)]
SUELTOS += [(f"{fin}_{lado}", f"{hueso}_{lado}", 1.0) for fin, hueso in (("mano", "antebrazo"), ("pie", "pierna"))
            for lado in ("izq", "der")]


def descendientes(hueso):
    """El hueso y los que cuelgan de él."""
    suyos = [CUAL[hueso]]
    for i, padre in enumerate(PADRES):
        if padre in suyos:
            suyos.append(i)
    return suyos


def colgar_de_las_dos(x, pesos, cruce=CRUCE):
    """El bajo de lo que cae por encima del pantalón cuelga de las dos piernas.

    Si cada mitad siguiera solo a la suya, al adelantar un pie se partiría por el centro.
    """
    pesos, parte = pesos.copy(), escalon(x[:, 0], -cruce, cruce)
    for hueso in ("muslo", "pierna"):
        izq, der = CUAL[f"{hueso}_izq"], CUAL[f"{hueso}_der"]
        las_dos = pesos[:, izq] + pesos[:, der]
        pesos[:, izq], pesos[:, der] = las_dos * parte, las_dos * (1 - parte)
    return pesos


def fundir(x, caras, pesos, radio):
    """Mezcla los pesos de cada punto con los de la tela que tiene a menos de un radio."""
    a, b = aristas_de(caras)[0].T
    veces, usados = np.bincount(np.r_[a, b], minlength=len(x))[:, None], np.flatnonzero(pesos.any(0))
    parte = pesos[:, usados]
    for _ in range(round(2 * (radio / np.linalg.norm(x[a] - x[b], axis=1).mean()) ** 2)):
        suma = np.zeros_like(parte)
        np.add.at(suma, a, parte[b])
        np.add.at(suma, b, parte[a])
        parte = (parte + suma / veces) / 2
    fundidos = np.zeros_like(pesos)
    fundidos[:, usados] = parte
    return fundidos


class Probador:
    """El cuerpo y las prendas que ya lleva: lo que la nueva no puede atravesar.

    `calzado` son los modelos que se llevarán con ella: chocan, pero la tela no se mueve con ellos. `tope` es la
    prenda de la que no puede salirse por encima de los bajos de la ropa que se cosió sobre esa otra.
    """

    def __init__(self, muneco, debajo=(), calzado=(), tope=None):
        self.muneco, self.vestidas = muneco, debajo
        self.debajo = [Campo(*tapar(*soldar(otro.v, otro.t))) for otro in debajo]
        if calzado:
            self.debajo.append(Campo(*horma_de(calzado)))
        self.tope = Campo(*tapar(*soldar(tope.v, tope.t))) if tope else None
        self.abrir(1)

    def abrir(self, cuanto):
        """Coloca los brazos: 1 es la pose de coser y 0, la de reposo."""
        giros = abrir_brazos(self.muneco.donde, cuanto)
        v, self.matrices = self.muneco.posar(giros)
        self.campo = Campo(v, self.muneco.t)
        for otro in self.debajo:
            self.campo.unir(otro)
        # Lo que hay debajo de la tela, para saber a qué huesos sigue: la piel y también la ropa que ya lleva.
        capas = [(v, self.muneco)] + [(otro.posar(giros)[0], otro) for otro in self.vestidas]
        self.v, self.pesos_debajo = np.concatenate([v for v, _ in capas]), np.concatenate([m.pesos for _, m in capas])
        self.de_ropa = np.arange(len(self.v)) >= len(v)
        self.n = np.concatenate([normales(v, m.t) for v, m in capas])

    def cenir(self, x, holgura=HOLGURA):
        """Mete dentro del tope lo que se salga. Por debajo de los bajos la ropa se va soltando poco a poco."""
        if self.tope:
            altos = np.flatnonzero(x[:, 2] > SUELTA - 0.1)
            d, n = self.tope(np.c_[x[altos, :2], np.minimum(x[altos, 2], CINTURA)])
            n = n * [1, 1, 0]
            sobra = d + holgura - np.maximum(SUELTA - x[altos, 2], 0) * 0.5
            x[altos] -= np.maximum(sobra, 0)[:, None] * n
        return x

    def lugar(self, hueso):
        """Dónde está ahora la articulación de un hueso."""
        matriz = self.matrices[CUAL[hueso]]
        return matriz[:, :3] @ self.muneco.donde[CUAL[hueso]] + matriz[:, 3]

    def pesos(self, x, caras):
        """Cuánto tira cada hueso de cada punto de la tela: lo mismo que de la piel o la ropa que tiene debajo."""
        n, arbol = normales(x, caras), arbol_de(self.v)
        pesos, sobre_ropa = np.empty((len(x), len(NOMBRES))), np.empty((len(x), 1))
        for tanda in np.array_split(np.arange(len(x)), len(x) // 4000 + 1):
            cerca = [arbol.find_n(p, VECINOS) for p in x[tanda]]
            quien, lejos = np.array([[(i, d) for _, i, d in fila] for fila in cerca]).transpose(2, 0, 1)
            quien = quien.astype(int)
            cuanto = np.exp(-(((lejos - lejos[:, :1]) / (0.006 + 0.5 * lejos[:, :1])) ** 2))
            # La que mira hacia el mismo lado: entre las piernas, la más cercana puede ser la del otro muslo.
            cuanto *= np.clip((self.n[quien] * n[tanda, None]).sum(-1), 0.01, 1)
            cuanto /= cuanto.sum(1, keepdims=True)
            pesos[tanda] = np.einsum("ij,ijk->ik", cuanto, self.pesos_debajo[quien])
            sobre_ropa[tanda, 0] = (cuanto * self.de_ropa[quien]).sum(1)
        for hueso, otro, parte in SUELTOS:
            for i in descendientes(hueso):
                pesos[:, CUAL[otro]] += parte * pesos[:, i]
                pesos[:, i] *= 1 - parte

        fundidos = fundir(x, caras, pesos, MEZCLA)
        # Los de otra prenda ya vienen fundidos: si las dos tiran igual, no se atraviesan al moverse.
        return fundidos + (pesos - fundidos) * sobre_ropa

    def soltar(self, x, caras, pesos):
        """Iguala lo que tiran los huesos de un bajo que cuelga lejos del pantalón.

        Por el centro lo más cercano pasa de golpe de ser un muslo a ser la ingle: al adelantar un pie haría un pico.
        """
        if not self.vestidas:
            return pesos
        piernas = [CUAL[f"{hueso}_{lado}"] for hueso in ("muslo", "pierna") for lado in ("izq", "der")]
        cuelga = escalon(self.campo(x)[0], *SEPARADO) * escalon(pesos[:, piernas].sum(1), 0, 0.2)
        return pesos + (fundir(x, caras, pesos, VUELO) - pesos) * cuelga[:, None]

    def bajar_brazos(self, tela, pasos=60, dt=0.0015, cruce=CRUCE, **tanda):
        """Los baja hasta el reposo. La tela va con sus huesos y a cada poco se vuelve a asentar.

        Devuelve cuánto tira cada hueso de cada punto de la tela.
        """
        pesos = self.pesos(tela.x, tela.caras)
        for cuanto in np.linspace(1, 0, TRAMOS + 1)[1:]:
            antes = self.matrices
            self.abrir(cuanto)
            tela.x, tela.campo = mover(tela.x, pesos, desde(antes, self.matrices)), self.campo
            tela.simular(pasos, dt, **tanda)
        return colgar_de_las_dos(tela.x, pesos, cruce) if self.vestidas else pesos
