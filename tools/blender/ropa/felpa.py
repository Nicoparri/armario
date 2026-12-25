"""Las sudaderas de felpa dibujada por código: sus costuras, sus pliegues, sus estampados y los nodos de la prenda.

La forma sale de `sudaderas.Hechura`. La tela, el canalé y las costuras son losetas de `tramas`, y lo que abulta (cuellos,
cremalleras, cordones) son piezas de malla puestas encima. Cada prenda es una `Sudadera` y lo que se cose en ella.
"""

import hashlib
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree

from . import tramas
from .arrugas import plegar
from .confeccion import LUZ, Costuras, Taller, arrimar, materiales
from .malla import acabar, con_luz, material_de_tela, nodo, separar, sombra, tubo
from .patron import curva
from .sudaderas import (
    CAPUCHA, CARA, CUELLO_CAPUCHA, JARETA, LADOS, NUCA, TIRA, Hechura, bajo_el_bolsillo, completar, largo,
)

GROSOR = 0.0030  # de la tela que se ve
ANCHO = 13 * tramas.PERIODO  # hasta dónde llegan a cada lado las costuras del canalé: así sus surcos siguen los de la tira
FORRO = 0.80  # luz que llega al forro de la capucha, que queda más cerrado que lo de fuera


@dataclass
class Sudadera:
    """`telas` son las tramas de cada color: la felpa y el canalé. Con varias, `color(panel, alto)` dice cuál va en cada cara."""

    nombre: str
    hechura: Hechura
    paso: float  # lado de los triángulos de la prenda acabada
    telas: dict
    color: object = None
    hoja: tuple = ("lateral", "sencilla", "centro", "pespunte", "union", "doble")
    tipos: dict = field(default_factory=dict)  # costura que lleva cada unión si no es la de siempre
    filas: tuple = (0.0062,)  # distancias de los pespuntes de encima del canalé
    alcance: dict = None
    arruga: float = 1.0  # cuánto fruncen las costuras
    pliegues: float = 1.0  # y cuánto se marcan los pliegues del uso
    hondura: float = 1.3  # contraste de la luz de los pliegues: en una tela muy oscura, con el de siempre no se ven
    rugosidad: float = 0.92
    base: float = LUZ  # luz de la tela lisa. Con menos (y la tela más clara, para compensar) caben lomos más vivos
    semilla: int = 0
    abertura: float = 0.0  # lo que se separan arriba los dos bordes del cuello abierto

    # --- La forma

    def retocar(self, tejida, x, probador):
        """Los pliegues del uso y la abertura del cuello, sin que nada toque el cuerpo."""
        self.campo, hueco = probador.campo, self.hechura.tejido.grosor
        x = plegar(tejida, x, self._pliegues(), self.pliegues)
        x = probador.cenir(separar(x, self.campo, hueco))
        if self.abertura:
            x = separar(self._abrir(tejida, x), self.campo, hueco)
        return x

    def _pliegues(self):
        """Los que hacen el cuerpo y las gomas, siempre en los mismos sitios: (panel, línea, ancho del lomo, alto)."""
        h, azar, lineas = self.hechura, np.random.default_rng(self.semilla), []
        ax, ay = h.axila

        def temblor(cuanto):
            return azar.uniform(-cuanto, cuanto)

        # De la axila hacia el centro, en abanico: tira de ella el brazo caído.
        for lado in (1, -1):
            for panel, sale in (("delante", ((0.034, 0.105, 0.030), (-0.004, 0.150, -0.045), (-0.042, 0.125, -0.085))),
                                ("detras", ((0.030, 0.130, 0.012), (-0.012, 0.170, -0.040), (-0.062, 0.120, -0.080)))):
                for k, (sube, entra, baja) in enumerate(sale):
                    y, entra = ay + sube + temblor(0.009), entra + temblor(0.030)
                    linea = [(ax - 0.014, y), (ax - 0.014 - entra * 0.45, y + baja * 0.35), (ax - 0.014 - entra, y + baja)]
                    lineas.append((panel, np.array(linea) * [lado, 1], 0.0175 + temblor(0.003), (0.0075, 0.0052, 0.0036)[k]))
        # Caídas largas y suaves hasta el canalé, y lo que se vence encima de él.
        for panel, xs in (("delante", (0.215, 0.105, -0.120, -0.225)), ("detras", (0.200, 0.070, -0.055, -0.190))):
            for x in xs:
                x, desde = x + temblor(0.02), h.union + 0.20 + temblor(0.05)
                linea = [(x, h.union + 0.012), (x + temblor(0.02), (h.union + desde) / 2), (x * 0.9 + temblor(0.02), desde)]
                lineas.append((panel, linea, 0.0240 + temblor(0.004), 0.0065 + temblor(0.0015)))
            for k in range(3):
                x, y, medio = (-0.17, 0.02, 0.19)[k] + temblor(0.03), h.union + 0.050 + temblor(0.016), 0.075 + temblor(0.02)
                cae = temblor(0.022)
                linea = [(x - medio, y - cae), (x, y - 0.012), (x + medio, y + cae)]
                lineas.append((panel, linea, 0.0165 + temblor(0.003), 0.0062 + temblor(0.0015)))
            # Lomos cortos que nacen de la costura del canalé, a distancias desiguales.
            for x in np.arange(-0.24, 0.25, 0.060):
                x, alto = x + temblor(0.020), 0.045 + temblor(0.020)
                linea = [(x, h.union + 0.004), (x + temblor(0.010), h.union + alto * 0.5), (x + temblor(0.022), h.union + alto)]
                lineas.append((panel, linea, 0.0100 + temblor(0.002), 0.0030 + temblor(0.0012)))
        # La manga: quebrada por dentro del codo, que mira hacia delante, y amontonada sobre el puño. Ninguna da la vuelta.
        for lado in LADOS:
            codo, manga = h.union_puno * 0.53, f"manga_{lado}"
            for k in range(3):
                y = codo + 0.050 - 0.048 * k + temblor(0.010)
                fin = -0.020 + temblor(0.035)
                linea = [(-0.155, y + 0.020), ((fin - 0.155) / 2, y + temblor(0.006)), (fin, y - 0.030 + temblor(0.012))]
                lineas.append((manga, linea, 0.0155 + temblor(0.003), (0.0055, 0.0080, 0.0045)[k] + temblor(0.0012)))
            for k, centro in enumerate((-0.055, 0.050, -0.010, 0.075, -0.080)):
                y, medio = h.union_puno + 0.024 + 0.024 * k + temblor(0.007), 0.052 + temblor(0.012)
                centro, cae = centro + temblor(0.018), temblor(0.020) + 0.012 * (-1) ** k
                linea = [(centro - medio, y + cae), (centro, y - 0.006), (centro + medio, y - cae)]
                lineas.append((manga, linea, 0.0125 + temblor(0.002), 0.0078 - 0.0007 * k + temblor(0.0012)))
            # Y algo de caída por detrás del brazo, de la sisa al codo.
            linea = [(0.105 + temblor(0.02), -0.150), (0.090, -0.215), (0.055 + temblor(0.02), codo - 0.03)]
            lineas.append((manga, linea, 0.0190, 0.0065))
        return lineas

    def _abrir(self, tejida, x):
        """Separa los dos bordes de la abertura del cuello: más cuanto más arriba. El pecho los acompaña un poco."""
        (plano, panel), h = tejida.por_vertice(), self.hechura
        sube = np.clip((plano[:, 1] - h.raja) / (h.escote[-1][1] - h.raja), 0, 1.6)
        delante, x_plano = panel == "delante", plano[:, 0]
        cuanto = self.abertura / 2 * np.minimum(sube, 1) ** 0.75 * np.exp(-((x_plano / 0.085) ** 2)) * delante
        # Los bordes, además, se despegan algo del pecho: debajo tienen que caber la tapeta o la cremallera.
        alza = 0.005 * np.exp(-((x_plano / 0.040) ** 2)) * np.clip((plano[:, 1] - h.raja) / 0.02 + 1, 0, 1) * delante
        return x + np.stack([cuanto * np.sign(x_plano), -alza, np.zeros(len(x))], 1)

    # --- Lo que se dibuja en ella

    def costuras(self):
        """Las que llevan todas: hombros, sisas, costados, mangas, cuello y las del canalé."""
        h, cosidas = self.hechura, Costuras(self.hoja, self.alcance)
        tipos = {"hombro": "lateral", "sisa": "lateral", "escote": "lateral", "costado": "sencilla", "manga": "sencilla"}
        tipos |= self.tipos
        for panel, signo in (("delante", -1), ("detras", 1)):
            escote = h.contorno_escote if signo < 0 else h.contorno_escote_detras
            cosidas.poner(tipos["costado"], panel, h.contorno_costado, signo)
            cosidas.poner(tipos["hombro"], panel, [h.cuello, h.punta], signo)
            cosidas.poner(tipos["sisa"], panel, h.contorno_sisa, 1)
            cosidas.poner(tipos["escote"], panel, escote, 1)
            for tira, lado in ((panel, 1), (f"canale_{panel}", -1)):
                cosidas.poner("union", tira, [(-ANCHO, h.union), (ANCHO, h.union)], lado, ambos=False, manda=True)
        for lado in LADOS:
            manga, puno = f"manga_{lado}", f"puno_{lado}"
            cosidas.poner(tipos["sisa"], manga, h.copa, -1)
            for signo in (-1, 1):
                cosidas.poner(tipos["manga"], manga, np.array(h.bajo_manga) * [signo, 1], signo, ambos=False)
            for tira, hacia in ((manga, 1), (puno, -1)):
                cosidas.poner("union", tira, [(-ANCHO, h.union_puno), (ANCHO, h.union_puno)], hacia, ambos=False, manda=True)
        if h.capucha:
            alto = largo(NUCA)
            for lado in LADOS:
                suya = f"capucha_{lado}"
                cosidas.poner("pespunte", suya, curva(CARA, 0.004) + [JARETA, 0], ambos=False)
                cosidas.poner("sencilla", suya, CUELLO_CAPUCHA, 1, ambos=False)
            cosidas.poner("pespunte", "capucha_centro", [(-TIRA, alto - JARETA), (TIRA, alto - JARETA)], ambos=False)
            cosidas.poner("centro", "capucha_centro", [(0, 0), (0, alto - JARETA)], ambos=False)
        return cosidas

    def _materiales(self, texturas, otras, estampados):
        """Uno por tela y color, más los de los estampados. Los relieves iguales comparten imagen."""
        laminas, primero = dict(otras or {}), next(iter(self.telas))
        for color, (tela, tira) in self.telas.items():
            de_ella = {
                "tela": tramas.tela(tela), "canale": tramas.tela(tira),
                "costuras": tramas.costuras(tela, self.arruga, self.hoja, tira, self.filas),
            }
            laminas |= {k + (f"_{color}" if color != primero else ""): v for k, v in de_ella.items()}
        del laminas["tela"]  # la primera ya la hace `materiales`
        hoja = laminas.pop("costuras")
        laminas |= {k: e.lamina for k, e in estampados.items() if e.relieve}
        hechos = materiales(self.nombre, self.telas[primero][0], texturas, laminas, self.rugosidad, hoja=hoja)
        for nombre, estampado in estampados.items():
            if not estampado.relieve:
                hechos[nombre] = self._impreso(nombre, estampado.lamina, texturas)
        _compartir(hechos.values())
        return hechos

    def _impreso(self, nombre, lamina, texturas):
        """El material de la tela con otro color, que va una sola vez y en las coordenadas de la lámina."""
        color, _ = lamina.guardar(texturas, nombre, 1 / LUZ)
        return con_luz(material_de_tela(f"{self.nombre}_{nombre}", texturas / "tela-relieve.jpg", color, rugosidad=0.90))

    def montar(self, tejida, x, texturas, cosidas=None, laminas=None, piezas=None, estampados=None, sombras=(), bolsillo=None):
        """Materiales y nodos. `piezas(taller)` da lo que se cose encima y `sombras`, lo que oscurece alrededor:
        (panel, línea, radio, fuerza). `estampados`, por su nombre, son los `rotulos.Estampado`, y `bolsillo`, el contorno
        de medio bolsillo canguro.
        """
        estampados, cosidas = estampados or {}, cosidas or self.costuras()
        telas = self._materiales(texturas, laminas, estampados)
        entera, grosor = tejida, GROSOR
        if bolsillo is not None:
            entera, x, grosor = completar(tejida, x, bolsillo, self.paso, GROSOR)
        luz = self.base * (sombra(x, entera.caras) ** self.hondura)[:, None] * np.ones(3)
        for panel, linea, radio, fuerza in sombras:
            luz = arrimar(luz, entera, panel, linea, radio, fuerza)
        trozos = acabar(entera, x, grosor, dict.fromkeys(np.unique(entera.panel), 0.02) | dict.fromkeys(CAPUCHA, np.inf), luz)
        if self.hechura.capucha:  # por dentro se ve, y recibe otra luz
            dentro = trozos.pop()
            suya = np.isin(dentro.panel, CAPUCHA)
            forro = FORRO * self.base * (sombra(x, entera.caras[:, ::-1]) ** self.hondura)[:, None] * np.ones(3)
            trozos += [dentro.solo(~suya), replace(dentro.solo(suya), dentro=False, luz=forro)]
        if bolsillo is not None:
            trozos = [t.solo(~bajo_el_bolsillo(bolsillo, t)) for t in trozos]

        def caras(panel, plano):
            cual, uv = cosidas.mirar(panel, plano)
            tira = np.char.startswith(panel.astype(str), "canale") | np.char.startswith(panel.astype(str), "puno")
            hechas = np.where(cual, "costuras", np.where(tira, "canale", "tela")).astype(object)
            if self.color:
                suyo, primero = self.color(panel, plano.mean(1)), next(iter(self.telas))
                hechas = np.array([h if c == primero else f"{h}_{c}" for h, c in zip(hechas, suyo)], object)
            uv = np.where(cual[:, None, None], uv, plano / tramas.PERIODO)
            for nombre, estampado in estampados.items():
                dentro = estampado.tiene(panel, plano) & ~cual
                hechas[dentro] = nombre
                if estampado.relieve:
                    uv[dentro] = estampado.lugar(plano[dentro])
            return [telas[h] for h in hechas], uv

        sueltas = piezas(Taller(entera, x, trozos[0].n, luz, telas, self.hoja)) if piezas else ()
        for nombre in ("torso", "manga_izq", "manga_der"):
            suyos = []
            for t in trozos:
                panel = t.panel.astype("U16")
                de_manga = np.char.startswith(panel, "manga") | np.char.startswith(panel, "puno")
                es = np.where(de_manga, np.char.add("manga_", np.char.rpartition(panel, "_")[:, 2]), "torso") == nombre
                suyos.append(t.solo(es))
            nodo(f"prenda_{nombre}", suyos, None, _Impresos(estampados), caras, sueltas if nombre == "torso" else ())


