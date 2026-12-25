"""Lo que comparten todas las sudaderas: el patrón, cómo se cose sobre el cuerpo, cómo cae y la capucha.

Cada una es una `Hechura`: medio patrón en metros, con el cero a la altura del cuello en el hombro. Sus proporciones son
las de las fotos, pero las mangas salen dobladas en unas y cortadas en otras: no se pueden calcar. Van algo más cortas
que las de verdad: con todo su largo, la tela se enrolla encima del puño.
"""

from dataclasses import dataclass, field
from itertools import chain, repeat

import numpy as np
from cabeza.geometria import escalon, normales
from mathutils.bvhtree import BVHTree

from .chandal import a_plomo
from .patron import Panel, Patron, coser, curva, dentro, distancia_a, espejo
from .tela import Tejido, Tela, colocar, pasar_a, sobre

# Un lado de la capucha, x hacia la espalda desde el borde de la cara.
CUELLO_CAPUCHA = [(0.0, 0.0), (0.06, -0.012), (0.13, -0.016), (0.20, -0.006), (0.236, 0.010)]
NUCA = [
    (0.236, 0.010), (0.245, 0.06), (0.249, 0.13), (0.243, 0.20),
    (0.217, 0.268), (0.168, 0.315), (0.10, 0.338), (0.03, 0.345),
]
CARA = [(0.03, 0.345), (0.016, 0.25), (0.006, 0.12), (0.0, 0.03)]
TIRA = 0.060  # mitad del ancho de la tira central
JARETA = 0.024  # ancho del dobladillo del borde de la cara
# Por dónde pasa la mano que baja la capucha, en y y z.
CAMINO = [(-0.11, 1.80), (-0.02, 1.835), (0.12, 1.79), (0.24, 1.66), (0.23, 1.55), (0.19, 1.47), (0.15, 1.475)]
AGARRE, ABERTURA = 0.23, 0.135  # largo de borde que coge a cada lado y radio con el que lo abre

CAPUCHA = ("capucha_izq", "capucha_der", "capucha_centro")
LADOS = ("izq", "der")
RAJA = 0.0004  # mitad del ancho en el patrón del corte de una abertura: lo justo para que sus bordes sean dos


def largo(puntos):
    return float(np.linalg.norm(np.diff(curva(puntos, 0.002), axis=0), axis=1).sum())


