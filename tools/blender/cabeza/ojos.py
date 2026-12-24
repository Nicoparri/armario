"""Ojos con el iris de la foto y pestañas.

Los globos giran, así que en ellos solo va lo que gira. Lo que rellena las esquinas y la sombra de los párpados van con
la piel, en una película transparente sobre ellos.
"""

import math

import numpy as np
from recursos import recurso

from .escena import material, objeto, pieza
from .geometria import dibujar, escalon, normales, triangular
from .imagen import guardar, leer, muestrear
from .parpadeo import Cierre, Parpadeo

RADIO = 0.0125
IRIS = 0.0067
ANCHO = 0.0185  # hasta dónde llega el globo: de un extremo a otro de los párpados
RECTO = 0.0108  # desde aquí deja de cerrarse como una esfera, para que no quede un hueco en la esquina
DISCO = 0.0175  # radio que cubre la textura
PARTE = IRIS / DISCO  # lo que ocupa el iris en ella
CORNEA = math.radians(50)  # inclinación de la córnea en el borde del iris
ABOMBA = 0.0021  # lo que sobresale el centro del iris
CORNEA_ALTA = math.sqrt(RADIO**2 - IRIS**2) + ABOMBA  # del centro del ojo a su punto más adelantado
PUPILA = 0.29  # respecto al iris
BARNIZ = (0.6, 0.07)  # peso y rugosidad de la humedad que da el brillo
HASTA = math.radians(100)  # del iris a donde acaba el globo: al girar enseña lo que tapaban los párpados
FINA = 0.00006  # lo que separa la película de la superficie del ojo
ASOMA = 0.0102  # a esta distancia del eje la conjuntiva sale de detrás del globo: el iris girado no llega más allá
LLEGA = 0.0122  # y aquí ya está a la altura de los párpados
FUNDE = 0.0008  # ancho de la transición entre los dos
SIN_CANTO = np.array([0, -0.0003, 0.00045])  # lo que se mueven para eso
PELICULA = "sombra_ojos"
LADOS = ("der", "izq")
NODOS = [f"ojo_{lado}" for lado in LADOS]  # los que gira la app


def segun_la_foto(camara, iris, referencias):
    """Dónde queda cada iris de la foto a la altura de los párpados."""
    puntos = []
    for lado in LADOS:
        rayo, origen = camara.rayo(iris[lado]), camara.posicion
        delante = (referencias[f"parpado_sup_{lado}"][1] + referencias[f"parpado_inf_{lado}"][1]) / 2
        puntos.append(origen + rayo * (delante - origen[1]) / rayo[1])
    return puntos


def _esfera(r):
    """Distancia del centro del ojo a la superficie del globo, a `r` del eje."""
    pendiente = RECTO / math.sqrt(RADIO**2 - RECTO**2)
    return np.sqrt(RADIO**2 - np.minimum(r, RECTO) ** 2) - pendiente * np.maximum(r - RECTO, 0)


def _delante(r):
    """Lo mismo con lo que abulta la córnea: es lo que respetan los párpados."""
    return _esfera(np.maximum(r, IRIS)) + ABOMBA * (1 - np.minimum(r / IRIS, 1) ** 2)


def _lejos_del_eje(v, centro):
    return np.hypot(v[..., 0] - centro[0], v[..., 2] - centro[2])


def contorno(malla, centro):
    """Vértices del borde de los párpados, de la nariz a la sien por arriba y de vuelta por abajo, y cuál es el de la sien."""
    suyos = np.flatnonzero(bordes_de_la_cuenca(malla)[1] & (malla.v[:, 0] * centro[0] > 0))
    p, lado = malla.v[suyos], np.sign(centro[0])
    medio = (p.min(0) + p.max(0)) / 2
    suyos = suyos[np.argsort(-np.arctan2(p[:, 2] - medio[2], (p[:, 0] - medio[0]) * lado))]
    suyos = np.roll(suyos, -np.argmin(malla.v[suyos, 0] * lado))
    return suyos, np.argmax(malla.v[suyos, 0] * lado)


def _canto(malla, centro):
    """Borde de dentro de cada párpado, el que va pegado al globo, de izquierda a derecha y desde el centro del ojo."""
    suyos, sien = contorno(malla, centro)
    p = malla.v[np.r_[suyos, suyos[:1]]] - centro
    return [b[np.argsort(b[:, 0])] for b in (p[: sien + 1], p[sien:])]


