"""Costuras, bolsillos, trabillas, botones y cordones de una prenda de tela ya simulada.

Las caras que tocan una costura usan la hoja de `tramas.costuras`: su lugar en ella es la distancia a la costura y el
camino recorrido, así que los pespuntes salen con relieve y a su tamaño, vaya por donde vaya. Lo que abulta es malla.
"""

import numpy as np
from cabeza.escena import material
from cabeza.geometria import escalon, normales

from . import tramas
from .malla import con_luz, material_de_tela, tubo
from .patron import curva
from .tela import sobre

# Hasta dónde llega el dibujo de cada costura a cada lado: las caras que quedan más lejos son tela lisa.
ALCANCE = {
    "lateral": (-0.0015, 0.0088), "sencilla": (-0.0025, 0.0025), "centro": (-0.0015, 0.0088),
    "canto": (-0.0085, 0.0030), "pespunte": (-0.0028, 0.0028), "cinturilla": (-0.0025, 0.0035),
    "vuelta": (-0.0020, 0.0030), "union": (-0.0040, 0.0075), "recubierta": (-0.0015, 0.0078),
    "doble": (-0.0010, 0.0100),
}
LIMITE = tramas.COLUMNA / 2 - 0.0002
LUZ = 0.86  # color de los vértices de la tela lisa: por encima queda sitio para los lomos de los pliegues
# La trabilla del costado, casi pegada: ahí la camiseta va justa y asomaría al cargar el peso en esa pierna.
PLANA = {"alto": 0.0007, "base": 0.0006}


def materiales(prenda, trama, texturas, otras=None, rugosidad=0.88, arruga=1.0, hoja=None):
    """Los de tela: la lisa, la de las costuras y las `otras` láminas que lleve, por su nombre. `hoja` es la de las costuras."""
    hechos = {}
    laminas = {"tela": tramas.tela(trama), "costuras": hoja or tramas.costuras(trama, arruga), **(otras or {})}
    for nombre, lamina in laminas.items():
        color, relieve = lamina.guardar(texturas, nombre, 1 / LUZ)
        hechos[nombre] = con_luz(material_de_tela(f"{prenda}_{nombre}", relieve, color, rugosidad=rugosidad), True)
    # Con este nombre se sabe luego hasta dónde llegan los cordones: no pueden asomar bajo la ropa de encima.
    if "cordon" not in hechos:
        hechos["cordon"] = hechos["tela"].copy()
    hechos["cordon"].name = "cordon"
    return hechos


def liso(nombre, color=(1, 1, 1), rugosidad=0.5, metal=0.0):
    """Un material sin textura. El color de cada vértice lo matiza."""
    m = con_luz(material(nombre, color=color, rugosidad=rugosidad, brillo=0.4))
    next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Metallic"].default_value = metal
    return m


def proyectar(linea, p):
    """Distancia de cada punto a una línea, con signo (positiva a su izquierda), y camino recorrido.

    Sigue recta más allá de sus extremos: así una costura llega hasta el borde de las caras que la tocan.
    """
    linea, hecho = np.asarray(linea, float), 0
    mejor, distancia, recorrido = (np.full(p.shape[:-1], v) for v in (np.inf, 0.0, 0.0))
    for i, (a, b) in enumerate(zip(linea[:-1], linea[1:])):
        d, largo = b - a, np.linalg.norm(b - a)
        t = (p - a) @ d / largo**2
        dentro = np.clip(t, -np.inf if i == 0 else 0, np.inf if i == len(linea) - 2 else 1)
        resto = p - a - dentro[..., None] * d
        lejos = np.linalg.norm(resto, axis=-1)
        lado = np.where(d[0] * (p - a)[..., 1] - d[1] * (p - a)[..., 0] < 0, -1, 1)
        gana = lejos < mejor
        mejor, distancia = np.where(gana, lejos, mejor), np.where(gana, lejos * lado, distancia)
        recorrido = np.where(gana, hecho + dentro * largo, recorrido)
        hecho += largo
    return distancia, recorrido, hecho


