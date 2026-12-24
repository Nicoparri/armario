"""Zapatillas de `privado/ropa/`: genera el GLB del calzado a partir de sus dos fotos.

blender --background --factory-startup --python tools/blender/zapatillas.py

Se modela la izquierda, con la forma y los colores de las fotos, y se refleja para la derecha.
"""

import json
import sys
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import bpy
import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools/blender"))

from cabeza.escena import material, objeto, pieza  # noqa: E402
from cabeza.imagen import a_srgb, guardar, leer  # noqa: E402
from cabeza.geometria import escalon  # noqa: E402
from calzado import camaras, cordones, horma, patron, revisar, tejidos  # noqa: E402
from calzado.horma import cerrar, normales_de, rejilla  # noqa: E402
from esqueleto import CUAL, HUESOS, Muneco, poner  # noqa: E402
from glb import Glb  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402
from ropa import conjuntos  # noqa: E402

ROPA = RAIZ / "privado/ropa"
MANIQUI = RAIZ / "public/models/maniqui.glb"
SALIDA = RAIZ / "public/models/prendas/zapatillas-adidas-lightstrike.glb"
TEXTURAS = RAIZ / "privado/salida/zapatillas"
REVISION = RAIZ / "privado/salida/revision/zapatillas"

# Dónde queda el pie del maniquí dentro de la zapatilla: su eje, su talón y su planta, en metros.
EJE, TALON, PLANTA = 0.128, 0.0846, 0.021
AL_MANIQUI = np.array([[0.0, -1, 0], [1, 0, 0], [0, 0, 1]])
COLLAR = np.r_[np.arange(118, 160), np.arange(0, 42)]  # columnas que van forradas
ABERTURA = np.arange(40, 121)  # columnas del borde de los cordones
COSTURAS = [4, 8, 11]  # puntos calcados de la cinta de la lengüeta en los que va cosida
DOBLEZ = 0.022  # a cada lado de la articulación de los dedos, lo que ocupa el doblez de la suela


def al_maniqui(p):
    return p @ AL_MANIQUI + [EJE, TALON, -PLANTA]


def a_la_zapatilla(v):
    return (v - [EJE, TALON, -PLANTA]) @ AL_MANIQUI.T


def cargar_pie():
    """Pie y pierna izquierdos del maniquí, en coordenadas de la zapatilla."""
    v, caras = [], []
    for nombre, o in revisar.importar(MANIQUI).items():
        if nombre in ("pie_izq", "pierna_izq"):
            m = np.array(o.matrix_world)
            p = np.array([w.co for w in o.data.vertices]) @ m[:3, :3].T + m[:3, 3]
            caras += [[len(v) + i for i in c.vertices] for c in o.data.polygons]
            v += a_la_zapatilla(p).tolist()
    return BVHTree.FromPolygons(v, caras)


def reconstruir(marcas, centro):
    """Cámaras y curvas ajustadas a las marcas. Se guardan mientras las marcas no cambien."""
    medido = {k: marcas[k] for k in ("puntos", "curvas", "aprox")}
    huella = sha256(json.dumps(medido).encode()).hexdigest()
    ruta = TEXTURAS / "ajuste.json"
    if ruta.exists() and "--sin-cache" not in sys.argv:
        guardado = json.loads(ruta.read_text())
        if guardado["huella"] == huella:
            return camaras.repartir(marcas, centro, guardado["camaras"], guardado["puntos"])
    vistas, puntos, error = camaras.ajustar(marcas, centro)
    print("Error medio del ajuste, en píxeles:", {k: round(e, 1) for k, e in error.items()})
    ruta.write_text(json.dumps({"huella": huella, "camaras": vistas.tolist(), "puntos": puntos.tolist()}))
    return camaras.repartir(marcas, centro, vistas, puntos)


# --- Texturas y materiales ---


def aligerar(ruta):
    """Vuelve a guardar la textura grande con más compresión: a este tamaño no se nota."""
    imagen = bpy.data.images.load(str(ruta))
    imagen.save(quality=80)
    bpy.data.images.remove(imagen)