def bordes_de_la_cuenca(malla):
    """Vértices de la cuenca y, aparte, los que comparte con la piel: el borde de los párpados."""
    cuenca, piel = np.zeros((2, len(malla.v)), bool)
    cuenca[malla.cuadros[malla.cuenca]] = True
    piel[malla.cuadros[~malla.cuenca]] = True
    return cuenca & ~piel, cuenca & piel


def despejar(malla, centros):
    """Retira la piel del interior de la cuenca que quedaría por delante del ojo."""
    dentro, v = bordes_de_la_cuenca(malla)[0], malla.v.copy()
    for centro in centros:
        r = _lejos_del_eje(v, centro)
        detras = centro[1] - _delante(r) + 0.0025
        mueve = dentro & (r < ANCHO + 0.002) & (v[:, 1] < detras)
        v[mueve, 1] = detras[mueve]
    return malla.con_forma(v)


def _globo(j):
    """Vértices, cuadros, normales y uv (por vértice) de un ojo, desde su centro.

    En el iris las normales son las de la córnea, que es donde se ve el brillo; `relieve` devuelve
    al color la luz de una superficie plana.
    """
    gajos, limbo, fondo = 40, math.asin(IRIS / RADIO), math.sqrt(RADIO**2 - IRIS**2)
    iris, blanco = np.array([0, 0.25, 0.5, 0.75, 0.9]), np.linspace(limbo, HASTA, 13)
    radio = np.r_[iris * IRIS, RADIO * np.sin(blanco)]
    # El iris queda dentro de la esfera: al girar no toca los párpados.
    delante = np.r_[fondo + (RADIO - fondo) * (1 - iris**2), RADIO * np.cos(blanco)]
    inclina = np.r_[iris * CORNEA, blanco]
    # En la textura, visto de frente; desde los lados, donde se estiraría, a medida que se aleja.
    recto = math.radians(60)
    dibujo = np.r_[
        iris * IRIS, RADIO * (np.sin(np.minimum(blanco, recto)) + math.cos(recto) * np.maximum(blanco - recto, 0))
    ]
    anillos, giro = len(radio) - 1, np.arange(gajos) / gajos * 2 * math.pi

    def girar(r, y):
        r, y = np.repeat(r, gajos), np.repeat(y, gajos)
        return np.c_[r * np.tile(np.cos(giro), anillos + 1), -y, r * np.tile(np.sin(giro), anillos + 1)]

    a = np.arange(gajos * anillos)
    b = a - a % gajos + (a + 1) % gajos
    convergencia = math.radians(1.5) * (1 - 2 * j)
    c, s = math.cos(convergencia), math.sin(convergencia)
    vuelta = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
    uv = _en_el_disco(girar(dibujo, dibujo)[:, [0, 2]], j)
    return (
        girar(radio, delante) @ vuelta, np.c_[a, a + gajos, b + gajos, b],
        girar(np.sin(inclina), np.cos(inclina)) @ vuelta, uv,
    )


def _en_el_disco(xz, j):
    """Sitio en la textura de un punto visto de frente, desde el centro de su ojo."""
    return (np.clip(xz / DISCO, -0.98, 0.98) / 2 + 0.5 + [j, 0]) * [0.5, 1]


def _rejilla(columnas, filas):
    """Cuadros de una rejilla de puntos guardada por filas, mirando hacia delante si van de abajo arriba."""
    a = (np.arange(filas - 1)[:, None] * columnas + np.arange(columnas - 1)).ravel()
    return a[:, None] + [0, 1, columnas + 1, columnas]


def _a_la_vista(bordes, canto):
    """Rejilla de puntos (filas, columnas, 3) sobre lo que se ve del ojo y un poco más allá, justo tras los párpados."""
    x = np.linspace(bordes[0][0, 0] - 0.0015, bordes[0][-1, 0] + 0.0015, 44)
    (alto, bajo), (techo, suelo) = ([np.interp(x, b[:, 0], b[:, 2]) for b in par] for par in (bordes, canto))
    # Más filas junto al párpado de arriba, donde la sombra cambia deprisa, y una justo en cada borde.
    parte = np.array([0, 0.12, 0.28, 0.44, 0.58, 0.70, 0.80, 0.88, 0.94, 1])[:, None]
    z = np.r_[[np.minimum(bajo, suelo) - 0.0004], bajo + (alto - bajo) * parte, [np.maximum(alto, techo) + 0.0008]]
    p = np.stack([np.broadcast_to(x, z.shape), np.zeros_like(z), z], -1)
    p[..., 1] = _entre_parpados(p.reshape(-1, 3), *bordes).reshape(z.shape)
    return p


