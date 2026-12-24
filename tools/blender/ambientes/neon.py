"""El callejón de neón: un anillo de luz abre un túnel al fondo; arcos cian, puerta magenta y asfalto mojado.

Los colores van siempre por el mismo lado, magenta a la izquierda y cian a la derecha: así cada uno recorta
un perfil del avatar y la luz blanca del frente deja ver el color de la ropa. Las paredes, el muro del anillo y
el del ventilador están en la caja en la que el visor proyecta el fondo.
"""

import bpy
import numpy as np

from . import utileria as u

PARED, FONDO, FRENTE, TECHO = 2.8, 7.5, -9.0, 5.5
CENTRO, RADIO = 1.88, 1.9  # altura y radio del anillo
# Con algo de los otros colores, como los tubos de verdad: con luz pura la ropa y las paredes serían de un solo tono.
MAGENTA, CIAN, VIOLETA = (1, 0.07, 0.43), (0.05, 0.60, 1), (0.30, 0.10, 1)
NEUTRO, AMBAR = (1, 0.93, 0.84), (1, 0.42, 0.09)
TUBO = 0.022
MEDIO, LARGO = (FONDO + FRENTE) / 2, FONDO - FRENTE
TAPA, REJILLA = (-0.78, 0.95), 1.2  # la del alcantarillado y el canal de desagüe


def montar():
    """Construye el plató. Devuelve el suelo y el material con el que se ve cuánto brilla."""
    materiales = _materiales()
    suelo = _suelo()
    _anillo(materiales)
    _tunel(materiales)
    for lado in (-1, 1):
        _pared(lado, materiales)
    _puerta(materiales)
    _arcos(materiales)
    _ventilador(materiales)
    _altura(materiales)
    _trastos(materiales)
    _luces(materiales)
    return suelo


# --- materiales --------------------------------------------------------------------------------


def _materiales():
    return {
        "hormigon": _hormigon("hormigon", (0.15, 0.152, 0.16)),
        "hormigon oscuro": _hormigon("hormigon oscuro", (0.075, 0.078, 0.086)),
        "chapa": _chapa("chapa", (0.055, 0.065, 0.08), 0.32),
        "tubo": _chapa("tuberia", (0.16, 0.17, 0.18), 0.38),
        "oxido": _chapa("oxido", (0.13, 0.075, 0.05), 0.6),
        "negro": u.pintura("negro", 0.012, 0.45),
        "goma": u.pintura("goma", 0.010, 0.6),
        "madera": u.pintura("madera", (0.10, 0.065, 0.04), 0.8),
        "magenta": _neon("magenta", MAGENTA, 22),
        "cian": _neon("cian", CIAN, 15),
        "magenta tenue": _neon("magenta tenue", MAGENTA, 9),
        "cian tenue": _neon("cian tenue", CIAN, 7),
        "anillo": _neon("anillo", MAGENTA, 22, (CIAN, 15)),
        "anillo tenue": _neon("anillo tenue", MAGENTA, 9, (CIAN, 7)),
        "ambar": u.luminoso("ambar", AMBAR, 5),
    }


def _neon(nombre, color, luz, hacia=None):
    """Un tubo encendido: alumbra con su color puro, pero mirado de frente quema y tira a blanco.

    `hacia`: el color y la luz a los que pasa, de izquierda a derecha, al cruzar por el centro.
    """
    n = u.Nodos(nombre)
    if hacia:
        x = n("SeparateXYZ", {"Vector": n.lugar()})
        color, luz = n.mezclar(n.tramo(x, -0.9, 0.9), color, hacia[0]), n.tramo(x, -0.9, 0.9, luz, hacia[1])
    visto = n.mezclar(n("LightPath", salida="Is Camera Ray"), color, n.mezclar(0.16, color, 1))
    return n.superficie(n("Emission", {"Color": visto, "Strength": luz}))


