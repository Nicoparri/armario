"""Piezas, materiales y luces con los que se construyen los platós, sin ningún archivo externo.

En los ejes de Blender: X a la derecha de la vista inicial, Y hacia el fondo y Z hacia arriba. La marca
del avatar está en el origen y todo mide lo que mediría de verdad, en metros. La luz va en las unidades de
la app: una radiancia de 1 es el blanco de la pantalla.
"""

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

NODO = "ShaderNode"


class Nodos:
    """Escribe un material como si fuera una cuenta: cada llamada añade un nodo y devuelve su salida."""

    def __init__(self, nombre):
        self.material = bpy.data.materials.new(nombre)
        self.arbol = self.material.node_tree
        self.arbol.nodes.clear()

    def __call__(self, tipo, entradas=None, salida=0, **ajustes):
        nodo = self.arbol.nodes.new(NODO + tipo)
        for nombre, valor in ajustes.items():
            setattr(nodo, nombre, valor)
        for cual, valor in (entradas or {}).items():
            entrada = nodo.inputs[cual]
            if isinstance(valor, bpy.types.NodeSocket):
                self.arbol.links.new(valor, entrada)
            else:
                entrada.default_value = _color(valor) if entrada.type == "RGBA" else valor
        return nodo.outputs[salida] if len(nodo.outputs) else None

    def cuenta(self, operacion, *valores):
        return self("Math", dict(enumerate(valores)), operation=operacion)

    def tramo(self, valor, desde, hasta, a=0.0, b=1.0):
        """Lleva `valor` de `desde`–`hasta` a `a`–`b`, sin aristas en los extremos."""
        entradas = {"Value": valor, "From Min": desde, "From Max": hasta, "To Min": a, "To Max": b}
        return self("MapRange", entradas, interpolation_type="SMOOTHSTEP")

    def mezclar(self, cuanto, a, b, modo="MIX"):
        """Mezcla dos colores."""
        # El nodo tiene las entradas repetidas para cada tipo de dato: las de color son la 6 y la 7.
        return self("Mix", {0: cuanto, 6: a, 7: b}, salida=2, data_type="RGBA", blend_type=modo)

    def ruido(self, lugar, escala, detalle=4.0, aspereza=0.55, **mas):
        return self("TexNoise", {"Vector": lugar, "Scale": escala, "Detail": detalle, "Roughness": aspereza, **mas})

    def estirar(self, lugar, x, y, z):
        return self("Mapping", {"Vector": lugar, "Scale": (x, y, z)}, vector_type="POINT")

    def lugar(self):
        """Posición en el plató, en metros."""
        return self("NewGeometry", salida="Position")

    def superficie(self, sombreador):
        self("OutputMaterial", {"Surface": sombreador})
        return self.material


def _color(valor):
    return (*np.broadcast_to(np.asarray(valor, float), 3), 1.0) if np.size(valor) != 4 else tuple(valor)


def pintura(nombre, color, rugosidad=0.6, metal=0.0, brillo=0.5):
    """Un material liso."""
    n = Nodos(nombre)
    return n.superficie(n("BsdfPrincipled", {
        "Base Color": color, "Roughness": rugosidad, "Metallic": metal, "Specular IOR Level": brillo,
    }))


def luminoso(nombre, color, radiancia, alumbra=None):
    """Una superficie que da luz. `alumbra`: la que reparte, si no es la misma con la que se ve.

    Con 0 solo se ve: el sitio se alumbra entonces con lámparas, que tienen haz y no manchan de ruido.
    """
    n = Nodos(nombre)
    fuerza = radiancia
    if alumbra is not None:
        de_la_camara = n("LightPath", salida="Is Camera Ray")
        fuerza = n("MapRange", {"Value": de_la_camara, "To Min": alumbra, "To Max": radiancia})
    if alumbra == 0:
        n.material.cycles.emission_sampling = "NONE"
    return n.superficie(n("Emission", {"Color": color, "Strength": fuerza}))


def neblina(nombre, color, radiancia):
    """Luz que flota sin tapar lo de detrás. Se apaga hacia los bordes y donde el atributo `luz` vale 0."""
    n = Nodos(nombre)
    n.material.cycles.emission_sampling = "NONE"
    de_canto = n("LayerWeight", {"Blend": 0.5}, salida="Facing")
    cuerpo = n.cuenta("POWER", n.cuenta("SUBTRACT", 1.0, de_canto), 1.6)
    queda = n("Attribute", salida="Fac", attribute_name="luz")
    # Solo la ve la cámara: no es una fuente, sino el rastro de otra.
    fuerza = n.cuenta("MULTIPLY", n.cuenta("MULTIPLY", cuerpo, queda), radiancia)
    fuerza = n.cuenta("MULTIPLY", fuerza, n("LightPath", salida="Is Camera Ray"))
    luz = n("Emission", {"Color": color, "Strength": fuerza})
    return n.superficie(n("AddShader", {0: luz, 1: n("BsdfTransparent")}))


