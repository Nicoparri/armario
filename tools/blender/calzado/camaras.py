"""Reconstrucción del calzado: cámaras de las fotos, puntos y curvas de la zapatilla en 3D.

Todo se mide en la zapatilla izquierda, apoyada en el suelo: `u` va del talón a la punta, `w` hacia
el lado exterior y `z` hacia arriba, en metros. La derecha es la misma reflejada, así que las cuatro
vistas de las dos fotos miran la misma forma.
"""

import numpy as np

LARGO = 0.299
FOCAL = 2795.0  # la de la cámara, en píxeles; se corrige un poco al ajustar
VISTAS = {  # foto y ¿es la zapatilla derecha?
    "exterior": (0, False),
    "interior": (0, True),
    "frente": (1, False),
    "talon": (1, True),
}
# Por foto: inclinación, ladeo y altura de la cámara. Por zapatilla: sitio y giro en el suelo.
PARTIDA = [
    0.70, 0, 0.36, 0.87, 0, 0.5,
    0.16, 0.42, np.pi, 0.12, 0.62, np.pi, 0.08, 0.28, -np.pi / 2, -0.13, 0.2, np.pi / 2,
]  # fmt: skip
N = 96  # puntos de cada curva: el 0 en el talón, por el lado exterior hasta la punta y vuelta


def _lazo(puntos):
    """Curva cerrada y simétrica por unos puntos (u, w, z) en milímetros, repartidos por igual."""
    ext = np.array(puntos, float) / 1000
    lazo = np.concatenate([ext, ext[-2:0:-1] * [1, -1, 1], ext[:1]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(lazo, axis=0), axis=1))]
    return np.stack([np.interp(np.arange(N) / N * s[-1], s, eje) for eje in lazo.T], 1)


CURVAS = {
    "mordida": _lazo([
        (6, 0, 58), (12, 15, 55), (30, 27, 50), (70, 38, 42), (140, 46, 36), (205, 53, 29),
        (250, 43, 33), (275, 28, 39), (287, 12, 41), (290, 0, 41),
    ]),
    "suela": _lazo([
        (1, 0, 28), (6, 25, 20), (40, 42, 9), (90, 42, 5), (145, 48, 5), (205, 59, 5),
        (250, 45, 12), (280, 26, 24), (290, 12, 28), (293, 0, 28),
    ]),
    "boca": _lazo([
        (25, 0, 105), (30, 13, 107), (53, 27, 99), (78, 35, 96), (106, 36, 108), (126, 29, 112),
        (141, 23, 104), (165, 20, 88), (185, 17, 76), (205, 14, 67), (222, 9, 61), (226, 0, 60),
    ]),
}


class Vista:
    """Cámara de una foto vista desde una zapatilla: x a la derecha, y hacia abajo, z hacia delante."""

    def __init__(self, camara, zapatilla, focal, reflejada, centro):
        inclinacion, ladeo, altura = camara
        x, y, giro = zapatilla
        c, s = np.cos(giro), np.sin(giro)
        lado = -1 if reflejada else 1
        ejes = np.array([[c, s, 0], [-s * lado, c * lado, 0], [0, 0, 1]])
        ci, si, cl, sl = np.cos(inclinacion), np.sin(inclinacion), np.cos(ladeo), np.sin(ladeo)
        mirada = np.array([[1, 0, 0], [0, -si, -ci], [0, ci, -si]])
        mirada = np.array([[cl, -sl, 0], [sl, cl, 0], [0, 0, 1]]) @ mirada
        self.giro = mirada @ ejes.T
        self.traslacion = mirada @ np.array([x, y, -altura])
        self.focal, self.centro = focal, np.asarray(centro, float)
        self.posicion = -self.giro.T @ self.traslacion

    def proyectar(self, p):
        q = p @ self.giro.T + self.traslacion
        return q[..., :2] / q[..., 2:] * self.focal + self.centro, q[..., 2]

    def derivada(self, p):
        """Píxeles que se mueve cada punto por metro, en cada eje."""
        q = p @ self.giro.T + self.traslacion
        j = np.zeros((len(p), 2, 3))
        j[:, 0, 0] = j[:, 1, 1] = self.focal / q[:, 2]
        j[:, :, 2] = -q[:, :2] / q[:, 2:] ** 2 * self.focal
        return j @ self.giro


