"""Las arrugas de un pantalón que se lleva puesto y cómo asienta el bajo.

La simulación da la forma de la pernera, pero en una malla de este tamaño la deja lisa como el plástico. Aquí van las
arrugas que siempre salen en el mismo sitio, porque las hace el cuerpo: las que tiran del tiro, las de detrás de la
rodilla y las que se amontonan sobre el empeine. Cada una es un lomo con su surco, y las dos piernas son distintas.
"""

import numpy as np
from cabeza.geometria import escalon, normales

from .patron import curva
from .tela import sobre

LARGO_BAJO = 0.30  # metros de pernera en los que se reparte lo que se mueve el bajo
ABRE = 0.38  # y en los que se abre para dejar sitio al calzado


def _lomo(plano, linea, ancho):
    """Un pliegue: un lomo que se afila hacia sus puntas, con el surco a un lado."""
    linea = curva(linea, 0.004)
    lejos = np.linalg.norm(plano[:, None] - linea[None], axis=2)
    cual = lejos.argmin(1)
    avance = np.gradient(linea, axis=0)[cual]
    resto = plano - linea[cual]
    d = (avance[:, 0] * resto[:, 1] - avance[:, 1] * resto[:, 0]) / np.linalg.norm(avance, axis=1)
    t = cual / (len(linea) - 1)
    # Más allá de las puntas se apaga en redondo.
    pasa = np.sqrt(np.maximum(lejos.min(1) ** 2 - d**2, 0))
    fuerza = np.sin(np.pi * np.clip(t, 0, 1)) ** 0.8 * np.exp(-((pasa / ancho) ** 2))
    ancho = ancho * (0.7 + 0.5 * t)
    return fuerza * (np.exp(-((d / ancho) ** 2)) - 0.75 * np.exp(-(((d + 1.7 * ancho) / (1.1 * ancho)) ** 2)))


def _dibujo(corte, bordes, azar):
    """Las arrugas de una pierna: (panel, línea, ancho del lomo, alto), con la x hacia fuera."""
    tiro, bajo = corte.tiro, corte.bajo
    rodilla = tiro + (bajo - tiro) * 0.42

    def en(parte, y):
        dentro, fuera = bordes(y)
        return [dentro + (fuera - dentro) * parte, y]

    def temblor(cuanto):
        return azar.uniform(-cuanto, cuanto)

    lineas = []
    # Del tiro salen abiertas en abanico: hacia la cadera por delante y hacia el costado por detrás.
    for k, (sube, largo) in enumerate(((0.030, 0.115), (0.004, 0.135), (-0.030, 0.120))):
        y = tiro + 0.012 - 0.022 * k + temblor(0.006)
        hasta = [0.016 + largo + temblor(0.02), y + sube + 0.020 + temblor(0.008)]
        lineas.append(("delante", [[0.012, y], [0.012 + largo * 0.45, y + sube * 0.35], hasta], 0.0125, 0.0030 - 0.0004 * k))
    for k, (baja, largo) in enumerate(((-0.012, 0.13), (-0.045, 0.15), (-0.085, 0.13))):
        y = tiro + 0.026 - 0.026 * k + temblor(0.007)
        hasta = [0.02 + largo + temblor(0.02), y + baja]
        lineas.append(("detras", [[0.014, y], [0.014 + largo * 0.5, y + baja * 0.28], hasta], 0.0145, 0.0038 - 0.0005 * k))
    # Detrás de la rodilla, atravesadas y algo caídas hacia los lados; delante solo asoman por los costados.
    for k in range(3):
        y = rodilla + 0.052 - 0.052 * k + temblor(0.012)
        a, b = sorted((0.10 + 0.10 * (k % 2) + temblor(0.06), 0.88 - 0.14 * (k % 2) + temblor(0.06)))
        cae = 0.022 + temblor(0.016)
        linea = [en(a, y - cae), en((a + b) / 2 + temblor(0.1), y + 0.004), en(b, y - cae - temblor(0.016))]
        lineas.append(("detras", linea, 0.0150 + temblor(0.0025), 0.0036 + temblor(0.0008)))
    for k, (a, b) in enumerate(((0.06, 0.46), (0.95, 0.52), (0.08, 0.40))):
        y = rodilla + 0.040 - 0.044 * k + temblor(0.010)
        linea = [en(a, y), en((a + b) / 2, y - 0.012), en(b, y - 0.030 + temblor(0.008))]
        lineas.append(("delante", linea, 0.0140, 0.0026 + temblor(0.0005)))
    # Sobre el empeine la pernera se quiebra: un par de pliegues cruzados que no llegan a dar la vuelta.
    for panel, alto in (("delante", 0.0042), ("detras", 0.0034)):
        for k in range(2):
            y = bajo + corte.doblado + 0.038 + 0.050 * k + temblor(0.007)
            a, b = (0.08, 0.80) if (k + (azar.random() < 0.5)) % 2 else (0.93, 0.22)
            linea = [en(a, y + 0.030), en((a + b) / 2, y + 0.006), en(b, y - 0.010 + temblor(0.008))]
            lineas.append((panel, linea, 0.0150 + temblor(0.0020), alto * (1 - 0.30 * k)))
    # Una caída larga y muy suave a lo largo del muslo.
    for panel, parte in (("delante", 0.62), ("detras", 0.40)):
        linea = [en(parte + temblor(0.08), tiro - 0.04), en(parte + temblor(0.10), rodilla + 0.06)]
        lineas.append((panel, linea, 0.026, 0.0030))
    return lineas


