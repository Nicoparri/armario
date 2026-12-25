"""Textura del corte y la mediasuela: las fotos llevadas al patrón plano y limpias de su luz.

La textura es de 2048 px. Arriba va el corte abierto por el talón, como una U tumbada con la punta a
la izquierda; debajo, la mediasuela en dos tiras, la exterior y la interior, también con la punta a
la izquierda. Lo que en las fotos tapan los cordones se rellena con trozos del mismo material.
"""

import bpy
import numpy as np
from cabeza.geometria import dibujar, escalon, triangular
from cabeza.imagen import a_lineal, con_margen, desenfocar, muestrear

from .horma import cerrar, normales_de, rejilla

LADO = 2048
ESCALA = 6.6  # píxeles por milímetro en el corte
ESCALA_M = 5.1  # y en la mediasuela
ORIGEN_M = (1566, 1804)  # fila en la que empieza cada tira
MARGEN = 10
# En el corte manda la foto que mejor lo ve; en la mediasuela, que es lisa, las fotos se funden despacio.
# Filas, ancho del fundido y cuánto pesan verlo mejor y estar lejos de lo que no se ve.
FUNDIDOS = ((slice(0, ORIGEN_M[0] - 4), 5, 4, 4), (slice(ORIGEN_M[0] - 4, None), 18, 0.5, 2))

# Color sRGB de cada material con luz neutra, grueso de su capa y altura de su grano, en milímetros.
MATERIALES = {
    "pelicula": ((0.60, 0.612, 0.575), 0.30, 0.03),
    "malla": ((0.90, 0.89, 0.865), 0.0, 0.45),
    "ante": ((0.775, 0.775, 0.757), 1.15, 0.16),
    "cuero": ((0.765, 0.75, 0.727), 1.05, 0.09),
    "ventana": ((0.41, 0.375, 0.385), 0.15, 0.16),
    "punto": ((0.30, 0.28, 0.31), 0.5, 0.45),
    "goma": ((0.30, 0.29, 0.31), 0.2, 0.05),
    "contrafuerte": ((0.30, 0.285, 0.29), 0.3, 0.06),
    "rayas": ((0.38, 0.375, 0.42), 1.35, 0.03),
    "espuma": ((0.88, 0.88, 0.872), 0.0, 0.32),
}
NOMBRES = list(MATERIALES)
HILO = np.array([0.80, 0.79, 0.74])


# --- Reparto en la textura ---