def _hormigon(nombre, color):
    """Hormigón encofrado: paneles, agujeros, chorretones, y mojado por abajo."""
    n = u.Nodos(nombre)
    lugar = n.lugar()
    x, y, z = (n("SeparateXYZ", {"Vector": lugar}, salida=k) for k in range(3))
    grande, medio, fino = n.ruido(lugar, 0.9, 4), n.ruido(lugar, 5, 6, 0.6), n.ruido(lugar, 60, 3)
    chorro = n.ruido(n.estirar(lugar, 5.5, 5.5, 0.35), 1.0, 5, 0.6)
    claro = n.cuenta("MULTIPLY", n.tramo(grande, 0.3, 0.7, 0.72, 1.25), n.tramo(medio, 0.3, 0.7, 0.82, 1.15))
    claro = n.cuenta("MULTIPLY", claro, n.tramo(chorro, 0.44, 0.66, 1.0, 0.42))
    claro = n.cuenta("MULTIPLY", claro, n.tramo(fino, 0.35, 0.7, 0.92, 1.06))
    # Juntas de los paneles de encofrar, a lo largo y a lo alto. En los muros, ninguna cae en el centro.
    ancho = n.cuenta("ADD", n.cuenta("ADD", x, y), 0.75)
    junta = 1.0
    for eje, paso in ((ancho, 1.5), (z, 1.35)):
        resto = n.cuenta("PINGPONG", eje, paso / 2)
        junta = n.cuenta("MULTIPLY", junta, n.tramo(resto, 0.006, 0.016, 0.35, 1.0))
    claro = n.cuenta("MULTIPLY", claro, junta)
    moja = n.tramo(n.cuenta("ADD", z, n.cuenta("MULTIPLY", medio, 0.9)), 0.55, 1.25, 1.0, 0.0)
    claro = n.cuenta("MULTIPLY", claro, n.tramo(moja, 0, 1, 1.0, 0.5))
    tinte = n("CombineColor", {"Red": claro, "Green": claro, "Blue": claro})
    relieve = n("Bump", {"Strength": 0.35, "Distance": 0.01, "Height": n.cuenta("ADD", medio, n.cuenta("MULTIPLY", junta, 0.6))})
    return n.superficie(n("BsdfPrincipled", {
        "Base Color": n.mezclar(1.0, color, tinte, "MULTIPLY"),
        "Roughness": n.tramo(moja, 0, 1, 0.62, 0.2),
        "Normal": relieve,
    }))


def _chapa(nombre, color, rugosidad):
    """Metal pintado, con roces y suciedad."""
    n = u.Nodos(nombre)
    lugar = n.lugar()
    mancha, roce = n.ruido(lugar, 3.2, 6, 0.62), n.ruido(n.estirar(lugar, 1, 1, 0.25), 14, 6, 0.7)
    sucio = n.tramo(mancha, 0.35, 0.7, 1.2, 0.55)
    tinte = n.mezclar(1.0, color, n("CombineColor", {"Red": sucio, "Green": sucio, "Blue": sucio}), "MULTIPLY")
    gastado = n.tramo(roce, 0.62, 0.72)
    return n.superficie(n("BsdfPrincipled", {
        "Base Color": n.mezclar(gastado, tinte, (0.09, 0.055, 0.035)),
        "Metallic": n.tramo(gastado, 0, 1, 0.75, 0.2),
        "Roughness": n.cuenta("ADD", rugosidad, n.tramo(mancha, 0.3, 0.75, -0.08, 0.2)),
    }))


# --- suelo -------------------------------------------------------------------------------------


def _suelo():
    n = u.Nodos("asfalto")
    color, _ = _asfalto(n)
    mate = n.superficie(n("BsdfDiffuse", {"Color": color}))
    n = u.Nodos("brillo del asfalto")
    _, pulido = _asfalto(n)
    brillo = n.superficie(n("Emission", {"Color": 1, "Strength": pulido}))
    lejos = 26
    v = [(-PARED, FRENTE - 2, 0), (PARED, FRENTE - 2, 0), (PARED, lejos, 0), (-PARED, lejos, 0)]
    return u.poner(u.malla("asfalto", v, [(0, 1, 2, 3)], mate)), brillo


