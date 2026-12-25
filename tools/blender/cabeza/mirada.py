"""Ojos de mi cabeza: los globos, que giran, y lo que se mueve con los párpados: su sombra, el lagrimal y las pestañas.

Los párpados de esta malla piden un globo de 16 mm de radio, mayor que el de verdad: así llega a las dos esquinas y
no hace falta rellenarlas. El iris se pinta fibra a fibra, con los colores del de las fotos.
"""

import math

import numpy as np

from .escena import material, pieza
from .escultura import GLOBO
from .geometria import ESPEJO, escalon
from .imagen import a_lineal, a_srgb, guardar, muestrear
from .mechones import trazar
from .ojos import humedad, rejilla

IRIS = 0.0064
PUPILA = 0.31  # respecto al iris
ABOMBA = 0.0005  # lo que sobresale la córnea de la esfera
CORNEA = math.radians(50)  # inclinación de su superficie en el borde del iris
LIMBO, HASTA = math.asin(IRIS / GLOBO), math.radians(98)  # del borde del iris a donde acaba el globo
PARTE = 0.44  # lo que ocupa el iris en la textura; el blanco va más apretado
BARNIZ = 0.035  # rugosidad de la humedad que da el brillo
FINA = 0.00007  # lo que separa la película de la superficie del ojo
LAGRIMAL = 0.0034  # hasta dónde llega desde la esquina de la nariz
BLANCO = np.array([0.640, 0.560, 0.515])  # lineal: el de verdad no es blanco
ROSA = np.array([0.600, 0.285, 0.245])
FILO, RAIZ = 1, (3, 4)  # filas de `Ict.parpado`: el filo pegado al globo y entre las que nacen las pestañas
SIEN, NARIZ = 0, 20  # columnas de las esquinas


# --- globo -----------------------------------------------------------------------------------------

def _globo(lado):
    """Vértices, cuadros, normales y uv (por vértice) de un ojo, desde su centro. `lado` es 1 en el izquierdo.

    En el iris las normales son las de la córnea, que es donde se ve el brillo; `relieve` devuelve al color la luz de
    una superficie plana.
    """
    gajos = 48
    t, blanco = np.array([0, 0.2, 0.4, 0.6, 0.8, 0.93]), np.linspace(LIMBO, HASTA, 15)
    radio = np.r_[t * IRIS, GLOBO * np.sin(blanco)]
    delante = np.r_[np.sqrt(GLOBO**2 - (t * IRIS) ** 2) + ABOMBA * (1 - t * t) ** 2, GLOBO * np.cos(blanco)]
    inclina = np.r_[t * CORNEA, blanco]
    dibujo = np.r_[t * PARTE, PARTE + (0.99 - PARTE) * (blanco - LIMBO) / (HASTA - LIMBO)]
    anillos, giro = len(radio) - 1, np.arange(gajos) / gajos * 2 * math.pi

    def girar(r, y):
        r, y = np.repeat(r, gajos), np.repeat(y, gajos)
        return np.c_[r * np.tile(np.cos(giro), anillos + 1), -y, r * np.tile(np.sin(giro), anillos + 1)]

    a = np.arange(gajos * anillos)
    b = a - a % gajos + (a + 1) % gajos
    c, s = math.cos(x := math.radians(1.5) * lado), math.sin(x)  # los ojos convergen un poco
    vuelta = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    uv = girar(dibujo, dibujo)[:, [0, 2]] * [lado, 1] / 2 + 0.5
    return (
        girar(radio, delante) @ vuelta, np.c_[a, a + gajos, b + gajos, b],
        girar(np.sin(inclina), np.cos(inclina)) @ vuelta, uv,
    )


def _disco(lado):
    """Distancia al centro y ángulo de cada píxel de un disco que llena la imagen."""
    eje = (np.arange(lado) + 0.5) / lado * 2 - 1
    x, y = np.meshgrid(eje, -eje)
    return np.hypot(x, y), np.arctan2(y, x)


