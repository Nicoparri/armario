"""Globos oculares con el iris de la foto y pestañas."""

import math

import numpy as np
from recursos import recurso

from .geometria import dibujar, escalon
from .imagen import leer, muestrear
from .malla import Malla

RADIO = 0.018  # algo más plano que un ojo real, para que llene el hueco entre los párpados
DISCO = 0.0138  # radio que cubre la textura; el iris ocupa la mitad
LADOS = ("der", "izq")


def segun_la_foto(camara, iris, referencias):
    """Dónde queda cada iris de la foto a la altura de los párpados."""
    puntos = []
    for lado in LADOS:
        rayo, origen = camara.rayo(iris[lado]), camara.posicion
        delante = (referencias[f"parpado_sup_{lado}"][1] + referencias[f"parpado_inf_{lado}"][1]) / 2
        puntos.append(origen + rayo * (delante - origen[1]) / rayo[1])
    return puntos


def colocar(malla, puntos):
    """Centro de cada ojo: justo detrás de los párpados, con el iris en el punto indicado."""
    centros = []
    for punto in puntos:
        centro = punto + [0, RADIO, 0]
        d = np.abs(malla.v - centro)
        parpados = malla.v[(d[:, 0] < 0.017) & (d[:, 2] < 0.009) & (malla.v[:, 1] < centro[1] - 0.002)]
        while np.linalg.norm(parpados - centro, axis=1).min() < RADIO + 0.0001:
            centro[1] += 0.0001
        centros.append(centro)
    return centros


def despejar(malla, centros):
    """Retira la piel del interior de la cuenca que quedaría por delante del ojo."""
    cuenca = malla.cuenca
    dentro = np.zeros(len(malla.v), bool)
    dentro[malla.cuadros[cuenca]] = True
    dentro[malla.cuadros[~cuenca]] = False
    v = malla.v.copy()
    for centro in centros:
        hondo = (RADIO + 0.0005) ** 2 - ((v - centro)[:, [0, 2]] ** 2).sum(1)
        detras = centro[1] - np.sqrt(np.maximum(hondo, 0)) + 0.002
        mueve = dentro & (hondo > 0) & (v[:, 1] < detras)
        v[mueve, 1] = detras[mueve]
    return malla.con_forma(v)


def globos(malla, centros):
    """Vértices, cuadros y uv (por vértice) de la mitad delantera de los dos ojos."""
    gajos, anillos = 32, 18
    polar = np.repeat(np.arange(anillos + 1), gajos) / anillos * math.pi * 0.52
    giro = np.tile(np.arange(gajos), anillos + 1) / gajos * 2 * math.pi
    esfera = np.c_[np.sin(polar) * np.cos(giro), -np.cos(polar), np.sin(polar) * np.sin(giro)]
    a = np.arange(gajos * anillos)
    b = a - a % gajos + (a + 1) % gajos
    cuadros = np.c_[a, a + gajos, b + gajos, b]
    vertices, caras, uv = [], [], []
    for j, centro in enumerate(centros):
        convergencia = math.radians(1.5) * (1 - 2 * j)
        c, s = math.cos(convergencia), math.sin(convergencia)
        globo = esfera @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) * RADIO
        # Junto a la nariz sigue a los párpados: si no, al girarlo se vería un hueco.
        arriba, abajo = _abertura(malla, centro)
        parpado = np.interp(globo[:, 0], arriba[:, 0], (arriba[:, 1] + abajo[:, 1]) / 2) + 0.0008
        hacia_la_nariz = escalon(globo[:, 0] * (1 - 2 * j), 0.0068, 0.0105)
        a_la_vista = 1 - escalon(np.abs(globo[:, 2]), 0.0055, 0.0085)
        globo[:, 1] -= hacia_la_nariz * a_la_vista * np.maximum(globo[:, 1] - parpado, 0)
        vertices.append(globo + centro)
        caras.append(cuadros + j * len(esfera))
        disco = np.clip(esfera[:, [0, 2]] * RADIO / DISCO, -0.98, 0.98) / 2 + 0.5
        uv.append((disco + [j, 0]) * [0.5, 1])
    return np.concatenate(vertices), np.concatenate(caras), np.concatenate(uv)


def generico(lado=512):
    """Ojo de MakeHuman recortado con el mismo encuadre que cada disco de `textura`."""
    eje = (np.arange(lado) + 0.5) / lado * 468
    x, y = np.meshgrid(eje, eje)
    return muestrear(leer(recurso("ojo.png")), 63 + x, 494 + y)