# --- formas ------------------------------------------------------------------------------------


def malla(nombre, vertices, caras, *materiales, suave=False, de_cada=None):
    """Una malla nueva. `de_cada`: el material de cada cara, si hay varios."""
    datos = bpy.data.meshes.new(nombre)
    datos.from_pydata(np.asarray(vertices, float).tolist(), [], [list(map(int, c)) for c in caras])
    for material in materiales:
        datos.materials.append(material)
    if de_cada is not None:
        datos.polygons.foreach_set("material_index", np.asarray(de_cada, np.int32))
    datos.polygons.foreach_set("use_smooth", np.full(len(datos.polygons), suave))
    datos.update()
    return datos


def poner(datos, lugar=(0, 0, 0), giro=0.0, escala=1.0):
    """Coloca una malla en el plató. `giro`: grados alrededor de la vertical, o los tres ángulos."""
    objeto = bpy.data.objects.new(datos.name, datos)
    angulos = np.radians((0, 0, giro) if np.isscalar(giro) else giro)
    tamano = np.broadcast_to(np.asarray(escala, float), 3)
    objeto.matrix_world = Matrix.LocRotScale(Vector(lugar), Euler(angulos.tolist()), Vector(tamano.tolist()))
    bpy.context.scene.collection.objects.link(objeto)
    return objeto


def _mirar(lugar, hacia):
    """Giro que lleva el eje −Z, por el que mira una lámpara, hacia un punto."""
    return (Vector(hacia) - Vector(lugar)).to_track_quat("-Z", "Y")


def apuntar(objeto, lugar, hacia):
    objeto.matrix_world = Matrix.LocRotScale(Vector(lugar), _mirar(lugar, hacia), objeto.matrix_world.to_scale())
    return objeto


ESQUINAS = np.array([(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)])
LADOS = (0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)


def caja(centro, medidas, material, giro=0.0, bisel=0.0):
    """Un bloque. Con el canto algo romo (`bisel`) atrapa la luz, como los de verdad."""
    datos = malla("caja", ESQUINAS * medidas, LADOS, material)
    objeto = poner(datos, centro, giro)
    if bisel:
        romo = objeto.modifiers.new("bisel", "BEVEL")
        romo.width, romo.segments, romo.limit_method = bisel, 2, "ANGLE"
    return objeto


def cajas(centros, medidas, material):
    """Muchos bloques iguales en una sola malla."""
    centros = np.asarray(centros, float)
    v = (centros[:, None] + ESQUINAS * medidas).reshape(-1, 3)
    c = (np.arange(len(centros))[:, None, None] * 8 + np.array(LADOS)).reshape(-1, 4)
    return poner(malla("cajas", v, c, material))


def tubo(puntos, radio, material, lados=10, cerrado=False):
    """Un tubo que sigue una línea."""
    p = np.asarray(puntos, float)
    n = len(p)
    if cerrado:
        avance = np.roll(p, -1, 0) - np.roll(p, 1, 0)
    else:
        avance = np.gradient(p, axis=0)
    avance /= np.linalg.norm(avance, axis=1, keepdims=True)
    # Un sistema de ejes que avanza sin retorcerse.
    u = np.empty_like(p)
    guia = np.eye(3)[np.abs(avance[0]).argmin()]
    for i in range(n):
        guia = guia - avance[i] * (guia @ avance[i])
        guia /= np.linalg.norm(guia)
        u[i] = guia
    w = np.cross(avance, u)
    a = np.arange(lados) / lados * 2 * np.pi
    v = p[:, None] + radio * (np.cos(a)[None, :, None] * u[:, None] + np.sin(a)[None, :, None] * w[:, None])
    i, j = np.meshgrid(np.arange(n if cerrado else n - 1), np.arange(lados), indexing="ij")
    s, k = (i + 1) % n, (j + 1) % lados
    caras = np.stack([i * lados + j, i * lados + k, s * lados + k, s * lados + j], -1).reshape(-1, 4).tolist()
    if not cerrado:
        caras += [list(range(lados))[::-1], [(n - 1) * lados + q for q in range(lados)]]
    return poner(malla("tubo", v.reshape(-1, 3), caras, material, suave=True))


def recta(a, b, puntos=2):
    return np.linspace(np.asarray(a, float), np.asarray(b, float), puntos)