class _Impresos:
    """Hace de `textura.Atlas`: el lugar en su lámina de las caras impresas, que las demás no usan."""

    def __init__(self, estampados):
        self.estampados = [e for e in estampados.values() if not e.relieve]

    def uv(self, panel, plano):
        uv = np.zeros_like(plano)
        for estampado in self.estampados:
            dentro = estampado.tiene(panel, plano)
            uv[dentro] = estampado.lugar(plano[dentro])
        return uv


def _compartir(materiales_):
    """Las imágenes que son iguales, como el relieve de una misma tela en dos colores, van una sola vez en el modelo."""
    vistas = {}
    for m in materiales_:
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE":
                clave = hashlib.sha256(Path(n.image.filepath_raw).read_bytes()).digest(), n.image.colorspace_settings.name
                n.image = vistas.setdefault(clave, n.image)


# --- Cordones


def arandela(m, sitio, eje, radio, grueso):
    """El aro de metal por el que sale un cordón, con su hueco oscuro detrás."""
    eje = eje / np.linalg.norm(eje)
    u = np.cross(eje, [0, 0, 1])
    u /= np.linalg.norm(u)
    a = np.linspace(0, 2 * np.pi, 25)[:, None]
    vuelta = np.cos(a) * u + np.sin(a) * np.cross(eje, u)
    aro = (m, *tubo(sitio + eje * grueso * 0.4 + radio * vuelta, grueso, tapa=False, lados=8))
    centro, borde = sitio + eje * 0.0004, sitio + eje * 0.0004 + radio * vuelta
    v = np.r_[[centro], borde]
    k = np.arange(1, len(v) - 1)
    caras = np.stack([np.zeros_like(k), k, k + 1], 1)
    fondo = m, v, np.tile(eje, (len(v), 1)), caras, np.zeros((len(caras), 3, 2)), np.full((len(v), 3), 0.02)
    return [aro, fondo]