def relieve(lado=128):
    """Mapa de normales que deja el iris plano bajo la curva de la córnea."""
    r, giro = _disco(lado)
    t = r / PARTE
    inclina = 0.86 * CORNEA * np.minimum(t, 0.93) * (1 - escalon(t, 0.90, 1.02))
    n = np.stack([-np.sin(inclina) * np.cos(giro), -np.sin(inclina) * np.sin(giro), np.cos(inclina)], -1)
    return n / 2 + 0.5


def _fibras(azar, angulos=2048, pasos=320):
    """Relieve del iris desplegado: una fila por distancia a la pupila y una columna por ángulo, de 0 a 1."""
    t = (np.arange(pasos) + 0.5) / pasos
    sale = np.full((pasos, angulos), 0.30, np.float32)
    onda = sum(azar.normal(0, 1) * np.sin(k * np.arange(angulos) / angulos * 2 * math.pi + azar.uniform(0, 6.3)) for k in range(3, 24))
    collar = 0.30 + 0.022 * onda / onda.std()  # corona que rodea la pupila, en zigzag
    tandas = ((900, 1.6, 0.16, 0.36), (520, 2.4, 0.30, 0.62), (190, 3.2, 0.55, 1.0))
    for cuantas, grueso, menos, mas in tandas:
        for centro, ancho, fuerza in zip(
            azar.uniform(0, angulos, cuantas), azar.uniform(0.6, 1.4, cuantas) * grueso, azar.uniform(menos, mas, cuantas)
        ):
            nace, acaba = (0.0, azar.uniform(0.22, 0.40)) if azar.random() < 0.35 else (azar.uniform(0.16, 0.36), azar.uniform(0.72, 1.05))
            va = centro + azar.normal(0, 11) * np.sin(azar.uniform(0, 6.3) + azar.uniform(2, 7) * t) * t
            peso = fuerza * escalon(t, nace - 0.03, nace + 0.05) * (1 - escalon(t, acaba - 0.16, acaba))
            abre = ancho * (0.75 + 0.7 * t)
            for salto in range(-9, 10):
                columna = np.floor(va).astype(int) + salto
                m = np.exp(-(((columna + 0.5 - va) / abre) ** 2)) * peso
                fila = np.arange(pasos)
                sale[fila, columna % angulos] += (1 - sale[fila, columna % angulos]) * m * 0.8
    # Huecos oscuros entre las fibras, justo por fuera de la corona.
    for _ in range(26):
        a, b, alto, ancho = azar.uniform(0, angulos), azar.uniform(0.34, 0.60), azar.uniform(0.035, 0.085), azar.uniform(14, 34)
        lejos = np.abs((np.arange(angulos) - a + angulos / 2) % angulos - angulos / 2)
        sale *= 1 - 0.50 * np.exp(-(((t[:, None] - b) / alto) ** 2) - (lejos / ancho) ** 2)
    return sale, collar


def _anillos(foto, centro, radio, pasos=96):
    """Color típico del iris a cada distancia, sin lo que tapan los párpados, y el del blanco."""
    angulo = np.linspace(0, 2 * math.pi, 720, endpoint=False)
    perfil = []
    for r in np.linspace(0, 1.12, pasos) * radio:
        alto = r * np.sin(angulo)
        a = np.abs(alto) < 0.4 * radio
        color = muestrear(foto, centro[0] + r * np.cos(angulo[a]), centro[1] + alto[a])
        perfil.append(np.percentile(color, 45, axis=0))
    perfil = np.array(perfil)
    for _ in range(3):
        perfil[1:-1] = (perfil[:-2] + 2 * perfil[1:-1] + perfil[2:]) / 4
    a = np.abs(np.sin(angulo)) < 0.15
    x, y = (centro[k] + 1.2 * radio * f(angulo[a]) for k, f in ((0, np.cos), (1, np.sin)))
    return perfil, np.median(muestrear(foto, x, y), axis=0)