def plegar(tejida, x, dibujo, firme=1.0):
    """Mueve la tela a lo largo de su normal con los pliegues de `dibujo`: (panel, línea, ancho del lomo, alto).

    `firme` baja su fuerza en los puntos donde la tela es doble o va tensa.
    """
    (plano, panel), alto = tejida.por_vertice(), np.zeros(len(x))
    for suyo, linea, ancho, cuanto in dibujo:
        linea = np.asarray(linea, float)
        cerca = np.flatnonzero(
            (panel == suyo) & (plano > linea.min(0) - 4 * ancho).all(1) & (plano < linea.max(0) + 4 * ancho).all(1)
        )
        alto[cerca] += cuanto * _lomo(plano[cerca], linea, ancho)
    return x + normales(x, tejida.caras) * (firme * alto)[:, None]


def arrugar(corte, tejida, x, bordes, fuerza=1.0, semilla=0):
    """Mueve la tela a lo largo de su normal con las arrugas de las dos piernas. `bordes(y)` son los de la pernera."""
    (plano, panel), alto = tejida.por_vertice(), np.zeros(len(x))
    azar = np.random.default_rng(semilla)
    for lado in (1, -1):
        for suyo, linea, ancho, cuanto in _dibujo(corte, bordes, azar):
            linea = np.array(linea) * [lado, 1]
            cerca = np.flatnonzero((panel == suyo) & (np.abs(plano - linea.mean(0)) < 0.22).all(1))
            alto[cerca] += cuanto * _lomo(plano[cerca], linea, ancho)
    # En las costuras la tela es doble: apenas se arruga. Y el dobladillo tampoco.
    dentro, fuera = bordes(plano[:, 1])
    ancho = np.abs(plano[:, 0])
    libre = np.where(plano[:, 1] < corte.tiro, np.minimum(ancho - dentro, fuera - ancho), np.minimum(fuera - ancho, 0.05))
    alto *= escalon(libre, 0.0, 0.016) * escalon(plano[:, 1], corte.bajo + corte.doblado - 0.006, corte.bajo + corte.doblado + 0.016)
    return x + normales(x, tejida.caras) * (fuerza * alto)[:, None]


def enderezar(corte, tejida, x, bordes, cuanto=0.85):
    """Quita a las perneras los vaivenes de la simulación: del tiro al bajo, cada hilo de la tela cae en una curva suave.

    Sin esto la silueta se mete y se saca a la altura de la rodilla, y una pernera recta parece un globo.
    """
    (plano, panel), x = tejida.por_vertice(), x.copy()
    u, y = np.linspace(0, 1, 25), np.linspace(corte.tiro - 0.004, corte.bajo - corte.sesgo * 0.5, 70)
    dentro, fuera = bordes(plano[:, 1])
    parte = np.clip((np.abs(plano[:, 0]) - dentro) / np.maximum(fuera - dentro, 1e-6), 0, 1)
    entra = escalon(-plano[:, 1], -corte.tiro + 0.01, -corte.tiro + 0.16) * cuanto
    t = np.linspace(-1, 1, len(y))
    for lado in (1, -1):
        for nombre in ("delante", "detras"):
            a, b = bordes(y)
            red = np.stack([(a[:, None] + (b - a)[:, None] * u) * lado, np.repeat(y[:, None], len(u), 1)], -1)
            sitio = sobre(tejida, x, nombre, red.reshape(-1, 2))
            curvas = np.polynomial.polynomial.polyvander(t, 3)
            liso = curvas @ np.linalg.lstsq(curvas, sitio.reshape(len(y), -1), rcond=None)[0]
            salto = (liso.reshape(-1, 3) - sitio).reshape(len(y), len(u), 3)
            suyos = np.flatnonzero((panel == nombre) & (plano[:, 0] * lado > 0) & (plano[:, 1] < corte.tiro))
            i = np.clip((plano[suyos, 1] - y[0]) / (y[-1] - y[0]) * (len(y) - 1), 0, len(y) - 1.001)
            j = np.clip(parte[suyos] * (len(u) - 1), 0, len(u) - 1.001)
            i0, j0 = i.astype(int), j.astype(int)
            di, dj = (i - i0)[:, None], (j - j0)[:, None]
            alli = (salto[i0, j0] * (1 - di) + salto[i0 + 1, j0] * di) * (1 - dj)
            alli += (salto[i0, j0 + 1] * (1 - di) + salto[i0 + 1, j0 + 1] * di) * dj
            x[suyos] += alli * entra[suyos, None]
    return x


