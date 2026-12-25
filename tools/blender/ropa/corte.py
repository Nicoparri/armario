"""El corte de los pantalones de tela: de las marcas de las fotos al patrón, la caída y las costuras que llevan todos.

De la foto salen el ancho de la pernera a cada altura y dónde va cada detalle. El patrón se dibuja ya con las piernas
como las tiene el maniquí: extendido en la cama están más abiertas. La cadera es la del maniquí con su holgura, para que
encima quepa lo que se cosió sobre el pantalón del chándal.
"""

from dataclasses import dataclass, field

import numpy as np
from cabeza.geometria import escalon, normales

from .arrugas import arrugar, asentar_bajos, enderezar
from .confeccion import LUZ, Costuras, Taller, arrimar, materiales
from .fotos import en_metros
from .malla import acabar, separar, sombra
from .pantalones import Cintura, a_lo_ancho, coser_perneras, repartir, vestir
from .patron import curva
from .probador import fundir
from .tela import Tejido, aristas_de
from .tramas import PERIODO

TIRA = 0.077  # metros que mide una tira de la colcha: con ella salen todas las fotos a la misma escala
# Mitad del ancho del patrón a cada distancia de la costura de la cinturilla.
CADERA = [(0.0, 0.2225), (-0.05, 0.2350), (-0.10, 0.2415), (-0.15, 0.2440), (-0.20, 0.2480), (-0.245, 0.2520)]
GROSOR = 0.0022  # de la tela que se ve
ONDA = 0.021  # ancho de los pliegues que deja una goma
TIRO, PICO = 0.08, 0.02  # metros alrededor del tiro en los que las dos piernas tiran a la par, y en los que se redondea