@dataclass
class Hechura:
    """Los contornos van de abajo arriba y de fuera adentro; la manga, abierta, con x hacia la espalda desde su línea de arriba."""

    cuello: tuple = (0.118, 0.0)
    punta: tuple = (0.255, -0.058)
    axila: tuple = (0.2925, -0.305)
    sisa: tuple = ((0.264, -0.272), (0.246, -0.21), (0.243, -0.14))  # entre la axila y la punta del hombro
    escote: tuple = ((0.112, -0.045), (0.085, -0.082), (0.045, -0.101), (0.0, -0.105))  # desde el cuello
    escote_detras: tuple = ((0.095, -0.013), (0.05, -0.021), (0.0, -0.023))
    union: float = -0.640  # costura de la tira de abajo
    bajo: float = -0.705  # y su borde
    costado: tuple = ((0.282, -0.640), (0.290, -0.50))  # hasta la axila
    canale: float = 0.258  # mitad del ancho de la tira de abajo
    copa: tuple = ((0.205, -0.140), (0.150, -0.118), (0.085, -0.048), (0.035, -0.007), (0.0, 0.0))
    bajo_manga: tuple = ((0.122, -0.445), (0.165, -0.300), (0.205, -0.140))
    union_puno: float = -0.445
    puno: float = -0.510
    ancho_puno: float = 0.088
    capucha: bool = False
    raja: float = None  # altura hasta la que baja la abertura del cuello. Se simula cerrada
    lineas: dict = field(default_factory=dict)  # alturas de cada panel que necesitan aristas: costuras entre colores
    tejido: Tejido = field(default_factory=lambda: Tejido(peso=0.32, estirado=900, doblez=1.6e-5, roce=0.3, grosor=0.005))
    # En el maniquí.
    altura: float = 1.485  # a la que cae el cero del patrón
    borde: float = 0.816  # la del borde de abajo
    brazo: tuple = (0.55, -0.835)  # hacia dónde baja, en x y z
    encoge: float = 0.8  # las mangas empiezan estrechas para no montarse sobre los costados
    final: float = 0.042  # de la muñeca al borde del puño: más cerca, su lado de abajo taparía el reloj

    def __post_init__(self):
        self.contorno_sisa = [self.axila, *self.sisa, self.punta]
        self.contorno_escote = [self.cuello, *self.escote]
        self.contorno_escote_detras = [self.cuello, *self.escote_detras]
        self.contorno_costado = [*self.costado, self.axila]

    # --- El patrón

    def _torso(self, paso, abierta):
        """Delante y detrás, con su tira de abajo."""
        escote, detras_ = self.contorno_escote, self.contorno_escote_detras
        n = {k: max(2, round(largo(v) / paso)) for k, v in {
            "union": [(0, 0), (self.costado[0][0], 0)], "costado": self.contorno_costado, "sisa": self.contorno_sisa,
            "hombro": [self.cuello, self.punta], "escote": escote, "lado": [(0, 0), (0, self.union - self.bajo)],
        }.items()}
        # El escote de detrás se parte donde se cosen los lados de la capucha y la tira.
        detras = curva(detras_, 0.001)
        resto = largo(detras_) - TIRA
        corte = int(round(resto / largo(detras_) * (len(detras) - 1)))
        delante = [("escote", curva(escote, tramos=n["escote"]))]
        if abierta and self.raja:
            delante[0][1][-1, 0] = RAJA
            abajo = np.array([RAJA, self.raja + 0.004])
            delante += [
                ("raja", curva([delante[0][1][-1], abajo], paso)), ("fondo", np.array([abajo, (0.0, self.raja)])),
            ]
        escotes = {
            "delante": delante,
            "detras": [
                ("escote", curva(detras[: corte + 1], tramos=max(2, round(resto / paso)))),
                ("escote_centro", curva(detras[corte:], tramos=max(2, round(TIRA / paso)))),
            ],
        }
        paneles = {}
        for nombre, escote in escotes.items():
            medio = [
                ("union", curva([(0, self.union), self.costado[0]], tramos=n["union"])),
                ("costado", curva(self.contorno_costado, tramos=n["costado"])),
                ("sisa", curva(self.contorno_sisa, tramos=n["sisa"])),
                ("hombro", curva([self.punta, self.cuello], tramos=n["hombro"])), *escote,
            ]
            tira = [
                ("bajo", curva([(0, self.bajo), (self.canale, self.bajo)], tramos=n["union"])),
                ("lado", curva([(self.canale, self.bajo), (self.canale, self.union)], tramos=n["lado"])),
                ("union", curva([(self.canale, self.union), (0, self.union)], tramos=n["union"])),
            ]
            for panel, mitad in ((nombre, medio), (f"canale_{nombre}", tira)):
                contorno = [(f"{k}_izq", v) for k, v in mitad] + [(f"{k}_der", espejo(v)) for k, v in reversed(mitad)]
                paneles[panel] = Panel(contorno, self._pliegues(panel, paso), detras=nombre == "detras")
        return paneles, n

    def _pliegues(self, panel, paso):
        """Las líneas de lado a lado que un panel necesita como aristas."""
        x = np.linspace(-0.35, 0.35, round(0.7 / paso) + 1)
        return [np.c_[x, np.full(len(x), y)] for y in self.lineas.get(panel, ())]

    def _manga(self, paso, n, detras):
        bajo = curva(self.bajo_manga, paso)
        copa = curva(self.copa, tramos=n["sisa"])
        ancho = self.bajo_manga[0][0]
        union = curva([(-ancho, self.union_puno), (ancho, self.union_puno)], paso)
        contorno = [
            ("union", union), ("bajo_detras", bajo), ("copa_detras", copa), ("copa_delante", espejo(copa)),
            ("bajo_delante", espejo(bajo)),
        ]
        puno = self.ancho_puno
        lado = curva([(puno, self.puno), (puno, self.union_puno)], paso)
        tira = [
            ("bajo", curva([(-puno, self.puno), (puno, self.puno)], tramos=len(union) - 1)), ("lado_detras", lado),
            ("union", curva([(puno, self.union_puno), (-puno, self.union_puno)], tramos=len(union) - 1)),
            ("lado_delante", espejo(lado)),
        ]
        return Panel(contorno, self._pliegues("manga", paso), detras=detras), Panel(tira, detras=detras)

    def _capucha(self, paso, torso):
        """Dos lados y una tira en medio, que va de la nuca a la frente."""
        delante, detras = (len(dict(torso[k].contorno)["escote_izq"]) - 1 for k in ("delante", "detras"))
        centro = len(dict(torso["detras"].contorno)["escote_centro_izq"]) - 1
        # El borde del cuello se reparte como el escote al que va cosido.
        cuello, de_delante = curva(CUELLO_CAPUCHA, 0.001), largo(self.contorno_escote)
        corte = round((len(cuello) - 1) * de_delante / (de_delante + largo(self.contorno_escote_detras) - TIRA))
        nuca = curva(NUCA, paso)
        alto = largo(NUCA)
        subida = np.linspace(0, alto, len(nuca))
        lado = [
            ("cuello_delante", curva(cuello[: corte + 1], tramos=delante)),
            ("cuello_detras", curva(cuello[corte:], tramos=detras)),
            ("nuca", nuca), ("cara", curva(CARA, paso)), ("cruce", curva([CARA[-1], (0.0, 0.0)], tramos=2)),
        ]
        tira = [
            ("cuello_izq", curva([(0, 0), (TIRA, 0)], tramos=centro)),
            ("nuca_izq", np.c_[np.full(len(nuca), TIRA), subida]),
            ("cara_izq", curva([(TIRA, alto), (0, alto)], tramos=max(2, round(TIRA / paso)))),
        ]
        tira += [(f"{k[:-4]}_der", espejo(v)) for k, v in reversed(tira)]
        return {
            "capucha_izq": Panel(lado), "capucha_der": Panel(lado, detras=True),
            "capucha_centro": Panel(tira, detras=True),
        }

    def patron(self, _, paso, entera=True):
        """Los paneles cosidos. Las tiras de abajo y de los puños van recogidas.

        Sin `entera`, como se simula al principio: sin capucha y con la abertura del cuello cerrada.
        """
        paneles, n = self._torso(paso, entera)
        costuras = []
        for lado in LADOS:
            al_reves = lado == "izq"
            costuras += [(("delante", f"{k}_{lado}"), ("detras", f"{k}_{lado}")) for k in ("costado", "hombro")]
            costuras.append((("canale_delante", f"lado_{lado}"), ("canale_detras", f"lado_{lado}")))
            costuras += [((p, f"union_{lado}"), (f"canale_{p}", f"union_{lado}"), True) for p in ("delante", "detras")]
            manga, puno = f"manga_{lado}", f"puno_{lado}"
            paneles[manga], paneles[puno] = self._manga(paso, n, detras=lado == "der")
            costuras += [
                (("delante", f"sisa_{lado}"), (manga, "copa_delante"), al_reves),
                (("detras", f"sisa_{lado}"), (manga, "copa_detras"), not al_reves),
                ((manga, "bajo_delante"), (manga, "bajo_detras"), True), ((manga, "union"), (puno, "union"), True),
                ((puno, "lado_delante"), (puno, "lado_detras"), True),
            ]
        if self.capucha and entera:
            paneles |= self._capucha(paso, paneles)
            for lado in LADOS:
                suya, al_reves = f"capucha_{lado}", lado == "izq"
                costuras += [
                    (("delante", f"escote_{lado}"), (suya, "cuello_delante"), al_reves),
                    (("detras", f"escote_{lado}"), (suya, "cuello_detras"), not al_reves),
                    (("detras", f"escote_centro_{lado}"), ("capucha_centro", f"cuello_{lado}"), True),
                    ((suya, "nuca"), ("capucha_centro", f"nuca_{lado}"), lado == "der"),
                ]
            costuras.append((("capucha_izq", "cruce"), ("capucha_der", "cruce")))
        cosido = coser(paneles, costuras, paso)
        sueltos = ("cruce", "fondo_izq", "fondo_der")
        cosido.guias = tuple(quien for (_, tramo), quien in cosido.tramos.items() if tramo not in sueltos)
        cosido.guias += tuple(self._dentro(cosido))
        return cosido

    def _dentro(self, cosido):
        """Los vértices de cada una de las `lineas`, en orden: también son costuras, aunque no unan dos paneles."""
        if not self.lineas:
            return
        plano, panel = cosido.por_vertice()
        for nombre, alturas in self.lineas.items():
            for suyo in (f"{nombre}_{lado}" for lado in LADOS) if nombre == "manga" else (nombre,):
                for y in alturas:
                    quien = np.flatnonzero((panel == suyo) & (np.abs(plano[:, 1] - y) < 1e-6))
                    yield quien[np.argsort(plano[quien, 0])]

    # --- Sobre el cuerpo

    def en_brazo(self, p):
        """Lugar (x, z) de los puntos de la manga izquierda, plana y a lo largo del brazo."""
        baja, ancho = -p[:, 1], np.abs(p[:, 0])
        return np.c_[
            self.punta[0] + baja * self.brazo[0] + ancho * self.encoge * self.brazo[1],
            self.altura + self.punta[1] + baja * self.brazo[1] - ancho * self.encoge * self.brazo[0],
        ]

    def tumbar(self, cosido):
        """Lugar (x, z) de cada vértice con la prenda plana sobre el cuerpo y si va delante o detrás."""
        plano, panel = cosido.por_vertice()
        lugar, signo = plano * [0.94, 1] + [0, self.altura], np.zeros(len(plano))
        for nombre in np.unique(panel):
            suyos = panel == nombre
            if nombre.startswith(("manga", "puno")):
                lado = 1 if nombre.endswith("izq") else -1
                lugar[suyos] = self.en_brazo(plano[suyos]) * [lado, 1]
                signo[suyos] = np.clip(plano[suyos, 0] / 0.02, -1, 1)
            else:
                signo[suyos] = -1 if nombre.endswith("delante") else 1
        # Las costuras de los lados van en el plano medio.
        for (nombre, tramo), quien in cosido.tramos.items():
            if tramo.startswith(("costado", "hombro", "lado", "sisa")) and not nombre.startswith("puno"):
                signo[quien] = 0
        return lugar, signo

    def rigidez(self, panel, p):
        """El canalé cede a lo ancho y es más grueso; la capucha es doble y su borde, aún más tieso.

        Las mangas se doblan peor y se estiran mejor: así caen en pliegues anchos y no en rollos.
        """
        canale = np.char.startswith(panel.astype(str), "canale") | np.char.startswith(panel.astype(str), "puno")
        manga, cuerpo = np.char.startswith(panel.astype(str), "manga"), np.isin(panel, ("delante", "detras"))
        estira = np.select([canale, manga], [0.5, 0.13], 1.0)
        dobla = np.select([canale, manga, np.isin(panel, CAPUCHA)], [6.0, 3.5, 2.0], 1.0)
        # Junto al canalé de abajo la costura es gruesa y la tela no puede arrugarse en pequeño.
        dobla = dobla + np.where(cuerpo, 2 * np.exp(-np.maximum(p[:, 1] - self.union, 0) / 0.025), 0)
        return estira, np.where(al_borde(panel, p) < JARETA, 4.0, dobla)

    def sujetar(self, cosido, probador):
        """Los elásticos no resbalan: la tira de abajo se queda en la cadera y los puños, en la muñeca."""
        alto = cosido.por_vertice()[0][:, 1]
        fijos = []
        for tira, arriba, abajo, borde in (
            ("canale", self.union, self.bajo, self.borde), ("puno", self.union_puno, self.puno, self.final),
        ):
            for cual in ("delante", "detras") if tira == "canale" else LADOS:
                suyos = np.unique(cosido.caras[cosido.panel == f"{tira}_{cual}"])
                fijos.append((suyos, cual, borde + np.clip(alto[suyos], abajo, arriba) - abajo))

        def ligar(x):
            for quien, cual, cuanto in fijos:
                origen, eje = np.zeros(3), np.array([0.0, 0, 1])
                if cual in LADOS:
                    origen = probador.lugar(f"mano_{cual}")
                    eje = probador.lugar(f"antebrazo_{cual}") - origen
                    eje /= np.linalg.norm(eje)
                x[quien] += 0.03 * (cuanto - (x[quien] - origen) @ eje)[:, None] * eje

        return ligar

    def vestir(self, probador, paso=0.022):
        """La sudadera sin capucha, puesta sobre el cuerpo."""
        cosido = self.patron(None, paso, entera=False)
        lugar, signo = self.tumbar(cosido)
        x = colocar(cosido, lugar, probador.campo, signo)
        tela = Tela(cosido, x, self.tejido, probador.campo, rigidez=self.rigidez)
        ligar = self.sujetar(cosido, probador)
        tela.simular(1000, 0.001, freno=10, gravedad=0.2, hinchar=True, presion=12, velocidad=1.0, ligar=ligar)
        tela.simular(900, 0.0015, freno=3, ligar=ligar)
        return cosido, tela.x

    def levantar(self, cosido, x):
        """Da lugar a los puntos de la capucha: subida alrededor de la cabeza y cosida al escote."""
        plano, panel = cosido.por_vertice()
        borde = {}
        for lado, signo in (("izq", 1), ("der", -1)):
            suya = f"capucha_{lado}"
            cuello = np.r_[cosido.tramos[suya, "cuello_delante"], cosido.tramos[suya, "cuello_detras"][1:]]
            abajo = curva(CUELLO_CAPUCHA, 0.002)
            sitio = np.linspace(0, 1, len(cuello)) * abajo[-1, 0]

            def subir(p, signo=signo, cuello=cuello, sitio=sitio, abajo=abajo):
                pegado = np.stack([np.interp(p[:, 0], sitio, x[cuello, i]) for i in range(3)], 1)
                alto = p[:, 1] - np.interp(p[:, 0], abajo[:, 0], abajo[:, 1])
                libre = np.c_[
                    np.full(len(p), signo * 0.105), p[:, 0] * 0.9 - 0.13, np.full(len(p), self.altura - 0.03),
                ]
                suelto = escalon(alto, 0, 0.15)[:, None]
                return pegado * (1 - suelto) + libre * suelto + [0, 0, 1] * alto[:, None]

            suyos = (panel == suya) & np.isnan(x[:, 0])
            x[suyos] = subir(plano[suyos])
            borde[lado] = subir(curva(NUCA, 0.004))
        suyos = (panel == "capucha_centro") & np.isnan(x[:, 0])
        recorrido = np.linspace(0, largo(NUCA), len(borde["izq"]))
        izq, der = (
            np.stack([np.interp(plano[suyos, 1], recorrido, b[:, i]) for i in range(3)], 1) for b in borde.values()
        )
        parte = (plano[suyos, :1] / TIRA + 1) / 2
        x[suyos] = der + (izq - der) * parte
        return x

    def encapuchar(self, basta, x, probador, paso=0.016):
        """Cose la capucha, la baja y la deja caer; después bajan los brazos."""
        cosido = self.patron(None, paso)
        tela = Tela(
            cosido, self.levantar(cosido, pasar_a(cosido, basta, x)), self.tejido, probador.campo, rigidez=self.rigidez,
        )
        sujeta = self.sujetar(cosido, probador)
        tela.simular(300, 0.001, freno=10, gravedad=0.3, ligar=sujeta)
        baja, iguala = bajar(cosido, 1400), igualar(cosido)

        def ligar(x):
            sujeta(x)
            baja(x)
            iguala(x)

        # Un poco de aire dentro: sin él, según cómo roce la cara al bajar, hace un bulto a cada lado del cuello.
        tela.simular(1400, 0.001, freno=3, ligar=ligar, presion=10)
        tela.simular(600, 0.0015, freno=3, gravedad=2, ligar=ligar, presion=10).simular(800, 0.0015, freno=3, ligar=ligar)
        pesos = probador.bajar_brazos(tela, freno=4, ligar=ligar)
        tela.simular(800, 0.0015, freno=3, ligar=ligar)
        return cosido, tela.x, pesos

    def bajar_brazos(self, basta, x, probador, paso=0.016):
        """Lo mismo sin capucha: solo bajan los brazos."""
        cosido = self.patron(None, paso, entera=False)
        tela = Tela(cosido, pasar_a(cosido, basta, x), self.tejido, probador.campo, rigidez=self.rigidez)
        ligar = self.sujetar(cosido, probador)
        tela.simular(600, 0.001, freno=6, gravedad=0.6, ligar=ligar)
        pesos = probador.bajar_brazos(tela, freno=4, ligar=ligar)
        tela.simular(900, 0.0015, freno=3, ligar=ligar)
        return cosido, tela.x, pesos

    def simular(self, _, probador, paso=0.009):
        puesta = self.vestir(probador)
        basta, x, pesos = (self.encapuchar if self.capucha else self.bajar_brazos)(*puesta, probador)
        fino = self.patron(None, paso, entera=self.capucha)
        tela = Tela(fino, pasar_a(fino, basta, x), self.tejido, probador.campo, rigidez=self.rigidez)
        sujeta, baja = self.sujetar(fino, probador), bajar(fino) if self.capucha else None

        def ligar(x):
            sujeta(x)
            if baja:
                baja(x)

        tela.simular(300, 0.0004, freno=20, gravedad=0.5, ligar=ligar)
        tela.simular(1300, 0.0007, freno=2, ligar=ligar).simular(400, 0.0007, freno=15, ligar=ligar)
        return fino, tela.x, pasar_a(fino, basta, pesos)


