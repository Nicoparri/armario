"""Hoja para elegir los parámetros de un sitio nuevo sin tener que probar a ciegas.

De arriba abajo: el panorama con sus ángulos; lo que se vería detrás del avatar en el móvil con cada
giro; y el suelo desde arriba, de cerca y de lejos, con una raya por metro.
"""

import numpy as np

from . import esfera, fuentes, guardar, luces, revelado, vista

ALTURA = 1.6  # metros: a la que suelen ponerse estas cámaras; el suelo sale a escala si es la buena
PASO = 15  # grados entre dos vistas
METROS = 8, 20  # lado de los dos trozos de suelo que se enseñan: para poner la marca y para medir las paredes
RADIO = 5  # grados: tamaño de las luces que se buscan
# Las cifras, en cinco filas de tres puntos: el OpenImageIO de Blender no trae tipos de letra.
CIFRAS = dict(zip("0123456789-.", ("75557", "26227", "71747", "71717", "55711", "74717", "74757", "71222", "75757", "75717", "00700", "00002")))


def explorar(hdri, giro, destino):
    """Descarga el panorama en 4k, dibuja la hoja y escribe lo que hay que copiar en `sitios.py`."""
    fichas = fuentes.fichas(hdri)
    huellas = {t: fichas[t]["md5"] for t in ("4k", "8k")}
    imagen, _ = fuentes.leer(fuentes.panorama(hdri, "4k", huellas["4k"]), giro, np.eye(3, dtype=np.float32), veces=2)
    alrededor = [esfera.direccion(a, 0.0) for a in np.radians(np.arange(0, 360, 45))]
    imagen *= 0.8 * np.pi / (esfera.irradiancia(imagen, alrededor) @ esfera.LUMINANCIA).mean()

    foto = np.concatenate([revelado.a_pantalla(revelado.saturar(trozo)) for trozo in np.split(imagen, 8)])
    destino.parent.mkdir(parents=True, exist_ok=True)
    suelos = np.concatenate([desde_arriba(foto, metros) for metros in METROS], 1)
    guardar.jpg(destino, revelado.a_8_bits(np.concatenate([con_angulos(foto, giro), *vistas(foto, giro), suelos])))
    print(f"{hdri}: {destino}")
    print(f"  huellas={huellas}".replace("'", '"'))
    buscar_luces(esfera.reducir(imagen, 2), giro)


def buscar_luces(imagen, giro):
    """Las más fuertes, con los ángulos que se ponen en `Sitio.luces` y lo que cuentan."""
    for _ in range(6):
        entera = esfera.irradiancia(imagen, (0, 1, 0))[0] @ esfera.LUMINANCIA
        d = luces.mas_fuerte(esfera.reducir(imagen, 2), RADIO)
        luz = luces.sacar(imagen, d, RADIO)
        x, y, z = luz["direccion"]
        azimut = (np.degrees(np.arctan2(x, -z)) + giro + 180) % 360 - 180
        print(
            f"  luz: azimut {azimut:.1f}, elevación {np.degrees(np.arcsin(y)):.1f}, radio {np.degrees(luz['radio']):.1f}; "
            f"de cara da {luz['color'] @ esfera.LUMINANCIA:.2f} y el suelo recibe en total {entera:.2f}"
        )


def con_angulos(foto, giro):
    """El panorama con una raya cada 30 grados. Los azimutes son los de la imagen original."""
    alto, ancho = foto.shape[:2]
    foto = foto.copy()
    for grados in range(-60, 61, 30):
        fila = int((0.5 - grados / 180) * alto)
        foto[fila] = 1 - foto[fila].round()
        rotular(foto, 4, fila + 4, f"{grados}")
    for azimut in range(-180, 180, 30):
        columna = int(((azimut - giro) / 360 + 0.5) % 1 * ancho)
        foto[:, columna] = 1 - foto[:, columna].round()
        rotular(foto, columna + 4, alto // 2 + 24, f"{azimut}")
    return foto


def vistas(foto, giro):
    """Dos filas con la vista inicial del móvil. Cada número es el `giro` con el que se vería eso."""
    datos = {"captura": (0, ALTURA, 0), "envolvente": {"tipo": "esfera", "radio": 10}, "suelo": {"lado": 0.01}}
    ancho = foto.shape[1] * PASO * 2 // 360
    giros = [g for g in range(-180, 180, PASO)]
    trozos = []
    for g in giros:
        # Girar la cámara a un lado es lo mismo que girar el panorama al otro.
        trozo = vista.telon(foto, foto[:2, :2], datos, giro - g, 45, ancho, ancho * 13 // 6)
        rotular(trozo, 4, 4, f"{g}")
        trozos.append(trozo)
    filas = [np.concatenate(trozos[i : i + len(giros) // 2], 1) for i in (0, len(giros) // 2)]
    return [np.pad(f, ((0, 0), (0, foto.shape[1] - f.shape[1]), (0, 0))) for f in filas]


def desde_arriba(foto, metros):
    """El suelo alrededor de la cámara con el giro pedido. Arriba queda el fondo; a la derecha, +X."""
    lado = foto.shape[1] // 2
    eje = ((np.arange(lado) + 0.5) / lado - 0.5) * metros
    d = np.stack(np.broadcast_arrays(eje[None, :], -ALTURA, eje[:, None]), -1)
    suelo = vista.leer_textura(foto, *esfera.lugar(d / np.linalg.norm(d, axis=-1, keepdims=True)), True)
    for metro in range(-metros // 2 + 1, metros // 2):
        i = int((metro / metros + 0.5) * lado)
        suelo[i] = suelo[i] * 0.6 + 0.4
        suelo[:, i] = suelo[:, i] * 0.6 + 0.4
        rotular(suelo, i + 4, 4, f"{metro}")
        rotular(suelo, 4, i + 4, f"{metro}")
    return suelo


def rotular(imagen, x, y, texto, veces=3):
    """Escribe un número en blanco sobre negro, con su esquina en (x, y)."""
    puntos = np.array([[[int(fila) >> b & 1 for b in (2, 1, 0, 3)] for fila in CIFRAS[c]] for c in texto], np.float32)
    puntos = np.pad(np.concatenate(list(puntos), 1), ((1, 1), (1, 0))).repeat(veces, 0).repeat(veces, 1)[..., None]
    hueco = imagen[y : y + len(puntos), x : x + puntos.shape[1]]
    hueco[:] = puntos[: hueco.shape[0], : hueco.shape[1]]