def textura(foto, iris, lado=1024):
    """El disco de los dos ojos, en color lineal: iris, pupila, blanco y venillas."""
    azar, (r, giro) = np.random.default_rng(11), _disco(lado)
    t = r / PARTE
    perfiles, blancos = zip(*(_anillos(foto, iris[x], iris["radio"]) for x in ("der", "izq")))
    perfil, blanco = a_lineal(np.mean(perfiles, 0)), a_lineal(np.mean(blancos, 0))
    perfil = perfil * (blanco.mean() / blanco) ** 0.8  # sin el color de la luz, que es el que toma el blanco del ojo
    # Solo el tono, y solo del medio: por dentro hay reflejos y por fuera, la piel de los párpados.
    tono = perfil / perfil.mean(1, keepdims=True)
    en = np.clip(t, 0.42, 0.62) / 1.12 * (len(tono) - 1)
    tono = np.stack([np.interp(en, np.arange(len(tono)), c) for c in tono.T], -1)
    tono = tono + (np.array(iris["tono"]) - tono) * 0.45  # en unas fotos no se ve limpio: `puntos.json` dice hacia cuál va

    fibras, collar = _fibras(azar)
    pasos, angulos = fibras.shape
    columna = (giro / (2 * math.pi) * angulos).astype(int) % angulos
    dentro = np.clip((t - PUPILA) / (1 - PUPILA), 0, 0.999)
    fibra, corona = fibras[(dentro * pasos).astype(int), columna], collar[columna]
    cerca = 1 - escalon(dentro + 0.10 * (fibra - 0.5), corona - 0.17, corona + 0.13)  # de la corona hacia dentro
    claro = 0.021 + 0.129 * fibra * (1 + 0.22 * np.exp(-(((dentro - corona) / 0.06) ** 2)))
    claro = claro * (1 - 0.10 * cerca) * (1 + 0.30 * escalon(-np.sin(giro) * t, -0.4, 0.8))
    color = claro[..., None] * tono**0.85 * (np.array([1.20, 1.04, 0.80]) ** (0.8 * cerca)[..., None])
    color = color * (1 - 0.86 * escalon(t, 0.70, 0.99)[..., None] * [1.0, 0.95, 0.89])
    # Pupila, con su borde pardo.
    color = color * (1 - 0.55 * np.exp(-(((t - PUPILA) / 0.035) ** 2)))[..., None]
    negro = 1 - escalon(t, PUPILA - 0.022 + 0.002 * np.sin(7 * giro), PUPILA + 0.014)
    color = color + (0.0035 - color) * negro[..., None]

    fuera = escalon(t, 0.93, 1.07)[..., None]
    return color * (1 - fuera) + _lo_blanco(azar, r, giro) * fuera


def _lo_blanco(azar, r, giro):
    """El blanco: azulado junto al iris y rosado hacia las esquinas, con venillas que salen de ellas."""
    lado = len(r)
    lejos = escalon(r, PARTE, 0.86)
    hacia_la_esquina = lejos * np.abs(np.cos(giro)) ** 2
    color = BLANCO * (1 + lejos[..., None] * [0.02, -0.05, -0.08]) * (1 + hacia_la_esquina[..., None] * [0.02, -0.14, -0.15])
    color = color * (1 - 0.16 * np.exp(-((r - PARTE) / 0.035) ** 2)[..., None] * [1.0, 0.85, 0.70])
    venas = np.zeros((lado, lado), np.float32)
    for tanda, (cuantas, grueso, fuerza) in enumerate(((13, 1.25, 0.60), (40, 0.75, 0.42))):
        hacia = np.where(azar.random(cuantas) < 0.5, 0, math.pi) + azar.normal(0, 0.62, cuantas)
        desde, largo = azar.uniform(0.84, 0.99, cuantas), azar.uniform(0.16, 0.40, cuantas) / (1 + tanda)
        s = np.linspace(0, 1, 26)
        zigzag = np.cumsum(azar.normal(0, 0.012, (cuantas, 26)), 1)
        radio = desde[:, None] - largo[:, None] * s
        angulo = hacia[:, None] + zigzag + 0.10 * azar.normal(0, 1, (cuantas, 1)) * s
        x, y = (0.5 + radio * f(angulo) / 2 for f in (np.cos, lambda a: -np.sin(a)))
        trazar(venas, x * lado, y * lado, np.full(cuantas, grueso), np.full(cuantas, fuerza), pasos=300)
    return color + (np.array([0.42, 0.10, 0.085]) - color) * 0.42 * venas[..., None]


