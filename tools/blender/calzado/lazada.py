"""Cordón plano atado: la barra de delante, los cruces y la lazada con sus herretes."""

from dataclasses import dataclass

import numpy as np
from cabeza.geometria import escalon

from . import cordones, horma, patron
from .horma import cerrar
from .paneles import MEDIA

HERRETE = 0.017  # largo de la punta de plástico


@dataclass(frozen=True)
class Atado:
    """Cómo va atada una zapatilla. Lo de los ojales, en milímetros."""

    plano: dict  # la sección del cordón, para `cordones.tubo`
    lazada: dict  # puntos desde el nudo, en milímetros: hacia la punta, hacia fuera y hacia arriba
    filas: int
    primero: float  # por la orilla, del centro al primer ojal
    ultimo: float  # y del último a la esquina del collar
    metido: tuple  # de la orilla a cada ojal
    vuelta: float = 0.0034  # medio ancho del cordón que abraza el nudo
    recta: bool = False  # la barra de delante va derecha de ojal a ojal, sin seguir la orilla, y tras ella hay un cruce
    barras: bool = False  # todas las filas van de ojal a ojal, y lo que cruza queda por debajo


def _suelto(puntos, piel, plano, punta=False):
    """Tramo que cuelga: donde toca la zapatilla se apoya en ella."""
    eje = cordones.suavizar(cordones.repartir(puntos, 0.0035), 0.8, cerrada=False)
    normal = np.zeros_like(eje)
    for i, p in enumerate(eje):
        sitio, n, _, _ = piel.find_nearest(p.tolist())
        n = np.array(n)
        hondo = (p - np.array(sitio)) @ n
        if hondo < 0.0022:
            eje[i] = p + n * (0.0022 - hondo)
        normal[i] = n
    eje = cordones.suavizar(eje, 1.2, cerrada=False)
    normal = cordones.suavizar(normal, 3, cerrada=False)
    normal /= np.linalg.norm(normal, axis=1, keepdims=True)
    return _con_punta(eje, normal, plano) if punta else (cordones.tubo(eje, normal, **plano), None)