def _asfalto(n):
    """El color del suelo y cuánto brilla: charcos como espejos, árido húmedo y zonas a medio secar."""
    lugar = n.estirar(n.lugar(), 1, 1, 0)
    x, y = (n("SeparateXYZ", {"Vector": lugar}, salida=k) for k in range(2))
    grande, medio = n.ruido(lugar, 0.62, 2, 0.5, Distortion=0.5), n.ruido(lugar, 4.5, 5, 0.6)
    nivel = n.cuenta("ADD", grande, n.cuenta("MULTIPLY", n.cuenta("SUBTRACT", medio, 0.5), 0.16))
    # Alrededor de la marca hay más agua: es donde se refleja el avatar.
    cerca = n("VectorMath", {0: lugar, 1: (0.1, -0.5, 0)}, salida="Value", operation="DISTANCE")
    nivel = n.cuenta("ADD", nivel, n.tramo(cerca, 0.3, 2.2, 0.05, 0.0))
    charco = n.tramo(nivel, 0.515, 0.55)
    orilla = n.tramo(nivel, 0.40, 0.53)

    grano = n("TexVoronoi", {"Vector": lugar, "Scale": 105.0, "Randomness": 1.0}, salida="Color")
    grano = n("SeparateColor", {"Color": grano})
    hueco = n.tramo(n("TexVoronoi", {"Vector": lugar, "Scale": 105.0}), 0.25, 0.62, 1.0, 0.35)
    parche = n.tramo(n.ruido(lugar, 1.4, 5, 0.6), 0.35, 0.65, 0.75, 1.25)
    grieta = n("TexVoronoi", {"Vector": n("VectorMath", {0: lugar, 1: n.mezclar(0.16, 0.0, n("TexNoise", {"Vector": lugar, "Scale": 2.5}, salida="Color"))}, operation="ADD"), "Scale": 0.55}, feature="DISTANCE_TO_EDGE")
    grieta = n.tramo(grieta, 0.002, 0.008, 0.25, 1.0)

    claro = n.cuenta("MULTIPLY", n.tramo(grano, 0, 1, 0.035, 0.16), n.cuenta("MULTIPLY", hueco, parche))
    claro = n.cuenta("MULTIPLY", n.cuenta("MULTIPLY", claro, grieta), n.tramo(orilla, 0, 1, 1.15, 0.5))
    claro = n("Mix", {0: charco, 2: claro, 3: 0.009})
    # Sin grano ni manchas: el alfa de la imagen va sin pérdida y pesaría más que todo lo demás junto.
    pulido = n("Mix", {0: charco, 2: n.cuenta("MULTIPLY", n.tramo(orilla, 0, 1, 0.11, 0.5), grieta), 3: 1.0})

    for dentro, metal, reluce in (_tapa(n, lugar, x, y), _rejilla(n, x, y)):
        claro = n("Mix", {0: dentro, 2: claro, 3: metal})
        pulido = n("Mix", {0: dentro, 2: pulido, 3: reluce})
    return n("CombineColor", {"Red": claro, "Green": claro, "Blue": n.cuenta("MULTIPLY", claro, 1.12)}), pulido


def _tapa(n, lugar, x, y):
    """Una tapa de hierro con su marco y sus tacos."""
    r = n("VectorMath", {0: lugar, 1: (*TAPA, 0)}, salida="Value", operation="DISTANCE")
    dentro = n.tramo(r, 0.338, 0.342, 1.0, 0.0)
    tacos = 1.0
    for eje in (n.cuenta("ADD", x, y), n.cuenta("SUBTRACT", x, y)):
        tacos = n.cuenta("MULTIPLY", tacos, n.tramo(n.cuenta("PINGPONG", eje, 0.032), 0.006, 0.010))
    borde = n.cuenta("MULTIPLY", n.tramo(r, 0.283, 0.287, 1.0, 0.0), tacos)
    aro = n.cuenta("MULTIPLY", n.tramo(r, 0.294, 0.298), n.tramo(r, 0.328, 0.332, 1.0, 0.0))
    alto = n.cuenta("ADD", borde, aro)
    return dentro, n.tramo(alto, 0, 1, 0.008, 0.045), n.tramo(alto, 0, 1, 0.12, 0.85)


def _rejilla(n, x, y):
    """El canal de desagüe, con su reja de barrotes."""
    lado = n.cuenta("ABSOLUTE", n.cuenta("SUBTRACT", x, REJILLA))
    dentro = n.tramo(lado, 0.118, 0.122, 1.0, 0.0)
    marco = n.tramo(lado, 0.093, 0.097)
    barrote = n.tramo(n.cuenta("PINGPONG", y, 0.02), 0.008, 0.012)
    travesano = n.tramo(n.cuenta("PINGPONG", y, 0.5), 0.02, 0.024, 1.0, 0.0)
    hierro = n.cuenta("MAXIMUM", marco, n.cuenta("MAXIMUM", barrote, travesano))
    return dentro, n.tramo(hierro, 0, 1, 0.002, 0.04), n.tramo(hierro, 0, 1, 0.0, 0.7)


# --- el fondo ----------------------------------------------------------------------------------


