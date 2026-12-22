"""Globos oculares con el iris de la foto y pestañas."""

import math

import numpy as np
from recursos import recurso

from .escena import material, pieza
from .geometria import dibujar, escalon, normales, triangular
from .imagen import guardar, leer, muestrear

RADIO = 0.013
ANCHO = 0.017  # hasta dónde llega el globo: de un extremo a otro de los párpados
RECTO = 0.0112  # desde aquí deja de cerrarse como una esfera, para que no quede un hueco en la esquina
DISCO = 0.0138  # radio que cubre la textura; el iris ocupa la mitad
IRIS = DISCO / 2
CORNEA = math.radians(50)  # inclinación de la córnea en el borde del iris
BARNIZ = (0.5, 0.15)  # peso y rugosidad de la película húmeda que da el brillo
LADOS = ("der", "izq")


def segun_la_foto(camara, iris, referencias):
    """Dónde queda cada iris de la foto a la altura de los párpados."""
    puntos = []
    for lado in LADOS:
        rayo, origen = camara.rayo(iris[lado]), camara.posicion
        delante = (referencias[f"parpado_sup_{lado}"][1] + referencias[f"parpado_inf_{lado}"][1]) / 2
        puntos.append(origen + rayo * (delante - origen[1]) / rayo[1])
    return puntos


def _delante(r):
    """Distancia del centro del ojo a su superficie, a `r` del eje: una esfera con el iris plano.

    Así la pupila queda centrada desde cualquier ángulo, como la muestra la córnea de un ojo real.
    """
    esfera = np.sqrt(RADIO**2 - np.clip(r, IRIS, RECTO) ** 2)
    pendiente = RECTO / math.sqrt(RADIO**2 - RECTO**2)
    return esfera - pendiente * np.maximum(r - RECTO, 0)


def _lejos_del_eje(v, centro):
    return np.hypot(v[..., 0] - centro[0], v[..., 2] - centro[2])


def _de_la_cuenca(malla):
    """Vértices de la cuenca y, aparte, los que comparte con la piel: el borde de los párpados."""
    cuenca, piel = np.zeros((2, len(malla.v)), bool)
    cuenca[malla.cuadros[malla.cuenca]] = True
    piel[malla.cuadros[~malla.cuenca]] = True
    return cuenca & ~piel, cuenca & piel


def colocar(malla, puntos):
    """Centro de cada ojo: tocando los párpados por detrás, con el iris en el punto indicado."""
    borde = malla.v[_de_la_cuenca(malla)[1]]
    centros = []
    for punto in puntos:
        r = _lejos_del_eje(borde, punto)
        # Junto a la nariz es el globo el que se adapta a los párpados.
        toca = (r < ANCHO) & ((borde[:, 0] - punto[0]) * np.sign(punto[0]) > -0.008)
        fondo = (borde[toca, 1] + _delante(r[toca])).max() + 0.0001
        centros.append(np.array([punto[0], fondo, punto[2]]))
    return centros


def despejar(malla, centros):
    """Retira la piel del interior de la cuenca que quedaría por delante del ojo."""
    dentro, v = _de_la_cuenca(malla)[0], malla.v.copy()
    for centro in centros:
        r = _lejos_del_eje(v, centro)
        detras = centro[1] - _delante(r) + 0.0025
        mueve = dentro & (r < ANCHO + 0.002) & (v[:, 1] < detras)
        v[mueve, 1] = detras[mueve]
    return malla.con_forma(v)