def al_borde(panel, p):
    """Distancia de cada punto al borde de la cara de la capucha; lejos si es de otro panel."""
    cara = np.array(CARA[::-1])
    lejos = np.where(np.isin(panel, CAPUCHA[:2]), p[:, 0] - np.interp(p[:, 1], cara[:, 1], cara[:, 0]), np.inf)
    return np.where(panel == "capucha_centro", largo(NUCA) - p[:, 1], lejos)


def bajar(cosido, pasos=0):
    """Las manos que quitan la capucha: llevan su borde por encima de la cabeza y lo dejan a la espalda.

    Sin `pasos`, el borde ya está abajo y solo se queda donde estaba.
    """
    plano, panel = cosido.por_vertice()
    # Lo que se aleja cada punto del centro del borde, a lo largo de él.
    alto = TIRA + CARA[0][1] - plano[:, 1]
    lejos = np.where(panel == "capucha_centro", plano[:, 0], np.where(panel == "capucha_der", -alto, alto))
    mano = np.flatnonzero((al_borde(panel, plano) < 0.004) & (np.abs(lejos) < AGARRE))
    lejos = lejos[mano]
    giro, fuerza = lejos / ABERTURA, 1 - escalon(np.abs(lejos), 0.3 * AGARRE, AGARRE)[:, None]
    arco = ABERTURA * np.stack([np.sin(giro), np.cos(giro) - 1, 0.18 * (1 - np.cos(giro))], 1)
    camino = chain(curva(CAMINO, tramos=pasos), repeat(CAMINO[-1])) if pasos else repeat(CAMINO[-1])

    def ligar(x):
        x[mano] += 0.08 * fuerza * (arco + [0, *next(camino)] - x[mano])

    return ligar