def _muro_con_hueco(y, grueso, radio, centro, material, borde, lados=96):
    """Un muro de lado a lado con un hueco redondo."""
    a = np.arange(lados) / lados * 2 * np.pi
    circulo = np.stack([np.cos(a), np.sin(a)], -1)
    # Cada punto del hueco se une con el del rectángulo que tiene enfrente.
    alto = np.where(circulo[:, 1] > 0, TECHO + 0.4 - centro, centro + 0.3)
    fuera = circulo * np.minimum(PARED / np.maximum(np.abs(circulo[:, 0]), 1e-6), alto / np.maximum(np.abs(circulo[:, 1]), 1e-6))[:, None]
    capas = [(fuera, y), (circulo * radio, y), (circulo * radio, y + grueso)]
    v = np.concatenate([np.stack([p[:, 0], np.full(lados, z), centro + p[:, 1]], -1) for p, z in capas])
    i = np.arange(lados)
    j = (i + 1) % lados
    caras = [np.stack([c * lados + i, c * lados + j, (c + 1) * lados + j, (c + 1) * lados + i], -1) for c in (0, 1)]
    datos = u.malla("muro", v, np.concatenate(caras), material, borde, de_cada=np.repeat([0, 1], lados))
    u.poner(datos)


def _anillo(m):
    """El muro del fondo, con su hueco redondo y un tubo que pasa de un color al otro."""
    _muro_con_hueco(FONDO, 0.6, RADIO, CENTRO, m["hormigon oscuro"], m["chapa"])
    u.tubo(u.arco((0, FONDO - 0.09, CENTRO), RADIO + 0.17, puntos=160), 0.034, m["anillo"], cerrado=True)
    u.tubo(u.arco((0, FONDO + 0.3, CENTRO), RADIO - 0.05, puntos=160), 0.014, m["anillo tenue"], cerrado=True)
    # Un aro de acero abraza el tubo, con sus pernos.
    for r in (RADIO + 0.06, RADIO + 0.29):
        u.tubo(u.arco((0, FONDO - 0.03, CENTRO), r), 0.028, m["tubo"], cerrado=True)
    pernos = u.arco((0, FONDO - 0.05, CENTRO), RADIO + 0.42, 0, 360, 28)
    u.cajas(pernos, (0.05, 0.05, 0.05), m["tubo"])


def _tunel(m):
    """Más allá del anillo: un túnel de costillas con aros que se pierden en la niebla."""
    hasta = 25.0
    a = np.radians(np.linspace(-62, 242, 49))
    perfil = np.stack([np.cos(a), np.sin(a)], -1) * 2.25
    y = np.linspace(FONDO + 0.6, hasta, 60)
    v = np.stack([np.broadcast_to(p, (len(y), len(a))) for p in (perfil[:, 0], y[:, None], CENTRO + perfil[:, 1])], -1)
    i, j = np.meshgrid(np.arange(len(y) - 1), np.arange(len(a) - 1), indexing="ij")
    k = i * len(a) + j
    u.poner(u.malla("tunel", v.reshape(-1, 3), np.stack([k, k + 1, k + len(a) + 1, k + len(a)], -1).reshape(-1, 4), m["chapa"], suave=True))
    for y in np.arange(FONDO + 1.4, hasta, 1.15):
        u.tubo(u.arco((0, y, CENTRO), 2.17, -62, 242, 64), 0.05, m["tubo"], lados=6)
    for y, color, luz in ((9.9, CIAN, 9), (12.6, MAGENTA, 8), (15.8, CIAN, 5), (19.4, MAGENTA, 4)):
        u.tubo(u.arco((0, y, CENTRO), RADIO, -62, 242, 80), 0.028, u.luminoso("aro", color, luz), lados=8)
    for lado in (-1, 1):
        for z in (0.9, 2.9):
            u.tubo(u.recta((lado * 1.98, FONDO + 0.6, z), (lado * 1.98, hasta, z)), 0.05, m["tubo"], lados=6)
    for y, color, luz in ((hasta - 0.1, (0.34, 0.42, 1), 0.60), (17.5, (0.30, 0.22, 1), 0.10), (13.8, (0.42, 0.18, 1), 0.07), (10.8, (0.55, 0.16, 0.9), 0.045)):
        _niebla((0, y, CENTRO - 0.4), 2.3, 2.2, color, luz)


def _niebla(centro, ancho, alto, color, luz):
    """Un velo de luz de cara a la cámara, más denso en medio."""
    n = u.Nodos("niebla")
    n.material.cycles.emission_sampling = "NONE"
    lugar = n("VectorMath", {0: n("VectorMath", {0: n.lugar(), 1: centro}, operation="SUBTRACT"), 1: (1 / ancho, 0, 1 / alto)}, operation="MULTIPLY")
    lejos = n("VectorMath", {0: lugar}, salida="Value", operation="LENGTH")
    grumos = n.tramo(n.ruido(n.lugar(), 0.9, 4), 0.3, 0.7, 0.7, 1.2)
    fuerza = n.cuenta("MULTIPLY", n.cuenta("MULTIPLY", n.tramo(lejos, 0.0, 1.0, 1.0, 0.0), grumos), luz)
    fuerza = n.cuenta("MULTIPLY", fuerza, n("LightPath", salida="Is Camera Ray"))
    n.superficie(n("AddShader", {0: n("Emission", {"Color": color, "Strength": fuerza}), 1: n("BsdfTransparent")}))
    x, y, z = centro
    v = [(x - ancho, y, z - alto), (x + ancho, y, z - alto), (x + ancho, y, z + alto), (x - ancho, y, z + alto)]
    u.poner(u.malla("niebla", v, [(0, 1, 2, 3)], n.material))


