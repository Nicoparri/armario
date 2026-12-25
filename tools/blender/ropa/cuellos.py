"""Cuellos y aberturas de una sudadera: el alto, el de polo con su pie y su hoja, la tapeta y la cremallera de metal.

Van cosidos al escote de la prenda ya simulada. No se simulan: son telas dobles y tiesas, y su forma depende más de cómo
se llevan (subido, abierto) que de cómo caen.
"""

import numpy as np
from cabeza.geometria import escalon
from mathutils.bvhtree import BVHTree

from .confeccion import LUZ
from .malla import tubo
from .patron import curva
from .sudaderas import RAJA
from .tramas import PERIODO

ARRIBA = np.array([0, 0, 1.0])


def unidad(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def recorrido(puntos):
    """Camino hecho hasta cada punto de una línea."""
    return np.r_[0, np.cumsum(np.linalg.norm(np.diff(puntos, axis=0), axis=1))]


def alrededor(taller, delante, detras, n=(16, 12)):
    """Puntos de una línea que rodea el cuello, del borde izquierdo de la abertura al derecho pasando por detrás.

    `delante` y `detras` son su mitad izquierda en el patrón, de la línea de los hombros al centro. Devuelve su sitio, su
    normal y qué parte de la vuelta lleva cada uno: -1 y 1 en la abertura y 0 en el centro de detrás.
    """
    frente, espalda = curva(delante, tramos=n[0])[::-1], curva(detras, tramos=n[1])
    frente[0, 0] = max(frente[0, 0], RAJA)
    trozos = [
        taller.lugar(panel, linea * [signo, 1])[:2]
        for panel, linea, signo in (
            ("delante", frente[:-1], 1), ("detras", espalda, 1), ("detras", espalda[-2::-1], -1), ("delante", frente[-2::-1], -1),
        )
    ]
    sitio, normal = (np.concatenate(p) for p in zip(*trozos))
    s = recorrido(sitio)
    return sitio, unidad(normal), 2 * s / s[-1] - 1


def hacia_fuera(sitio):
    """La dirección horizontal que se aleja del centro del cuello en cada punto de su vuelta."""
    centro = (sitio[len(sitio) // 2] + (sitio[0] + sitio[-1]) / 2) / 2
    return unidad((sitio - centro) * [1, 1, 0])


def apartar(v, campo, hueco, vueltas=6):
    """Saca del cuerpo los puntos que hayan quedado dentro o demasiado cerca."""
    forma, v = v.shape, v.reshape(-1, 3)
    for _ in range(vueltas):
        d, n = campo(v)
        v = v + np.maximum(hueco - d, 0)[:, None] * n
    return v.reshape(forma)


def posar(v, taller, hueco):
    """Deja una pieza por encima de la prenda, a `hueco` metros por lo menos."""
    tela, forma, v = BVHTree.FromPolygons(taller.x.tolist(), taller.tejida.caras.tolist()), v.shape, v.reshape(-1, 3).copy()
    for i, p in enumerate(v):
        for _ in range(3):
            cerca, n, *_ = tela.find_nearest(p)
            falta = hueco - (p - np.array(cerca)) @ np.array(n)
            if falta <= 0:
                break
            p = p + np.array(n) * falta
        v[i] = p
    return v.reshape(forma)


def alisar(v, vueltas=2):
    """Reparte a lo largo de cada fila los saltos que hayan dejado los empujones. Los extremos no se mueven."""
    v = v.copy()
    for _ in range(vueltas):
        v[:, 1:-1] = (v[:, :-2] + 2 * v[:, 1:-1] + v[:, 2:]) / 4
    return v


def alto(taller, m, sitio, vuelta, campo, medida, abre, grosor, luz=LUZ, filas=11):
    """Un cuello subido. `medida` es su alto y `abre`, lo que se separa hacia los lados cada borde de delante en lo alto.

    Devuelve sus piezas y los dos bordes de delante, de arriba abajo, con su normal.
    """
    fuera, h = hacia_fuera(sitio), np.linspace(-0.002, medida, filas)[:, None]
    frente = escalon(np.abs(vuelta), 0.45, 1.0)
    t = np.clip(h / medida, 0, 1)
    # Por detrás sigue al cuello, que va hacia delante; por delante, abierto, cae hacia fuera.
    echa = -0.012 * (1 - frente) * t + 0.010 * frente * t**1.4
    # El borde de arriba no copia las vueltas del escote: baja de la nuca a la garganta en una curva larga.
    tendido = alisar(sitio[None], 60)[0]
    v = sitio + (tendido - sitio) * (escalon(t, 0, 0.9) * 0.9)[..., None]
    v = v + ARRIBA * (h * (1 - 0.22 * frente * t))[..., None]
    v = v + fuera * (echa + 0.0010 + 0.0030 * np.sin(np.pi * t))[..., None]
    v = v + (np.sign(-vuelta) * frente**2 * abre * t**1.2)[..., None] * [1, 0, 0]
    v = alisar(apartar(v, campo, grosor + 0.004))
    s = recorrido(sitio)
    uv = np.stack(np.broadcast_arrays(s, h), -1) / PERIODO
    # Abajo, junto a la costura, queda en un surco; por dentro casi no hay luz.
    luz = (luz * (0.62 + 0.38 * escalon(t, 0, 0.10)))[..., None] * np.ones((1, len(s), 3))
    piezas = taller.pieza_doble(m, v, uv, luz, np.full(v.shape[:2], grosor), np.broadcast_to(fuera, v.shape))
    n = piezas[0][2].reshape(v.shape)
    n = n * np.where((n * fuera).sum(-1, keepdims=True) < 0, -1, 1)
    return piezas, [(v[::-1, k], n[::-1, k]) for k in (0, -1)]


def polo(taller, tela, hoja, sitio, vuelta, borde, campo, pie=(0.040, 0.016), grosor=0.0016):
    """El cuello de una camisa: un pie que sube del escote y una hoja que se dobla y cae por fuera hasta la línea `borde`.

    `pie` es su alto detrás y en los dos extremos de delante. `tela` es el material que se repite y `hoja`, el de la hoja, con
    sus pespuntes: su lámina la cubre entera, de un pico al otro y del doblez al borde. Devuelve sus piezas y los dos
    extremos del pie, como `alto`.
    """
    fuera, lejos = hacia_fuera(sitio), np.abs(vuelta)
    alza = pie[0] + (pie[1] - pie[0]) * escalon(lejos, 0.35, 1.0)
    t = np.linspace(0, 1, 6)[:, None]
    entra = -0.027 * (1 - escalon(lejos, 0.50, 0.95)) + 0.003 * escalon(lejos, 0.6, 1)
    v = sitio + ARRIBA * (-0.002 + t * (alza + 0.002))[..., None] + fuera * (entra * t - 0.0010)[..., None]
    v = alisar(apartar(v, campo, 0.0035), 1)
    s, doblez = recorrido(sitio), v[-1]
    extremos = [(v[::-1, k], np.tile(fuera[k], (len(v), 1))) for k in (0, -1)]
    uv = np.stack(np.broadcast_arrays(s, t * alza), -1) / PERIODO
    luz = (LUZ * (0.66 + 0.34 * t))[..., None] * np.ones((1, len(s), 3))
    piezas = [taller._rejilla(tela, v, uv, luz, np.broadcast_to(-fuera, v.shape))]

    # Del doblez al borde, algo ahuecada: apoya en la prenda por su filo y no toda ella.
    filas = np.r_[0, 0.03, 0.08, 0.16, 0.28, 0.42, 0.56, 0.70, 0.82, 0.92, 1.0][:, None]
    cae = doblez + (borde - doblez) * filas[..., None]
    lado = unidad(fuera + ARRIBA * 0.9)
    v = cae + lado * (0.0115 * np.sin(np.pi * filas**0.55) ** 0.8)[..., None]
    v = alisar(posar(v, taller, grosor + 0.0022), 2)
    parte = recorrido(borde)
    uv = np.stack(np.broadcast_arrays(parte / parte[-1], 1 - filas), -1)
    luz = np.full(v.shape, LUZ * 1.04)
    piezas += taller.pieza_doble(hoja, v, uv, luz, np.full(v.shape[:2], grosor), np.broadcast_to(lado, v.shape), tela)
    return piezas, extremos


def bordes(taller, escote, hasta, paso=0.005):
    """Los dos filos de la abertura, de arriba abajo: el izquierdo y el derecho de quien la lleva, con su normal y su luz."""
    y = np.linspace(escote, hasta, max(3, round((escote - hasta) / paso) + 1))
    return [taller.lugar("delante", np.c_[np.full(len(y), signo * RAJA), y]) for signo in (1, -1)]


def seguir(arriba, abajo):
    """El filo de la abertura con el del cuello que lleva encima, en una sola línea sin quiebro: su sitio y su normal."""
    return [alisar(np.concatenate([a[:-1], b])[None], 6)[0] for a, b in zip(arriba, abajo)]


def tira(taller, m, filo, desde, hasta, hondo, lado, luz=LUZ, grosor=0.0012, campo=None):
    """Una tira de tela a lo largo de un filo de la abertura, por dentro: entre dos distancias a él y a `hondo` de la cara.

    `lado` es 1 para el filo izquierdo y -1 para el derecho; las distancias crecen hacia la abertura. Con el `campo` del
    cuerpo, no se mete en él.
    """
    sitio, n, claro = filo
    avance = unidad(np.gradient(sitio, axis=0))
    cruza = unidad(np.cross(avance, n))
    cruza *= np.where(cruza[:, :1] * lado > 0, -1, 1)  # hacia el centro
    if campo:  # a nivel, para que arriba acabe recta
        cruza = unidad(cruza * [1, 1, 0])
    d = np.linspace(desde, hasta, 6)
    v = sitio[:, None] + cruza[:, None] * d[:, None] - n[:, None] * hondo
    if campo:
        v = alisar(apartar(v, campo, grosor + 0.0015).transpose(1, 0, 2), 3).transpose(1, 0, 2)
    s = recorrido(sitio)
    uv = np.stack(np.broadcast_arrays(d, -s[:, None]), -1) / PERIODO
    tono = np.broadcast_to(claro[:, None] / LUZ * luz, v.shape)
    piezas = taller.pieza_doble(m, v, uv, tono, np.full(v.shape[:2], grosor), np.broadcast_to(n[:, None], v.shape))
    return piezas, v, piezas[0][2].reshape(v.shape)


# --- La cremallera


def bloques(m, centros, ejes, medidas, luz):
    """Muchas cajas iguales, cada una con sus tres ejes: los dientes de una cremallera."""
    esquinas, normal, caras = [], [], []
    for eje in range(3):
        for signo in (1, -1):
            a, b = (eje + 1) % 3, (eje + 2) % 3
            k = len(esquinas)
            for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                q = np.zeros(3)
                q[[eje, a, b]] = signo, i, j
                esquinas.append(q)
                normal.append(np.eye(3)[eje] * signo)
            vuelta = [0, 1, 2, 3] if signo > 0 else [3, 2, 1, 0]
            caras += [[k + vuelta[i] for i in tri] for tri in ((0, 1, 2), (0, 2, 3))]
    esquinas, normal, caras = np.array(esquinas), np.array(normal), np.array(caras)
    v = centros[:, None] + np.einsum("kc,nci->nki", esquinas * np.asarray(medidas) / 2, ejes)
    n = np.einsum("kc,nci->nki", normal, ejes)
    al_reves = np.linalg.det(ejes) < 0
    caras = np.where(al_reves[:, None, None], caras[None, :, ::-1], caras[None])
    caras = (caras + np.arange(len(v))[:, None, None] * len(esquinas)).reshape(-1, 3)
    return m, v.reshape(-1, 3), n.reshape(-1, 3), caras, np.zeros((len(caras), 3, 2)), np.full((v.size // 3, 3), luz)


def pastilla(taller, m, centro, ejes, medidas, luz=1.0, punta=0.45):
    """Una pieza de metal de cantos redondos. `punta` cerca de 0 es una caja y 1, un óvalo."""
    a, b = np.linspace(-np.pi / 2, np.pi / 2, 11)[:, None], np.linspace(0, 2 * np.pi, 25)

    def redondo(k):
        return np.sign(k) * np.abs(k) ** punta

    p = np.stack(np.broadcast_arrays(
        redondo(np.cos(a)) * redondo(np.cos(b)), redondo(np.cos(a)) * redondo(np.sin(b)), redondo(np.sin(a)),
    ), -1) * np.asarray(medidas) / 2
    v = centro + p @ ejes
    return taller._rejilla(m, v, np.zeros((*p.shape[:2], 2)), np.full(v.shape, luz), (p / np.asarray(medidas)) @ ejes)


def cremallera(taller, filos, telas, metal, ancho=0.0052, paso=0.0023, cinta=0.0055):
    """Los dientes de los dos filos (izquierdo y derecho, de arriba abajo, con su normal), su cinta, el carro y el tirador."""
    piezas = []
    for (sitio, n), lado in zip(filos, (1, -1)):
        s = recorrido(sitio)
        fino = np.arange(0.001, s[-1] - 0.002, paso)
        suave = [np.stack([np.interp(fino, s, k) for k in q.T], 1) for q in (sitio, n)]
        p, normal = suave[0], unidad(suave[1])
        filo = p, normal, np.full(p.shape, LUZ)
        hechas, _, _ = tira(taller, telas["cinta"], filo, -0.003, cinta, 0.0016, lado, LUZ, 0.0007)
        piezas += hechas
        avance = unidad(np.gradient(p, axis=0))
        cruza = unidad(np.cross(avance, normal))
        cruza *= np.where(cruza[:, :1] * lado > 0, -1, 1)
        ejes = np.stack([avance, cruza, np.cross(avance, cruza)], 1)
        centros = p + cruza * (cinta - 0.0002) - normal * 0.0018 + avance * paso / 2 * (lado > 0)
        piezas.append(bloques(metal, centros, ejes, (paso * 0.54, ancho * 0.62, 0.0024), 0.95))
    # El carro, donde los dientes se juntan (más abajo ya los tapa la tela), y el tirador, que cuelga por su peso.
    junta = np.flatnonzero(np.linalg.norm(filos[0][0] - filos[1][0], axis=1) > 0.0045)[-1]
    abajo, n = (np.mean([filo[k][junta] for filo in filos], 0) for k in (0, 1))
    n = unidad(n)
    baja = unidad(-ARRIBA + n * n[2])
    ejes = np.stack([np.cross(n, baja), baja, n])
    centro = abajo + n * 0.0016
    piezas.append(pastilla(taller, metal, centro, ejes, (0.0088, 0.0112, 0.0042)))
    piezas.append(pastilla(taller, metal, centro + n * 0.0030, ejes, (0.0032, 0.0084, 0.0030), punta=0.6))
    giro = np.linspace(0, 2 * np.pi, 19)[:, None]
    aro = centro + n * 0.0040 + baja * 0.0052 + 0.0028 * (np.cos(giro) * ejes[0] + np.sin(giro) * baja)
    piezas.append((metal, *tubo(aro, 0.0007, tapa=False, lados=6)))
    cuelga = centro + n * 0.0042 + baja * 0.0170
    piezas.append(pastilla(taller, metal, cuelga, ejes, (0.0056, 0.0215, 0.0017), punta=0.35))
    piezas.append(pastilla(taller, metal, cuelga + n * 0.0008 + baja * 0.0025, ejes, (0.0034, 0.0120, 0.0004), 0.45, 0.35))
    return piezas