# --- lo que va con los párpados ----------------------------------------------------------------------

class Ojo:
    """Los bordes del ojo izquierdo, abierto y cerrado, desde el centro del globo. El derecho es su reflejo.

    Aquí todo tiene el tamaño de los retoques de `escultura`; `montar` le da el de la cabeza.
    """

    def __init__(self, ict, escultura):
        self.parpado = ict.parpado()
        formas = escultura.v, escultura.v + escultura.parpadeo
        self.v = [(v[self.parpado] - escultura.centros["izq"]) / escultura.talla for v in formas]
        filo = self.v[0][:, FILO]
        self.sien, self.nariz = filo[SIEN, 0], filo[NARIZ, 0]

    def bordes(self, cual, x):
        """Altura del párpado de arriba y del de abajo en cada `x`, con el ojo abierto (0) o cerrado (1)."""
        filo = self.v[cual][:, FILO]
        salen = []
        for fila in (filo[SIEN : NARIZ + 1], np.r_[filo[NARIZ:], filo[:1]]):
            fila = fila[np.argsort(fila[:, 0])]
            salen.append(np.interp(x, fila[:, 0], fila[:, 2]))
        return salen

    def pelicula(self, columnas=52):
        """Rejilla de lo que se ve del ojo y un poco más: posición abierta y cerrada, cuadros, normales y uv."""
        s = np.linspace(0, 1, columnas)
        t = np.array([-0.10, 0, 0.05, 0.12, 0.24, 0.40, 0.56, 0.70, 0.82, 0.91, 1.0, 1.12])[:, None]
        x = np.broadcast_to(self.nariz - 0.0004 + (self.sien - self.nariz + 0.0008) * s, (len(t), columnas))
        formas = []
        for cual in (0, 1):
            arriba, abajo = self.bordes(cual, x[0])
            alto = np.maximum(arriba - abajo, 0.0002)
            z = abajo + alto * (t if cual == 0 else np.clip(t, 0, 1))
            abulta = 0.0007 * self._lagrimal(x, z) if cual == 0 else 0
            # Pasa por delante de la córnea, mire hacia donde mire: si no, el iris no tendría sombra.
            abulta = abulta + ABOMBA * np.clip(1 - (z / (1.25 * IRIS)) ** 2, 0, 1) ** 2 * (1 - escalon(np.abs(x), 0.0080, 0.0115))
            y = -np.sqrt(np.maximum((GLOBO + FINA + abulta) ** 2 - x**2 - z**2, 1e-9))
            formas.append(np.stack([x, y, z], -1))
        n = formas[0] / np.linalg.norm(formas[0], axis=-1, keepdims=True)
        # Junto al párpado de abajo la lágrima sube por él: su borde recoge la luz de arriba.
        n = n + (1 - escalon(t, 0.0, 0.09))[..., None] * [0, 0.1, 0.55]
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        uv = np.stack(np.broadcast_arrays(s, (t + 0.10) / 1.22), -1)
        cuadros = rejilla(columnas, len(t))
        return [p.reshape(-1, 3) for p in formas], cuadros, n.reshape(-1, 3), uv.reshape(-1, 2)

    def _lagrimal(self, x, z):
        """1 en la carnosidad rosada de la esquina de la nariz."""
        arriba, abajo = self.bordes(0, x if np.ndim(x) == 1 else x[0])
        medio = (arriba + abajo) / 2
        return np.exp(-(((x - self.nariz - 0.0011) / 0.0014) ** 2) - ((z - medio) / 0.0012) ** 2)

    def dibujo(self, ancho=512, alto=256):
        """Color y opacidad de la película: la sombra de los párpados, el rosa de los bordes y el lagrimal."""
        s = (np.arange(ancho) + 0.5) / ancho
        t = 1 - (np.arange(alto)[:, None] + 0.5) / alto
        t = t * 1.22 - 0.10
        x = self.nariz - 0.0004 + (self.sien - self.nariz + 0.0008) * s
        arriba, abajo = self.bordes(0, x)
        hueco = np.maximum(arriba - abajo, 0.0002)
        techo, suelo = np.maximum((1 - t) * hueco, 0), np.maximum(t * hueco, 0)
        z = abajo + t * hueco
        luz = 1 - 0.58 * np.exp(-techo / 0.0013) - 0.16 * np.exp(-techo / 0.0042)
        luz = luz * (1 - 0.24 * np.exp(-suelo / 0.0006))
        a_la_sien, a_la_nariz = self.sien - x, x - self.nariz
        luz = luz * (1 - 0.26 * (1 - escalon(a_la_sien, 0.0005, 0.0050))) * (1 - 0.14 * (1 - escalon(a_la_nariz, 0.0005, 0.0060)))
        # El blanco se vuelve sonrosado hacia las esquinas y pegado a los párpados.
        esquina = np.maximum(1 - escalon(a_la_sien, 0.001, 0.0065), 1 - escalon(a_la_nariz, 0.002, 0.0085))
        rosa = np.maximum(0.42 * esquina, 0.55 * np.exp(-np.minimum(techo, suelo) / 0.0007))
        rosa = np.maximum(rosa, 0.66 * (1 - escalon(a_la_nariz, 0.0034, 0.0054)))  # el pliegue que toca el lagrimal
        carne = (1 - escalon(a_la_nariz + 0.0009 * np.cos((z - (arriba + abajo) / 2) / 0.0016), LAGRIMAL - 0.0013, LAGRIMAL + 0.0009))
        lagrima = 0.50 * np.exp(-((suelo / 0.00030) ** 2)) * (1 - carne)
        pasa = (1 - rosa[..., None] * [0.02, 0.30, 0.32]) * ((1 - 0.94 * carne) * (1 - lagrima) * luz)[..., None]
        opaco = 1 - pasa.min(-1)
        pone = ROSA * (carne * (0.45 + 0.55 * luz))[..., None] + np.array([0.62, 0.44, 0.40]) * (lagrima * luz)[..., None]
        falta = (pasa - (1 - opaco)[..., None]) * BLANCO + pone
        return np.clip(falta / np.maximum(opaco, 1e-3)[..., None], 0, 1), opaco

    # --- pestañas ------------------------------------------------------------------------------------

    def pestanas(self, largos=44, filas=6):
        """Tiras curvas, unas sobre otras: tres en el párpado de arriba y dos en el de abajo, abiertas y cerradas."""
        piezas = []
        s, u = np.linspace(0, 1, largos), np.linspace(0, 1, filas)[:, None]
        capas = (  # párpado, largo, cuánto sale hacia delante, cuánto se riza y si el dibujo va del revés
            (1, 0.0086, -0.10, 0.62, False), (1, 0.0078, -0.26, 0.50, True), (1, 0.0066, 0.04, 0.74, False),
            (-1, 0.0042, -0.06, 0.40, False), (-1, 0.0034, 0.10, 0.50, True),
        )
        for sube, largo, abre, riza, reves in capas:
            columnas = np.arange(1, 18) if sube > 0 else np.arange(41, 25, -1)  # de la sien a la nariz
            raices = [_suave(v[columnas][:, RAIZ].mean(1), s) for v in self.v]
            raiz = raices[0]
            fuera = raiz / np.linalg.norm(raiz, axis=1, keepdims=True)
            sigue = np.gradient(raiz, axis=0)
            sigue /= np.linalg.norm(sigue, axis=1, keepdims=True)
            alza = np.cross(sigue, fuera) * sube
            alza *= np.sign((alza[:, 2] * sube).mean())
            # Se abren en abanico, sobre todo hacia la sien, donde son más largas.
            abanico = -np.interp(s, [0, 0.35, 0.75, 1], [0.95, 0.35, -0.10, -0.55])[:, None] * sigue
            mide = largo * np.interp(s, [0, 0.12, 0.35, 0.70, 1], [0.70, 0.98, 1.0, 0.82, 0.50])[:, None]
            sale = fuera + (abre - 0.28) * alza + 0.35 * abanico
            acaba = 0.45 * fuera + riza * alza + abanico
            curva = [(sale * (k - k * k / 2) + acaba * k * k / 2) * mide for k in u[:, 0]]
            abiertas = np.stack([raiz + c for c in curva])
            # Al cerrar, cada pestaña gira con su párpado alrededor del ojo.
            giro = [np.arctan2(r[:, 2], -r[:, 1]) for r in raices]
            a = 0.85 * (giro[1] - giro[0])
            cos, sen = np.cos(a), np.sin(a)
            cerradas = np.stack([
                raices[1] + np.stack([c[:, 0], c[:, 1] * cos + c[:, 2] * sen, c[:, 2] * cos - c[:, 1] * sen], 1)
                for c in curva
            ])
            franja = 0.5 if sube > 0 else 0.0
            uv = np.stack(np.broadcast_arrays(1 - s if reves else s, franja + (0.01 + 0.97 * u) / 2), -1)
            n = np.tile(fuera + 0.3 * alza, (filas, 1, 1))
            n /= np.linalg.norm(n, axis=-1, keepdims=True)
            # Por arriba se recorren de la sien a la nariz: vistas de frente, los cuadros quedan del revés.
            cuadros = rejilla(largos, filas)[:, ::-1 if raiz[0, 0] > raiz[-1, 0] and sube > 0 else 1]
            piezas.append((abiertas.reshape(-1, 3), cerradas.reshape(-1, 3), cuadros, n.reshape(-1, 3), uv.reshape(-1, 2)))
        saltos = np.cumsum([0, *(len(p[0]) for p in piezas)])
        abiertas, cerradas, cuadros, n, uv = zip(*piezas)
        return [np.concatenate(abiertas), np.concatenate(cerradas)], np.concatenate([c + k for c, k in zip(cuadros, saltos)]), np.concatenate(n), np.concatenate(uv)