def redondear(puntos, radio, pasos=6):
    """Una línea quebrada con las esquinas en curva, como las de una tubería."""
    p = [np.asarray(q, float) for q in puntos]
    linea = [p[0]]
    for a, b, c in zip(p, p[1:], p[2:]):
        r = min(radio, np.linalg.norm(a - b) / 2, np.linalg.norm(c - b) / 2)
        entra = b + (a - b) / np.linalg.norm(a - b) * r
        sale = b + (c - b) / np.linalg.norm(c - b) * r
        t = np.linspace(0, 1, pasos)[:, None]
        linea += list((1 - t) ** 2 * entra + 2 * t * (1 - t) * b + t**2 * sale)
    return np.array([*linea, p[-1]])


def arco(centro, radio, desde=0.0, hasta=360.0, puntos=96):
    """Puntos de un arco de pie, de cara a la vista inicial. Los grados van desde la derecha y hacia arriba."""
    a = np.radians(np.linspace(desde, hasta, puntos, endpoint=(hasta - desde) % 360 != 0))
    return np.asarray(centro, float) + radio * np.stack([np.cos(a), np.zeros_like(a), np.sin(a)], -1)


def cable(a, b, cae, radio, material, puntos=24):
    """Un cable flojo entre dos puntos."""
    p = recta(a, b, puntos)
    t = np.linspace(-1, 1, puntos)
    p[:, 2] -= cae * (1 - t * t)
    return tubo(p, radio, material, lados=6)


def torno(perfil, material, lados=32, suave=True, tapas=True):
    """Pieza redonda alrededor del eje Z, a partir de su perfil: pares de radio y altura."""
    perfil = np.asarray(perfil, float)
    a = np.arange(lados) / lados * 2 * np.pi
    v = np.stack([perfil[:, :1] * np.cos(a), perfil[:, :1] * np.sin(a), np.broadcast_to(perfil[:, 1:], (len(perfil), lados))], -1)
    i, j = np.meshgrid(np.arange(len(perfil) - 1), np.arange(lados), indexing="ij")
    k = (j + 1) % lados
    caras = np.stack([i * lados + j, i * lados + k, (i + 1) * lados + k, (i + 1) * lados + j], -1).reshape(-1, 4).tolist()
    if tapas:
        caras += [list(range(lados))[::-1], [(len(perfil) - 1) * lados + q for q in range(lados)]]
    return malla("torno", v.reshape(-1, 3), caras, material, suave=suave)


# --- luces -------------------------------------------------------------------------------------


def cielo(luz):
    """La luz que llega por igual de más allá del plató. Sin él, todo eso es negro."""
    mundo = bpy.data.worlds.new("cielo")
    mundo.node_tree.nodes["Background"].inputs["Color"].default_value = _color(luz)
    bpy.context.scene.world = mundo


def _lampara(tipo, lugar, hacia, color, potencia, **ajustes):
    luz = bpy.data.lights.new("luz", tipo)
    luz.color, luz.energy = color, potencia
    for nombre, valor in ajustes.items():
        setattr(luz, nombre, valor)
    objeto = bpy.data.objects.new("luz", luz)
    bpy.context.scene.collection.objects.link(objeto)
    objeto.visible_camera = False
    return apuntar(objeto, lugar, hacia)


def foco(lugar, hacia, llega, color=(1, 1, 1), abre=30.0, radio=0.12, borde=0.35):
    """Un foco del que `llega` esa irradiancia al punto al que apunta. `abre`: grados del cono."""
    lejos = np.linalg.norm(np.subtract(hacia, lugar))
    potencia = 4 * np.pi * lejos**2 * llega
    return _lampara("SPOT", lugar, hacia, color, potencia, spot_size=np.radians(abre), spot_blend=borde, shadow_soft_size=radio)


def panel(lugar, hacia, medidas, llega, color=(1, 1, 1)):
    """Una luz grande y suave, que no se ve."""
    lejos = np.linalg.norm(np.subtract(hacia, lugar))
    potencia = np.pi * lejos**2 * llega
    return _lampara("AREA", lugar, hacia, color, potencia, shape="RECTANGLE", size=medidas[0], size_y=medidas[1])


def haz(lugar, hacia, radio, abre, largo, material, lados=40, tramos=14):
    """El rastro que deja un foco en el aire: un cono que se apaga con la distancia."""
    t = np.linspace(0, 1, tramos)
    ancho = radio + np.tan(np.radians(abre / 2)) * largo * t
    datos = torno(np.stack([ancho, -largo * t], -1), material, lados, tapas=False)
    luz = datos.attributes.new("luz", "FLOAT", "POINT")
    luz.data.foreach_set("value", np.repeat((1 - t) ** 1.5 * radio / ancho, lados).astype(np.float32))
    return apuntar(poner(datos), lugar, hacia)