def igualar(cosido):
    """Hace que los dos lados caigan igual: sin esto la capucha se arruga al azar por uno de ellos."""
    plano, panel = cosido.por_vertice()
    otro = np.array([k[:-3] + {"izq": "der", "der": "izq"}.get(k[-3:], k[-3:]) for k in panel])
    suelto = np.isin(np.char.partition(panel.astype(str), "_")[:, 0], ("manga", "puno")) | np.isin(panel, CAPUCHA[:2])
    clave = [(k, *np.round(p * 2e4).astype(int)) for k, p in zip(panel, plano + 0.0)]
    lugar = {k: i for i, k in enumerate(clave)}
    reflejo = np.where(suelto[:, None], plano, plano * [-1, 1]) + 0.0
    # Los de la costura de delante solo están en un lado: son su propia pareja.
    pareja = np.array([
        lugar.get((k, *np.round(p * 2e4).astype(int)), i) for i, (k, p) in enumerate(zip(otro, reflejo))
    ])

    def ligar(x):
        x[:] = (x + x[pareja] * [-1, 1, 1]) / 2

    return ligar


# --- Lo que se cose encima


def bolsillo(tejida, x, contorno, paso):
    """El bolsillo canguro: una pieza sobre el delantero, cosida salvo por las dos bocas.

    `contorno` es su mitad: centro y esquina de arriba, final de la boca y lado hasta la costura de abajo. Devuelve
    sus puntos, sus caras y su lugar en el plano.
    """
    arriba, boca, lado = contorno[:2], contorno[1:3], curva(contorno[2:], paso)
    union = contorno[-1, 1]
    medio = [("lado", lado[::-1]), ("boca", curva(boca, paso)[::-1]), ("arriba", curva(arriba, paso)[::-1])]
    bajo = curva([-lado[-1] * [1, -1], lado[-1]], paso)
    vuelta = [("bajo", bajo)] + [(f"{k}_izq", v) for k, v in medio]
    vuelta += [(f"{k}_der", espejo(v)) for k, v in reversed(medio)]
    plano, caras, _ = Panel(vuelta).triangular(paso)
    p = np.c_[np.abs(plano[:, 0]), plano[:, 1]]
    cosido = np.minimum(distancia_a(arriba, p), np.minimum(distancia_a(lado, p), plano[:, 1] - union))
    alto = 0.0018 + 0.0035 * escalon(cosido, 0, 0.018) + 0.006 * escalon(cosido, 0, 0.09)
    n = sobre(tejida, normales(x, tejida.caras), "delante", plano)
    n *= alto[:, None] / np.linalg.norm(n, axis=1, keepdims=True)
    return sobre(tejida, x, "delante", plano) + n, caras, plano


