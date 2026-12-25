"""Tejidos y costuras dibujados por código: color y relieve en losetas que se repiten, sin nada de las fotos.

La tela, sus costuras y sus detalles salen de una misma `Trama`, así que casan. Todo en metros: x a lo ancho, y a lo alto.
"""

import numpy as np
from cabeza.geometria import escalon
from cabeza.imagen import a_lineal, a_srgb, guardar

PERIODO = 0.024  # lado de la loseta de tela; toda trama y toda costura se repite a esa distancia
COLUMNA = 0.028  # ancho de cada costura en la hoja de todas
COSTURAS = ("lateral", "sencilla", "centro", "canto", "pespunte", "cinturilla", "cintas", "vuelta")
PUNTADA, HILO = 0.003, 0.00032  # largo de cada puntada, contando el hueco, y radio del hilo
CINTA, PRESILLA = -0.007, 0.007  # centro de la trabilla y del remate de hilo dentro de la columna `cintas`


def ruido(x, y, corte, semilla):
    """Ruido que casa por los bordes de una rejilla, con detalles de unos `corte` metros (a lo alto y a lo ancho)."""
    partes = corte[0] / abs(y[1, 0] - y[0, 0]), corte[1] / abs(x[0, 1] - x[0, 0])
    fy, fx = np.meshgrid(*(np.fft.fftfreq(n) * parte for n, parte in zip(x.shape, partes)), indexing="ij")
    azar = np.random.default_rng(semilla).normal(size=x.shape)
    h = np.fft.ifft2(np.fft.fft2(azar) * np.exp(-4 * (fx**2 + fy**2))).real
    return h / h.std()