# --- las paredes -------------------------------------------------------------------------------


def _en(lado, y, z, fuera=0.0):
    """Un punto de una pared, separado de ella `fuera` metros."""
    return np.array([lado * (PARED - fuera), y, z])


def _pared(lado, m):
    """Hormigón, zócalo, tuberías, conductos y los tubos de neón que llevan la vista hasta el anillo."""
    color = "magenta" if lado < 0 else "cian"
    u.caja((lado * (PARED + 0.15), MEDIO, TECHO / 2 + 0.2), (0.3, LARGO, TECHO + 0.4), m["hormigon"])
    u.caja(_en(lado, MEDIO, 0.09, 0.05), (0.10, LARGO, 0.18), m["hormigon oscuro"], bisel=0.02)
    for z, r, material in ((3.52, 0.075, "tubo"), (3.74, 0.045, "oxido"), (4.02, 0.03, "goma"), (4.10, 0.03, "goma")):
        u.tubo(u.recta(_en(lado, FRENTE, z, 0.14), _en(lado, FONDO, z, 0.14)), r, m[material])
    abrazaderas = [_en(lado, y, 3.68, 0.08) for y in np.arange(FRENTE + 0.7, FONDO, 1.5)]
    u.cajas(abrazaderas, (0.16, 0.05, 0.75), m["negro"])
    # Bajan junto a los pilares y se meten en el suelo.
    for y, r in ((3.28, 0.06), (3.47, 0.035), (-3.35, 0.06), (-3.55, 0.045)):
        recorrido = [_en(lado, y, 0, 0.11), _en(lado, y, 3.9, 0.11), _en(lado, y + 0.35, 4.4, 0.11), _en(lado, y + 0.35, 5.6, 0.11)]
        u.tubo(u.redondear(recorrido, 0.18), r, m["tubo" if r > 0.05 else "goma"])
        u.cajas([_en(lado, y, z, 0.08) for z in (0.6, 1.9, 3.1)], (0.16, 3 * r, 0.05), m["negro"])
    for y in (2.35, -2.35, 5.6, -6.2):
        u.caja(_en(lado, y, TECHO / 2, 0.07), (0.14, 0.42, TECHO), m["hormigon oscuro"], bisel=0.015)
    for a, b in ((2.75, FONDO - 0.15), (-2.75, FRENTE + 0.4)):
        for z, brillo in ((2.30, color), (2.46, f"{color} tenue")):
            u.tubo(u.recta(_en(lado, a, z, 0.17), _en(lado, b, z, 0.17)), TUBO, m[brillo])
    _maquina(lado, 4.6, 2.95, m)
    _maquina(lado, -4.75, 2.85, m)
    _armario(lado, 6.5 if lado < 0 else -5.6, m)
    _persiana_de_aire(lado, -4.6 if lado < 0 else 4.5, 1.25, m)


def _maquina(lado, y, z, m):
    """Un aparato de aire acondicionado, con su ventilador y sus soportes."""
    u.caja(_en(lado, y, z, 0.27), (0.38, 0.92, 0.62), m["tubo"], bisel=0.02)
    centro = _en(lado, y + 0.14, z, 0.47)
    aro = u.torno([(0.25, 0), (0.25, 0.03), (0.21, 0.03), (0.21, 0.0), (0.0, 0.0)], m["negro"], 28, tapas=False)
    u.poner(aro, centro, (0, -90 * lado, 0))
    for r in (0.07, 0.12, 0.17):
        giro = np.linspace(0, 2 * np.pi, 28, endpoint=False)
        u.tubo(centro + np.stack([np.full(28, -lado * 0.03), r * np.cos(giro), r * np.sin(giro)], -1), 0.006, m["tubo"], 5, cerrado=True)
    u.cajas([_en(lado, y + s * 0.34, z - 0.36, 0.22) for s in (-1, 1)], (0.42, 0.04, 0.05), m["negro"])
    u.tubo(u.redondear([_en(lado, y - 0.3, z - 0.3, 0.2), _en(lado, y - 0.3, z - 0.75, 0.1), _en(lado, y - 0.3, 0.1, 0.08)], 0.1), 0.018, m["goma"], 6)