def globos(malla, centros):
    """Vértices, cuadros, normales y uv (por vértice) de la mitad delantera de los dos ojos.

    En el iris las normales son las de la córnea, que es donde se ve el brillo; `relieve` devuelve
    al color la luz de una superficie plana.
    """
    gajos, limbo = 40, math.asin(IRIS / RADIO)
    iris = np.array([0, 0.25, 0.5, 0.75, 0.9])
    radio = np.r_[iris * IRIS, np.linspace(IRIS, ANCHO, 13)]
    inclina = np.r_[iris * CORNEA, np.arcsin(np.minimum(radio[5:], RECTO) / RADIO)]
    anillos, giro = len(radio) - 1, np.arange(gajos) / gajos * 2 * math.pi

    def girar(r, y):
        r, y = np.repeat(r, gajos), np.repeat(y, gajos)
        return np.c_[r * np.tile(np.cos(giro), anillos + 1), -y, r * np.tile(np.sin(giro), anillos + 1)]

    frente, hacia = girar(radio, _delante(radio)), girar(np.sin(inclina), np.cos(inclina))
    a = np.arange(gajos * anillos)
    b = a - a % gajos + (a + 1) % gajos
    cuadros = np.c_[a, a + gajos, b + gajos, b]
    piezas = []
    for j, centro in enumerate(centros):
        convergencia = math.radians(1.5) * (1 - 2 * j)
        c, s = math.cos(convergencia), math.sin(convergencia)
        vuelta = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
        globo, n = frente @ vuelta, hacia @ vuelta
        # Los párpados van por delante de la esfera: fuera del iris el globo los sigue y no deja hueco.
        parpado = _entre_parpados(globo, *_abertura(malla, centro))
        sigue = escalon(np.repeat(radio, gajos), IRIS, 0.0110)
        globo[:, 1] -= sigue * np.maximum(globo[:, 1] - parpado, 0)
        n += (normales(globo, triangular(cuadros)) - n) * escalon(sigue, 0, 0.3)[:, None]
        disco = np.clip(frente[:, [0, 2]] / DISCO, -0.98, 0.98) / 2 + 0.5
        uv = (disco + [j, 0]) * [0.5, 1]
        piezas.append((globo + centro, cuadros + j * len(frente), n, uv))
    return tuple(np.concatenate(x) for x in zip(*piezas))


def _entre_parpados(p, arriba, abajo):
    """Profundidad de una superficie que va del párpado de abajo al de arriba, justo detrás de ellos."""
    (y1, z1), (y0, z0) = ([np.interp(p[:, 0], b[:, 0], b[:, k]) for k in (1, 2)] for b in (arriba, abajo))
    t = np.clip((p[:, 2] - z0) / np.maximum(z1 - z0, 1e-4), 0, 1)
    fuera = np.maximum(np.maximum(p[:, 2] - z1, z0 - p[:, 2]), 0)
    # Pasadas las esquinas se hunde deprisa: ahí ya hay piel.
    fuera += 4 * np.maximum(np.maximum(p[:, 0] - arriba[-1, 0], arriba[0, 0] - p[:, 0]) + 0.0005, 0)
    return y0 + (y1 - y0) * t + 0.0008 + 0.5 * fuera


def pieza_de_los_globos(malla, centros, color, carpeta):
    """Los dos ojos con su material. `color` son los dos discos ya sombreados."""
    guardar(color, carpeta / "ojos.jpg")
    guardar(relieve(), carpeta / "ojos-relieve.png")
    m = material(
        "ojos", carpeta / "ojos.jpg", relieve=carpeta / "ojos-relieve.png",
        rugosidad=0.6, brillo=0.2, barniz=BARNIZ,
    )
    v, cuadros, n, uv = globos(malla, centros)
    return pieza(m, v, cuadros, n, uv[cuadros.ravel()])


def relieve(lado=128):
    """Mapa de normales que deja el iris plano bajo la curva de la córnea."""
    x, y = _disco(lado)
    r = np.hypot(x, y) * 2
    inclina = CORNEA * np.minimum(r, 0.9) * (1 - escalon(r, 0.9, 1.0))
    n = np.stack([-np.sin(inclina) * x * 2 / np.maximum(r, 1e-6),
                  np.sin(inclina) * y * 2 / np.maximum(r, 1e-6), np.cos(inclina)], -1)
    return np.concatenate([n, n], 1) / 2 + 0.5


def _disco(lado):
    """Coordenadas de cada píxel de un disco de la textura, de -1 a 1 y con la y hacia abajo."""
    eje = (np.arange(lado) + 0.5) / lado * 2 - 1
    return np.meshgrid(eje, eje)


def sombrear(discos, malla, centros):
    """Sombra de los párpados y las pestañas sobre cada ojo, la que da el aspecto de estar dentro."""
    lado, salen = discos[0].shape[0], []
    for j, (disco, centro) in enumerate(zip(discos, centros)):
        x, y = np.array(_disco(lado)) * DISCO
        arriba, abajo = _abertura(malla, centro)
        techo, suelo = (np.interp(x, b[:, 0], b[:, 2]) for b in (arriba, abajo))
        luz = 1 - 0.62 * np.exp(-np.maximum(techo + y, 0) / 0.0013)
        luz *= 1 - 0.30 * np.exp(-np.maximum(-y - suelo, 0) / 0.0008)
        luz *= 1 - 0.22 * escalon(np.abs(x), 0.0085, 0.0130)
        # Hacia las esquinas y en el borde, el blanco se vuelve sonrosado.
        rosa = np.maximum(escalon(-x * (2 * j - 1), 0.0085, 0.0120), 1 - luz)[..., None] * 0.5
        fuera = escalon(np.hypot(x, y), IRIS, IRIS * 1.1)[..., None]
        calido = 1 + fuera * [0.06, -0.03, -0.03]  # sin esto el blanco parecería metal
        salen.append(disco * calido * (1 - rosa * fuera * [0.0, 0.32, 0.36]) * luz[..., None])
    return np.concatenate(salen, axis=1)


