"""Relieves de tejido que se repiten: mapas de normales pequeños y sin costuras."""

import numpy as np

LADO = 256
CANALES = 10  # canaladuras por loseta: casan por los bordes


def _de_altura(h, metros, fuerza):
    """Mapa de normales de una altura en metros, sobre una loseta de `metros` de lado."""
    paso = metros / LADO
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * paso) * fuerza
    dy = (np.roll(h, 1, 0) - np.roll(h, -1, 0)) / (2 * paso) * fuerza
    n = np.stack([-dx, -dy, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) / 2 + 0.5


def _ruido(corte, semilla, alto=1.0):
    """Ruido que casa por los bordes, con detalles de unos `corte` píxeles, `alto` veces más altos."""
    f = np.hypot(*np.meshgrid(np.fft.fftfreq(LADO), np.fft.fftfreq(LADO) * alto))
    azar = np.random.default_rng(semilla).normal(size=(LADO, LADO))
    h = np.fft.ifft2(np.fft.fft2(azar) * np.exp(-((f * corte) ** 2) * 4)).real
    return h / h.std()


def malla_deportiva(metros=0.018, celdas=8, fuerza=1.0):
    """Punto de poliéster con hoyitos al tresbolillo. Devuelve sus normales y sus huecos."""
    y, x = np.mgrid[0:LADO, 0:LADO] / LADO * celdas * 2 * np.pi
    rombos = np.minimum(np.cos(x) * np.cos(y), 0.45)
    h = 0.00010 * rombos + 0.000012 * _ruido(4, 1)
    return _de_altura(h, metros, fuerza), (0.45 - rombos) / 1.45


def sombrear(hondo, tapa, rugosidad):
    """Imagen de sombra (rojo) y rugosidad (verde) de un tejido: en los huecos entra menos luz y no brillan.

    `hondo` va de 0, el hilo, a 1, el fondo. `tapa` es la luz que allí se pierde.
    """
    return np.stack([1 - tapa * hondo, rugosidad + (1 - rugosidad) * hondo, np.zeros_like(hondo)], -1)


def felpa(metros=0.03, fuerza=1.0):
    """Felpa perchada: columnas de punto muy finas casi borradas por la pelusa."""
    x = np.mgrid[0:LADO, 0:LADO][1] / LADO * 24 * 2 * np.pi
    h = 0.00002 * np.cos(x) + 0.00005 * _ruido(5, 2, 1.6) + 0.00005 * _ruido(16, 3)
    return _de_altura(h, metros, fuerza)


def canaladuras(canales=CANALES):
    """Perfil del canalé: 1 en el lomo de cada canaladura y 0 en el fondo del surco."""
    x = np.mgrid[0:LADO, 0:LADO][1] / LADO * canales * 2 * np.pi
    return np.sqrt(0.5 + 0.5 * np.cos(x))


def canale(metros=0.03, canales=CANALES, fuerza=1.0):
    """Punto elástico de canalé: surcos a lo alto."""
    h = 0.00045 * canaladuras(canales) + 0.00003 * _ruido(4, 4)
    return _de_altura(h, metros, fuerza)


def fruncido(metros=0.03, fuerza=1.0):
    """Tela recogida sobre una goma: arrugas verticales desiguales."""
    ondas = _ruido(30, 5, 6.0)
    h = 0.00045 * ondas + 0.00004 * _ruido(5, 6)
    return _de_altura(h, metros, fuerza)