def _armario(lado, y, m):
    """El cuadro eléctrico, con sus pilotos."""
    u.caja(_en(lado, y, 1.35, 0.13), (0.26, 0.66, 1.15), m["chapa"], bisel=0.02)
    u.caja(_en(lado, y, 1.35, 0.265), (0.02, 0.56, 1.03), m["tubo"], bisel=0.01)
    u.cajas([_en(lado, y - 0.18 + 0.09 * k, 1.74, 0.28) for k in range(2)], (0.012, 0.03, 0.03), m["ambar"])
    for d in (-0.2, 0.0, 0.2):
        u.tubo(u.redondear([_en(lado, y + d, 1.9, 0.1), _en(lado, y + d, 2.7, 0.1), _en(lado, y + d * 0.4, 3.45, 0.12)], 0.2), 0.02, m["goma"], 6)


def _persiana_de_aire(lado, y, z, m):
    """Una rejilla de ventilación con luz detrás: el único punto cálido de cada lado."""
    ancho, alto = 1.05, 0.8
    u.caja(_en(lado, y, z, 0.01), (0.02, ancho, alto), u.luminoso("sala de máquinas", AMBAR, 0.9))
    for s in (-1, 1):
        u.caja(_en(lado, y + s * ancho / 2, z, 0.06), (0.12, 0.06, alto + 0.06), m["chapa"])
        u.caja(_en(lado, y, z + s * alto / 2, 0.06), (0.12, ancho + 0.06, 0.06), m["chapa"])
    for k in np.arange(-0.34, 0.36, 0.095):
        u.caja(_en(lado, y, z + k, 0.065), (0.10, ancho, 0.012), m["chapa"], (0, 38 * lado, 0))


def _ondular(lado, largo, alto, desde, fuera, perfil, material, de_pie):
    """Una chapa ondulada pegada a la pared. `de_pie`: las ondas van de arriba abajo."""
    t = np.arange(0, (largo if de_pie else alto) + 1e-6, 0.0125)
    sale = fuera + perfil(t)
    if de_pie:
        filas = [np.stack([lado * (PARED - sale), t - largo / 2, np.full_like(t, z)], -1) for z in (desde, desde + alto)]
    else:
        filas = [np.stack([lado * (PARED - sale), np.full_like(t, y), desde + t], -1) for y in (-largo / 2, largo / 2)]
    i, m = np.arange(len(t) - 1), len(t)
    u.poner(u.malla("onda", np.concatenate(filas), np.stack([i, i + 1, i + m + 1, i + m], -1), material))


def _puerta(m):
    """A la izquierda, un portón de lamas con luz detrás, enmarcado en magenta."""
    lado, ancho, alto = -1, 1.72, 2.72
    n = u.Nodos("detras de las lamas")
    z = n("SeparateXYZ", {"Vector": n.lugar()}, salida="Z")
    color = n.mezclar(n.tramo(z, 0.2, alto), VIOLETA, (1, 0.07, 0.55))
    luz = n.superficie(n("Emission", {"Color": color, "Strength": n.tramo(z, 0, alto, 0.7, 1.5)}))
    u.caja(_en(lado, 0, alto / 2, 0.01), (0.02, ancho, alto), luz)
    for z in np.arange(0.09, alto, 0.17):
        u.caja(_en(lado, 0, z, 0.06), (0.012, ancho, 0.15), m["chapa"], (0, 16, 0))
    for s in (-1, 1):
        u.caja(_en(lado, s * (ancho / 2 + 0.05), alto / 2, 0.07), (0.14, 0.10, alto), m["tubo"], bisel=0.012)
    u.caja(_en(lado, 0, alto + 0.16, 0.16), (0.32, ancho + 0.2, 0.34), m["chapa"], bisel=0.02)
    for d, r, color in ((1.08, 0.026, "magenta"), (1.24, 0.014, "magenta tenue")):
        techo = alto + 0.42 + (d - 1.08)
        u.tubo(u.redondear([_en(lado, -d, 0.12, 0.2), _en(lado, -d, techo, 0.2), _en(lado, d, techo, 0.2), _en(lado, d, 0.12, 0.2)], 0.16), r, m[color])


