"""Párpados: les da la abertura de las fotos y los ciñe al globo del ojo."""

import numpy as np

from .geometria import ESPEJO, escalon
from .ojos import CORNEA_ALTA, IRIS, LADOS, RADIO, bordes_de_la_cuenca

HUNDIDO = 0.0070  # del entrecejo al párpado de arriba, en profundidad
GRUESO = 0.0022  # canto del párpado de arriba
# Lo que se le quita al canto de arriba y al de abajo: los del cuerpo base hunden la mirada.
ADELGAZA = (0.0015, 0.0024)
ALCANCE = 0.0125  # hasta dónde se nota el cambio alrededor de la abertura
HASTA_EL_POMULO = 0.0075  # lo que llega de más hacia abajo, para que el párpado no haga de repisa


def _bajo_el_parpado(r):
    """Distancia del centro del ojo al párpado: la esfera, más el bulto de la córnea en el centro."""
    curva = 0.0087  # radio de la córnea
    esfera = np.sqrt(np.maximum(RADIO**2 - np.maximum(r, IRIS) ** 2, 1e-8))
    return esfera + np.sqrt(curva**2 - np.minimum(r, IRIS) ** 2) - np.sqrt(curva**2 - IRIS**2)


def centrar(iris, entrecejo):
    """Centro de cada globo: detrás del iris y con el párpado de arriba a su profundidad."""
    fondo = entrecejo[1] + HUNDIDO + GRUESO + _bajo_el_parpado(0.6 * IRIS)
    return [np.array([p[0], fondo, p[2]]) for p in iris]


def aberturas_de_la_foto(camara, marcas, iris, centros):
    """Contorno marcado de cada ojo, en metros desde el centro: arriba y abajo, de la nariz a la sien."""
    salen = []
    for lado, centro in zip(LADOS, centros):
        origen = camara.posicion
        pixeles = [np.array(marcas[lado][borde], float) for borde in ("arriba", "abajo")]

        def en_el_ojo(pixel, y):
            rayo = camara.rayo(pixel)
            return (origen + rayo * (y - origen[1]) / rayo[1])[[0, 2]]

        medio = en_el_ojo(iris[lado], centro[1] - CORNEA_ALTA)
        bordes = []
        for curva, abre in zip(pixeles, (max, min)):
            puntos = []
            for pixel in curva:
                p = en_el_ojo(pixel, centro[1] - RADIO) - medio
                for _ in range(3):
                    fondo = centro[1] - _bajo_el_parpado(np.hypot(*p))
                    p = en_el_ojo(pixel, fondo) - medio
                # El canto tapa parte del ojo según de dónde se mire: ni él ni el fondo invaden la foto.
                puntos.append([p[0], abre(p[1], (en_el_ojo(pixel, fondo - GRUESO) - medio)[1])])
            bordes.append(np.array(puntos))
        salen.append(bordes)
    return salen


def igualar(aberturas):
    """La misma abertura en los dos ojos: el promedio de uno y el reflejo del otro."""
    der, izq = ([_repartir(b, 40) for b in bordes] for bordes in aberturas)
    der = [(d + i * ESPEJO[[0, 2]]) / 2 for d, i in zip(der, izq)]
    return [der, [d * ESPEJO[[0, 2]] for d in der]]


def _repartir(curva, donde):
    """Puntos de una curva según el camino recorrido: `donde` va de 0 a 1 o dice cuántos."""
    donde = np.linspace(0, 1, donde) if np.isscalar(donde) else donde
    largo = np.r_[0, np.cumsum(np.linalg.norm(np.diff(curva, axis=0), axis=1))]
    return np.stack([np.interp(donde * largo[-1], largo, c) for c in curva.T], 1)


def _alisar(p, veces=3):
    for _ in range(veces):
        p = (np.roll(p, 1, 0) + 2 * p + np.roll(p, -1, 0)) / 4
    return p


def _planchar(v, cuadros, zona, veces=30):
    """Alisa la malla donde `zona` es mayor que cero."""
    a = cuadros.ravel()
    b = np.roll(cuadros, -1, 1).ravel()
    cerca = (zona[a] > 0) | (zona[b] > 0)
    a, b = np.r_[a[cerca], b[cerca]], np.r_[b[cerca], a[cerca]]
    vecinos = np.bincount(a, minlength=len(v))[:, None]
    v, zona = v.copy(), zona[:, None] * (vecinos > 0) * 0.5
    for _ in range(veces):
        suma = np.stack([np.bincount(a, v[b, k], len(v)) for k in range(3)], 1)
        v += (suma / np.maximum(vecinos, 1) - v) * zona
    return v


