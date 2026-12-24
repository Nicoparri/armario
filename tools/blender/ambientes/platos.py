"""Los ambientes que no salen de una foto: un plató construido con código y fotografiado con Cycles.

Da lo mismo que una descarga de Poly Haven: un panorama de 4k y otro de 8k, este solo con el suelo de
alrededor de la marca, que es lo único que se usa de él. El suelo se pinta mate, porque su reflejo lo calcula
el visor; cuánto brilla cada punto va aparte, visto desde arriba.
"""

import hashlib
import importlib
from pathlib import Path

import numpy as np
import OpenImageIO as oiio

from . import esfera, luces, revelado, suelo, vista
from .fuentes import CACHE, FRANJA

AQUI = Path(__file__).resolve().parent
ANCHO, CERCA = 4096, 8192  # del panorama entero y del trozo de suelo
MUESTRAS, BORRADOR = 160, 32  # rayos por píxel
RUGOSIDAD = 0.06  # la de `acabados.ts`, para la miniatura
TOMAS = 32  # lecturas con las que se emborrona un reflejo
NIVELES = 20  # distintos de brillo: el alfa de un WebP va sin pérdida, y con más pesaría el doble
PURO, TOPE = 0.9, 245  # un color con un canal así de bajo no pasa de ahí, de 0 a 255


def fotografiar(nombre, sitio, borrador=False):
    """Rutas del panorama, del suelo de cerca y de su brillo. Solo los rehace si ha cambiado el plató."""
    sufijo = "_borrador" if borrador else ""
    rutas = [CACHE / f"{nombre}{sufijo}_{cual}.exr" for cual in ("4k", "8k", "brillo")]
    huella = CACHE / f"{nombre}{sufijo}.huella"
    actual = _huella(nombre, sitio)
    if not (huella.exists() and huella.read_text() == actual and all(r.exists() for r in rutas)):
        CACHE.mkdir(parents=True, exist_ok=True)
        _hacer(nombre, sitio, rutas, BORRADOR if borrador else MUESTRAS)
        huella.write_text(actual)
    return rutas


def _huella(nombre, sitio):
    """Resume de qué depende la foto: el código que construye el plató y dónde se pone la cámara."""
    suma = hashlib.md5(repr((sitio.captura, sitio.lado, ANCHO, CERCA)).encode())
    for archivo in (f"{nombre}.py", "utileria.py", "publico.py", "platos.py"):
        suma.update((AQUI / archivo).read_bytes())
    return suma.hexdigest()


def _hacer(nombre, sitio, rutas, muestras):
    # Fuera de Blender también se puede revelar un plató ya fotografiado.
    from cuerpo import activar_mpfb

    activar_mpfb()
    pulido, brillo = importlib.import_module(f"{__package__}.{nombre}").montar()
    _encender(muestras)
    entero, cerca, desde_arriba = rutas
    _panorama(entero, sitio.captura, ANCHO)
    _panorama(cerca, sitio.captura, CERCA, suelo.desde_que_altura(sitio.captura, sitio.lado))
    _brillo(desde_arriba, pulido, brillo, sitio.lado)


def _encender(muestras):
    """Cycles en la tarjeta gráfica, con las muestras justas y eliminación de ruido."""
    import bpy

    escena = bpy.context.scene
    escena.render.engine = "CYCLES"
    ajustes = bpy.context.preferences.addons["cycles"].preferences
    ajustes.compute_device_type = "OPTIX"
    ajustes.get_devices()
    for aparato in ajustes.devices:
        aparato.use = aparato.type == "OPTIX"
    ciclos = escena.cycles
    ciclos.device = "GPU"
    ciclos.samples, ciclos.adaptive_threshold = muestras, 0.01
    ciclos.use_denoising, ciclos.denoiser = True, "OPENIMAGEDENOISE"
    ciclos.denoising_use_gpu = True
    ciclos.denoising_input_passes, ciclos.denoising_prefilter = "RGB_ALBEDO_NORMAL", "ACCURATE"
    ciclos.max_bounces, ciclos.diffuse_bounces, ciclos.glossy_bounces = 6, 3, 3
    ciclos.transparent_max_bounces = 48
    ciclos.sample_clamp_indirect = 8
    ciclos.caustics_reflective = ciclos.caustics_refractive = False
    escena.render.use_persistent_data = True
    escena.render.image_settings.file_format = "OPEN_EXR"
    escena.render.image_settings.color_depth = "16"