class Costuras:
    """Las de una prenda: qué caras tocan y en qué lugar de la hoja cae cada esquina."""

    def __init__(self, nombres=tramas.COSTURAS, alcance=None):
        self.lineas, self.nombres, self.alcance = [], nombres, ALCANCE | (alcance or {})

    def poner(self, tipo, panel, linea, lado=None, ambos=True, paso=0.004, manda=False):
        """`linea` va en el plano del panel. `lado` es 1 o -1 cuando es el borde del panel y todo él queda a un lado.

        Con `ambos` se cose también la del otro lado de la prenda, reflejada. Si `manda`, tapa a las que tenga al lado.
        """
        linea = curva(linea, paso)
        self.lineas.append((tipo, panel, linea, lado, False, manda))
        if ambos:
            self.lineas.append((tipo, panel, linea * [-1, 1], lado, True, manda))

    def mirar(self, panel, plano):
        """Qué caras son de alguna costura y el lugar en la hoja de sus esquinas."""
        cual, uv = np.zeros(len(plano), bool), np.zeros((*plano.shape[:2], 2))
        mejor, centro = np.full(len(plano), np.inf), plano.mean(1)
        for tipo, suyo, linea, lado, reflejada, manda in self.lineas:
            cerca = (centro > linea.min(0) - 0.02) & (centro < linea.max(0) + 0.02)
            quien = np.flatnonzero((panel == suyo) & cerca.all(1))
            if not len(quien):
                continue
            d, s, largo = proyectar(linea, plano[quien])
            d = np.abs(d) * lado if lado else d * (-1 if reflejada else 1)
            menos, mas = self.alcance[tipo]
            medio = s.mean(1)
            vale = (d.max(1) > menos) & (d.min(1) < mas) & (np.abs(d).max(1) < LIMITE) & (medio > 0) & (medio < largo)
            lejos = np.abs(d.mean(1) - (menos + mas) / 2) / (mas - menos) - 9 * manda
            vale &= lejos < mejor[quien]
            elegidas = quien[vale]
            columna = self.nombres.index(tipo) + 0.5
            uv[elegidas] = np.stack([
                (columna + d[vale] / tramas.COLUMNA) / len(self.nombres), s[vale] / tramas.PERIODO
            ], -1)
            cual[elegidas], mejor[elegidas] = True, lejos[vale]
        return cual, uv