def cenir(malla, centros, lagrimales, aberturas=None):
    """Mueve el borde de los párpados a su sitio y reparte el cambio por la piel de alrededor.

    `lagrimales` son las esquinas de dentro, que quedan por delante de la esfera. Sin `aberturas` se
    respeta la forma que ya tiene el ojo y solo cambia la profundidad.
    """
    borde, v = np.flatnonzero(bordes_de_la_cuenca(malla)[1]), malla.v.copy()
    tocados = np.zeros(len(v))
    for j, (centro, lagrimal) in enumerate(zip(centros, lagrimales)):
        lado = np.sign(centro[0])
        suyos = borde[malla.v[borde, 0] * lado > 0]
        p = malla.v[suyos]
        # En orden: de la nariz a la sien por arriba y de vuelta por abajo.
        medio = (p.min(0) + p.max(0)) / 2
        suyos = suyos[np.argsort(-np.arctan2(p[:, 2] - medio[2], (p[:, 0] - medio[0]) * lado))]
        suyos = np.roll(suyos, -np.argmin(malla.v[suyos, 0] * lado))
        p = malla.v[suyos]
        fuera = np.argmax(p[:, 0] * lado)
        xz = p[:, [0, 2]]
        if aberturas:
            largo = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[xz, xz[:1]], axis=0), axis=1))]
            arriba = largo[: fuera + 1] / largo[fuera]
            abajo = (largo[-1] - largo[fuera + 1 : -1]) / (largo[-1] - largo[fuera])
            xz = np.r_[_repartir(aberturas[j][0], arriba), _repartir(aberturas[j][1], abajo)]
            xz = _alisar(xz) + centro[[0, 2]]
        r = np.linalg.norm(xz - centro[[0, 2]], axis=1)
        y = centro[1] - _bajo_el_parpado(np.minimum(r, 0.93 * RADIO)) - 0.0001
        hacia_la_nariz = escalon((centro[0] - xz[:, 0]) * lado, 0.0065, 0.0125)
        y = _alisar(y + (np.minimum(y, lagrimal[1]) - y) * hacia_la_nariz)
        cambio = np.c_[xz[:, 0], y, xz[:, 1]] - p

        cerca = np.flatnonzero(np.linalg.norm(malla.v - centro, axis=1) < 0.05)
        d = np.linalg.norm(malla.v[cerca, None] - p[None], axis=2)
        pesos = 1 / (d**2 + 1e-8) ** 1.5
        lejos = d.min(1)
        mueve = pesos @ cambio / pesos.sum(1, keepdims=True)
        abajo = _alisar(np.arange(len(p)) > fuera, 6)
        quita = ADELGAZA[0] + (ADELGAZA[1] - ADELGAZA[0]) * (pesos @ abajo / pesos.sum(1))
        mueve[:, 1] += quita * escalon(lejos, 0, 0.0035)
        pomulo = escalon(centro[2] - malla.v[cerca, 2], 0.004, 0.012)
        caida = 1 - escalon(lejos, 0.002, ALCANCE + HASTA_EL_POMULO * pomulo)
        v[cerca] += mueve * caida[:, None]
        tocados[cerca] = np.maximum(tocados[cerca], caida)
        # Más allá del lagrimal, el pliegue del cuerpo base alargaría el ojo.
        esquina = np.r_[xz[0, 0], y[0], xz[0, 1]]
        d = v - esquina
        zona = escalon(-d[:, 0] * lado, 0.0002, 0.0015) * (1 - escalon(-d[:, 0] * lado, 0.0045, 0.0080))
        zona *= (1 - escalon(np.abs(d[:, 2]), 0.0025, 0.0060)) * (np.abs(d[:, 1]) < 0.008)
        v = _planchar(v, malla.cuadros[~malla.cuenca], zona)
    cenida = malla.con_forma(v)
    # Lejos de los ojos las normales no se tocan: en el cuello son las del maniquí.
    cenida.n = np.where(tocados[:, None] > 0, cenida.n, malla.n)
    return cenida