def _camara(lugar, giro, **ajustes):
    import bpy

    camara = bpy.data.cameras.new("camara")
    for nombre, valor in ajustes.items():
        setattr(camara, nombre, valor)
    objeto = bpy.data.objects.new("camara", camara)
    objeto.location, objeto.rotation_euler = lugar, giro
    bpy.context.scene.collection.objects.link(objeto)
    bpy.context.scene.camera = objeto


def _disparar(ruta, ancho, alto):
    import bpy

    render = bpy.context.scene.render
    render.resolution_x, render.resolution_y, render.filepath = ancho, alto, str(ruta)
    bpy.ops.render.render(write_still=True)


def _panorama(ruta, captura, ancho, desde=0.0):
    """La vuelta entera, o solo lo que queda por debajo de la fracción `desde` de su altura."""
    x, alto, z = captura
    filas = ancho // 2
    primera = int(desde * filas) // FRANJA * FRANJA
    # Mira hacia el fondo, que va en el centro de la imagen.
    _camara((x, -z, alto), (np.pi / 2, 0, 0), type="PANO", panorama_type="EQUIRECTANGULAR", latitude_max=np.pi * (0.5 - primera / filas))
    _disparar(ruta, ancho, filas - primera)
    if primera:
        _completar(ruta, primera, filas)


def _completar(ruta, primera, filas):
    """Añade por arriba, en negro, lo que falta para que tenga la altura de un panorama entero."""
    trozo = oiio.ImageBuf(str(ruta)).get_pixels("half")[..., :3]
    ficha = oiio.ImageSpec(trozo.shape[1], filas, 3, "half")
    ficha.attribute("compression", "zip")
    salida = oiio.ImageOutput.create(str(ruta))
    salida.open(str(ruta), ficha)
    salida.write_scanlines(0, primera, 0, np.zeros((primera, *trozo.shape[1:]), np.float16))
    salida.write_scanlines(primera, filas, 0, trozo.copy())
    salida.close()


def _brillo(ruta, pulido, material, lado):
    """El suelo solo, visto desde arriba y con lo que brilla en vez de su color."""
    import bpy

    for objeto in bpy.context.scene.objects:
        objeto.hide_render = objeto != pulido
    pulido.data.materials[0] = material
    ciclos = bpy.context.scene.cycles
    ciclos.samples, ciclos.use_denoising = 32, False
    _camara((0, 0, 3), (0, 0, 0), type="ORTHO", ortho_scale=lado)
    _disparar(ruta, 2048, 2048)