def _arcos(m):
    """A la derecha, tres arcos cian sobre chapa ondulada."""
    lado = 1
    _ondular(lado, 4.2, 3.3, 0.12, 0.02, lambda t: 0.035 * np.clip(1.5 * np.sin(2 * np.pi * t / 0.18), -1, 1) + 0.035, m["chapa"], True)
    for ancho, techo, r, color in ((0.72, 2.45, 0.024, "cian"), (1.08, 2.85, 0.024, "cian"), (1.44, 3.25, 0.014, "cian tenue")):
        a = np.linspace(0, np.pi, 40)
        curva = [_en(lado, ancho * np.cos(t), techo - ancho + ancho * np.sin(t), 0.2) for t in a]
        u.tubo([_en(lado, ancho, 0.12, 0.2), *curva, _en(lado, -ancho, 0.12, 0.2)], r, m[color])
        for t in (0.25, 0.75):
            u.cajas([_en(lado, s * ancho, (techo - ancho) * t * 1.6, 0.13) for s in (-1, 1)], (0.14, 0.05, 0.03), m["negro"])


# --- enfrente ----------------------------------------------------------------------------------


def _ventilador(m):
    """El otro extremo: un extractor enorme a contraluz, entre dos tubos."""
    y, z, radio = FRENTE, 2.35, 1.55
    n = u.Nodos("detras")
    d = n("VectorMath", {0: n.lugar(), 1: (0.5, y - 1.2, z + 0.4)}, salida="Value", operation="DISTANCE")
    luz = n("Emission", {"Color": n.mezclar(n.tramo(d, 0, 2.2), (0.40, 0.62, 1), (0.34, 0.10, 0.95)), "Strength": n.tramo(d, 0.0, 2.3, 1.25, 0.28)})
    u.poner(u.malla("detras", [(-3, y - 1.2, 0), (3, y - 1.2, 0), (3, y - 1.2, 5), (-3, y - 1.2, 5)], [(0, 1, 2, 3)], n.superficie(luz)))
    # El mismo muro que el del anillo, mirando hacia el otro lado.
    antes = set(_objetos())
    _muro_con_hueco(0, 0.5, radio, z, m["hormigon oscuro"], m["chapa"])
    for objeto in set(_objetos()) - antes:
        objeto.rotation_euler.z, objeto.location.y = np.pi, y
    aspas = 6
    for k in range(aspas):
        a = np.linspace(0, 1, 9)
        r = 0.22 + a * (radio - 0.30)
        giro = np.radians(360 / aspas * k + 14)
        medio = np.radians(17 + 7 * a)
        borde = [np.stack([r * np.cos(giro + s * medio), y - 0.3 + s * 0.10 * (1 - 0.4 * a), z + r * np.sin(giro + s * medio)], -1) for s in (-1, 1)]
        i = np.arange(8)
        u.poner(u.malla("aspa", np.concatenate(borde), np.stack([i, i + 1, i + 10, i + 9], -1), m["chapa"]))
    u.poner(u.torno([(0.0, 0.16), (0.2, 0.14), (0.26, 0.0), (0.26, -0.3), (0.0, -0.3)], m["tubo"], 24, tapas=False), (0, y - 0.15, z), (-90, 0, 0))
    for r in (0.62, 1.02, radio + 0.08):
        u.tubo(u.arco((0, y + 0.06, z), r), 0.02 if r < radio else 0.05, m["tubo"], cerrado=True)
    for a in np.radians(np.arange(0, 180, 45)):
        u.tubo(u.recta((-radio * np.cos(a), y + 0.05, z - radio * np.sin(a)), (radio * np.cos(a), y + 0.05, z + radio * np.sin(a))), 0.018, m["tubo"], 6)
    for lado, color in ((-1, "magenta"), (1, "cian")):
        for x, r, brillo in ((2.05, 0.026, color), (2.25, 0.014, f"{color} tenue")):
            u.tubo(u.recta((lado * x, y + 0.12, 0.25), (lado * x, y + 0.12, 4.5)), r, m[brillo])
    u.tubo(u.redondear([(-PARED, y + 0.16, 4.75), (PARED, y + 0.16, 4.75)], 0.1), 0.09, m["tubo"])


def _objetos():
    return bpy.context.scene.objects