def textura(foto, iris, lado=512):
    """Un disco por ojo: el color del iris de la foto con las fibras y el blanco de uno genérico."""
    ojo = generico(lado)
    eje = (np.arange(lado) + 0.5) / lado * 2 - 1
    x, y = np.meshgrid(eje, eje)
    r = np.hypot(x, y) / 0.5
    brillo, anillo = ojo.mean(-1), np.clip(r * 60, 0, 90).astype(int)
    medio = np.bincount(anillo.ravel(), brillo.ravel()) / np.maximum(np.bincount(anillo.ravel()), 1)
    fibras = np.clip(brillo / medio[anillo], 0.6, 1.6) ** 0.8
    fibras = np.where((r > 0.36) & (r < 0.97), fibras, 1)
    discos = []
    for nombre in LADOS:
        perfil = _anillos(foto, iris[nombre], iris["radio"])
        i = np.clip(r / 1.12 * (len(perfil) - 1), 0, len(perfil) - 1.01)
        base, resto = i.astype(int), (i % 1)[..., None]
        color = perfil[base] * (1 - resto) + perfil[base + 1] * resto
        color = color * fibras[..., None]
        cx, cy = iris[nombre]
        real = muestrear(foto, cx + x * 2 * iris["radio"], cy + y * 2 * iris["radio"])
        reflejo = escalon(real.mean(-1) / perfil[base].mean(-1), 1.2, 1.35)
        visible = (1 - escalon(np.abs(y) * 2, 0.35, 0.5)) * (1 - reflejo) * (r < 1.05)
        color = color + (real - color) * 0.55 * visible[..., None]
        color = color * (1 - 0.38 * escalon(r, 0.82, 1.0))[..., None]
        pupila = (1 - escalon(r, 0.33, 0.39))[..., None]
        color = color * (1 - pupila) + np.array([0.03, 0.03, 0.035]) * pupila
        fuera = escalon(r, 0.95, 1.07)[..., None]
        sombra = 1 - 0.45 * escalon(-y, 0.10, 0.50)  # la del párpado superior
        discos.append((color * (1 - fuera) + ojo * [0.96, 0.92, 0.90] * fuera) * sombra[..., None])
    return np.concatenate(discos, axis=1)


def _anillos(foto, centro, radio, pasos=96):
    """Color típico del iris a cada distancia, sin la parte que tapan los párpados."""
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
    return perfil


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
    hondo = RADIO**2 - x[None] ** 2 - z[:, None] ** 2
    globo = np.where(hondo > 0, centro[1] - np.sqrt(np.maximum(hondo, 0)), 9)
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


def pestanas(malla, centros):
    """Tiras curvas muy finas en los dos bordes de cada ojo."""
    azar = np.random.default_rng(3)
    vertices, tramos, ancho = [], 3, 0.00012
    for centro in centros:
        arriba, abajo = _abertura(malla, centro)
        for borde, cuantas, largo, sube in ((arriba, 70, 0.0065, 1), (abajo, 28, 0.0028, -1)):
            for t in np.linspace(0.06, 0.97, cuantas) + azar.normal(0, 0.006, cuantas):
                x, y, z = borde[int(np.clip(t, 0, 0.999) * len(borde))]
                raiz = centro + [x, y - 0.0002, z + sube * 0.0002]
                lado = x / 0.015 * 0.55 + azar.normal(0, 0.12)
                l = largo * (0.65 + 0.45 * math.sin(math.pi * np.clip(t, 0.1, 0.95)))
                l *= azar.uniform(0.75, 1.1)
                sale = np.array([lado / 2, -1, -0.25 if sube > 0 else -0.35])
                acaba = np.array([lado, -0.55, sube])
                for u in np.linspace(0, 1, tramos + 1):
                    p = raiz + l * (sale * u * (1 - u / 2) + acaba * u * u / 2) / 1.1
                    grueso = np.array([ancho * (1 - 0.85 * u), 0, 0])
                    vertices += [p - grueso, p + grueso]
    n = len(vertices) // (2 * tramos + 2)
    inicio = (np.arange(n)[:, None] * (2 * tramos + 2) + np.arange(tramos) * 2).ravel()
    return np.array(vertices), inicio[:, None] + [0, 1, 3, 2]