def _suave(puntos, s):
    """Curva de Catmull-Rom por unos puntos, a tramos iguales de su longitud."""
    largo = np.r_[0, np.cumsum(np.linalg.norm(np.diff(puntos, axis=0), axis=1))]
    tangente = np.gradient(puntos, largo, axis=0)
    x = s * largo[-1]
    k = np.clip(np.searchsorted(largo, x, "right") - 1, 0, len(largo) - 2)
    ancho = (largo[k + 1] - largo[k])[:, None]
    t = (x - largo[k])[:, None] / ancho
    return (
        (1 + 2 * t) * (1 - t) ** 2 * puntos[k] + t * (1 - t) ** 2 * ancho * tangente[k]
        + t * t * (3 - 2 * t) * puntos[k + 1] + t * t * (t - 1) * ancho * tangente[k + 1]
    )


def _dibujar_pestanas(azar, cuantas, corta, ancho=1024, alto=192):
    """Opacidad de una fila de pestañas, con la raíz abajo. Se juntan de dos en dos o de tres en tres por la punta."""
    grupos = np.sort(azar.uniform(0, 1, cuantas // 3))
    raiz = np.clip((np.arange(cuantas) + 0.5) / cuantas + azar.normal(0, 0.25 / cuantas, cuantas), 0.004, 0.996)
    punta = grupos[np.abs(grupos - raiz[:, None]).argmin(1)]
    punta = raiz + np.clip(punta - raiz, -0.016, 0.016) * azar.uniform(0.3, 0.9, cuantas) + azar.normal(0, 0.003, cuantas)
    llega = azar.uniform(corta, 1.0, cuantas) * 0.97
    s = np.linspace(0, 1, 14)
    x = raiz[:, None] + (punta - raiz)[:, None] * s**1.6 + (azar.normal(0, 0.004, cuantas)[:, None] * np.sin(math.pi * s))
    y = 1 - llega[:, None] * s
    dibujo = np.zeros((alto, ancho), np.float32)
    # `trazar` afina hacia la punta y empieza tenue: la raíz se repasa.
    for grueso, fuerza in ((1.35, 1.0), (0.95, 1.0)):
        trazar(dibujo, x * ancho - 0.5, y * (alto - 1), azar.uniform(0.85, 1.15, cuantas) * grueso, np.full(cuantas, fuerza), pasos=260)
    return dibujo


# --- todo junto ------------------------------------------------------------------------------------

def montar(ict, escultura, foto, iris, carpeta, parpadeo):
    """Las piezas de la cabeza y las de cada globo, respecto a su centro. Apunta en `parpadeo` cómo se cierran."""
    ojo, azar = Ojo(ict, escultura), np.random.default_rng(6)
    guardar(a_srgb(textura(foto, iris)), carpeta / "ojos.jpg")
    guardar(relieve(), carpeta / "ojos-relieve.png")
    guardar(humedad(PARTE), carpeta / "ojos-humedad.png")
    m_ojos = material(
        "ojos", carpeta / "ojos.jpg", relieve=carpeta / "ojos-relieve.png", rugosidad=0.55, brillo=0.25,
        barniz=(carpeta / "ojos-humedad.png", BARNIZ),
    )
    color, opaco = ojo.dibujo()
    guardar(a_srgb(color), carpeta / "ojos-sombra.png", opaco)
    m_pelicula = material(
        "sombra_ojos", carpeta / "ojos-sombra.png", rugosidad=0.5, brillo=0.25, barniz=(0.6, BARNIZ), alfa="mezcla"
    )
    filas = [_dibujar_pestanas(azar, *c) for c in ((104, 0.62), (72, 0.50))]
    guardar(np.tile([0.150, 0.112, 0.094], (384, 1024, 1)), carpeta / "pestanas.png", np.concatenate(filas))
    m_pestanas = material("pestanas", carpeta / "pestanas.png", rugosidad=0.7, brillo=0.15, alfa="recorte", doble=True)

    piezas = []
    for m, (formas, cuadros, n, uv) in ((m_pelicula, ojo.pelicula()), (m_pestanas, ojo.pestanas())):
        lados = []
        for signo in (ESPEJO, np.ones(3)):
            abierto, cerrado = ((f * escultura.talla + escultura.centros["izq"]) * signo for f in formas)
            parpadeo.anotar(m.name, abierto, cerrado)
            lados.append((abierto, cuadros[:, ::-1] if signo[0] < 0 else cuadros, n * signo))
        salto = len(lados[0][0])
        cuadros = np.r_[lados[0][1], lados[1][1] + salto]
        piezas.append(pieza(
            m, np.r_[lados[0][0], lados[1][0]], cuadros, np.r_[lados[0][2], lados[1][2]], np.r_[uv, uv][cuadros.ravel()]
        ))
    globos = []
    for lado in (-1, 1):
        v, cuadros, n, uv = _globo(lado)
        globos.append(pieza(m_ojos, v * escultura.talla, cuadros, n, uv[cuadros.ravel()]))
    return piezas, globos