def _con_punta(eje, normal, plano):
    """El cordón y, aparte, su herrete: un tubo más fino y casi redondo."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(eje, axis=0), axis=1))]
    corte = np.searchsorted(s, s[-1] - HERRETE)
    cabo = eje[corte:] if len(eje) - corte > 3 else eje[-4:]
    tubo, largo = cordones.tubo(eje[: corte + 1], normal[: corte + 1], **plano)
    tubo[-1] = eje[corte] + (tubo[-1] - eje[corte]) * [0.6, 0.6, 0.6]
    fino, s = cordones.tubo(cabo, normal[-len(cabo) :], radio=0.0016, aplastado=0.8, lados=8)
    fino = np.concatenate([np.broadcast_to(cabo[0], fino[:1].shape), fino, np.broadcast_to(cabo[-1], fino[:1].shape)])
    return (tubo, largo), (fino, np.r_[0, s, s[-1]])


def ojales(z, atado):
    """Centro de cada ojal en el patrón, en píxeles, y en el corte, y el punto de la orilla que le toca: (lado, fila, 3)."""
    orilla, vecina, puesto = z.uv[-1], z.uv[-4], cerrar(z.puesto)
    pixeles, bordes = [], []
    for esquina in z.esquinas:
        j = np.arange(MEDIA, esquina + (1 if esquina > MEDIA else -1), 1 if esquina > MEDIA else -1)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(orilla[j], axis=0), axis=1))] / z.escala
        donde = np.linspace(atado.primero, s[-1] - atado.ultimo, atado.filas)
        en = lambda a: np.stack([np.interp(donde, s, eje) for eje in a[j].T], 1)  # noqa: E731, B023
        dentro = en(vecina) - en(orilla)
        dentro /= np.linalg.norm(dentro, axis=1, keepdims=True)
        pixeles.append(en(orilla) + dentro * np.array(atado.metido)[:, None] * z.escala)
        bordes.append(en(puesto[-1]))
    pixeles = np.array(pixeles)
    centros = patron.sitio_en_el_corte(pixeles.reshape(-1, 2), puesto, z.uv).reshape(2, -1, 3)
    return pixeles, centros, np.array(bordes)


def _tirante(puntos, piel, plano, separado=0.0019, esconde=0.0055):
    """Cordón tenso por unos puntos, sin meterse en lo que tiene debajo, salvo en los extremos que entran o se esconden.

    `esconde` es lo que el final puede ir por debajo.
    """
    eje = cordones.suavizar(cordones.repartir(puntos, 0.0035), 0.9, cerrada=False)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(eje, axis=0), axis=1))]
    libre = (s > 0.0055) & (s[-1] - s > esconde)
    normal = np.zeros_like(eje)
    for i, p in enumerate(eje):
        sitio, n, _, _ = piel.find_nearest(p.tolist())
        normal[i] = n
        hondo = (p - np.array(sitio)) @ normal[i]
        if libre[i] and hondo < separado:
            eje[i] = p + normal[i] * (separado - hondo)
    # La media encoge las puntas: cerca del ojal manda una más corta, para que el cordón lo siga tapando.
    punta = escalon(np.minimum(s, s[-1] - s), 0.004, 0.014)[:, None]
    eje = cordones.suavizar(eje, 1.7, cerrada=False) * punta + cordones.suavizar(eje, 0.5, cerrada=False) * (1 - punta)
    return cordones.tubo(eje, cordones.suavizar(normal, 2, cerrada=False), **plano)


def atar(z, atado):
    """Las barras, los cruces y la lazada, como en la foto."""
    plano = atado.plano
    piel = horma.arbol(cerrar(z.puesto), z.lengua)
    _, centros, bordes = ojales(z, atado)
    sale = bordes - centros
    sale /= np.linalg.norm(sale, axis=2, keepdims=True)
    fuera = np.array([[piel.find_nearest(p.tolist())[1] for p in lado] for lado in centros])
    dentro = centros - fuera * 0.0035 - sale * 0.0012
    asoma = centros + fuera * 0.0016 - sale * 0.0004
    canto = bordes + fuera * 0.0020
    # El otro cabo pasa bajo el borde de enfrente, a la altura del ojal siguiente, y sigue hasta que no se ve.
    bajo = lambda lado, fila, hondo, sigue: (  # noqa: E731
        bordes[lado, fila] * 0.1 + bordes[lado, fila + 1] * 0.9 - fuera[lado, fila] * hondo - sale[lado, fila] * sigue
    )

    def barra(fila, entre):
        return _tirante([dentro[0, fila], asoma[0, fila], *entre, asoma[1, fila], dentro[1, fila]], piel, plano)

    def por_debajo(lado, fila, alza):
        """El cabo que pasa sobre la lengüeta, de un lado a la fila siguiente del otro."""
        de, a = bordes[lado, fila] - fuera[lado, fila] * 0.0030, bordes[1 - lado, fila + 1] - fuera[1 - lado, fila + 1] * 0.0030
        medio = (de + a) / 2 + fuera[:, fila : fila + 2].mean((0, 1)) * alza
        fuera_de = (de - a) / np.linalg.norm(de - a) * 0.004
        return _tirante([de + fuera_de, de, medio, a, a - fuera_de], piel, plano, esconde=0.0085)

    ultimo = atado.filas - 1
    derecha = [asoma[0, 0] * (1 - t) + asoma[1, 0] * t + fuera[:, 0].mean(0) * 0.0012 for t in (0.25, 0.5, 0.75)]
    tramos = [barra(0, derecha if atado.recta else canto[:, 0])]
    if atado.recta:  # por debajo de la barra ya se cruzan los dos cabos
        tramos += [por_debajo(0, 0, 0.0004), por_debajo(1, 0, 0.0030)]
    if atado.barras:
        tramos += [barra(fila, canto[:, fila]) for fila in range(1, ultimo)] + [por_debajo(1, fila, 0.0004) for fila in range(ultimo)]
    else:
        for fila in range(1, ultimo):
            # El que sale por dentro pasa por encima del otro.
            for lado, alza in ((0, 0.0002), (1, 0.0031)):
                medio = (canto[0, fila] + canto[1, fila]) / 2 * 0.52 + (canto[0, fila + 1] + canto[1, fila + 1]) / 2 * 0.48
                medio = medio + fuera[:, fila].mean(0) * alza
                llega = bajo(1 - lado, fila, 0.0008, -0.0010)
                tramos.append(_tirante([
                    dentro[lado, fila], asoma[lado, fila], canto[lado, fila] + fuera[lado, fila] * alza * 0.4, medio,
                    llega, bajo(1 - lado, fila, 0.0026, 0.0080 if fila < atado.filas - 2 else 0.0035),
                ], piel, plano, esconde=0.0085))
    centro = canto[:, ultimo].mean(0) * 0.55 + canto[:, ultimo - 1].mean(0) * 0.45
    _, arriba, _, _ = piel.find_nearest(centro.tolist())
    arriba = np.array(arriba)
    arriba[1] *= 0.3
    arriba /= np.linalg.norm(arriba)
    # El nudo descansa en la lengüeta, que aquí queda más alta que la recta entre los dos ojales.
    sitio = horma.arbol(z.lengua).ray_cast((centro + arriba * 0.03).tolist(), (-arriba).tolist())[0]
    centro = np.array(sitio) + arriba * 0.0038
    delante = np.array([1.0, 0, 0]) - arriba * arriba[0]
    delante /= np.linalg.norm(delante)
    ejes = np.array([delante, np.cross(arriba, delante), arriba])
    for lado in (0, 1):
        tramos.append(_tirante([
            dentro[lado, ultimo], asoma[lado, ultimo], canto[lado, ultimo] + fuera[lado, ultimo] * 0.0004,
            centro - arriba * 0.0012,
        ], piel, plano))
    puntas = []
    for nombre, puntos in atado.lazada.items():
        tramo, punta = _suelto(centro + np.array(puntos) / 1000 @ ejes, piel, plano, nombre.startswith("cabo"))
        tramos.append(tramo)
        if punta:
            puntas.append(punta)
    return tramos + _nudo(centro, ejes, piel, atado.vuelta), puntas


def _nudo(centro, ejes, piel, vuelta):
    """Dos vueltas apretadas de cordón plano alrededor del cruce."""
    a = np.linspace(0, 2 * np.pi, 21)[:-1]
    aros = []
    for corre, ladea, ancho, alto in ((0.0006, 0.35, 0.0064, 0.0056), (-0.0016, -0.55, 0.0060, 0.0048)):
        anillo = np.c_[np.cos(a) * ancho, corre + np.cos(a) * ancho * ladea, np.sin(a) * alto] @ ejes
        for i, p in enumerate(centro + anillo):  # por debajo se aplasta contra la lengüeta
            sitio, n, _, _ = piel.find_nearest(p.tolist())
            anillo[i] += np.array(n) * max(0.0014 - (p - np.array(sitio)) @ np.array(n), 0)
        anillo = np.r_[anillo, anillo[:2]]
        aros.append(cordones.tubo(centro + anillo, anillo, radio=vuelta, aplastado=0.42, lados=8))
    return aros