def generico(lado=512):
    """Ojo de MakeHuman recortado con el mismo encuadre que cada disco de `textura`."""
    x, y = _disco(lado)
    return muestrear(leer(recurso("ojo.png")), 297 + x * 234, 728 + y * 234)


def textura(foto, iris, lado=512):
    """Un disco por ojo: el color del iris de la foto con las fibras y el blanco de uno genérico."""
    ojo, (x, y) = generico(lado), _disco(lado)
    r = np.hypot(x, y) / 0.5
    brillo, anillo = ojo.mean(-1), np.clip(r * 60, 0, 90).astype(int)
    medio = np.bincount(anillo.ravel(), brillo.ravel()) / np.maximum(np.bincount(anillo.ravel()), 1)
    fibras = np.clip(brillo / medio[anillo], 0.6, 1.6) ** 0.8
    fibras = np.where((r > 0.36) & (r < 0.97), fibras, 1)
    discos = []
    for nombre in LADOS:
        perfil, blanco = _anillos(foto, iris[nombre], iris["radio"])
        # La luz de la habitación es rosada: el blanco del ojo dice cuánto.
        neutro = (blanco.mean() / blanco) ** 0.9
        i = np.clip(r / 1.12 * (len(perfil) - 1), 0, len(perfil) - 1.01)
        base, resto = i.astype(int), (i % 1)[..., None]
        color = perfil[base] * (1 - resto) + perfil[base + 1] * resto
        color = color * fibras[..., None]
        cx, cy = iris[nombre]
        real = muestrear(foto, cx + x * 2 * iris["radio"], cy + y * 2 * iris["radio"])
        reflejo = escalon(real.mean(-1) / perfil[base].mean(-1), 1.2, 1.35)
        visible = (1 - escalon(np.abs(y) * 2, 0.35, 0.5)) * (1 - reflejo) * (r < 1.05)
        color = (color + (real - color) * 0.55 * visible[..., None]) * neutro
        color = color * (1 - 0.55 * escalon(r, 0.78, 0.98))[..., None]
        pupila = (1 - escalon(r, 0.33, 0.39))[..., None]
        color = color * (1 - pupila) + np.array([0.02, 0.02, 0.022]) * pupila
        fuera = escalon(r, 0.95, 1.07)[..., None]
        discos.append(color * (1 - fuera) + ojo * 1.03 * fuera)
    return discos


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