def _despegar(vista, desde, hasta):
    """La rejilla pegada al globo en el centro y a los párpados en las esquinas, y cuánto se separa de él."""
    p, r = vista.copy(), np.hypot(vista[..., 0], vista[..., 2])
    esfera = _esfera(r)
    sale = np.maximum(-vista[..., 1] - esfera, 0) * escalon(r, desde, hasta)
    p[..., 1] = -(esfera + sale) - FINA
    return p, sale


def _sombreado(vista):
    """Rejilla de la sombra y el rosa: se despegan del globo poco a poco, y él gira por detrás."""
    return _despegar(vista, IRIS, 0.0095)


def _conjuntiva(vista):
    """Rejilla de lo que se ve del ojo más allá del globo: no gira, y asoma donde ya no llega el iris."""
    return _despegar(vista, ASOMA, LLEGA)[0]


def _normales_del_ojo(vista):
    """Las de la rejilla de la sombra. La conjuntiva lleva las mismas: con las suyas se vería el escalón."""
    p, sale = _sombreado(vista)
    suyas = normales(p.reshape(-1, 3), triangular(_rejilla(p.shape[1], len(p)))).reshape(p.shape)
    # En el borde de los párpados se dobla hacia dentro, y la arista brillaría.
    suyas[:2], suyas[-2:] = suyas[2], suyas[-3]
    r = np.hypot(p[..., 0], p[..., 2])
    inclina = np.where(r < IRIS, r / IRIS * CORNEA, np.arcsin(np.minimum(r / RADIO, 0.98)))
    hacia = np.sin(inclina) / np.maximum(r, 1e-9)
    n = np.stack([p[..., 0] * hacia, -np.cos(inclina), p[..., 2] * hacia], -1)
    n += (suyas - n) * escalon(sale, 0, 0.0012)[..., None]
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def _pelicula(vista, j):
    """Dos hojas transparentes sobre el globo: la conjuntiva y, encima, la sombra de los párpados."""
    n, hojas = _normales_del_ojo(vista).reshape(-1, 3), []
    for capa, p in enumerate((_conjuntiva(vista), _sombreado(vista)[0])):
        v = p.reshape(-1, 3)
        # En la textura, la segunda va en la mitad de arriba.
        uv = (_en_el_disco(v[:, [0, 2]], j) + [0, capa]) * [1, 0.5]
        hojas.append((v, _rejilla(p.shape[1], len(p)), n, uv))
    return _juntar(hojas)


def _juntar(piezas):
    """Varios trozos (vértices, cuadros, normales y uv por vértice) en uno."""
    saltos = np.cumsum([0, *(len(p[0]) for p in piezas)])
    v, cuadros, n, uv = zip(*piezas)
    return np.concatenate(v), np.concatenate([c + s for c, s in zip(cuadros, saltos)]), *map(np.concatenate, (n, uv))


def _entre_parpados(p, arriba, abajo):
    """Profundidad de una superficie que va del párpado de abajo al de arriba, justo detrás de ellos."""
    (y1, z1), (y0, z0) = ([np.interp(p[:, 0], b[:, 0], b[:, k]) for k in (1, 2)] for b in (arriba, abajo))
    t = np.clip((p[:, 2] - z0) / np.maximum(z1 - z0, 1e-4), 0, 1)
    fuera = np.maximum(np.maximum(p[:, 2] - z1, z0 - p[:, 2]), 0)
    # Pasadas las esquinas se hunde deprisa: ahí ya hay piel.
    fuera += 4 * np.maximum(np.maximum(p[:, 0] - arriba[-1, 0], arriba[0, 0] - p[:, 0]) - 0.0008, 0)
    return y0 + (y1 - y0) * t + 0.0008 + 1.5 * fuera