def hacer_materiales(color, alto, foto, marca_cordon, medida_lengua):
    telas = {
        "cordon": (tejidos.cordon(foto, *marca_cordon), 0.85),
        "punto": (tejidos.punto(), 0.95),
        "cinta": (tejidos.cinta(), 0.7),
        "lengueta": (tejidos.lengueta(*medida_lengua), 0.6),
    }
    guardar(a_srgb(color), TEXTURAS / "zapatilla.jpg")
    # El relieve va a la mitad: pesa la cuarta parte y no se nota.
    relieve = patron.relieve(alto).reshape(patron.LADO // 2, 2, patron.LADO // 2, 2, 3).mean((1, 3))
    guardar(relieve, TEXTURAS / "zapatilla-relieve.jpg")
    aligerar(TEXTURAS / "zapatilla.jpg"), aligerar(TEXTURAS / "zapatilla-relieve.jpg")
    m = {"zapatilla": material("zapatilla", TEXTURAS / "zapatilla.jpg", relieve=TEXTURAS / "zapatilla-relieve.jpg",
                               rugosidad=0.8, brillo=0.35)}
    for nombre, ((c, h, escala), rugosidad) in telas.items():
        guardar(a_srgb(c), TEXTURAS / f"{nombre}.jpg")
        guardar(patron.relieve(h, escala), TEXTURAS / f"{nombre}-relieve.jpg")
        m[nombre] = material(nombre, TEXTURAS / f"{nombre}.jpg", relieve=TEXTURAS / f"{nombre}-relieve.jpg",
                             rugosidad=rugosidad, brillo=0.3)
    m["goma"] = material("goma", color=(0.082, 0.078, 0.088), rugosidad=0.62, brillo=0.4)
    m["hilo"] = material("hilo", color=(0.40, 0.38, 0.36), rugosidad=0.8, brillo=0.2)
    m["blanco"] = material("blanco", color=(0.78, 0.79, 0.76), rugosidad=0.6, brillo=0.4)
    m["plantilla"] = material("plantilla", color=(0.36, 0.35, 0.33), rugosidad=0.9, brillo=0.2)
    return m


# --- Montaje ---


class Montaje:
    """Va juntando las rejillas de una zapatilla izquierda y monta con ellas las dos."""

    def __init__(self, materiales):
        self.materiales, self.piezas = materiales, []

    def poner(self, mat, p, uv=None, reves=False, lado=None, filas=slice(None), columnas=slice(None)):
        """`lado` limita la pieza a una zapatilla: 1 la izquierda, -1 la derecha.

        Las normales salen de la rejilla entera, aunque solo se use una parte.
        """
        uv = np.zeros((*p.shape[:2], 2)) if uv is None else uv
        n = normales_de(p) * (-1 if reves else 1)
        self.piezas.append((mat, *(a[filas][:, columnas] for a in (p, n, uv)), reves, lado))

    def montar(self, nombre, lado):
        juntas = {}
        for mat, p, n, uv, reves, solo in self.piezas:
            if solo not in (None, lado):
                continue
            q = rejilla(*p.shape[:2])
            v, n = al_maniqui(p.reshape(-1, 3)), n.reshape(-1, 3) @ AL_MANIQUI
            if reves != (lado < 0):
                q = q[:, ::-1]
            # Los triángulos sin área de los polos y las puntas no se exportan.
            llanos = np.linalg.norm(np.cross(v[q[:, 2]] - v[q[:, 0]], v[q[:, 3]] - v[q[:, 1]]), axis=1) < 1e-10
            q = q[~llanos]
            grupo = juntas.setdefault(mat, ([], [], [], []))
            grupo[1].append(q + sum(map(len, grupo[0])))
            grupo[0].append(v * [lado, 1, 1]), grupo[2].append(n * [lado, 1, 1])
            grupo[3].append(uv.reshape(-1, 2)[q])
        return objeto(nombre, [
            pieza(self.materiales[mat], *(np.concatenate(g) for g in grupo)) for mat, grupo in juntas.items()
        ])


def _repetir(p, lado):
    """UV de un tejido que se repite: milímetros recorridos a lo largo de filas y columnas."""
    mm = lambda eje: np.concatenate([  # noqa: E731
        np.zeros_like(p[..., 0]).take([0], eje),
        np.cumsum(np.linalg.norm(np.diff(p, axis=eje), axis=2), eje),
    ], eje) * 1000
    return np.stack([mm(1), mm(0)], -1) / lado


def _en_textura(uv):
    return np.stack([uv[..., 0], patron.LADO - uv[..., 1]], -1) / patron.LADO


def poner_cordones(montaje, tramos):
    for tubo, s in tramos:
        vuelta = np.linspace(0, 1, tubo.shape[1])
        uv = np.stack(np.broadcast_arrays(s[:, None] * 1000 / tejidos.LARGO_CORDON, vuelta + 0.25), -1)
        montaje.poner("cordon", tubo, uv, reves=True)


def sobre_la_cinta(cinta, largo, ancho, alto=0.0004):
    """Puntos en la cara de fuera de una cinta, a unos milímetros de su principio y de su eje."""
    s = recorrido(cinta)
    fuera = cinta[:, 1] - cinta[:, 6]
    fuera /= np.linalg.norm(fuera, axis=1, keepdims=True)
    en = lambda a: np.stack([np.interp(largo, s, eje) for eje in a.T], -1)  # noqa: E731
    # A lo ancho lleva cuatro puntos, y puede ir curvada.
    sitios = np.array([-0.5, -0.17, 0.17, 0.5]) * np.linalg.norm(cinta[0, 3] - cinta[0, 0]) * 1000
    pesos = [np.interp(ancho, sitios, cual)[..., None] for cual in np.eye(4)]
    return sum(en(cinta[:, k]) * peso for k, peso in enumerate(pesos)) + en(fuera) * alto


# Las tres barras del logotipo, en milímetros: abajo izquierda y derecha, arriba izquierda y derecha.
LOGOTIPO = [
    ((-5.7, 0), (-1.2, 0), (-5.7, 0.7), (-2.3, 2.0)),
    ((-0.1, 0), (3.0, 0), (-2.2, 3.4), (1.0, 5.0)),
    ((4.0, 0), (7.0, 0), (0.6, 5.7), (3.4, 7.6)),
]


def poner_logotipo(montaje, tira, principio):
    """Barras en relieve en el bucle de la lengüeta. En la derecha no se reflejan."""
    for lado in (1, -1):
        for abajo_i, abajo_d, arriba_i, arriba_d in np.array(LOGOTIPO):
            t = np.linspace(0, 1, 5)[:, None]
            bordes = np.stack([abajo_d * (1 - t) + arriba_d * t, abajo_i * (1 - t) + arriba_i * t], 1)
            # Vistas de frente, la izquierda de quien mira es el lado interior de la zapatilla izquierda.
            p = sobre_la_cinta(tira, principio + bordes[..., 1], -bordes[..., 0] * lado)
            montaje.poner("blanco", p, reves=lado < 0, lado=lado)


def coser_cinta(montaje, cinta, costuras):
    """Puntadas en relieve entre dos puntos de una cinta, en milímetros a lo largo y a lo ancho."""
    for desde, hasta in np.array(costuras, float):
        largo = np.linalg.norm(hasta - desde)
        eje = (hasta - desde) / largo
        lado = np.array([-eje[1], eje[0]]) * 0.28
        for s in np.arange(0.3, largo - 1.8, 2.9):
            a, b = desde + eje * s, desde + eje * (s + 2.0)
            p = np.array([[a - lado, a + lado], [b - lado, b + lado]])
            montaje.poner("hilo", sobre_la_cinta(cinta, p[..., 0], p[..., 1], 0.0003))


def recorrido(cinta):
    """Milímetros desde el principio de una cinta hasta cada una de sus filas."""
    return np.r_[0, np.cumsum(np.linalg.norm(np.diff(cinta[:, 1:3].mean(1), axis=0), axis=1))] * 1000


def dar_forma(marcas, vistas, curvas, puntos, pie):
    """Todas las superficies de la zapatilla izquierda, ya puesta en el pie."""
    corte = horma.corte(curvas, puntos)
    puesto = horma.calzar(corte, pie)
    lengua, dorso = cordones.lengueta(pie, horma.arbol(cerrar(puesto)))
    tira, cosida = cordones.tira_de_la_lengueta(marcas["tira"], vistas, lengua)
    tramos, entradas = cordones.acordonar(marcas["cordones"], vistas, cerrar(puesto), lengua, tira)
    return SimpleNamespace(
        corte=corte, puesto=puesto, media=horma.mediasuela(curvas, corte[0]), lengua=lengua, dorso=dorso, tira=tira,
        cosida=cosida, tramos=tramos, entradas=entradas, tirador=cordones.tirador_del_talon(cerrar(puesto)),
        forro=horma.apartar(horma.forro(puesto, COLLAR, PLANTA - 0.0004), pie),
        canto=horma.canto(puesto, ABERTURA, PLANTA - 0.0004),
        plantilla=cerrar(horma.plantilla(puesto[0], PLANTA - 0.0006)),
    )


def poner_mediasuela(montaje, z, uv_ext, uv_int, con_rotulo, uv_rotulo):
    """La derecha usa en el rótulo la copia que se lee bien al reflejarla."""
    media, mitad = cerrar(z.media), horma.COLUMNAS // 2
    a, b, fin = con_rotulo.start, con_rotulo.stop, mitad + 1
    exterior, interior = np.zeros((2, *media.shape[:2], 2))
    exterior[:, :fin], interior[:, mitad:] = _en_textura(uv_ext), _en_textura(uv_int)
    rotulo = exterior.copy()
    rotulo[:, con_rotulo] = _en_textura(uv_rotulo)
    for uv, lado, columnas in (
        (interior, None, slice(mitad, None)), (exterior, 1, slice(0, fin)),
        (exterior, -1, slice(0, a + 1)), (rotulo, -1, con_rotulo), (exterior, -1, slice(b - 1, fin)),
    ):
        montaje.poner("zapatilla", media, uv, reves=True, lado=lado, columnas=columnas)


def poner_corte(montaje, z, uv):
    # La forma es suave: con la mitad de las filas basta.
    montaje.poner("zapatilla", cerrar(z.puesto), _en_textura(uv), filas=np.r_[0, np.arange(1, horma.FILAS, 2)])
    montaje.poner("punto", z.forro, _repetir(z.forro, tejidos.LADO_PUNTO))
    # El revés de la abertura es del corte hasta donde se ve por los lados de la lengüeta; más abajo, forro.
    borde = np.repeat(_en_textura(uv[-2:-1, ABERTURA]), len(z.canto), 0)
    montaje.poner("zapatilla", z.canto, borde, filas=slice(0, 5))
    montaje.poner("punto", z.canto, _repetir(z.canto, tejidos.LADO_PUNTO), filas=slice(4, None))
    montaje.poner("plantilla", z.plantilla)


def poner_lengueta(montaje, z):
    filas, columnas = z.lengua.shape[:2]
    uv = np.stack(np.meshgrid(np.linspace(0, 1, columnas), np.linspace(0, 1, filas)), -1)
    alternas = slice(None, None, 2)
    montaje.poner("lengueta", z.lengua, uv)
    montaje.poner("lengueta", z.dorso, uv, reves=True, filas=alternas, columnas=alternas)
    canto = np.stack([cordones.contorno(p) for p in (z.dorso, z.lengua)])
    vuelta = cordones.contorno(uv)
    montaje.poner("lengueta", canto, np.stack([vuelta * 0.98 + 0.01, vuelta]))


def poner_cintas(montaje, z):
    for cinta in (z.tira, z.tirador):
        entera = cordones.con_cabos(cerrar(cinta))
        montaje.poner("cinta", entera, _repetir(entera, tejidos.LADO_CINTA), reves=True)
    filas = [np.linalg.norm(z.tira.mean(1) - p, axis=1).argmin() for p in z.cosida[COSTURAS]]
    costuras = recorrido(z.tira)[filas]
    coser_cinta(montaje, z.tira, [((s, -6.8), (s, 6.8)) for s in costuras])
    coser_cinta(montaje, z.tirador, [((5, lado), (23, lado)) for lado in (-6.8, 6.8)])
    poner_logotipo(montaje, z.tira, costuras[-1] + 14)


def vestir(marcas, vistas, fotos, z):
    """Texturas y piezas de la zapatilla, listas para montar las dos."""
    ojales = patron.sitio_en_el_patron(z.entradas, z.puesto, patron.desplegar(z.corte))
    color, alto, (uv, uv_ext, uv_int) = patron.pintar(marcas, vistas, fotos, z.corte, z.media, ojales)
    rotulo = patron.rotulo_de_la_derecha(color, alto, uv_ext)
    lengua = np.array([np.ptp(z.lengua[-6], axis=0), np.ptp(z.lengua[:, cordones.MEDIA_L], axis=0)])
    m = Montaje(hacer_materiales(
        color, alto, fotos[1], marcas["trama_del_cordon"], np.linalg.norm(lengua, axis=1) * 1000
    ))
    poner_corte(m, z, uv)
    poner_mediasuela(m, z, uv_ext, uv_int, *rotulo)
    m.poner("goma", cerrar(horma.suela(z.media[-1])), reves=True)
    m.poner("goma", horma.puntera(z.media, z.puesto, patron.altura_de_la_puntera(marcas["puntera"], uv)))
    poner_lengueta(m, z)
    poner_cintas(m, z)
    poner_cordones(m, z.tramos)
    return m


def poner_huesos(ruta, donde):
    """Al levantar el talón, la suela se dobla por donde se doblan los dedos. Lo demás va rígido con el pie."""
    def pesos(nombre, puntos):
        pie, punta = (CUAL[f"{hueso}_{nombre[-3:]}"] for hueso in ("pie", "punta"))
        delante = escalon(donde[punta, 1] - puntos[:, 1], -DOBLEZ, DOBLEZ)
        pesos = np.zeros((len(puntos), len(HUESOS)))
        pesos[:, punta], pesos[:, pie] = delante, 1 - delante
        return pesos

    archivo = Glb(ruta)
    poner(archivo, donde, pesos)
    archivo.guardar(ruta)


def main():
    TEXTURAS.mkdir(parents=True, exist_ok=True)
    marcas = json.loads((ROPA / "marcas-zapatillas.json").read_text(encoding="utf-8"))
    fotos = [leer(ROPA / nombre) for nombre in marcas["fotos"]]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    pie = cargar_pie()
    bpy.ops.wm.read_factory_settings(use_empty=True)

    vistas, puntos, curvas = reconstruir(marcas, (fotos[0].shape[1] / 2, fotos[0].shape[0] / 2))
    z = dar_forma(marcas, vistas, curvas, puntos, pie)
    revisar.comprobar_el_pie(pie, {
        "corte": cerrar(z.puesto), "mediasuela": cerrar(z.media), "lengüeta": z.dorso, "forro": z.forro,
        "plantilla": z.plantilla, "cinta de la lengüeta": cerrar(z.tira), "cinta del talón": cerrar(z.tirador),
    })
    montaje = vestir(marcas, vistas, fotos, z)
    montaje.montar("calzado_izq", 1), montaje.montar("calzado_der", -1)
    bpy.ops.export_scene.gltf(
        filepath=str(SALIDA), export_format="GLB", export_yup=True, export_image_format="JPEG"
    )
    poner_huesos(SALIDA, Muneco(MANIQUI).donde)
    print(f"{SALIDA.relative_to(RAIZ)}: {SALIDA.stat().st_size} bytes")
    revisar.todo(REVISION, SALIDA, MANIQUI, vistas, fotos, al_maniqui)
    conjuntos.comprobar(SALIDA.stem)


if __name__ == "__main__":
    main()