def _altura(m):
    """Lo que cruza de lado a lado: vigas, conductos y cables."""
    for y in (-6.4, -2.9, 2.9, 5.9):
        u.caja((0, y, 5.25), (2 * PARED, 0.24, 0.06), m["chapa"])
        u.caja((0, y, 5.05), (2 * PARED, 0.05, 0.4), m["chapa"])
        u.caja((0, y, 4.85), (2 * PARED, 0.24, 0.06), m["chapa"])
    for y, z, r in ((6.7, 4.75, 0.17), (6.3, 4.65, 0.07), (-7.6, 4.8, 0.17), (4.1, 5.05, 0.09)):
        u.tubo(u.recta((-PARED, y, z), (PARED, y, z)), r, m["tubo"])
    azar = np.random.default_rng(5)
    for y in (6.9, 5.2, 4.6, 3.4, -3.6, -5.1, -5.9, -7.9):
        a, b = _en(-1, y, azar.uniform(4.2, 5.2)), _en(1, y + azar.uniform(-1.1, 1.1), azar.uniform(4.2, 5.2))
        u.cable(a, b, azar.uniform(0.15, 0.6), 0.014, m["goma"])


def _trastos(m):
    """Cajas, bidones y bolsas junto a las paredes."""
    for centro, medidas, giro, material in (
        ((-2.28, 5.2, 0.31), (0.62, 0.72, 0.62), 8, "oxido"), ((-2.32, 5.15, 0.80), (0.46, 0.5, 0.36), -14, "chapa"),
        ((-2.3, 6.2, 0.22), (0.6, 0.6, 0.44), 20, "madera"), ((2.3, -5.3, 0.33), (0.66, 0.8, 0.66), -6, "chapa"),
        ((2.34, -4.35, 0.2), (0.5, 0.6, 0.4), 12, "madera"), ((2.3, -5.25, 0.84), (0.5, 0.5, 0.36), 16, "oxido"),
    ):
        u.caja(centro, medidas, m[material], giro, bisel=0.02)
        largo, ancho, alto = medidas
        u.caja(centro, (largo + 0.02, ancho + 0.02, 0.05), m["negro"], giro)
    bidon = [(0.0, 0.0), (0.29, 0.0), (0.3, 0.02), (0.285, 0.05), (0.285, 0.29), (0.3, 0.31), (0.285, 0.33), (0.285, 0.57), (0.3, 0.59), (0.285, 0.61), (0.285, 0.85), (0.3, 0.88), (0.27, 0.88), (0.27, 0.86), (0.0, 0.86)]
    for x, y, material in ((2.36, 5.5, "oxido"), (2.38, 6.2, "chapa"), (-2.36, -5.9, "chapa"), (-2.3, -6.6, "oxido")):
        u.poner(u.torno(bidon, m[material], 28, tapas=False), (x, y, 0))


def _luces(m):
    """La blanca del frente y dos de color a la espalda, cada una con la lente que se ve; y la noche."""
    marca = np.array([0, 0, 1.6])
    for lugar, medidas, llega, color, abre in (
        ((1.3, -4.1, 5.15), (0.62, 0.36), 2.9, NEUTRO, 40),
        ((-2.4, 2.7, 3.95), (0.24, 0.24), 1.7, MAGENTA, 34),
        ((2.4, 2.7, 3.95), (0.24, 0.24), 1.7, CIAN, 34),
    ):
        lugar = np.array(lugar)
        lejos = np.linalg.norm(marca - lugar)
        lente = u.luminoso("lente", color, llega * lejos**2 / (medidas[0] * medidas[1]), alumbra=0)
        x, y = np.array(medidas) / 2
        cara = u.malla("lente", [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)], [(0, 1, 2, 3)], lente)
        u.apuntar(u.poner(cara), lugar, marca)
        atras = lugar + (lugar - marca) / lejos * 0.05
        u.apuntar(u.caja((0, 0, 0), (medidas[0] + 0.08, medidas[1] + 0.08, 0.08), m["negro"]), atras, marca)
        u.foco(lugar, (0, 0, 1.0), llega, color, abre, min(medidas) / 2, borde=0.7)
    _noche()


def _noche():
    """El resplandor de la ciudad en las nubes, para que nada sea un agujero negro."""
    u.cielo((0.05, 0.032, 0.12))
    u.panel((0, 0, 9), (0, 0, 2), (5, 15), 0.32, (0.40, 0.34, 1))
    n = u.Nodos("nubes")
    n.material.cycles.emission_sampling = "NONE"
    nubes = n.tramo(n.ruido(n.lugar(), 0.11, 5, 0.6, Distortion=0.6), 0.36, 0.7)
    n.superficie(n("Emission", {"Color": n.mezclar(nubes, (0.012, 0.008, 0.045), (0.105, 0.042, 0.145))}))
    u.poner(u.malla("nubes", [(-40, -40, 14), (40, -40, 14), (40, 40, 14), (-40, 40, 14)], [(0, 1, 2, 3)], n.material))