@dataclass
class Corte:
    cintura: Cintura
    tejido: Tejido
    bajo: float  # altura del borde del bajo en el patrón
    altura: float = 1.042  # del borde de la cinturilla, en los lados
    medio: float = 0.2105  # mitad del borde de la cinturilla
    tiro: float = -0.372
    eje: float = 0.135  # del centro de la pernera en el bajo
    sobra: float = 0.040  # lo que se acorta el costado, que si no se abomba en rollos
    sesgo: float = 0.030  # lo que baja el bajo hacia fuera en el patrón: puesto queda a nivel
    asiento: float = 0.07  # parte que se alarga por detrás el tiro
    usada: float = 0.06  # parte que ha cedido la tela en la rodilla y en el tiro
    goma: dict = field(default_factory=dict)  # parte de más que lleva cada panel fruncida bajo la cinturilla
    ajuste: tuple = ((0, 1), (1, 1))  # lo que cambia el ancho de la pernera del tiro (0) al bajo (1)
    doblado: float = 0.038  # alto del dobladillo
    asentar: tuple = ((1600, 2), (400, 15))
    bajos: tuple = (0.096, 0.090, 0.086)  # altura del borde del bajo delante, a los lados y detrás
    arrugada: float = 1.0  # cuánto se marcan las arrugas del uso
    semilla: int = 0

    def trazos(self, marcas):
        """El contorno de media prenda en metros, con el ancho que tiene la pernera en la foto."""
        foto = en_metros(marcas, TIRA)
        fuera, dentro = (foto[k][np.argsort(foto[k][:, 1])].T[::-1] for k in ("costado", "entrepierna"))
        arriba, abajo = foto["entrepierna"][0, 1], (foto["costado"][-1, 1] + foto["entrepierna"][-1, 1]) / 2
        t = np.linspace(0, 1, 9)
        y = arriba + (abajo - arriba) * np.maximum(t, 0.12)  # junto al tiro la tela está doblada y engaña
        entre = [np.interp(y, *linea) for linea in (dentro, fuera)]
        ladea = np.polyfit(y, np.mean(entre, 0), 1)[0]
        ancho = (entre[1] - entre[0]) * np.cos(np.arctan(ladea)) * np.interp(t, *np.transpose(self.ajuste))
        y = self.tiro + (self.bajo - self.tiro) * t
        dentro = (self.eje - ancho[-1] / 2) * t
        costura = self.cintura.arriba(CADERA[0][1]) - self.cintura.alto
        cadera = [(x, costura + baja) for baja, x in CADERA]
        fuera = np.c_[dentro + ancho, y - self.sesgo * t][1:]
        return {"costado": np.array([*cadera, *fuera]), "entrepierna": np.c_[dentro, y]}

    def en(self, puntos, detras=False):
        """Lugar en el patrón de unos puntos dados por su x y su altura sobre la costura de la cinturilla."""
        x, y = np.asarray(puntos, float).T
        return np.c_[x, self.costura(x, detras) + y]

    def costura(self, x, detras=False):
        """Altura de la costura de la cinturilla."""
        return self.cintura.arriba(x, detras) - self.cintura.alto

    def patron(self, lineas, paso):
        costado, entrepierna = lineas["costado"], lineas["entrepierna"]
        medio = self.medio
        cosido = coser_perneras({
            "cinturilla": [[medio, self.cintura.arriba(medio)], costado[0]], "costado": costado,
            "puno": np.array([costado[-1], entrepierna[-1]]), "entrepierna": entrepierna,
        }, self.cintura, medio, paso)
        cosido.reposo = self._reposo(cosido.plano, costado)
        alto = cosido.por_vertice()[0][:, 1]
        cosido.guias = tuple(linea[alto[linea] < self.tiro] for linea in cosido.tramos.values())
        return cosido

    def _reposo(self, p, costado):
        orden = np.argsort(costado[:, 1])
        parte = np.abs(p[..., 0]) / np.interp(p[..., 1], costado[orden, 1], costado[orden, 0])
        sube = self.sobra * escalon(parte, 0.45, 1) * escalon(-p[..., 1], self.cintura.alto, 0.42)
        return np.stack([p[..., 0], p[..., 1] + sube], -1)

    def rigidez(self, panel, p):
        """La cinturilla y el dobladillo son dobles."""
        parte = np.clip((np.abs(p[:, 0]) - 0.04) / 0.17, 0, 1)  # del interior de la pierna al costado
        cinta, bajo = self.cintura.bajo(panel, p) < 0, p[:, 1] < self.bajo - self.sesgo * parte + self.doblado
        return np.where(cinta, 2.0, 1.0), np.select([cinta, bajo], [10.0, 4.0], 1.0)

    def escala(self, panel, p):
        """Lo que va fruncido a una goma tiene ancho de más; el tiro de detrás, largo de más: rodea las nalgas."""
        cae, x = self.cintura.bajo(panel, p), np.abs(p[:, 0])
        frunce = sum(cuanto * (panel == quien) for quien, cuanto in self.goma.items()) if self.goma else 0
        ancho = 1 + frunce * np.exp(-np.maximum(cae, 0) / 0.05) * (cae > 0)
        # Detrás de la rodilla y alrededor del tiro la tela está dada de sí: ahí hace los pliegues del uso.
        y, usada = p[:, 1], self.usada
        rodilla = usada * np.exp(-(((y + 0.56) / 0.06) ** 2)) * (panel == "detras")
        ancho = ancho + usada * np.exp(-(((y - self.tiro - 0.05) / 0.07) ** 2) - (x / 0.09) ** 2)
        nalgas = escalon(cae, 0, 0.06) * escalon(p[:, 1], self.tiro - 0.05, self.tiro + 0.06) * escalon(-x, -0.17, -0.05)
        return np.stack([ancho, 1 + self.asiento * nalgas * (panel == "detras") + rodilla], 1)

    def simular(self, lineas, probador, paso=0.009):
        def ligar_de(cosido):
            plano, panel = cosido.por_vertice()
            baja, fijos = self.cintura.bajo(panel, plano), []
            borde = np.where(panel == "detras", self.cintura.arriba(plano[:, 0], True), self.cintura.arriba(plano[:, 0]))
            borde = borde - self.cintura.arriba(self.medio)
            for cuales, cae in ((baja < -self.cintura.alto + 0.002, 0), (np.abs(baja) < 0.002, self.cintura.alto)):
                quien = np.flatnonzero(cuales)
                fijos.append((quien, self.altura + borde[quien] - cae))

            def ligar(x):
                # La cinturilla no resbala: se queda a su altura.
                for quien, z in fijos:
                    x[quien, 2] += 0.03 * (z - x[quien, 2])
                probador.cenir(x)

            return ligar

        cosido, x, pesos = vestir(
            lambda paso: self.patron(lineas, paso), lambda cosido: cosido.por_vertice()[0] + [0, self.altura - self.cintura.arriba(self.medio)],
            ligar_de, self.tejido, probador, self.escala, self.rigidez, paso, self.asentar,
        )
        return cosido, x, self.igualar(cosido, x, pesos)

    def junto_al_tiro(self, tejida, x, radio):
        """1 en el punto donde se juntan las costuras de las dos piernas y menos cuanto más lejos."""
        tiro = np.linalg.norm(tejida.por_vertice()[0] - [0, self.tiro], axis=1).argmin()
        return np.exp(-((np.linalg.norm(x - x[tiro], axis=1) / radio) ** 2))[:, None]

    def igualar(self, tejida, x, pesos):
        """Junto al tiro cada pernera seguiría de golpe a su muslo: al adelantar un pie la tela haría un diente."""
        return pesos + (fundir(x, tejida.caras, pesos, TIRO) - pesos) * self.junto_al_tiro(tejida, x, TIRO)

    def costuras(self, lineas, costado="lateral", entrepierna="sencilla", lisa=("delante", "detras"), tapeta=None):
        """Las que llevan todos: los lados, el tiro, el dobladillo y, en los paneles de `lisa`, la de la cinturilla.

        `tapeta` es la altura a la que acaba la bragueta: por encima no hay costura en el centro, sino su borde.
        """
        cosidas, x = Costuras(), np.linspace(0, 0.225, 12)
        fuera, dentro = lineas["costado"], lineas["entrepierna"]
        for panel, signo in (("delante", -1), ("detras", 1)):
            detras = signo > 0
            centro = self.costura(0, detras)
            # El primer tramo de la entrepierna está casi en el centro: ahí mandan las del tiro.
            cosidas.poner(costado, panel, fuera, signo)
            cosidas.poner(entrepierna, panel, dentro, signo)
            hasta = centro if detras or tapeta is None else tapeta
            cosidas.poner("centro", panel, [[0, self.tiro], [0, hasta]], ambos=False)
            if panel in lisa:
                y = self.costura(x, detras)
                lado = np.r_[np.c_[-x[:0:-1], y[:0:-1]], np.c_[x, y]]
                cosidas.poner("cinturilla", panel, lado, ambos=False)
                cosidas.poner("pespunte", panel, lado + [0, self.cintura.alto - 0.0035], ambos=False)
            if self.doblado:
                altos = [linea[-1, 1] + self.doblado for linea in (dentro, fuera)]
                bordes = [np.interp(y, *linea[::-1, ::-1].T) for y, linea in zip(altos, (dentro, fuera))]
                cosidas.poner("pespunte", panel, np.c_[bordes, altos])
        return cosidas

    def nivelar(self, tejida, x):
        """Deja la cinturilla lisa y a escuadra, que es doble y rodea el cuerpo sin temblar ni torcerse.

        Su borde y su costura se vuelven dos anillos suaves con los puntos repartidos por igual, y entre los dos va
        tensa: si uno resbalara sobre el otro, las trabillas saldrían torcidas.
        """
        (plano, panel), alto = tejida.por_vertice(), self.cintura.alto
        baja = self.cintura.bajo(panel, plano)
        mitad = np.interp(baja, [-alto, *(-cae for cae, _ in CADERA)], [self.medio, *(ancho for _, ancho in CADERA)])
        # Vuelta que da cada punto: 0 en el centro de delante, 1/4 en el costado izquierdo y 1/2 en el centro de detrás.
        vuelta = np.clip(plano[:, 0] / mitad, -1, 1) / 4
        vuelta = np.where(panel == "detras", 0.5 - vuelta, vuelta) % 1
        filas = []
        for fila in (-alto, 0):
            quien = np.flatnonzero(np.abs(baja - fila) < 0.001)
            quien = quien[np.argsort(vuelta[quien])]
            fina = np.linspace(0, 1, 721)
            anillo = _ondas(fina) @ np.linalg.lstsq(_ondas(vuelta[quien]), x[quien], rcond=None)[0]
            s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(anillo, axis=0), axis=1))]
            igual = np.interp(fina, [0, 0.5, 1], [0, s[360], s[-1]])
            anillo = np.stack([np.interp(igual, s, k) for k in anillo.T], 1)
            nuevo = np.stack([np.interp(vuelta, fina, k) for k in anillo.T], 1)
            salto = np.stack([np.interp(vuelta, vuelta[quien], k, period=1) for k in (nuevo - x)[quien].T], 1)
            filas.append((nuevo, salto))
        parte = np.clip(1 + baja / alto, 0, 1)[:, None]
        tensa = filas[0][0] * (1 - parte) + filas[1][0] * parte
        return np.where(baja[:, None] < 0.001, tensa, x + filas[1][1] * escalon(-baja, -0.07, 0)[:, None])

    def retocar(self, tejida, x, probador):
        """Lo que se le hace a la forma ya simulada, hasta dejarla fuera del cuerpo y dentro del tope."""
        plano = tejida.por_vertice()[0]
        lineas = {k: plano[tejida.tramos["delante", f"{k}_izq"]] for k in ("entrepierna", "costado")}
        bordes = a_lo_ancho(lineas)
        x = enderezar(self, tejida, self.nivelar(tejida, x), bordes)
        x = asentar_bajos(self, tejida, x, self.bajos, probador.campo)
        x = arrugar(self, tejida, x, bordes, self.arrugada, self.semilla)
        x = self.fruncir(tejida, x)
        a, b = aristas_de(tejida.caras)[0].T
        veces = np.bincount(np.r_[a, b], minlength=len(x))[:, None]

        def vecinos(q):
            """La media de lo que tienen los vecinos de cada punto."""
            return np.stack([np.bincount(a, q[b, k], len(q)) + np.bincount(b, q[a, k], len(q)) for k in range(3)], 1) / veces

        pico = self.junto_al_tiro(tejida, x, PICO)
        for _ in range(6):
            x = x + (vecinos(x) - x) / 2 * pico
        firme = escalon(-self.cintura.bajo(tejida.por_vertice()[1], plano), -0.06, -0.03)[:, None]
        libre = probador.cenir(separar(x, probador.campo, self.tejido.grosor))
        for _ in range(8):
            # En la cintura casi no hay sitio entre el cuerpo y el tope: a cada punto lo que le toque, saldrían picos.
            suave = separar(probador.cenir(x.copy()), probador.campo, self.tejido.grosor) - x
            for _ in range(25):
                suave = (suave + vecinos(suave)) / 2
            x = x + suave * firme
        return separar(x, probador.campo, GROSOR + 0.0008) * firme + libre * (1 - firme)

    def fruncir(self, tejida, x):
        """Los pliegues finos que salen de la goma: la simulación solo da los anchos."""
        plano, panel = tejida.por_vertice()
        baja, n = self.cintura.bajo(panel, plano), normales(x, tejida.caras)
        cuanto = sum(0.024 * parte * (panel == quien) for quien, parte in self.goma.items())
        azar = np.random.default_rng(5).uniform(0, 6.3, 3)
        lado = plano[:, 0] * (1 + 0.5 * np.maximum(baja, 0))
        onda = sum(np.sin(2 * np.pi * lado / (ONDA * k) + a) for k, a in zip((0.8, 1.13, 1.7), azar)) / 2
        largo = 0.036 + 0.012 * np.sin(2 * np.pi * lado / 0.067 + azar[0])  # unos llegan más abajo que otros
        cae = escalon(baja, -0.004, 0.010) * np.exp(-np.maximum(baja, 0) / largo) * escalon(-np.abs(plano[:, 0]), -0.21, -0.17)
        return x + n * (cuanto * cae * onda)[:, None]

    def montar(self, prenda, tejida, x, cosidas, trama, texturas, laminas, piezas, sombras=(), recogida=0.12, **tela):
        """Materiales y nodos. `laminas` son las hojas que lleva además de las de costura; la `fruncido` es la goma.

        `piezas(taller)` da lo que se cose encima y `sombras`, lo que oscurece alrededor: (panel, línea, radio, fuerza).
        """
        telas = materiales(prenda, trama, texturas, laminas, **tela)
        luz = LUZ * (sombra(x, tejida.caras) ** 1.3)[:, None] * np.ones(3)
        for panel, linea, radio, fuerza in sombras:
            luz = arrimar(luz, tejida, panel, linea, radio, fuerza)
        trozos = acabar(tejida, x, GROSOR, max(self.cintura.alto, self.doblado) + 0.006, luz)

        def caras(panel, plano):
            cual, uv = cosidas.mirar(panel, plano)
            uv = np.where(cual[:, None, None], uv, plano / PERIODO)
            hechas = np.where(cual, "costuras", "tela").astype(object)
            en_goma = (self.cintura.bajo(panel, plano.mean(1)) < 0) & np.isin(panel, list(self.goma))
            x, y = plano[en_goma].transpose(2, 0, 1)
            sube = y - np.where(panel[en_goma, None] == "detras", self.costura(x, True), self.costura(x))
            uv[en_goma], hechas[en_goma] = np.stack([x / recogida, sube / self.cintura.alto], -1), "fruncido"
            return [telas[h] for h in hechas], uv

        repartir(trozos, None, None, caras, piezas(Taller(tejida, x, trozos[0].n, luz, telas)))


def _ondas(vuelta, cuantas=7):
    """Base de curvas cerradas: cosenos y senos de unas pocas ondas."""
    k = 2 * np.pi * np.outer(vuelta, np.arange(cuantas + 1))
    return np.concatenate([np.cos(k), np.sin(k[:, 1:])], 1)


def con_bragueta(cosidas, linea):
    """El pespunte en J de la bragueta, en el lado izquierdo de quien lo lleva, y el borde de la tapeta en el centro."""
    cosidas.poner("pespunte", "delante", linea, ambos=False)
    cosidas.poner("vuelta", "delante", [[0, linea[-1, 1]], [0, linea[0, 1]]], ambos=False)


def con_bolsillo(cosidas, panel, boca, costado):
    """La boca de un bolsillo en diagonal, de la cinturilla a la costura del costado."""
    fino = curva(costado, 0.002)
    lejos = np.linalg.norm(fino - boca[-1], axis=1)
    boca = np.r_[boca[:-1], [fino[lejos.argmin()]]]
    cosidas.poner("canto", panel, boca)