class Taller:
    """Una prenda simulada sobre la que se cosen piezas. Cada método devuelve las suyas para `malla.nodo`."""

    def __init__(self, tejida, x, n, luz, telas, nombres=tramas.COSTURAS):
        self.tejida, self.x, self.n, self.luz, self.telas, self.nombres = tejida, x, n, luz, telas, nombres

    def lugar(self, panel, puntos):
        """Sitio, normal y luz de unos puntos del patrón, con cualquier forma de matriz."""
        planos = np.reshape(puntos, (-1, 2))
        sitio, normal, luz = (sobre(self.tejida, a, panel, planos) for a in (self.x, self.n, self.luz))
        normal /= np.linalg.norm(normal, axis=1, keepdims=True)
        return tuple(a.reshape(*np.shape(puntos)[:-1], 3) for a in (sitio, normal, luz))

    def parche(self, m, panel, puntos, alturas, uv, lisa=True, brillo=1.0):
        """Una rejilla de tela puesta encima: `puntos` del patrón (filas, columnas, 2) y su altura sobre él.

        Con `lisa` las normales son las de la tela de debajo: el relieve lo pone la textura.
        """
        sitio, normal, luz = self.lugar(panel, puntos)
        return self._rejilla(m, sitio + normal * np.asarray(alturas)[..., None], uv, luz * brillo, normal, lisa)

    def estampa(self, m, panel, en, xs, ys, alto=0.0007, borde=0.003, paso=0.004, brillo=1.0):
        """Una lámina entera puesta sobre la tela, entre dos x y dos alturas. `en` las lleva al patrón (`Corte.en`)."""
        x, y = (np.unique(np.r_[np.linspace(a, b, round((b - a) / paso) + 1), a + borde, b - borde])
                for a, b in (np.sort(xs), np.sort(ys)))
        u, v = ((k - k[0]) / (k[-1] - k[0]) for k in (x, y))
        u = 1 - u if panel == "detras" else u  # vista desde detrás, la x crece hacia la izquierda
        alturas = np.full((len(y), len(x)), alto)
        alturas[[0, -1]] = alturas[:, [0, -1]] = -0.0003
        puntos = en(np.stack(np.meshgrid(x, y), -1).reshape(-1, 2), panel == "detras").reshape(len(y), len(x), 2)
        uv = np.stack(np.meshgrid(u, v), -1)
        return self.parche(m, panel, puntos, alturas, uv, borde >= 0.002, brillo)

    def ojete(self, panel, centro, alto=0.009):
        """El agujero cosido por el que sale un cordón: dos remates de hilo juntos."""
        return [self.presilla(panel, np.add(centro, [d, 0]), [0, 1], alto, 0.0017) for d in (-0.0014, 0.0014)]

    @staticmethod
    def _rejilla(m, v, uv, luz, hacia, lisa=False):
        filas, columnas = v.shape[:2]
        i, j = np.meshgrid(np.arange(filas - 1), np.arange(columnas - 1), indexing="ij")
        a = (i * columnas + j).ravel()
        caras = np.concatenate([
            np.stack([a, a + 1, a + columnas + 1], 1), np.stack([a, a + columnas + 1, a + columnas], 1)
        ])
        v, hacia = v.reshape(-1, 3), hacia.reshape(-1, 3)
        a, b, c = (v[caras[:, k]] for k in range(3))
        al_reves = (np.cross(b - a, c - a) * hacia[caras[:, 0]]).sum(1).sum() < 0
        caras = caras[:, ::-1] if al_reves else caras
        n = hacia if lisa else normales(v, caras)
        return m, v, n, caras, np.reshape(uv, (-1, 2))[caras], np.reshape(luz, (-1, 3))

    def pieza_doble(self, m, v, uv, luz, grosor, hacia, del_reves=None):
        """Una rejilla de tela con grosor: su cara, el revés y el canto redondo de los cuatro bordes.

        `hacia` dice hacia qué lado mira la cara en cada punto, y `del_reves`, el material de detrás si es otro.
        """
        filas, columnas = v.shape[:2]
        cara = self._rejilla(m, v, uv, luz, hacia)
        n = cara[2].reshape(v.shape)
        n = n * np.where((n * hacia).sum(-1, keepdims=True) < 0, -1, 1)
        dentro, oscura = v - n * np.asarray(grosor)[..., None], np.asarray(luz) * 0.72
        i = np.r_[np.arange(columnas), np.full(filas - 1, columnas - 1), np.arange(columnas - 2, -1, -1), np.zeros(filas - 1, int)]
        j = np.r_[np.zeros(columnas, int), np.arange(1, filas), np.full(columnas - 1, filas - 1), np.arange(filas - 2, -1, -1)]
        borde, normal = v[j, i], n[j, i]
        sale = np.cross(np.gradient(borde, axis=0), normal)
        sale *= np.sign((sale * (borde - v.mean((0, 1)))).sum())
        sale /= np.maximum(np.linalg.norm(sale, axis=1, keepdims=True), 1e-9)
        g = np.broadcast_to(np.asarray(grosor)[..., None] * 1.0, (*v.shape[:2], 1))[j, i]
        giros = np.linspace(0, np.pi, 5)
        canto = np.stack([borde + (np.cos(a) - 1) * g / 2 * normal + np.sin(a) * g / 2 * sale for a in giros], 1)
        miran = np.stack([np.cos(a) * normal + np.sin(a) * sale for a in giros], 1)
        lugar = np.repeat(np.asarray(uv)[j, i][:, None], 5, 1) + np.linspace(0, 0.06, 5)[:, None]
        tono = np.repeat(np.broadcast_to(luz, v.shape)[j, i][:, None], 5, 1)
        return [cara, self._rejilla(del_reves or m, dentro, uv, oscura, -n), self._rejilla(m, canto, lugar, tono, miran, True)]

    def cinta(self, panel, camino, ancho, altura, columna=tramas.CINTA, brillo=1.0):
        """Una tira de la hoja de costuras a lo largo de una línea del patrón. `altura(t)`, de 0 a 1 a lo largo."""
        camino = curva(camino, 0.003)
        avance = np.gradient(camino, axis=0)
        lado = np.stack([-avance[:, 1], avance[:, 0]], 1) / np.linalg.norm(avance, axis=1, keepdims=True)
        # De canto a canto: baja hasta la tela, sube y se redondea.
        a_traves, sube = np.array([-1, -1, -0.86, 0, 0.86, 1, 1]), np.array([-0.25, 0.55, 1, 1.05, 1, 0.55, -0.25])
        puntos = camino[:, None] + lado[:, None] * (a_traves[:, None] * ancho / 2)
        t = np.linspace(0, 1, len(camino))
        alto = altura(t)[:, None] * sube
        alto[[0, -1]] = -0.0004  # los extremos se meten en la tela
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(camino, axis=0), axis=1))]
        u = self.nombres.index("cintas") + 0.5 + (columna - a_traves * min(ancho, 0.0118) / 2) / tramas.COLUMNA
        uv = np.stack([np.tile(u / len(self.nombres), (len(s), 1)), np.tile(s[:, None] / tramas.PERIODO, 7)], -1)
        return self.parche(self.telas["costuras"], panel, puntos, alto, uv, False, brillo)

    def presilla(self, panel, centro, eje, largo=0.009, ancho=0.0020, alto=0.0007):
        """Un remate de hilo muy junto, como los que sujetan las trabillas y las bocas de los bolsillos."""
        eje = np.asarray(eje, float) / np.linalg.norm(eje)
        lado = np.array([-eje[1], eje[0]])
        t, c = np.linspace(-1, 1, 5), np.array([-1, -0.6, 0, 0.6, 1])
        puntos = np.asarray(centro) + eje * (t[:, None, None] * largo / 2) + lado * (c[:, None] * ancho / 2)
        alturas = np.tile(alto * np.array([-0.4, 0.7, 1, 0.7, -0.4]), (5, 1))
        alturas[[0, -1]] = -0.0003
        # Las hebras cruzan el remate a lo ancho: se leen a lo largo de la columna.
        u = self.nombres.index("cintas") + 0.5 + (tramas.PRESILLA + t * min(largo, 0.0115) / 2) / tramas.COLUMNA
        uv = np.stack([np.tile(u[:, None] / len(self.nombres), 5), np.tile(c * 0.02, (5, 1))], -1)
        return self.parche(self.telas["costuras"], panel, puntos, alturas, uv, False)

    def trabilla(self, panel, x, arriba, abajo, ancho=0.0110, alto=0.0028, base=0.0012):
        """La trabilla del cinturón: cosida arriba y abajo, y algo ahuecada en medio."""
        def altura(t):
            return base + alto * escalon(t, 0.06, 0.30) * escalon(-t, -0.94, -0.70)

        piezas = [self.cinta(panel, [[x, abajo], [x, arriba]], ancho, altura)]
        for y in (abajo + 0.0032, arriba - 0.0032):
            v = self.presilla(panel, [x, y], [1, 0], ancho * 0.86, 0.0019, base + 0.0009)
            piezas.append(v)
        return piezas

    def boton(self, m, hilo, panel, centro, radio, tonos, alto=0.0026, semilla=0, giro=0.4, en=None):
        """Botón de cuatro agujeros con su reborde y su hilo. `tonos` son sus colores lineales, que se jaspean.

        Va cosido en un punto del patrón o, si no está sobre la prenda sino sobre una pieza suelta, en `en`: sitio, eje y luz.
        """
        (sitio,), (eje,), (luz,) = [[a] for a in en] if en else self.lugar(panel, [centro])
        arriba = np.array([0, 0, 1.0]) - eje[2] * eje
        arriba /= np.linalg.norm(arriba)
        derecha = np.cross(arriba, eje)

        def poner(a, b, h):
            return sitio + np.multiply.outer(a, derecha) + np.multiply.outer(b, arriba) + np.multiply.outer(h, eje)

        # Perfil de dentro afuera: fondo del plato, reborde redondo y canto.
        r = np.array([0, 0.25, 0.45, 0.58, 0.66, 0.78, 0.90, 0.97, 1.0, 0.97, 0.90]) * radio
        h = np.array([0.62, 0.62, 0.62, 0.66, 0.88, 1.0, 0.94, 0.76, 0.50, 0.24, 0.0]) * alto + 0.0006
        angulo = np.linspace(0, 2 * np.pi, 29)
        a, b = np.cos(angulo)[:, None] * r, np.sin(angulo)[:, None] * r
        v = poner(a, b, np.tile(h, (len(angulo), 1)))
        azar = np.random.default_rng(semilla).uniform(0, 6.3, (4, 3))
        veta = sum(
            np.sin((a * np.cos(f) + b * np.sin(f)) / radio * (2.2 + k) + g + 1.6 * np.sin(b / radio * 2.5 + q))
            for k, (f, g, q) in enumerate(azar)
        ) / 4
        mezcla = escalon(veta, -0.35, 0.45)[..., None]
        color = tonos[0] + (tonos[1] - tonos[0]) * mezcla
        color = color * (0.72 + 0.28 * escalon(r, 0.52 * radio, 0.70 * radio))[:, None] * luz.mean()
        cuerpo = self._rejilla(m, v, np.zeros((*a.shape, 2)), color, np.broadcast_to(eje, v.shape))
        piezas, separados, ancho = [cuerpo], 0.20 * radio, 0.085 * radio
        agujeros = [np.array([i, j]) * separados for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        gira = np.array([[np.cos(giro), -np.sin(giro)], [np.sin(giro), np.cos(giro)]])
        agujeros = [gira @ g for g in agujeros]
        fondo = 0.62 * alto + 0.0006
        for g in agujeros:
            disco = np.linspace(0, 2 * np.pi, 11)
            aro = np.array([0, 1.0])
            v = poner(g[0] + np.cos(disco)[:, None] * aro * ancho * 1.5, g[1] + np.sin(disco)[:, None] * aro * ancho * 1.5,
                      np.full((len(disco), 2), fondo + 0.00005))
            piezas.append(self._rejilla(m, v, np.zeros((*v.shape[:2], 2)), np.full(v.shape, 0.012),
                                        np.broadcast_to(eje, v.shape), True))
        for i, j in ((0, 2), (1, 3)):
            t = np.linspace(0, 1, 7)
            p = agujeros[i] + (agujeros[j] - agujeros[i]) * t[:, None]
            camino = poner(p[:, 0], p[:, 1], fondo - 0.0003 + 0.00065 * np.sin(np.pi * t))
            piezas.append((hilo, *tubo(camino, ancho * 0.95, tapa=False, lados=5)))
        return piezas

    def sacar(self, panel, plano, separado, tenso=30):
        """Camino en el espacio de algo que cuelga por fuera de la tela, sin meterse en sus pliegues, y sus normales."""
        sitio, normal, _ = self.lugar(panel, plano)
        camino = sitio + normal * np.reshape(separado, (-1, 1))
        for _ in range(tenso):
            camino[1:-1, 1] = np.minimum(camino[1:-1, 1], (camino[:-2, 1] + camino[2:, 1]) / 2)
        return camino, normal

    def colgar(self, m, panel, linea, ancho, grueso, remate=None, brillo=1.15, separado=0.0008, cabo=None, salta=None):
        """Un cordón que sale de un agujero y cuelga por una línea del patrón. `remate` es el nudo de su punta:
        ancho, grueso y largo, y `cabo`, el material de la funda que lleva en su lugar. `separado` es su distancia a la
        tela: `salta`, si lo hay, el punto en el que pasa por encima de otro cordón."""
        linea = curva(linea, 0.003)
        if salta is not None:
            separado = separado + (grueso - 0.0003) * np.exp(-((np.linalg.norm(linea - salta, axis=1) / 0.013) ** 2))
        fuera = np.minimum(np.linspace(0, 1, len(linea)) * len(linea) / 3, 1)
        camino, normal = self.sacar(panel, linea, grueso / 2 + separado + (fuera - 1) * (grueso + 0.0025))
        # Lo que la tela se hunde de golpe el cordón lo salva recto.
        normal = np.stack([np.convolve(np.pad(k, 4, "edge"), np.ones(9) / 9, "valid") for k in normal.T], 1)
        color = (brillo * self.lugar(panel, linea)[2].mean(),) * 3
        piezas = [self.cordon(m, camino, normal, ancho, grueso, color)]
        if remate:
            ancho_en, grueso_en, largo = remate
            s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(camino, axis=0), axis=1))]
            t = np.linspace(s[-1] - largo * 0.8, s[-1], 9)
            punta = np.stack([np.interp(t, s, k) for k in camino.T], 1)
            punta += (punta[-1] - punta[0]) / np.linalg.norm(punta[-1] - punta[0]) * largo * 0.2
            suyas = normal[np.clip(np.searchsorted(s, t), 0, len(s) - 1)]
            abulta = np.array([0.55, 0.85, 0.98, 1, 1, 1, 0.97, 0.88, 0.7]) if not cabo else np.r_[0.86, np.ones(7), 0.9]
            piezas.append(self.cordon(
                cabo or m, punta + suyas * (grueso_en - grueso) / 2, suyas, ancho_en * abulta, grueso_en * abulta,
                color, lados=10,
            ))
            if cabo:  # el hueco de la punta
                hacia = (punta[-1] - punta[-2]) / np.linalg.norm(punta[-1] - punta[-2])
                boca = punta[-1] + suyas[-1] * (grueso_en - grueso) / 2 + hacia * np.array([[-0.001], [0], [0.0003]])
                piezas.append(self.cordon(cabo, boca, suyas[-3:], ancho_en * 0.62, grueso_en * 0.62, (0.03,) * 3))
        return piezas

    def vuelta(self, panel, lineas, lado, alto, abulta=0.0022, columnas=30):
        """El bajo de una pernera vuelto hacia fuera: una tira más que la rodea, con su canto arriba."""
        bajo = [lineas[k][-1, 1] for k in ("entrepierna", "costado")]
        sube = np.r_[0, 0, 0.0008, np.linspace(0.004, alto - 0.0015, 7), alto, alto + 0.0002, alto - 0.0004]
        alza = np.r_[-0.0012, 0.0008, 0.0020, np.full(7, 1.0) * abulta, abulta * 0.85, abulta * 0.45, -0.0002]
        dentro, fuera = (np.interp(y + sube, *lineas[k][::-1, ::-1].T) for y, k in zip(bajo, ("entrepierna", "costado")))
        parte = np.linspace(0, 1, columnas)
        ancho = dentro[:, None] + (fuera - dentro)[:, None] * parte
        puntos = np.stack([ancho * lado, bajo[0] + (bajo[1] - bajo[0]) * parte + sube[:, None]], -1)
        # En la rejilla de la tela, para que los dientes sigan los de la pernera.
        sitio, normal, luz = self.lugar(panel, puntos)
        for k in (0, -1):  # en las costuras, la normal de los dos paneles
            normal[:, k] = normal[:, k] - (normal[:, k] @ [0, 0, 1])[:, None] * [0, 0, 1]
        normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
        v = sitio + normal * alza[:, None, None]
        v[..., 2] -= np.where(np.arange(len(sube)) < 2, 0.0016, 0)[:, None]
        sombra = np.r_[0.55, 0.8, np.ones(8), 1.04, 0.9, 0.5]
        return self._rejilla(self.telas["tela"], v, puntos / tramas.PERIODO, luz * sombra[:, None, None], normal)

    def cordon(self, m, camino, normal, ancho, grueso, color=(1, 1, 1), lados=8, vuelta=0.012, puntas=(True, True)):
        """Un cordón plano o redondo: su corte es una elipse de `ancho` por `grueso`, con el lado plano contra la tela."""
        avance = np.gradient(camino, axis=0)
        avance /= np.linalg.norm(avance, axis=1, keepdims=True)
        lado = np.cross(avance, normal)
        lado /= np.linalg.norm(lado, axis=1, keepdims=True)
        fuera = np.cross(lado, avance)
        a = np.linspace(0, 2 * np.pi, lados + 1)
        ancho, grueso = (np.broadcast_to(np.asarray(q, float), len(camino)).copy() for q in (ancho, grueso))
        camino, r = camino.copy(), np.ones(len(camino))
        for extremo, redonda in zip((0, -1), puntas):
            r[extremo] = 0.05 if redonda else 1
        corte = np.cos(a)[:, None] * lado[:, None] * (ancho * r / 2)[:, None, None]
        corte = corte + np.sin(a)[:, None] * fuera[:, None] * (grueso * r / 2)[:, None, None]
        v = camino[:, None] + corte
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(camino, axis=0), axis=1))]
        uv = np.stack([np.tile(a / (2 * np.pi) * vuelta, (len(s), 1)), np.tile(s[:, None], len(a))], -1) / tramas.PERIODO
        # Por debajo, contra la tela, casi no le llega luz.
        luz = np.asarray(color) * (0.78 + 0.22 * np.sin(a))[None, :, None] * np.ones((len(s), 1, 1))
        return self._rejilla(m, v, uv, luz, corte)


def arrimar(luz, tejida, panel, linea, radio, fuerza):
    """Oscurece la tela alrededor de algo que está encima o que se hunde en ella. Solo en su panel."""
    plano, suyo = tejida.por_vertice()
    lejos = np.linalg.norm(plano[:, None] - np.asarray(curva(linea, radio))[None], axis=2).min(1)
    cerca = np.exp(-((lejos / radio) ** 2)) * (suyo == panel)
    return luz * (1 - fuerza * cerca)[:, None]