def _vistas(parametros, centro):
    camaras, zapatillas = parametros[1:7].reshape(2, 3), parametros[7:].reshape(4, 3)
    return [
        Vista(camaras[foto], z, parametros[0] * 1000, derecha, centro)
        for z, (foto, derecha) in zip(zapatillas, VISTAS.values())
    ]


def _segmento(proyectada, xy, lado):
    """Tramo de la curva proyectada más cercano a cada punto marcado: índice, fracción y normal."""
    tramos = np.arange(N // 2) + (0 if lado == "ext" else N // 2)
    a, b = proyectada[tramos], proyectada[(tramos + 1) % N]
    d = b - a
    h = np.clip(((xy[:, None] - a) * d).sum(2) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
    cerca = np.linalg.norm(xy[:, None] - a - h[..., None] * d, axis=2).argmin(1)
    n = np.c_[-d[cerca, 1], d[cerca, 0]]
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    return tramos[cerca], h[np.arange(len(xy)), cerca], n


def repartir(marcas, centro, camaras, x):
    """Las vistas, los puntos y las curvas de una solución de `ajustar`."""
    n = len(marcas["puntos"])
    return (
        dict(zip(VISTAS, _vistas(np.asarray(camaras), centro))),
        dict(zip(marcas["puntos"], np.asarray(x)[:n])),
        dict(zip(CURVAS, np.asarray(x)[n:].reshape(-1, N, 3))),
    )


def _observar(marcas, vistas, x, desde, con_curvas):
    """Lo marcado en las fotos: vista, dos puntos con su fracción, píxel y peso de cada dirección."""
    orden, partes = list(VISTAS), []
    for i, por_vista in enumerate(marcas["puntos"].values()):
        for vista, xy in por_vista.items():
            partes.append(([orden.index(vista)], [i], [i], [0.0], [xy], [np.eye(2) / 5]))
    for c in marcas["curvas"] if con_curvas else []:
        v, xy, d = orden.index(c["vista"]), np.array(c["xy"], float), desde[c["curva"]]
        k, f, n = _segmento(vistas[v].proyectar(x[d : d + N])[0], xy, c["lado"])
        # A lo largo de la curva, la marca casi no sujeta.
        pesos = np.stack([n / 5, np.c_[n[:, 1], -n[:, 0]] / 150], 1)
        partes.append((np.full(len(k), v), d + k, d + (k + 1) % N, f, xy, pesos))
    return [np.concatenate(columna) for columna in zip(*partes)]


def _ecuaciones(q, x, centro, observado, holgura):
    """Ecuaciones normales de las marcas y el error de cada una, en píxeles."""
    quien, i, j, h, objetivo, pesos = observado
    p = x[i] * (1 - h)[:, None] + x[j] * h[:, None]

    def error(vistas):
        e = np.empty((len(p), 2))
        for v, vista in enumerate(vistas):
            e[quien == v] = vista.proyectar(p[quien == v])[0]
        return e - objetivo

    vistas = _vistas(q, centro)
    e, dp = error(vistas), np.empty((len(p), 2, 3))
    for v, vista in enumerate(vistas):
        dp[quien == v] = vista.derivada(p[quien == v])
    dq = np.stack([(error(_vistas(q + d, centro)) - e) / 1e-6 for d in np.eye(len(q)) * 1e-6], 2)
    suelto = 1 / np.sqrt(1 + (np.linalg.norm(e, axis=1) / holgura) ** 2)
    w = pesos * np.sqrt(suelto)[:, None, None]
    # Cada marca solo depende de las cámaras y de sus dos puntos: se suma nada más que ese trozo.
    jp, coordenada = w @ dp, len(q) + np.arange(3)
    j_marca = np.concatenate([w @ dq, jp * (1 - h)[:, None, None], jp * h[:, None, None]], 2)
    cual = np.c_[np.tile(np.arange(len(q)), (len(p), 1)), 3 * i[:, None] + coordenada, 3 * j[:, None] + coordenada]
    a, g = np.zeros((len(q) + x.size,) * 2), np.zeros(len(q) + x.size)
    np.add.at(a, (cual[:, :, None], cual[:, None]), np.einsum("nki,nkj->nij", j_marca, j_marca))
    np.add.at(g, cual, np.einsum("nki,nki->ni", j_marca, w @ e[..., None]))
    return a, g, e


def _previo(nombres, desde, camaras, total):
    """Lo que se sabe sin las fotos: cuánto se sujeta cada incógnita a su partida y cuáles son iguales entre sí."""
    s = np.r_[0.05, np.tile([0.3, 0.05, 0.2], 2), np.full(camaras - 7, 0.5)]
    rigidez = np.full(((total - camaras) // 3, 3), 1 / 0.03**2)
    rigidez[desde["suela"] + np.flatnonzero(np.abs(CURVAS["suela"][:, 0] - 0.14) < 0.07), 2] = 1 / 0.0015**2
    rigidez[[nombres.index("punta"), nombres.index("trasera")], 0] = 1 / 0.0005**2
    partida, iguales = np.diag(np.r_[1 / s**2, rigidez.ravel()]), np.zeros((total, total))
    vuelta = np.roll(np.eye(N), 1, 1) + np.roll(np.eye(N), -1, 1) - 2 * np.eye(N)
    for d in desde.values():
        for eje in range(3):
            k = camaras + 3 * (d + np.arange(N)) + eje
            partida[np.ix_(k, k)] += vuelta.T @ vuelta / 0.0009**2

    def igualar(a, b, eje, margen):
        k = [camaras + 3 * a + eje, camaras + 3 * b + eje]
        iguales[np.ix_(k, k)] += np.array([[1, -1], [-1, 1]]) / margen**2

    for i, n in enumerate(nombres):
        if n.endswith("_ext") and n[:-3] + "int" in nombres:
            igualar(i, nombres.index(n[:-3] + "int"), 0, 0.012)
            igualar(i, nombres.index(n[:-3] + "int"), 2, 0.010)
    for curva in ("mordida", "boca"):
        for k in range(1, N // 2):
            igualar(desde[curva] + k, desde[curva] + N - k, 2, 0.008)
    return partida, iguales


def ajustar(marcas, centro, pasos=60):
    """Mínimos cuadrados de todo a la vez. Devuelve las cámaras, los puntos 3D y el error medio de cada vista."""
    nombres = list(marcas["puntos"])
    desde = {c: len(nombres) + i * N for i, c in enumerate(CURVAS)}
    x = np.concatenate([np.array([marcas["aprox"][n] for n in nombres]) / 1000, *CURVAS.values()])
    z = np.r_[FOCAL / 1000, PARTIDA, x.ravel()]
    camaras, z0 = z.size - x.size, z.copy()
    for extremo, u in (("punta", LARGO), ("trasera", 0)):
        z0[camaras + 3 * nombres.index(extremo)] = u
    partida, iguales = _previo(nombres, desde, camaras, z.size)
    for paso in range(pasos):
        q, x = z[:camaras], z[camaras:].reshape(-1, 3)
        # Las curvas entran cuando los puntos ya han colocado las cámaras.
        observado = _observar(marcas, _vistas(q, centro), x, desde, paso >= 15)
        a, g, e = _ecuaciones(q, x, centro, observado, 60 if paso < 15 else 15)
        cambio = -np.linalg.solve(a + partida + iguales, g + partida @ (z - z0) + iguales @ z)
        z = z + cambio
        if paso > 20 and np.abs(cambio).max() < 2e-5:
            break
    por_vista = {n: float(np.linalg.norm(e[observado[0] == v], axis=1).mean()) for v, n in enumerate(VISTAS)}
    return z[:camaras], z[camaras:].reshape(-1, 3), por_vista