def desplegar(corte, escala=ESCALA):
    """Píxel de cada punto del corte, abierto por la columna del talón."""
    p = cerrar(corte)
    filas, columnas = p.shape[:2]
    malla = bpy.data.meshes.new("patron")
    malla.from_pydata(p.reshape(-1, 3).tolist(), [], rejilla(filas, columnas).tolist())
    capa = malla.uv_layers.new(name="UVMap")
    objeto = bpy.data.objects.new("patron", malla)
    bpy.context.scene.collection.objects.link(objeto)
    bpy.context.view_layer.objects.active = objeto
    objeto.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0)
    bpy.ops.object.mode_set(mode="OBJECT")
    uv, cual = np.empty(len(malla.loops) * 2), np.empty(len(malla.loops), int)
    capa.data.foreach_get("uv", uv)
    malla.loops.foreach_get("vertex_index", cual)
    plano = np.zeros((filas * columnas, 2))
    plano[cual] = uv.reshape(-1, 2)
    plano = plano.reshape(filas, columnas, 2)
    bpy.data.objects.remove(objeto)
    bpy.data.meshes.remove(malla)
    # A tamaño real, con la punta a la izquierda y el lado exterior abajo.
    largo = lambda a: np.linalg.norm(np.diff(a, axis=1), axis=2)  # noqa: E731
    plano /= np.median(largo(plano) / largo(p)) * 0.001
    media = plano[filas // 2]
    eje = media[columnas // 2] - (media[0] + media[-1]) / 2
    eje /= np.linalg.norm(eje)
    plano = np.stack([-plano @ eje, plano @ [-eje[1], eje[0]]], -1)
    media = plano[filas // 2, :, 1]
    plano[..., 1] *= np.sign(media[columnas // 4] - media[-columnas // 4])
    return (plano - plano.min((0, 1))) * escala + MARGEN


def juntar_brazos(uv, giro):
    """Dobla hacia dentro los dos brazos de la U, que en una zapatilla ancha se abren demasiado para la textura.

    Cada travesaño gira más cuanto más atrás está, hasta `giro` grados: la piel se estira o se encoge
    por los bordes un poco, y como todo se dibuja a través del patrón, no se nota.
    """
    centro, mitad = uv[len(uv) // 2], uv.shape[1] // 2
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(centro, axis=0), axis=1))]
    lejos = np.abs(s - s[mitad]) / np.abs(s - s[mitad]).max()
    a = np.radians(giro) * escalon(lejos, 0.12, 0.90) * np.where(np.arange(len(s)) < mitad, -1, 1)

    def girar(v, a):
        return np.stack([v[..., 0] * np.cos(a) - v[..., 1] * np.sin(a), v[..., 0] * np.sin(a) + v[..., 1] * np.cos(a)], -1)

    pasos = girar(np.diff(centro, axis=0), (a[1:] + a[:-1]) / 2)
    nuevo = np.r_[np.zeros((1, 2)), np.cumsum(pasos, 0)]
    uv = girar(uv - centro, a) + nuevo
    return uv - uv.min((0, 1)) + MARGEN


def tiras(media):
    """Píxel de cada punto de la mediasuela, en dos tiras: (exterior, interior)."""
    p = cerrar(media)
    centro = p[len(p) // 2]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(centro, axis=0), axis=1))] * 1000
    baja = np.r_[np.zeros((1, p.shape[1])), np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=2), 0)] * 1000
    mitad = p.shape[1] // 2
    salida = []
    for tramo, origen in ((slice(0, mitad + 1), ORIGEN_M[0]), (slice(mitad, None), ORIGEN_M[1])):
        x = s[tramo] - s[tramo][0]
        if origen == ORIGEN_M[0]:
            x = x[-1] - x
        x = np.broadcast_to(x, baja[:, tramo].shape)
        salida.append(np.stack([x * ESCALA_M + MARGEN, baja[:, tramo] * ESCALA_M + origen], -1))
    return salida


def poligono(puntos, forma):
    """Píxeles dentro de un polígono (regla par-impar)."""
    alto, ancho = forma
    cambia = np.zeros((alto, ancho + 1), np.int32)
    p = np.asarray(puntos, float)
    for (x0, y0), (x1, y1) in zip(p, np.roll(p, -1, 0)):
        if y0 == y1:
            continue
        (x0, y0), (x1, y1) = sorted(((x0, y0), (x1, y1)), key=lambda q: q[1])
        filas = np.arange(max(0, int(np.ceil(y0))), min(alto, int(np.ceil(y1))))
        x = x0 + (filas - y0) * (x1 - x0) / (y1 - y0)
        np.add.at(cambia, (filas, np.clip(np.ceil(x), 0, ancho).astype(int)), 1)
    return np.cumsum(cambia, 1)[:, :ancho] % 2 == 1


# --- De las fotos al patrón ---


class Lienzo:
    """Punto 3D y normal que corresponden a cada píxel de la textura."""

    def __init__(self, piezas):
        self.dentro = np.zeros((LADO, LADO), bool)
        self.punto = np.zeros((LADO, LADO, 3), np.float32)
        self.normal = np.zeros((LADO, LADO, 3), np.float32)
        for uv, p, n in piezas:
            t = triangular(rejilla(*p.shape[:2]))
            cual, pesos, _ = dibujar(uv.reshape(-1, 2), np.zeros(p[..., 0].size), t, LADO, LADO)
            d = cual >= 0
            for destino, valor in ((self.punto, p), (self.normal, n)):
                destino[d] = (valor.reshape(-1, 3)[t[cual[d]]] * pesos[d][..., None]).sum(1)
            self.dentro |= d
        self.normal /= np.maximum(np.linalg.norm(self.normal, axis=2, keepdims=True), 1e-9)


def _mirar(vista, foto, lienzo, escena):
    """Color lineal de la foto en cada píxel del patrón y cuánto vale (0 si no se ve)."""
    v, t = escena
    d, k = lienzo.dentro, 4
    alto, ancho = foto.shape[:2]
    xy, z = vista.proyectar(v)
    _, _, fondo = dibujar(xy / k, z, t, ancho // k + 1, alto // k + 1)
    q, lejos = vista.proyectar(lienzo.punto[d].astype(float))
    mirada = vista.posicion - lienzo.punto[d]
    coseno = (mirada * lienzo.normal[d]).sum(1) / np.linalg.norm(mirada, axis=1)
    i = np.clip((q / k).round().astype(int), 0, [ancho // k, alto // k])
    ve = (coseno > 0.24) & (lejos < fondo[i[:, 1], i[:, 0]] + 0.004)
    ve &= (q > 2).all(1) & (q < [ancho - 3, alto - 3]).all(1)
    color, valor = np.zeros((LADO, LADO, 3), np.float32), np.zeros((LADO, LADO), np.float32)
    color[d] = a_lineal(muestrear(foto, q[:, 0], q[:, 1]))
    valor[d] = ve * np.clip(coseno, 0, 1) ** 3 / lejos**2
    return color, valor


def ampliar(a):
    """De un cuarto de tamaño a la textura entera."""
    n = len(a)
    donde = np.clip((np.arange(LADO) + 0.5) / 4 - 0.5, 0, n - 1.001)
    i = donde.astype(int)
    f = (donde - i).astype(np.float32)[:, None, None]
    a = a[i] * (1 - f) + a[i + 1] * f
    f = f.reshape(1, -1, 1)
    return a[:, i] * (1 - f) + a[:, i + 1] * f


def _sin_luz(color, vale, destino, limpio):
    """Divide la foto por su luz: lo que se aparta, a grandes rasgos, del color que tiene cada material."""
    peso = (vale & limpio).astype(np.float32)[..., None]
    n = LADO // 4
    visto, debido = (np.mean((a * peso).reshape(n, 4, n, 4, 3), (1, 3)) for a in (color, destino))
    luz = 1.0
    for radio in (15, 6):
        arriba, abajo = desenfocar(visto / luz, radio), desenfocar(debido, radio)
        luz = luz * np.where(abajo > 1e-4, arriba / np.maximum(abajo, 1e-4), 1)
    color = color / np.maximum(ampliar(luz.astype(np.float32)), 1e-4)
    razon = color / destino
    gris = (razon @ np.array([0.25, 0.6, 0.15], np.float32))[..., None]
    # Dentro de cada panel se conserva el claroscuro y se apagan las manchas de color; junto a los
    # bordes manda la foto, porque el calco no es tan fino.
    igualado = destino * np.clip(gris, 0.25, 2.6) * np.clip(razon / np.maximum(gris, 1e-4), 0.8, 1.25) ** 0.6
    cerca = np.clip(desenfocar(1 - limpio.astype(np.float32), 5) * 3, 0, 1)[..., None]
    return igualado * (1 - cerca) + np.clip(color, 0, 1) * cerca


TROZO = {"espuma": 150, "malla": 44}  # lado de los trozos que se copian, en píxeles


def _mejor_salto(color, bueno, donde, junto, fuentes, azar):
    """Desplazamiento a otra zona del mismo material que cubre lo que falta y casa con lo de alrededor."""
    (y, x), (cy, cx) = donde, junto
    k = azar.integers(0, len(fuentes[0]), 300)
    saltos = np.stack([fuentes[0][k] - y[len(y) // 2], fuentes[1][k] - x[len(x) // 2]], 1)
    saltos = saltos[np.abs(saltos).sum(1) > 20]
    a, b = (np.clip(v[::7] + saltos[:, i : i + 1], 0, LADO - 1) for i, v in enumerate((y, x)))
    coste = 4 * (1 - bueno[a, b].mean(1))
    if len(cy):
        c, d = (np.clip(v + saltos[:, i : i + 1], 0, LADO - 1) for i, v in enumerate((cy, cx)))
        suyo = color[cy, cx]
        coste += np.abs(color[c, d] - suyo).mean((1, 2)) / (suyo.mean() + 0.02)
    return saltos[coste.argmin()]


def _rellenar(color, falta, etiqueta, fiable, azar):
    """Copia sobre lo que falta trozos del mismo material, fundidos con lo que tienen al lado."""
    color, falta = color.copy(), falta.copy()
    for material in np.unique(etiqueta[falta]):
        suyo, trozo = etiqueta == material, TROZO.get(NOMBRES[material], 64)
        for trozo in (trozo, trozo // 2, trozo // 3, trozo // 5, 16):
            y, x = np.nonzero(falta & suyo)
            bueno = suyo & ~falta & fiable
            if not len(y) or not bueno.any():
                break
            fuentes = np.nonzero(bueno)
            solape = max(5, trozo // 5)
            grupo = (y // trozo) * 1000 + x // trozo
            for g in np.unique(grupo):
                yy, xx = y[grupo == g], x[grupo == g]
                y0, x0 = max(yy.min() - solape, 0), max(xx.min() - solape, 0)
                caja = np.s_[y0 : yy.max() + solape + 1, x0 : xx.max() + solape + 1]
                cy, cx = np.nonzero(suyo[caja] & ~falta[caja])
                paso = max(1, len(cy) // 300)
                junto = cy[::paso] + y0, cx[::paso] + x0
                dy, dx = _mejor_salto(color, bueno, (yy, xx), junto, fuentes, azar)
                parche = np.zeros(falta[caja].shape, np.float32)
                parche[yy - y0, xx - x0] = 1
                peso = np.clip(desenfocar(parche, solape // 3) * 2, 0, 1)
                peso[parche > 0] = 1
                ly, lx = np.nonzero((peso > 0) & suyo[caja])
                a, b = np.clip(ly + y0 + dy, 0, LADO - 1), np.clip(lx + x0 + dx, 0, LADO - 1)
                sirve = bueno[a, b]
                ly, lx, a, b = ly[sirve], lx[sirve], a[sirve], b[sirve]
                w = peso[ly, lx][:, None]
                color[ly + y0, lx + x0] = color[ly + y0, lx + x0] * (1 - w) + color[a, b] * w
                falta[ly + y0, lx + x0] = False
        color[falta & suyo] = a_lineal(np.array(MATERIALES[NOMBRES[material]][0]))
        falta &= ~suyo
    return color


def _igualar(color, dentro, destino, radio):
    """Quita a un material las diferencias suaves de claridad que quedan entre fotos y entre trozos."""
    peso = desenfocar(dentro.astype(np.float32), radio)
    media = desenfocar(color * dentro[..., None], radio) / np.maximum(peso, 1e-3)[..., None]
    color[dentro] *= (destino[dentro] / np.maximum(media[dentro], 0.02)) ** 0.8


def _punteado(linea, largo=2.3, hueco=0.9):
    """Centro y dirección de cada puntada de una costura, en píxeles."""
    p = np.asarray(linea, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    donde = np.arange((largo + hueco) * ESCALA / 2, s[-1], (largo + hueco) * ESCALA)
    centro = np.stack([np.interp(donde, s, eje) for eje in p.T], 1)
    delante = np.stack([np.interp(donde + 2, s, eje) for eje in p.T], 1) - centro
    return centro, delante / np.maximum(np.linalg.norm(delante, axis=1, keepdims=True), 1e-6)


def _copiar_del_otro_lado(imagenes, marca, uv, dentro):
    """Repite en el talón interior el exterior, que en las fotos se ve mejor.

    Los dos lados no son iguales del todo: al empezar la zona se corre unas filas para que casen.
    """
    zona = np.array(marca["zona"], float)
    dentro = dentro & poligono(zona, dentro.shape)
    filas, columnas = uv.shape[:2]
    # Fila y columna de la rejilla que corresponden a cada píxel; el otro lado es la columna simétrica.
    i, j = np.mgrid[:filas, :columnas].astype(float)
    t = triangular(rejilla(filas, columnas))
    cual, pesos, _ = dibujar(uv.reshape(-1, 2), np.zeros(filas * columnas), t, LADO, LADO)
    y, x = np.nonzero(dentro & (cual >= 0))
    w, v = pesos[y, x], t[cual[y, x]]
    f, c = ((a.ravel()[v] * w).sum(1) for a in (i, j))
    avance = np.clip((x - zona[:, 0].min()) / 160, 0, 1)
    corre = np.interp(f, *marca["filas"])
    origen = muestrear(uv, columnas - 1 - c, f + corre * (1 - avance))
    # En el límite de la zona se funde con lo que había.
    fuerza = np.clip((x - zona[:, 0].min()) / 24, 0, 1)
    for imagen in imagenes:
        nuevo = muestrear(imagen.reshape(LADO, LADO, -1), origen[:, 0], origen[:, 1])
        imagen.reshape(LADO, LADO, -1)[y, x] += (nuevo - imagen.reshape(LADO, LADO, -1)[y, x]) * fuerza[:, None]


def _limpiar_cantos(color, uv):
    """Rehace los bordes de la mediasuela con lo que tienen al lado: ahí las fotos ven el corte y el suelo."""
    for tira, y0 in zip(uv, ORIGEN_M):
        x = np.arange(MARGEN, int(tira[..., 0].max()))
        orden = tira[-1, :, 0].argsort()
        fondo = np.interp(x, tira[-1, orden, 0], tira[-1, orden, 1]).astype(int)
        filas = slice(y0, fondo.max() + 1)
        y = np.arange(y0, fondo.max() + 1)[:, None]
        dentro = np.clip(y, y0 + 15, fondo - 11)
        trozo = color[filas, MARGEN : x[-1] + 1]
        liso = (desenfocar(trozo, 5) / desenfocar(np.ones_like(trozo), 5))[dentro - y0, x - MARGEN]
        trozo[:] = np.where((dentro != y)[..., None], liso, trozo)


def _unir_tiras(color, uv, destino):
    """Iguala la claridad de las dos tiras de la mediasuela donde se tocan, en el talón y en la punta."""
    ancho = 130
    rampa = escalon(np.arange(ancho), ancho, 0)[None, :, None]
    for tira, y0 in zip(uv, ORIGEN_M):
        fin = int(tira[..., 0].max())
        filas = slice(y0, int(tira[..., 1].max()))
        for x, r in ((slice(MARGEN, MARGEN + ancho), rampa), (slice(fin - ancho, fin), rampa[:, ::-1])):
            trozo = color[filas, x]
            media = desenfocar(trozo, 14) / desenfocar(np.ones_like(trozo), 14)
            trozo *= 1 + (destino / np.maximum(media, 0.2) - 1) * r


# Trozo de la tira exterior con el nombre de la espuma y sitio libre donde va su copia, en píxeles.
ROTULO, COPIA = (418, 1586, 580, 1624), (700, 740)


def rotulo_de_la_derecha(color, alto, uv):
    """Copia del rótulo con las letras giradas, para que al reflejar la zapatilla se siga leyendo.

    Devuelve las columnas de la tira que ocupa y su sitio nuevo en la textura.
    """
    x0, y0, x1, y1 = ROTULO
    dentro = np.flatnonzero((uv[0, :, 0] > x0 - 8) & (uv[0, :, 0] < x1 + 8))
    columnas = slice(dentro[0] - 1, dentro[-1] + 2)
    trozo = uv[:, columnas]
    a, b = trozo.min((0, 1)).astype(int) - 3, trozo.max((0, 1)).astype(int) + 4
    letras = np.zeros((LADO, LADO), np.float32)
    letras[y0:y1, x0:x1] = 1
    letras = np.clip(desenfocar(letras, 3) * 2, 0, 1) * (letras > 0)
    for imagen in (color, alto):
        girada = imagen.copy()
        girada[y0:y1, x0:x1] = imagen[y0:y1, x0:x1][:, ::-1]
        peso = letras if imagen.ndim == 2 else letras[..., None]
        nueva = imagen * (1 - peso) + girada * peso
        imagen[COPIA[1] : COPIA[1] + b[1] - a[1], COPIA[0] : COPIA[0] + b[0] - a[0]] = nueva[a[1] : b[1], a[0] : b[0]]
    return columnas, trozo - a + COPIA


def _coser(color, alto, lineas, donde):
    """Dibuja puntadas donde las fotos no las enseñan."""
    largo, ancho = 2.3 * ESCALA / 2, 0.33 * ESCALA
    for linea in lineas:
        for (cx, cy), (dx, dy) in zip(*_punteado(linea)):
            r = int(largo + 5)
            y, x = np.mgrid[int(cy) - r : int(cy) + r + 1, int(cx) - r : int(cx) + r + 1]
            a, b = (x - cx) * dx + (y - cy) * dy, -(x - cx) * dy + (y - cy) * dx
            fuera = np.hypot(np.maximum(np.abs(a) - largo + ancho, 0), b)
            hilo = (1 - escalon(fuera, ancho - 0.8, ancho + 0.8)) * donde[y, x]
            hoyo = (1 - escalon(fuera, ancho, ancho + 4)) * 0.45 * donde[y, x]
            color[y, x] *= 1 - hoyo[..., None]
            color[y, x] += (a_lineal(HILO) - color[y, x]) * hilo[..., None]
            alto[y, x] += 0.25 * hilo


def etiquetar(marcas, piezas):
    """Material de cada píxel, según los paneles calcados en el patrón."""
    etiqueta = np.full((LADO, LADO), NOMBRES.index("pelicula"), np.int8)
    for material, puntos in marcas["paneles"]:
        etiqueta[poligono(puntos, etiqueta.shape)] = NOMBRES.index(material)
    etiqueta[ORIGEN_M[0] - 4 :] = NOMBRES.index("espuma")
    # La mediasuela empieza donde acaba el corte, que es curvo y ocupa parte de esas filas.
    uv = piezas[0][0]
    corte = poligono(np.r_[uv[0], uv[-1][::-1]], etiqueta.shape)
    contrafuerte = corte & (etiqueta == NOMBRES.index("espuma"))
    etiqueta[contrafuerte] = NOMBRES.index("contrafuerte")
    return etiqueta


def _de_tira(puntos, tira, largo):
    """De milímetros en la mediasuela (desde el talón por fuera, desde la punta por dentro) a píxeles."""
    p = np.asarray(puntos, float)
    x = largo - p[:, 0] if tira == 0 else p[:, 0]
    return np.c_[x * ESCALA_M + MARGEN, p[:, 1] * ESCALA_M + ORIGEN_M[tira]]


def relieve(alto, escala=None):
    """Mapa de normales de una altura en milímetros. `escala`, en píxeles por milímetro."""
    if escala is None:
        escala = np.where(np.arange(len(alto)) < ORIGEN_M[0], ESCALA, ESCALA_M)[:, None]
    dy, dx = np.gradient(alto * escala)
    n = np.stack([-dx, dy, np.ones_like(dx)], -1)
    return n / np.linalg.norm(n, axis=2, keepdims=True) / 2 + 0.5


def _denso(corte, uv, fino=6):
    """El corte muestreado muy fino: cada fila lleva un punto y su píxel. Los dos vienen cerrados."""
    filas, columnas = uv.shape[:2]
    i, j = np.mgrid[: (filas - 1) * fino, : (columnas - 1) * fino] / fino
    pares = np.concatenate([corte, uv], -1)
    a, b = i.astype(int), j.astype(int)
    x, y = (i - a)[..., None], (j - b)[..., None]
    denso = (pares[a, b] * (1 - x) + pares[a + 1, b] * x) * (1 - y) + (
        pares[a, b + 1] * (1 - x) + pares[a + 1, b + 1] * x
    ) * y
    return denso.reshape(-1, 5)


def sitio_en_el_patron(puntos, corte, uv):
    """Píxel de la textura que cae en cada punto del corte, que viene cerrado."""
    denso = _denso(corte, uv)
    return np.array([denso[np.linalg.norm(denso[:, :3] - p, axis=1).argmin(), 3:] for p in puntos])


def sitio_en_el_corte(pixeles, corte, uv):
    """Punto del corte, que viene cerrado, en el que cae cada píxel de la textura."""
    denso = _denso(corte, uv)
    return np.array([denso[np.linalg.norm(denso[:, 3:] - p, axis=1).argmin(), :3] for p in pixeles])


def altura_de_la_puntera(borde, uv):
    """Fila del corte a la que llega la goma de la punta en cada columna; negativas, en la mediasuela."""
    borde = np.asarray(borde, float)
    limite = np.interp(uv[:, :-1, 1], borde[:, 1], borde[:, 0])
    alto = np.full(uv.shape[1] - 1, -11.0)
    for j in np.flatnonzero(uv[0, :-1, 0] < limite[0]):
        i = np.flatnonzero(uv[:, j, 0] < limite[:, j])[-1]
        antes, despues = limite[i, j] - uv[i, j, 0], uv[i + 1, j, 0] - limite[i + 1, j]
        alto[j] = i + antes / (antes + despues)
    # A los lados cae con rapidez hasta la suela.
    a, b = np.flatnonzero(alto > -11)[[0, -1]]
    for paso, fila in ((1, -3), (2, -7), (3, -10)):
        alto[a - paso] = alto[b + paso] = fila
    return alto


def agujerear(color, alto, sitios, escala=ESCALA, ancho=1):
    """Agujeros por los que entra el cordón."""
    for cx, cy in sitios:
        r = 30
        y, x = np.mgrid[int(cy) - r : int(cy) + r + 1, int(cx) - r : int(cx) + r + 1]
        lejos = np.hypot(x - cx, y - cy) / escala / ancho
        color[y, x] *= (0.12 + 0.88 * escalon(lejos, 1.7, 3.0))[..., None]
        alto[y, x] -= 0.9 * (1 - escalon(lejos, 1.8, 2.8))


def _fundir_vistas(marcas, vistas, fotos, lienzo, escena, etiqueta, destino, largos):
    """Las cuatro vistas en una, sin su luz. Devuelve también lo que no enseña ninguna y dónde no hay bordes."""
    forma = etiqueta.shape
    # Junto a los bordes de los paneles, la foto y el calco no coinciden del todo.
    borde = np.zeros(forma, bool)
    for eje in (0, 1):
        borde |= np.roll(etiqueta, 1, eje) != etiqueta
    limpio = desenfocar(borde.astype(np.float32), 2) < 0.02
    suma, total = np.zeros((*forma, 3), np.float32), np.zeros(forma, np.float32)
    for nombre, vista in vistas.items():
        color, valor = _mirar(vista, fotos[nombre], lienzo, escena)
        for puntos in marcas["tapado"].get(nombre, []):
            valor[poligono(puntos, forma)] = 0
        for tira, puntos in marcas["tapado_abajo"].get(nombre, []):
            valor[poligono(_de_tira(puntos, tira, largos[tira]), forma)] = 0
        ve = valor > 0
        color = _sin_luz(color, ve, destino, limpio)
        valor = desenfocar(valor, 4) * ve
        for filas, radio, mejor, lejos in FUNDIDOS:
            seguro, pieza = (desenfocar(a[filas].astype(np.float32), radio) for a in (ve, lienzo.dentro))
            firme = np.clip(seguro / np.maximum(pieza, 1e-3) * 2 - 1, 0.02, 1)
            valor[filas] = valor[filas] ** mejor * firme**lejos
        suma += color * valor[..., None]
        total += valor
    visto = total > 1e-12
    color = np.where(visto[..., None], suma / np.maximum(total, 1e-12)[..., None], destino)
    return color, lienzo.dentro & ~visto, limpio


def _dar_relieve(color, etiqueta, falta, costuras, ojales):
    """Altura de cada píxel, en milímetros; de paso cose y agujerea también el color."""
    capa, grano = (np.array([MATERIALES[n][i] for n in NOMBRES], np.float32)[etiqueta] for i in (1, 2))
    alto = desenfocar(capa, 1.4)
    en_hueco = np.clip(desenfocar(falta.astype(np.float32), 2) * 1.5, 0, 1)
    canto = np.clip(desenfocar(capa, 5) - capa, 0, 1)
    color *= 1 - (0.45 * canto * en_hueco)[..., None]
    _coser(color, alto, costuras, en_hueco)
    gris = color.mean(2)
    fino = np.clip(desenfocar(gris, 1) / np.maximum(desenfocar(gris, 14), 1e-3) - 1, -0.7, 0.7)
    alto = alto + fino * grano
    agujerear(color, alto, ojales)
    return alto


def pintar(marcas, vistas, fotos, corte, media, ojales=()):
    """Color lineal y altura de la textura, y el píxel de cada punto del corte y de las dos tiras.

    `fotos` lleva la de cada vista.
    """
    c, m = cerrar(corte), cerrar(media)
    nc, nm = normales_de(c), -normales_de(m)
    mitad = m.shape[1] // 2
    uv_c, (uv_e, uv_i) = desplegar(corte), tiras(media)
    piezas = [
        (uv_c, c, nc),
        (uv_e, m[:, : mitad + 1], nm[:, : mitad + 1]),
        (uv_i, m[:, mitad:], nm[:, mitad:]),
    ]
    lienzo = Lienzo(piezas)
    etiqueta = etiquetar(marcas, piezas)
    destino = a_lineal(np.array([MATERIALES[n][0] for n in NOMBRES], np.float32))[etiqueta].astype(np.float32)
    escena = (
        np.r_[c.reshape(-1, 3), m.reshape(-1, 3)],
        triangular(np.r_[rejilla(*c.shape[:2]), rejilla(*m.shape[:2]) + c[..., 0].size]),
    )
    largos = [np.ptp(uv[..., 0]) / ESCALA_M for uv in (uv_e, uv_i)]
    color, falta, limpio = _fundir_vistas(marcas, vistas, fotos, lienzo, escena, etiqueta, destino, largos)
    fiable = limpio & (desenfocar(lienzo.dentro.astype(np.float32), 5) > 0.99)
    color = _rellenar(color, falta, etiqueta, fiable, np.random.default_rng(3))

    _limpiar_cantos(color, (uv_e, uv_i))
    for material, radio in (("espuma", 32), ("ventana", 16)):
        _igualar(color, lienzo.dentro & (etiqueta == NOMBRES.index(material)), destino, radio)
    _unir_tiras(color, (uv_e, uv_i), destino[-1, -1])
    etiqueta = etiqueta.astype(np.float32)
    _copiar_del_otro_lado((color, etiqueta), marcas["espejo"], uv_c, lienzo.dentro)
    etiqueta = etiqueta.round().astype(int)

    alto = _dar_relieve(color, etiqueta, falta, marcas["costuras"], ojales)
    # La espuma es lisa: salvo en el rótulo, las arrugas las da el relieve y las de la foto se suavizan.
    espuma = etiqueta == NOMBRES.index("espuma")
    espuma[ROTULO[1] : ROTULO[3], ROTULO[0] : ROTULO[2]] = False
    color[espuma] = destino[espuma] * np.minimum(color[espuma] / destino[espuma], 1.05) ** 0.75
    color = con_margen(color, lienzo.dentro, destino[~lienzo.dentro].mean(0))
    return color.astype(np.float32), alto.astype(np.float32), (uv_c, uv_e, uv_i)