def _abertura(malla, centro, paso=0.00012):
    """Bordes superior e inferior del ojo, vistos de frente: puntos desde el centro del ojo."""
    ancho, alto = int(0.044 / paso), int(0.030 / paso)
    d = np.abs(malla.v[malla.triangulos] - centro).max(1)
    delante = malla.v[malla.triangulos][..., 1].max(1) < centro[1] + 0.004
    cerca = (d[:, 0] < 0.03) & (d[:, 2] < 0.03) & delante
    xy = np.c_[(malla.v[:, 0] - centro[0]) / paso + ancho / 2, alto / 2 - (malla.v[:, 2] - centro[2]) / paso]
    piel = dibujar(xy, malla.v[:, 1], malla.triangulos[cerca], ancho, alto)[2]
    x = (np.arange(ancho) - ancho / 2) * paso
    z = (alto / 2 - np.arange(alto)) * paso
    r = np.hypot(x[None], z[:, None])
    globo = np.where(r < RADIO, centro[1] - _delante(r), 9)
    libre, visto = globo < piel, np.zeros((alto, ancho), bool)
    pila = [(alto // 2, ancho // 2)]
    while pila:
        i, j = pila.pop()
        if 0 <= i < alto and 0 <= j < ancho and libre[i, j] and not visto[i, j]:
            visto[i, j] = True
            pila += [(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)]
    columnas = np.flatnonzero(visto.any(0))
    arriba = visto[:, columnas].argmax(0)
    abajo = alto - 1 - visto[::-1, columnas].argmax(0)
    bordes = []
    for fila, salto in ((arriba, -4), (abajo, 4)):
        fondo = piel[np.clip(fila + salto, 0, alto - 1), columnas] - centro[1]
        fondo = np.where(np.isfinite(fondo), fondo, np.median(fondo))
        # El párpado es una curva suave: un ajuste quita los saltos de la malla.
        curva = np.polyval(np.polyfit(columnas - columnas.mean(), fondo, 4), columnas - columnas.mean())
        bordes.append(np.c_[x[columnas], curva, z[fila]])
    return bordes


def pestanas(malla, centros, carpeta):
    """Una cinta curva con pestañas dibujadas en cada borde del ojo."""
    arriba_y_abajo = enumerate(((95, 0.45), (40, 0.55)))
    dibujo = [_dibujar_pestanas(np.random.default_rng(k), *como) for k, como in arriba_y_abajo]
    guardar(np.tile([0.13, 0.095, 0.08], (256, 1024, 1)), carpeta / "pestanas.png", np.concatenate(dibujo))
    m = material("pestanas", carpeta / "pestanas.png", rugosidad=0.8, brillo=0.1, alfa="recorte", doble=True)
    largos, filas, vertices, cuadros, uv = 36, 4, [], [], []
    s, u = (x.ravel() for x in np.meshgrid(np.linspace(0, 1, largos), np.linspace(0, 1, filas)))
    rejilla = (np.arange(filas - 1)[:, None] * largos + np.arange(largos - 1)).ravel()
    rejilla = rejilla[:, None] + [0, 1, largos + 1, largos]
    for centro in centros:
        for k, (borde, largo, sube) in enumerate(zip(_abertura(malla, centro), (0.0075, 0.0036), (1, -1))):
            t = 0.03 + 0.95 * s if centro[0] > 0 else 0.97 - 0.95 * s  # de la nariz hacia fuera
            raiz = np.stack([np.interp(t * (len(borde) - 1), np.arange(len(borde)), c) for c in borde.T], 1)
            abre = (raiz[:, 0] / 0.015 * 0.6)[:, None] * [1, 0, 0]
            # Sale hacia delante y algo hacia abajo, y se curva hacia arriba (o hacia abajo la de abajo).
            sale, acaba = abre / 2 + [0, -1, -0.12], abre + [0, -0.55, 0.62 * sube]
            curva = sale * (u * (1 - u / 2))[:, None] + acaba * (u * u / 2)[:, None]
            cuadros.append(rejilla + sum(map(len, vertices)))
            vertices.append(centro + raiz + [0, -0.0001, 0.0001 * sube] + curva * largo)
            uv.append(np.c_[s, (1 - k + 0.02 + 0.96 * u) / 2])
    v, cuadros, uv = (np.concatenate(x) for x in (vertices, cuadros, uv))
    return pieza(m, v, cuadros, np.tile([0.0, -1.0, 0.0], (len(v), 1)), uv[cuadros.ravel()])


def _dibujar_pestanas(azar, cuantas, corta, ancho=1024, alto=128):
    """Opacidad de una fila de pestañas, con la raíz abajo y agrupadas de tres en tres."""
    x, opaco = np.arange(ancho) + 0.5, np.zeros((alto, ancho), np.float32)
    grupos = np.sort(azar.uniform(0.01, 0.99, cuantas // 3))
    for i in range(cuantas):
        raiz = np.clip(i / cuantas + azar.normal(0, 0.004), 0, 1)
        punta = raiz + (grupos[np.abs(grupos - raiz).argmin()] - raiz) * 0.6 + 0.02 * raiz
        # Más cortas junto a la nariz y en el extremo.
        llega = azar.uniform(corta, 0.97) * (0.55 + 0.45 * math.sin(math.pi * np.clip(raiz * 0.85 + 0.1, 0, 1)))
        for fila in range(alto):
            u = (alto - fila - 0.5) / alto / llega
            if u < 1:
                centro = (raiz + (punta - raiz) * u**1.5) * ancho
                grueso = 2.2 * (1 - 0.8 * u)
                opaco[fila] = np.maximum(opaco[fila], np.clip(1.4 - np.abs(x - centro) / grueso, 0, 1))
    return opaco