def leer_brillo(ruta, lado):
    """Cuánto brilla cada punto de `suelo.webp`, de 0 a 1."""
    imagen = oiio.ImageBuf(str(ruta)).get_pixels("float")[..., :1]
    return np.round(np.clip(esfera.reducir(imagen, len(imagen) // lado), 0, 1) * NIVELES) / NIVELES


def leer_suelo(ruta):
    """`suelo.webp` como lo recibe la app: el alfa es un dato más y no multiplica al color."""
    ficha = oiio.ImageSpec()
    ficha.attribute("oiio:UnassociatedAlpha", 1)
    return oiio.ImageBuf(str(ruta), 0, 0, ficha).get_pixels("float")


def sin_deslumbrar(panorama, sitio):
    """El panorama sin la luz principal, para calcular el velo que dejan las luces en la foto.

    Está fuera de cuadro, encima de la cámara: su halo asomaría por arriba como una mancha gris sin dueño.
    """
    radio, azimut, elevacion = sitio.luces[0]
    copia = panorama.copy()
    luces.sacar(copia, esfera.direccion(*np.radians((azimut - sitio.giro, elevacion))), radio)
    return copia


def templar(foto):
    """Rebaja un poco el centro de los tubos de color, que se queda pegado al tope de la curva.

    Si la compresión de la imagen lo pasa de ese tope, el visor ya no puede deshacer la curva y saca puntos blancos.
    """
    pico, menor = (extremo(-1, keepdims=True).astype(np.float32) for extremo in (foto.max, foto.min))
    sobra = np.maximum(pico - TOPE, 0) * (menor < PURO * pico)
    return (foto * (1 - sobra / np.maximum(pico, 1)) + 0.5).astype(np.uint8)


# --- la miniatura ------------------------------------------------------------------------------


def telon(fondo, cerca, datos, azimut, campo, ancho, alto):
    """Como `vista.telon`, pero con el reflejo del sitio en el suelo, igual que lo calcula el visor."""
    captura = np.array(datos["captura"], float)
    base = _a_luz(vista.telon(fondo, cerca[..., :3], datos, azimut, campo, ancho, alto))
    camara, d = vista.rayos(azimut, campo, ancho, alto)
    pared = vista.salida(camara, d, captura, datos["envolvente"])
    with np.errstate(divide="ignore"):
        piso = np.where(d[..., 1] < 0, -camara[1] / d[..., 1], np.inf)
    pisa = piso < pared
    punto, d = camara + d[pisa] * piso[pisa][:, None], d[pisa]
    lugar = punto[:, [0, 2]] / datos["suelo"]["lado"]
    t = np.clip((np.hypot(*lugar.T) - vista.FUNDIDO[0]) / (vista.FUNDIDO[1] - vista.FUNDIDO[0]), 0, 1)
    pulido = vista.leer_textura(cerca[..., 3:], *(lugar.T + 0.5), False)[:, 0]
    pulido += (1 - pulido) * t * t * (3 - 2 * t)
    espejo = datos["brillo"] + (1 - datos["brillo"]) * (1 + d[:, 1]) ** 5 * (1 - 1.5 * RUGOSIDAD)
    espejo = (espejo * pulido)[:, None]
    base[pisa] = base[pisa] * (1 - espejo) + _reflejo(fondo, punto, d * (1, -1, 1), captura, datos["envolvente"]) * espejo
    return revelado.a_srgb(np.clip(revelado.neutral(base), 0, 1))


def _reflejo(fondo, punto, hacia, captura, envolvente):
    recorrido = vista.salida(punto, hacia, captura, envolvente)[:, None]
    toca = punto + hacia * recorrido - captura
    lejos = np.linalg.norm(toca, axis=-1, keepdims=True)
    pie = -captura[1] / np.linalg.norm(toca * (1, 0, 1) - (0, captura[1], 0), axis=-1)
    suma, pesos = 0, 0
    for altura in ((np.arange(TOMAS) + 0.5) / TOMAS - 0.5) * 3:
        mirada = toca / lejos
        mirada[:, 1] = np.maximum(pie, mirada[:, 1] + altura * RUGOSIDAD * (recorrido / lejos)[:, 0])
        mirada /= np.linalg.norm(mirada, axis=-1, keepdims=True)
        peso = np.exp(-1.6 * altura**2)
        suma, pesos = suma + peso * _a_luz(vista.leer_textura(fondo, *esfera.lugar(mirada), True)), pesos + peso
    return suma / pesos


def _a_luz(pantalla):
    """Deshace `revelado.a_pantalla`: la misma cuenta que `aLuz` en `tono.ts`."""
    c = np.where(pantalla <= 0.04045, pantalla / 12.92, ((pantalla + 0.055) / 1.055) ** 2.4)
    c = np.minimum(c, 0.9985)
    compresion, desaturacion = 0.76, 0.15
    pico = c.max(-1, keepdims=True)
    original = (1 - compresion) ** 2 / (1 - np.maximum(pico, compresion)) - (1 - compresion) + compresion
    mezcla = desaturacion * (original - pico) + 1
    abierto = np.maximum(0, c * mezcla - pico * (mezcla - 1)) * original / np.maximum(pico, 1e-6)
    c = np.where(pico > compresion, abierto, c)
    minimo = c.min(-1, keepdims=True)
    return c + np.where(minimo < 0.04, np.sqrt(np.maximum(minimo, 0) / 6.25) - minimo, 0.04)