def normales_de(h, ancho, alto):
    """Mapa de normales de una altura en metros sobre una imagen que mide `ancho` por `alto` metros."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * ancho / h.shape[1])
    dy = (np.roll(h, 1, 0) - np.roll(h, -1, 0)) / (2 * alto / h.shape[0])
    n = np.stack([-dx, -dy, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) / 2 + 0.5


def rejilla(ancho, alto, columnas, filas):
    """Lugar de cada píxel, con la fila 0 arriba."""
    x, y = (np.arange(columnas) + 0.5) / columnas * ancho, alto - (np.arange(filas) + 0.5) / filas * alto
    return np.meshgrid(x, y)


class Sarga:
    """Tela de cordoncillos en diagonal. `ondas` son las vueltas que dan en una loseta, a lo ancho y a lo alto."""

    def __init__(self, color, hilo, ondas=(28, -28), relieve=0.00005, contraste=0.10):
        self.color, self.hilo = (a_lineal(np.array(c) / 255) for c in (color, hilo))
        self.ondas, self.relieve, self.contraste = ondas, relieve, contraste

    def __call__(self, x, y):
        """Altura y color lineal en cada punto."""
        kx, ky = (2 * np.pi * o / PERIODO for o in self.ondas)
        lomo = 0.5 + 0.5 * np.cos(kx * x + ky * y)
        # Cada cordoncillo son hilos que pasan por encima de otros: se marca a lo largo de él.
        paso = 0.5 + 0.5 * np.cos(2 * np.pi * 40 / PERIODO * y + 0.5 * (kx * x + ky * y))
        grano = ruido(x, y, (0.00014, 0.0001), 1)
        h = self.relieve * (lomo**0.7 * (0.75 + 0.25 * paso)) + 0.000006 * grano
        tono = 1 + self.contraste * (lomo - 0.5) * 2 + 0.05 * (paso - 0.5) * lomo + 0.025 * grano
        tono = tono * (1 + 0.018 * ruido(x, y, (0.0025, 0.0008), 2))
        return h, self.color * tono[..., None]


class Punto:
    """Punto de dos hilos: dientes claros al tresbolillo sobre un fondo más oscuro, que suben en diagonal."""

    CELDA = np.array([0.004, 0.003])

    def __init__(self, claro, oscuro, hilo, relieve=0.00032):
        self.claro, self.oscuro, self.hilo = (a_lineal(np.array(c) / 255) for c in (claro, oscuro, hilo))
        self.relieve, self.color = relieve, (self.claro + self.oscuro) / 2

    def _diente(self, u, v):
        """Un bucle: el tronco a la izquierda y un gancho que cae hacia la derecha. u y v, de -0.5 a 0.5."""
        tronco = np.exp(-(((u + 0.13 - 0.10 * v) / 0.17) ** 4) - ((v + 0.02) / 0.40) ** 4)
        gancho = np.exp(-(((u - 0.17) / 0.15) ** 2) - ((v - 0.18 + 0.9 * (u - 0.10)) / 0.13) ** 2)
        return np.maximum(tronco, 0.9 * gancho)

    def __call__(self, x, y):
        azar = [ruido(x, y, (c, c), s) for c, s in ((0.0022, 3), (0.0022, 4), (0.0030, 5))]
        u, v = x / self.CELDA[0] + 0.05 * azar[0], y / self.CELDA[1] + 0.06 * azar[1]
        diente = np.zeros_like(x)
        for salto in (0, 0.5):
            diente = np.maximum(diente, self._diente(*((w + salto + 0.5) % 1 - 0.5 for w in (u, v))))
        # Las fibras de cada hilo: finas y a lo alto en el claro, retorcidas en el oscuro.
        fibra, torcido = ruido(x, y, (0.0005, 0.0001), 6), 0.5 + 0.5 * np.cos(2 * np.pi * (v * 4 + u * 3))
        h = self.relieve * diente + 0.00006 * torcido * (1 - diente) + 0.000014 * fibra
        mezcla = np.clip(escalon(diente, 0.15, 0.62) + 0.05 * fibra, 0, 1)[..., None]
        tono = (1 + 0.05 * fibra + 0.05 * azar[2]) * (0.80 + 0.20 * diente)
        fondo = self.oscuro * (0.86 + 0.28 * torcido * (1 - diente))[..., None]
        return h, (fondo + (self.claro - fondo) * mezcla) * tono[..., None]


class Felpa:
    """Punto liso por su derecho: columnas de uves, una dentro de otra, con algo de pelusa por encima.

    `columna` y `vuelta` son el ancho y el alto de cada punto: tienen que caber un número entero de veces en la loseta.
    """

    def __init__(self, color, hilo=None, columna=0.0012, vuelta=0.0010, relieve=0.00013, contraste=0.24, pelusa=1.0):
        self.color, self.hilo = (a_lineal(np.array(c) / 255) for c in (color, hilo or color))
        self.columna, self.vuelta, self.relieve, self.contraste, self.pelusa = columna, vuelta, relieve, contraste, pelusa

    def __call__(self, x, y):
        azar = [ruido(x, y, c, s) for c, s in (((0.0030, 0.0008), 21), ((0.0012, 0.0012), 22), ((0.0004, 0.00012), 23))]
        u = (x / self.columna + 0.035 * azar[0]) % 1 - 0.5
        v = y / self.vuelta + 0.05 * azar[1]
        lado = np.abs(u)
        # Cada uve son dos hebras que suben hacia fuera. La derecha se ve algo más: el hilo está retorcido hacia ella.
        hebra = np.exp(-(((lado - 0.25) / 0.19) ** 4)) * np.where(u > 0, 1.0, 0.86)
        punto = 0.5 + 0.5 * np.cos(2 * np.pi * (v - 1.7 * lado))
        h = hebra * (0.45 + 0.55 * punto**0.7)
        tono = 1 + self.contraste * (h - 0.55) + 0.030 * self.pelusa * azar[2] + 0.012 * azar[0]
        return self.relieve * h + 0.000008 * self.pelusa * azar[2], self.color * tono[..., None]


class Canale:
    """El canalé de unos puños: el mismo punto en lomos a lo alto, separados por surcos adonde llega menos luz."""

    def __init__(self, base, ancho=0.004, hondo=0.0008, sombra=0.42):
        self.base, self.ancho, self.hondo, self.sombra = base, ancho, hondo, sombra
        self.color, self.hilo = base.color, base.hilo

    def __call__(self, x, y):
        h, color = self.base(x, y)
        lomo = np.clip(0.62 + 0.75 * np.cos(2 * np.pi * x / self.ancho), 0, 1) ** 0.6
        return h * (0.4 + 0.6 * lomo) + self.hondo * lomo, color * (1 - self.sombra * (1 - lomo))[..., None]


class Lamina:
    """Una imagen de tela en la que se cose: altura, color y luz de cada punto."""

    def __init__(self, trama, ancho, alto, columnas, filas):
        self.trama, self.ancho, self.alto = trama, ancho, alto
        self.x, self.y = rejilla(ancho, alto, columnas, filas)
        self.h, self.color = trama(self.x, self.y)

    def ensombrecer(self, cuanto):
        """Quita de 0 a 1 de la luz de un hueco. En una tela clara rebota dentro: queda menos oscuro y con más color.

        Es el ajuste de Jiménez y otros (2016) para la luz del ambiente entre paredes de un color.
        """
        luz, c = (1 - cuanto)[..., None], self.color
        rebota = ((luz * (2.0404 * c - 0.3324) + 0.6417 - 4.7951 * c) * luz + 2.7552 * c + 0.6903) * luz
        self.color *= np.maximum(luz, rebota)

    def pespunte(self, d, s, hondo=0.00035):
        """Una fila de puntadas. `d` es la distancia a ella y `s`, el camino recorrido."""
        largo = np.abs((s / PUNTADA) % 1 - 0.5) * PUNTADA
        fuera = np.hypot(d, np.maximum(largo - (PUNTADA * 0.36 - HILO), 0)) / HILO
        hilo = np.sqrt(np.clip(1 - fuera**2, 0, 1))
        cubre = np.clip((1.05 - fuera) / 0.25, 0, 1)
        # La puntada aprieta la tela: queda hundida y con sombra alrededor, sobre todo donde entra la aguja.
        hoyo = np.exp(-((d / 0.0011) ** 2)) * (0.65 + 0.35 * np.cos(2 * np.pi * s / PUNTADA + np.pi))
        torcido = 0.88 + 0.12 * np.cos(2 * np.pi * (s / 0.0005 + d / 0.0008))
        self.h += cubre * (0.0003 * hilo + 0.00003 * torcido) - hondo * hoyo
        self.ensombrecer(0.30 * hoyo * (1 - cubre))
        self.color += (self.trama.hilo * (0.62 + 0.38 * hilo * torcido)[..., None] - self.color) * cubre[..., None]

    def surco(self, d, hondo=0.0008, ancho=0.0007, oscuro=0.55):
        """Donde se juntan dos piezas."""
        raya = np.exp(-((d / ancho) ** 2))
        self.h -= hondo * raya
        self.ensombrecer(oscuro * raya)

    def arrugar(self, d, s, desde, hasta, fuerza=0.00022, semilla=0):
        """Los fruncidos pequeños de una costura que ha encogido, entre dos distancias a ella."""
        azar = np.random.default_rng(semilla)
        onda = sum(np.cos(2 * np.pi * k * s / PERIODO + azar.uniform(0, 6.3) + 400 * d) / k**0.4 for k in (3, 4, 6))
        zona = escalon(d, desde - 0.002, desde + 0.001) * escalon(-d, -hasta - 0.002, -hasta + 0.001)
        self.h += fuerza * onda * zona
        self.color *= (1 + 0.09 * onda * zona)[..., None]

    def escalon_de(self, d, alto, borde=0.0006):
        """Más tela a un lado (d > 0) que al otro: sube y el filo se gasta y aclara."""
        self.h += alto * escalon(d, -borde, borde)
        self.color *= (1 + 0.10 * np.exp(-(((d - borde * 1.4) / 0.0007) ** 2)))[..., None]

    def guardar(self, texturas, nombre, aclarar=1.0):
        """Deja sus dos imágenes y devuelve sus rutas: color y relieve."""
        rutas = texturas / f"{nombre}-color.jpg", texturas / f"{nombre}-relieve.jpg"
        guardar(a_srgb(np.clip(self.color * aclarar, 0, 1)), rutas[0])
        guardar(normales_de(self.h, self.ancho, self.alto), rutas[1])
        return rutas


def tela(trama, lado=512):
    return Lamina(trama, PERIODO, PERIODO, lado, lado)


def costuras(trama, arruga=1.0, nombres=COSTURAS, tira=None, filas=(0.0062,)):
    """Las costuras puestas en columnas; cada una va de abajo arriba por el centro de la suya.

    La distancia negativa queda a la izquierda. `arruga` dice cuánto han encogido y `nombres`, cuáles lleva la hoja.
    En la `union` con el canalé de abajo o de un puño, `tira` es su trama y `filas`, las distancias de sus pespuntes.
    """
    hoja = Lamina(trama, COLUMNA * len(nombres), PERIODO, 256 * len(nombres), 256)
    ancho = hoja.x.shape[1] // len(nombres)
    for i, nombre in enumerate(nombres):
        trozo = Lamina.__new__(Lamina)
        zona = np.s_[:, i * ancho : (i + 1) * ancho]
        trozo.trama, trozo.h, trozo.color = trama, hoja.h[zona].copy(), hoja.color[zona].copy()
        d, s = hoja.x[zona] - (i + 0.5) * COLUMNA, hoja.y[zona]
        if nombre == "lateral":  # las dos telas, vueltas hacia atrás y pespunteadas
            trozo.h += 0.0005 * escalon(d, 0, 0.001) * escalon(-d, -0.0090, -0.0072)
            trozo.arrugar(d, s, 0.0006, 0.0062, 0.00026 * arruga, 1)
            trozo.surco(d)
            trozo.pespunte(d - 0.0066, s)
        elif nombre == "sencilla":
            trozo.arrugar(d, s, -0.004, 0.004, 0.00012 * arruga, 2)
            trozo.surco(d, 0.0007)
        elif nombre == "centro":
            trozo.h += 0.0005 * escalon(d, 0, 0.001) * escalon(-d, -0.0090, -0.0075)
            trozo.arrugar(d, s, 0.0006, 0.0065, 0.0002 * arruga, 3)
            trozo.surco(d)
            trozo.pespunte(d - 0.0016, s)
            trozo.pespunte(d - 0.0070, s + PUNTADA / 3)
        elif nombre in ("canto", "vuelta"):  # la boca de un bolsillo y el borde de una tapeta
            trozo.escalon_de(-d, 0.0013)
            trozo.ensombrecer(0.68 * np.exp(-(((d - 0.0009) / 0.0011) ** 2)))
            if nombre == "canto":
                trozo.arrugar(d, s, -0.0062, -0.0008, 0.00024 * arruga, 4)
                trozo.pespunte(d + 0.0065, s)
        elif nombre == "pespunte":
            trozo.arrugar(d, s, -0.005, 0.005, 0.00010 * arruga, 5)
            trozo.pespunte(d, s)
        elif nombre == "doble":  # dos filas junto al borde de una pieza puesta encima
            trozo.arrugar(d, s, 0.0010, 0.0100, 0.00012 * arruga, 8)
            trozo.pespunte(d - 0.0030, s)
            trozo.pespunte(d - 0.0085, s + PUNTADA / 2)
        elif nombre == "cinturilla":
            trozo.escalon_de(d, 0.0010)
            trozo.ensombrecer(0.50 * np.exp(-(((d + 0.0008) / 0.0010) ** 2)))
            trozo.pespunte(d - 0.0019, s)
        elif nombre in ("union", "recubierta"):
            # Van a lo ancho de la prenda: el punto sube desde la costura, no a lo largo de ella.
            debajo = tira if tira and nombre == "union" else trama
            for pieza, suya in ((trama, d > 0), (debajo, d <= 0)):
                h, color = pieza(s.T, (d + COLUMNA / 2).T)
                trozo.h = np.where(suya, h.T, trozo.h)
                trozo.color = np.where(suya[..., None], color.transpose(1, 0, 2), trozo.color)
            if nombre == "union":  # la tela, vuelta sobre sí misma, abulta y proyecta sombra en el canalé
                hasta = max(filas)
                trozo.h += 0.0011 * escalon(d, -0.0002, 0.0012) * (0.55 + 0.45 * escalon(-d, -hasta - 0.002, -hasta))
                trozo.arrugar(d, s, 0.0010, hasta, 0.00020 * arruga, 7)
                trozo.ensombrecer(0.55 * np.exp(-((np.minimum(d - 0.0002, 0) / 0.0016) ** 2)) * (d < 0.0003))
                for fila in filas:
                    trozo.pespunte(d - fila, s + fila)
            else:  # costura de recubrimiento: dos filas de aguja y, entre ellas, los hilos que van y vienen
                dentro = escalon(d, 0.0006, 0.0012) * escalon(-d, -0.0074, -0.0068)
                vaiven = 0.5 + 0.5 * np.cos(2 * np.pi * (s / 0.0012 + 0.35 * np.sin((d - 0.0008) / 0.0060 * np.pi)))
                trozo.h += dentro * (0.0005 + 0.00026 * vaiven)
                trozo.color += (trama.hilo * (0.66 + 0.46 * vaiven)[..., None] - trozo.color) * (0.85 * dentro)[..., None]
                trozo.surco(d, 0.0009, 0.0008)
                for fila in (0.0018, 0.0062):
                    trozo.pespunte(d - fila, s)
        else:  # cintas: a la izquierda, la tela de una trabilla y, a la derecha, un remate de hilo muy junto
            lado = np.abs(d - CINTA)
            trozo.h += 0.0004 * escalon(-lado, -0.0055, -0.0042)
            trozo.pespunte(lado - 0.0036, s)
            macizo = (d > 0)[..., None]
            vueltas = 0.5 + 0.5 * np.cos(2 * np.pi * d / 0.0007)
            trozo.color = np.where(macizo, trama.hilo * (0.60 + 0.40 * vueltas)[..., None], trozo.color)
            trozo.h = np.where(macizo[..., 0], 0.00022 * np.sqrt(vueltas), trozo.h)
        hoja.h[zona], hoja.color[zona] = trozo.h, trozo.color
    return hoja


def fruncido(trama, alto, filas=(), ancho=0.12, hondo=0.0014, pliegue=0.0048):
    """Una tira recogida sobre una goma, con la costura de abajo. `filas` son las alturas de sus pespuntes."""
    tira = Lamina(trama, ancho, alto, 1280, 448)
    x, y = tira.x, tira.y
    azar, cuantos = np.random.default_rng(11), round(ancho / pliegue)
    centros = (np.arange(cuantos) + azar.uniform(-0.32, 0.32, cuantos)) * ancho / cuantos
    fuerza, tuerce = azar.uniform(0.45, 1.0, cuantos), azar.uniform(-0.06, 0.06, cuantos)
    surcos = np.zeros_like(x)
    # En los pespuntes los pliegues van apretados; entre dos, la tela se ahueca.
    atado = np.maximum.reduce([np.exp(-(((y - f) / 0.0045) ** 2)) for f in (0, *filas)])
    for c, f, t in zip(centros, fuerza, tuerce):
        d = (x - c - t * (y - alto / 2) - 0.0002 * np.sin(y * 150 + c * 900) + ancho / 2) % ancho - ancho / 2
        surcos = np.maximum(surcos, f * np.exp(-np.abs(d / (0.0009 + 0.0003 * (1 - atado))) ** 1.5))
    tira.h -= hondo * surcos * (0.75 + 0.45 * atado)
    tira.h += 0.0006 * (1 - atado) - 0.0006 * escalon(y, alto - 0.004, alto)
    tira.color *= ((1.08 - 0.52 * surcos) * (1 + 0.10 * (1 - atado) - 0.06 * atado))[..., None]
    for f in filas:
        tira.pespunte(y - f, x, 0.0005)
    tira.pespunte(y - 0.0024, x, 0.0005)
    tira.surco(y, 0.0010, 0.0012, 0.6)
    return tira


def ojal(trama, largo, vivo, margen=0.012, marco=0.0030, boton=None):
    """Un bolsillo de ojal: dos vivos con la raja en medio, su marco pespunteado y un remate de hilo en cada punta.

    `boton` es la distancia del centro de la raja a la del agujero del botón, que va debajo.
    """
    abajo = margen + (boton or 0)
    hoja = Lamina(trama, largo + 2 * margen, vivo + margen + abajo, 1024, 384 if boton is None else 448)
    x, y = hoja.x - hoja.ancho / 2, hoja.y - abajo - vivo / 2
    dx, dy = np.abs(x) - largo / 2, np.abs(y) - vivo / 2
    fuera, s = np.maximum(dx, dy), np.where(dx > dy, y, x)
    hoja.arrugar(fuera, s, 0.0006, 0.006, 0.00012, 6)
    alto = np.clip(np.abs(y) / (vivo / 2), 0, 1)
    dentro = escalon(-fuera, -0.0003, 0.0005)
    hoja.h += dentro * (0.0005 + 0.0007 * np.sqrt(np.clip(1 - (2 * alto - 1) ** 2, 0, 1)))
    hoja.surco(fuera, 0.0005, 0.0006, 0.45)
    raja = np.exp(-((y / 0.0008) ** 2)) * escalon(-dx, -0.0006, 0.0006)
    hoja.h -= 0.0012 * raja
    hoja.ensombrecer(0.88 * raja)
    if marco:
        hoja.pespunte(fuera - marco, s)
    remates = [(np.abs(x) - largo / 2 - 0.0002, y, vivo / 2 + 0.0012, 0.0010)]
    if boton is not None:  # el agujero, a lo alto y rematado con hilo
        z = y + boton
        remates += [(np.abs(x) - 0.0011, z, 0.0085, 0.0009), (np.abs(z) - 0.0085, x, 0.0020, 0.0010)]
        hoja.ensombrecer(0.8 * np.exp(-((x / 0.0005) ** 2)) * escalon(-np.abs(z), -0.0085, -0.0075))
    for lejos, largo_en, hasta, ancho in remates:
        macizo = escalon(-np.abs(lejos), -ancho - 0.0002, -ancho + 0.0002) * escalon(-np.abs(largo_en), -hasta, -hasta + 0.0004)
        vueltas = 0.5 + 0.5 * np.cos(2 * np.pi * largo_en / 0.0007)
        hoja.h += macizo * 0.00035 * np.sqrt(vueltas)
        hoja.color += (trama.hilo * (0.6 + 0.4 * vueltas)[..., None] - hoja.color) * macizo[..., None]
    return hoja