def cinta_colgada(taller, camino, ancho, grueso, m, cabo=None, luz=LUZ):
    """Un cordón plano por un camino ya hecho, con la cara vuelta como la tela que tiene debajo.

    `cabo` es (material, ancho, largo) de la punta, que va doblada y cosida.
    """
    hecho = np.r_[0, np.cumsum(np.linalg.norm(np.diff(camino, axis=0), axis=1))]
    igual = np.linspace(0, hecho[-1], round(hecho[-1] / 0.004) + 1)
    camino = np.stack([np.interp(igual, hecho, k) for k in camino.T], 1)
    tela = BVHTree.FromPolygons(taller.x.tolist(), taller.tejida.caras.tolist())
    n = np.array([tela.find_nearest(p)[1] for p in camino])
    n[n[:, 1] > 0] *= -1  # la cara de fuera mira hacia delante
    suave = np.stack([np.convolve(np.pad(k, 6, "edge"), np.ones(13) / 13, "valid") for k in n.T], 1)
    suave /= np.linalg.norm(suave, axis=1, keepdims=True)
    aprieta = np.interp(np.arange(len(camino)) * 0.004, [0, 0.012], [0.72, 1])  # el aro lo estrecha
    piezas = [taller.cordon(m, camino, suave, ancho * aprieta, grueso, (luz,) * 3, lados=12, vuelta=tramas.PERIODO)]
    if cabo:
        otro, mas, hasta = cabo
        hacia = (camino[-1] - camino[-2]) / np.linalg.norm(camino[-1] - camino[-2])
        fin = camino[-1] + hacia * np.r_[-0.0063, np.linspace(-0.0060, hasta, 9), hasta + 0.0003][:, None]  # cantos rectos
        normal = np.tile(suave[-1], (len(fin), 1))
        piezas.append(taller.cordon(otro, fin, normal, mas, grueso * 1.9, (luz,) * 3, 12, 2 * tramas.PERIODO))
    return piezas