def completar(tejida, x, contorno, paso, grosor):
    """Añade el bolsillo y el volumen de la jareta. Devuelve la prenda, sus puntos y su grosor en cada uno."""
    plano, panel = tejida.por_vertice()
    borde = al_borde(panel, plano)
    x = x + normales(x, tejida.caras) * (0.0035 * np.sin(np.pi * np.clip(borde / JARETA, 0, 1)) ** 0.7)[:, None]
    doble = np.where(np.isin(panel, CAPUCHA), escalon(plano[:, 1], 0, 0.03), 0)
    gruesa = caber(x, tejida.caras, grosor + 0.0015 * doble)
    suyos, caras, en_plano = bolsillo(tejida, x, contorno, paso)
    entera = Patron(
        np.r_[tejida.caras, caras + tejida.total], np.r_[tejida.plano, en_plano[caras]],
        np.r_[tejida.panel.astype("U16"), np.full(len(caras), "bolsillo")], {}, tejida.total + len(suyos),
    )
    return entera, np.r_[x, suyos], np.r_[gruesa, np.full(len(suyos), grosor)]


def bajo_el_bolsillo(contorno, trozo):
    """Las caras del delantero que tapa: solo hace falta la tela que se ve por las bocas."""
    silueta, p = np.r_[contorno, espejo(contorno)], trozo.plano.mean(1)
    cerca = distancia_a(contorno[1:3], np.c_[np.abs(p[:, 0]), p[:, 1]])
    return (trozo.panel == "delante") & dentro(silueta, p) & (cerca > 0.04) & (
        distancia_a(np.r_[silueta, silueta[:1]], p) > 0.012
    )