def asentar_bajos(corte, tejida, x, alturas, campo):
    """Deja el borde de cada bajo a la altura de `alturas` (delante, a los lados, detrás) y con todo su contorno.

    En el patrón es una línea recta, y al rodear la pierna los lados suben y el centro se descuelga. Lo que quede dentro
    del calzado (`campo` lo lleva unido al cuerpo) sale hacia fuera, y la pernera se abre con él poco a poco.
    """
    plano, _ = tejida.por_vertice()
    x = x.copy()
    for nombre, lado in (("izq", 1), ("der", -1)):
        borde = np.unique(np.concatenate([tejida.tramos[(panel, f"puno_{nombre}")] for panel in ("delante", "detras")]))
        sube = plano[:, 1] - np.interp(np.abs(plano[:, 0]), *_linea_del_bajo(plano, borde))
        suyos = np.flatnonzero((plano[:, 0] * lado > 0) & (sube < ABRE) & (plano[:, 1] < corte.tiro))
        cerca = suyos[sube[suyos] < LARGO_BAJO]
        eje = np.stack([np.polyval(np.polyfit(x[cerca, 2], x[cerca, k], 1), x[:, 2]) for k in (0, 1)], 1)
        radio = x[:, :2] - eje
        rumbo = np.arctan2(radio[:, 1], radio[:, 0])
        delante, lados, detras = alturas
        cara = np.sin(rumbo)  # -1 es el frente
        quiere = lados + (delante - lados) * np.maximum(-cara, 0) ** 2 + (detras - lados) * np.maximum(cara, 0) ** 2
        orden = borde[np.argsort(rumbo[borde])]
        p = np.r_[x[orden, :2], x[orden[:1], :2]]
        mide = np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
        ancho = np.ptp(np.abs(plano[borde, 0])) * 2
        crece = np.clip(ancho / mide, 0.94, 1.15) - 1
        salto = np.interp(rumbo[suyos], rumbo[orden], (quiere - x[:, 2])[orden], period=2 * np.pi)
        parte = escalon(-sube[suyos], -LARGO_BAJO, -0.01)
        print(f"  bajo {nombre}: baja entre {salto.min() * 1000:.0f} y {salto.max() * 1000:.0f} mm, contorno x{crece + 1:.3f}")
        x[suyos, 2] += salto * parte
        x[suyos, :2] += radio[suyos] * (crece * parte)[:, None]
        radio = x[:, :2] - eje
        largo = np.linalg.norm(radio, axis=1, keepdims=True)
        falta = _salir(x[orden], (radio / largo)[orden], campo, corte.tejido.grosor + 0.002)
        abre = np.interp(rumbo[suyos], rumbo[orden], falta, period=2 * np.pi) * escalon(-sube[suyos], -ABRE, -corte.doblado)
        x[suyos, :2] += (radio / largo)[suyos] * abre[:, None]
    return x


def _salir(borde, hacia, campo, holgura):
    """Cuánto hay que apartar cada punto del borde para que ni él ni lo que tiene encima toquen el calzado."""
    falta = np.zeros(len(borde))
    for alto in np.arange(0, 0.036, 0.006):
        for _ in range(30):
            d, _n = campo(np.c_[borde[:, :2] + hacia * falta[:, None], borde[:, 2] + alto])
            falta += np.clip(holgura - d, 0, 0.004)
    # Todo el borde acompaña, sin picos: lo que más sobresale de cada lado, redondeado.
    n = len(falta)
    lejos = np.abs((np.arange(n)[:, None] - np.arange(n) + n / 2) % n - n / 2) / n
    pico = np.where(lejos < 0.05, falta, 0).max(1)
    peso = np.exp(-((lejos / 0.05) ** 2))
    return np.maximum((peso @ pico) / peso.sum(1), falta)


def _linea_del_bajo(plano, borde):
    """La x y la y del borde del bajo en el patrón, de dentro a fuera."""
    p = np.abs(plano[borde] * [1, 0]) + plano[borde] * [0, 1]
    return p[np.argsort(p[:, 0])].T