def relieve(lado=128):
    """Mapa de normales que deja el iris plano bajo la curva de la córnea."""
    x, y = _disco(lado)
    r = np.hypot(x, y) / PARTE
    inclina = CORNEA * np.minimum(r, 0.9) * (1 - escalon(r, 0.9, 1.0))
    n = np.stack([-np.sin(inclina) * x / PARTE / np.maximum(r, 1e-6),
                  np.sin(inclina) * y / PARTE / np.maximum(r, 1e-6), np.cos(inclina)], -1)
    return np.concatenate([n, n], 1) / 2 + 0.5


def _disco(lado):
    """Coordenadas de cada píxel de un disco de la textura, de -1 a 1 y con la y hacia abajo."""
    eje = (np.arange(lado) + 0.5) / lado * 2 - 1
    return np.meshgrid(eje, eje)


def _pintar_pelicula(bordes, disco, j, lado=256):
    """Color y opacidad de sus dos hojas."""
    x, y = np.array(_disco(lado)) * DISCO
    r = np.hypot(x, y)
    ojo = disco.reshape(lado, len(disco) // lado, lado, -1, 3).mean((1, 3))
    blanco = np.median(ojo[r > 1.5 * IRIS], axis=0)
    # El borde de la conjuntiva se difumina sobre el globo, que se mueve por debajo.
    tapa = escalon(r, ASOMA - FUNDE, ASOMA)
    color, opaco = _sombra(bordes, blanco, x, y, j)
    return np.concatenate([color, np.where(tapa[..., None] > 0, ojo, blanco)]), np.concatenate([opaco, tapa])


def _sombra(bordes, blanco, x, y, j):
    """La sombra de los párpados y, junto a la nariz, el rosa del lagrimal."""
    arriba, abajo = bordes
    techo, suelo = (np.interp(x, b[:, 0], b[:, 2]) for b in bordes)
    hacia_la_nariz, ancho = x * (1 - 2 * j), arriba[:, 0] * (1 - 2 * j)
    esquina, sien = ancho.max(), -ancho.min()
    luz = 1 - 0.50 * np.exp(-np.maximum(techo + y, 0) / 0.0011)
    luz *= 1 - 0.15 * np.exp(-np.maximum(-y - suelo, 0) / 0.0006)
    luz *= 1 - 0.25 * escalon(-hacia_la_nariz, sien - 0.0045, sien)
    # Hacia las esquinas y pegado a los párpados, el blanco se vuelve sonrosado; el iris, no.
    rosa = np.maximum(escalon(np.abs(x), 0.0085, 0.0120) * 0.35, 0.8 * (1 - luz) * escalon(np.abs(x), 0.0045, 0.0080))
    # El lagrimal solo asoma donde los párpados se juntan.
    lagrimal = 0.75 * escalon(hacia_la_nariz, esquina - 0.0050, esquina - 0.0022)
    lagrimal *= 1 - escalon(techo - suelo, 0.0040, 0.0075)
    # Una hoja solo sabe tapar: lo que deja pasar es lo del canal que más se oscurece, y el resto lo pone su color.
    pasa = (1 - rosa[..., None] * [0.0, 0.30, 0.32]) * ((1 - lagrimal) * luz)[..., None]
    opaco = 1 - pasa.min(-1)
    falta = (pasa - (1 - opaco)[..., None]) * blanco + np.array([0.60, 0.29, 0.25]) * (lagrimal * luz)[..., None]
    return np.clip(falta / np.maximum(opaco, 1e-3)[..., None], 0, 1), opaco


def generico(lado=512):
    """Ojo de MakeHuman recortado con el mismo encuadre que cada disco de `textura`."""
    x, y = np.array(_disco(lado)) / PARTE
    lejos = np.maximum(np.hypot(x, y) / 2.3, 1)  # más allá el dibujo se acaba
    return muestrear(leer(recurso("ojo.png")), 297 + x / lejos * 117, 728 + y / lejos * 117)


def textura(foto, iris, lado=512):
    """Un disco por ojo: el color del iris de la foto con las fibras y el blanco de uno genérico."""
    ojo, (x, y) = generico(lado), _disco(lado)
    r = np.hypot(x, y) / PARTE
    brillo, anillo = ojo.mean(-1), np.clip(r * 60, 0, 90).astype(int)
    medio = np.bincount(anillo.ravel(), brillo.ravel()) / np.maximum(np.bincount(anillo.ravel()), 1)
    fibras = np.clip(brillo / medio[anillo], 0.6, 1.6) ** 0.8
    fibras = np.where((r > PUPILA) & (r < 0.97), fibras, 1)
    # Al dibujo le asoma por arriba el borde de su iris, que es pardo: ahí vale la mitad de abajo, reflejada.
    limpio = ((1 - escalon(r, 1.15, 1.35)) * (y < 0))[..., None]
    ojo = ojo + (ojo[::-1] - ojo) * limpio
    discos = []
    for nombre in LADOS:
        perfil, blanco = _anillos(foto, iris[nombre], iris["radio"])
        # La luz de la habitación es rosada: el blanco del ojo dice cuánto.
        neutro = (blanco.mean() / blanco) ** 0.78
        i = np.clip(r / 1.12 * (len(perfil) - 1), 0, len(perfil) - 1.01)
        base, resto = i.astype(int), (i % 1)[..., None]
        color = perfil[base] * (1 - resto) + perfil[base + 1] * resto
        color = color * fibras[..., None]
        cx, cy = iris[nombre]
        real = muestrear(foto, cx + x / PARTE * iris["radio"], cy + y / PARTE * iris["radio"])
        reflejo = escalon(real.mean(-1) / perfil[base].mean(-1), 1.2, 1.35)
        visible = (1 - escalon(np.abs(y) / PARTE, 0.35, 0.5)) * (1 - reflejo) * (r < 1.05)
        color = (color + (real - color) * 0.55 * visible[..., None]) * neutro
        color = color * (1 - 0.55 * escalon(r, 0.78, 0.98))[..., None]
        pupila = (1 - escalon(r, PUPILA - 0.03, PUPILA + 0.04))[..., None]
        color = color * (1 - pupila) + np.array([0.02, 0.02, 0.022]) * pupila
        fuera = escalon(r, 0.95, 1.07)[..., None]
        discos.append(color * (1 - fuera) + ojo * 1.03 * fuera)
    return discos


def _tinte_del_blanco(disco):
    """El blanco del ojo es algo más cálido que el del dibujo."""
    x, y = _disco(disco.shape[0])
    fuera = escalon(np.hypot(x, y) / PARTE, 1, 1.1)[..., None]
    return disco * (1 + fuera * [0.05, -0.02, -0.03])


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


def abertura(malla, centro, paso=0.00012):
    """Bordes superior e inferior del ojo, vistos de frente: puntos desde el centro del ojo."""
    ancho, alto = int(0.044 / paso), int(0.030 / paso)
    d = np.abs(malla.v[malla.triangulos] - centro).max(1)
    delante = malla.v[malla.triangulos][..., 1].max(1) < centro[1] + 0.004
    cerca = (d[:, 0] < 0.03) & (d[:, 2] < 0.03) & delante & ~np.tile(malla.cuenca, 2)
    xy = np.c_[(malla.v[:, 0] - centro[0]) / paso + ancho / 2, alto / 2 - (malla.v[:, 2] - centro[2]) / paso]
    piel = dibujar(xy, malla.v[:, 1], malla.triangulos[cerca], ancho, alto)[2]
    x = (np.arange(ancho) - ancho / 2) * paso
    z = (alto / 2 - np.arange(alto)) * paso
    r = np.hypot(x[None], z[:, None])
    globo = np.where(r < ANCHO, centro[1] - _delante(r), 9)
    libre, visto = globo < piel, np.zeros((alto, ancho), bool)
    pila = [(alto // 2, ancho // 2)]
    while pila:
        i, j = pila.pop()
        if 0 <= i < alto and 0 <= j < ancho and libre[i, j] and not visto[i, j]:
            visto[i, j] = True
            pila += [(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)]
    columnas = np.flatnonzero(visto.sum(0) * paso > 0.0006)  # más fino es el pliegue de la esquina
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


def _pestanas(cierre, bordes):
    """Una cinta curva por borde del ojo. Devuelve también dónde acaba con el ojo cerrado.

    Al cerrarse, las de arriba quedan colgando del filo del párpado: ahí nacen algo más arriba, en su línea oscura,
    para que entre ella y las pestañas no se vea el canto, que es rosado.
    """
    largos, filas, piezas, cerradas = 36, 4, [], []
    s, u = (x.ravel() for x in np.meshgrid(np.linspace(0, 1, largos), np.linspace(0, 1, filas)))
    for k, (borde, largo, sube) in enumerate(zip(bordes, (0.0075, 0.0036), (1, -1))):
        t = 0.03 + 0.95 * s if cierre.centro[0] > 0 else 0.97 - 0.95 * s  # de la nariz hacia fuera
        raiz = np.stack([np.interp(t * (len(borde) - 1), np.arange(len(borde)), c) for c in borde.T], 1)
        abre = (raiz[:, 0] / 0.015 * 0.6)[:, None] * [1, 0, 0]
        # Sale hacia delante y algo hacia abajo, y se curva hacia arriba (o hacia abajo la de abajo).
        sale, acaba = abre / 2 + [0, -1, -0.12], abre + [0, -0.55, 0.62 * sube]
        curva = sale * (u * (1 - u / 2))[:, None] + acaba * (u * u / 2)[:, None]
        v = raiz + [0, -0.0001, 0.0001 * sube] + curva * largo
        uv = np.c_[s, (1 - k + 0.02 + 0.96 * u) / 2]
        piezas.append((cierre.centro + v, _rejilla(largos, filas), np.tile([0.0, -1.0, 0.0], (len(v), 1)), uv))
        cerradas.append(cierre(cierre.centro + v, cierre.centro + raiz) + (SIN_CANTO if k == 0 else 0))
    return _juntar(piezas), np.concatenate(cerradas)


def montar(malla, centros, discos, carpeta):
    """Todo lo de los ojos: lo que va con la piel, los dos globos y cómo se cierran.

    Devuelve las piezas de la cabeza, las de cada globo respecto a su centro y el `Parpadeo`.
    """
    guardar(np.concatenate([_tinte_del_blanco(d) for d in discos], axis=1), carpeta / "ojos.jpg")
    guardar(relieve(), carpeta / "ojos-relieve.png")
    m_ojos = material(
        "ojos", carpeta / "ojos.jpg", relieve=carpeta / "ojos-relieve.png",
        rugosidad=0.6, brillo=0.2, barniz=BARNIZ,
    )
    como = enumerate(((95, 0.45), (40, 0.55)))
    dibujo = [_dibujar_pestanas(np.random.default_rng(k), *c) for k, c in como]
    guardar(np.tile([0.13, 0.095, 0.08], (256, 1024, 1)), carpeta / "pestanas.png", np.concatenate(dibujo))
    m_pestanas = material("pestanas", carpeta / "pestanas.png", rugosidad=0.8, brillo=0.1, alfa="recorte", doble=True)

    parpadeo, trozos, dibujos = Parpadeo(), {PELICULA: [], "pestanas": []}, []
    for j, (centro, disco) in enumerate(zip(centros, discos)):
        bordes, canto = abertura(malla, centro), _canto(malla, centro)
        cierre = Cierre(malla, centro, bordes, canto, RADIO)
        parpadeo.cierres.append(cierre)
        pelos, cerrados = _pestanas(cierre, bordes)
        trozos["pestanas"].append(pelos)
        parpadeo.anotar("pestanas", pelos[0], cerrados)
        v, *resto = _pelicula(_a_la_vista(bordes, canto), j)
        trozos[PELICULA].append((v + centro, *resto))
        parpadeo.anotar(PELICULA, v + centro, cierre.entre_los_parpados(v + centro))
        dibujos.append(_pintar_pelicula(bordes, _tinte_del_blanco(disco), j))
    color, opaco = (np.concatenate(x, axis=1) for x in zip(*dibujos))
    guardar(color, carpeta / "ojos-sombra.png", opaco)
    m_pelicula = material(PELICULA, carpeta / "ojos-sombra.png", rugosidad=0.6, brillo=0.2, barniz=BARNIZ, alfa="mezcla")
    suyas = [_pieza(m, *_juntar(trozos[m.name])) for m in (m_pelicula, m_pestanas)]
    return suyas, [_pieza(m_ojos, *_globo(j)) for j in range(2)], parpadeo


def colgar(globos, centros):
    """Un nodo por globo, con el origen en su centro: la app lo gira alrededor de él."""
    for nombre, globo, centro in zip(NODOS, globos, centros):
        objeto(nombre, [globo]).location = centro


def _pieza(m, v, cuadros, n, uv):
    return pieza(m, v, cuadros, n, uv[cuadros.ravel()])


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