def caber(x, caras, grosor):
    """Adelgaza la tela donde se dobla sobre sí misma, para que la cara de dentro no asome por la de fuera."""
    tela, n = BVHTree.FromPolygons(x.tolist(), caras.tolist()), normales(x, caras)
    hueco = [tela.ray_cast(p - 5e-4 * d, -d, 0.03)[3] for p, d in zip(x, n)]
    cabe = np.array([np.inf if h is None else 0.4 * h for h in hueco])
    por_cara = cabe[caras].min(1)
    for i in range(3):
        np.minimum.at(cabe, caras[:, i], por_cara)
    return np.minimum(grosor, cabe)


def colgando(entera, x, n, lado, ojal, baja, radio, tramos=50):
    """Camino de un cordón que sale del `ojal` de su lado de la capucha y baja apoyado en el pecho por unos puntos del
    patrón, a su `radio` de la tela. Devuelve también el sitio y la dirección del ojal."""
    tela = BVHTree.FromPolygons(x.tolist(), entera.caras.tolist())
    sitio, eje = (sobre(entera, a, f"capucha_{lado}", [ojal])[0] for a in (x, n))
    pasa = np.r_[[sitio - [0, 0, 0.004]], sobre(entera, x, "delante", baja)]
    ancho, alto = curva(pasa[:, [0, 2]], tramos=tramos).T
    toca = [tela.ray_cast((a, -1, z), (0, 1, 0)) for a, z in zip(ancho, alto)]
    # A su radio de la tela, también donde está inclinada.
    fuera = np.array([p.y - radio / max(abs(hacia.y), 0.5) for p, hacia, *_ in toca])
    return np.c_[ancho, a_plomo(fuera), alto], sitio, eje
