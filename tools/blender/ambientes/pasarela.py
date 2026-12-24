"""La pasarela: un portal de luz al fondo, líneas que fugan hacia él, público a los lados y fotógrafos enfrente.

Lo que dibuja la perspectiva (paredes, techo y portal) está justo en la caja en la que el visor proyecta el
fondo: así sus líneas siguen rectas desde cualquier sitio. Lo de detrás solo se ve a través de ella.
"""

import numpy as np

from . import publico, utileria as u
from .publico import Persona

MEDIO = 1.3  # del eje al borde iluminado
LADO = 2.3  # del eje a los pies del público: ahí pone el visor la pared
FONDO, FRENTE, TECHO = 14.0, -10.5, 5.0
PUERTA = 1.7, 4.5  # medio ancho y alto del portal
FILAS, ENTRE_FILAS, ESCALON = 4, 0.8, 0.28

BLANCO, FRIO, CALIDO = (0.93, 0.97, 1), (0.8, 0.9, 1), (1, 0.8, 0.62)
CUELLOS = (-50, -22, 22, 50)  # hacia dónde pueden mirar: todos siguen al avatar


def montar():
    """Construye el plató. Devuelve el suelo y el material con el que se ve cuánto brilla."""
    suelo = _suelo()
    _portal()
    _lineas()
    for lado in (-1, 1):
        _grada(lado)
        _focos_del_lado(lado)
    _publico()
    _fotografos()
    _luces()
    return suelo


def _suelo():
    """Negro y pulido, en losas grandes. El reflejo lo pone el visor."""
    n = u.Nodos("suelo")
    lugar = n.lugar()
    mancha = n.ruido(lugar, 0.6)
    color = n.mezclar(mancha, (0.010, 0.011, 0.013), (0.022, 0.023, 0.026))
    mate = n.superficie(n("BsdfDiffuse", {"Color": color}))

    n = u.Nodos("brillo del suelo")
    lugar = n.lugar()
    # Juntas de las losas, y lo que dejan los zapatos: zonas algo más apagadas.
    x, y, _ = (n("SeparateXYZ", {"Vector": lugar}, salida=k) for k in range(3))
    junta = None
    for eje, paso, corrido in ((x, 1.3, 0.0), (y, 1.95, 0.6)):
        resto = n.cuenta("PINGPONG", n.cuenta("ADD", eje, corrido), paso / 2)
        linea = n.tramo(resto, 0.0015, 0.004)
        junta = linea if junta is None else n.cuenta("MULTIPLY", junta, linea)
    pisadas = n.tramo(n.ruido(lugar, 1.7, 6, 0.62), 0.42, 0.68, 1.0, 0.8)
    rayas = n.tramo(n.ruido(n.estirar(lugar, 60, 2.2, 1), 1.0, 3), 0.6, 0.74, 1.0, 0.9)
    pulido = n.cuenta("MULTIPLY", n.cuenta("MULTIPLY", pisadas, rayas), n.cuenta("MAXIMUM", junta, 0.25))
    brillo = n.superficie(n("Emission", {"Color": 1, "Strength": pulido}))

    objeto = u.poner(u.malla("suelo", [(-9, -16, 0), (9, -16, 0), (9, 16, 0), (-9, 16, 0)], [(0, 1, 2, 3)], mate))
    return objeto, brillo


def _portal():
    """Un túnel blanco con marcos de luz que se alejan: por ahí acaba de salir."""
    ancho, alto = PUERTA
    a, b = FONDO + 0.02, FONDO + 7.0
    x, z = ancho, alto
    v = [(-x, a, 0), (x, a, 0), (x, a, z), (-x, a, z), (-x, b, 0), (x, b, 0), (x, b, z), (-x, b, z)]
    # Al fondo, una luz grande y suave, más viva detrás del avatar: parece niebla iluminada.
    n = u.Nodos("claridad")
    lejos = n("VectorMath", {0: n.lugar(), 1: (0, b, 1.2)}, salida="Value", operation="DISTANCE")
    claridad = n.superficie(n("Emission", {"Color": BLANCO, "Strength": n.tramo(lejos, 0.2, 3.7, 0.95, 0.5)}))
    caras = (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)
    lacado, paredes = u.pintura("suelo del tunel", 0.8, 0.22), u.pintura("tunel", 0.42, 0.8, brillo=0.2)
    u.poner(u.malla("tunel", v, caras, lacado, paredes, claridad, de_cada=(0, 1, 1, 1, 2)))
    marco = u.luminoso("marco", BLANCO, 3.6)
    for y, ancha in ((a, 0.11), (FONDO + 2.0, 0.08), (FONDO + 4.4, 0.08)):
        _marco(y, ancho - ancha / 2, alto - ancha / 2, ancha, marco)
    pared = u.pintura("pared", (0.05, 0.052, 0.058), 0.5)
    for lado in (-1, 1):
        u.caja((lado * (ancho + 9) / 2, FONDO + 0.1, 3.2), (9 - ancho, 0.2, 6.4), pared)
    u.caja((0, FONDO + 0.1, (alto + 6.4) / 2), (2 * ancho, 0.2, 6.4 - alto), pared)


def _marco(y, x, z, grueso, material):
    for lado in (-1, 1):
        u.caja((lado * x, y, z / 2), (grueso, grueso, z), material)
    u.caja((0, y, z), (2 * x + grueso, grueso, grueso), material)


def _lineas():
    """Las del techo, que bajan por las dos paredes del fondo, y los bordes de la pasarela."""
    linea = u.luminoso("linea", BLANCO, 5.0, alumbra=12.0)
    largo, medio = FONDO + 13.8, (FONDO - 13.8) / 2
    for x in (-1.98, -0.62, 0.62, 1.98):
        u.caja((x, medio, TECHO), (0.07, largo, 0.03), linea)
        # Las de fuera llegan al suelo junto al portal; las de dentro mueren en su dintel.
        baja = 0 if abs(x) > 1 else PUERTA[1]
        u.caja((x, FONDO - 0.02, (TECHO + baja) / 2), (0.07, 0.03, TECHO - baja), linea)
        u.caja((x, -13.8, (TECHO + 4) / 2), (0.07, 0.03, TECHO - 4), linea)
    borde = u.luminoso("borde", BLANCO, 5.0, alumbra=20.0)
    for x in (-MEDIO, MEDIO):
        u.caja((x, (FONDO - 9.6) / 2, 0.002), (0.03, FONDO + 9.6, 0.008), borde)
    u.caja((0, -9.6, 0.002), (2 * MEDIO + 0.03, 0.03, 0.008), borde)
    negro = u.pintura("techo", 0.012, 0.8)
    u.caja((0, 0, TECHO + 1.4), (18, 32, 0.2), negro)
    u.caja((0, -14.2, 3.2), (18, 0.2, 6.4), u.pintura("pared del frente", (0.045, 0.048, 0.055), 0.7))


def _grada(lado):
    """Los escalones, los bancos y, detrás, la cortina con su línea de luz."""
    alfombra = u.pintura("alfombra", 0.018, 0.95, brillo=0.1)
    banco = u.pintura("banco", 0.16, 0.6)
    largo, medio = 22.4, 2.2
    for fila in range(FILAS):
        x = LADO + 0.42 + ENTRE_FILAS * fila
        if fila:
            u.caja((lado * (x + 0.02), medio, ESCALON * fila / 2), (ENTRE_FILAS, largo, ESCALON * fila), alfombra)
        u.caja((lado * (x + 0.05), medio, ESCALON * fila + 0.22), (0.36, largo, 0.44), banco, bisel=0.02)
    y = np.linspace(-14, 14.2, 900)
    x = 6.25 + 0.09 * np.sin(y * 17) + 0.05 * np.sin(y * 9.1 + 1) + 0.03 * np.sin(y * 31)
    v = np.concatenate([np.stack([lado * x, y, np.full_like(y, z)], -1) for z in (0, 6.4)])
    i, m = np.arange(len(y) - 1), len(y)
    tela = u.pintura("cortina", (0.075, 0.08, 0.095), 0.9)
    u.poner(u.malla("cortina", v, np.stack([i, i + 1, i + m + 1, i + m], -1), tela, suave=True))
    # Bien por encima de la cabeza del avatar cuando se le ve de lado.
    u.caja((lado * 6.0, 0, 3.7), (0.05, 28, 0.05), u.luminoso("cornisa", FRIO, 9.0, alumbra=30.0))


def _estructura(a, b, material, canto=0.26):
    """Una viga de celosía como las que sostienen los focos."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    largo = np.linalg.norm(b - a)
    avance = (b - a) / largo
    lado = np.cross(avance, (0, 0, 1)) * canto / 2
    arriba = np.array([0, 0, canto / 2])
    esquinas = [-lado - arriba, lado - arriba, lado + arriba, -lado + arriba]
    for e in esquinas:
        u.tubo(u.recta(a + e, b + e), 0.022, material, lados=8)
    pasos = int(largo / 0.42)
    for e, f in zip(esquinas, esquinas[1:] + esquinas[:1]):
        # En zigzag de un larguero al otro.
        puntos = [a + avance * largo * k / pasos + (e if k % 2 else f) for k in range(pasos + 1)]
        u.tubo(puntos, 0.010, material, lados=5)


def _proyector(lugar, hacia, radio, material, cuerpo):
    """La carcasa de un foco con su lente encendida."""
    perfil = np.array([(0.0, 0.42), (0.5, 0.42), (0.85, 0.36), (1.0, 0.3), (1.0, 0.02), (1.12, 0.0), (1.12, -0.05), (1.0, -0.05)])
    caja = u.torno(perfil * (radio, radio / 0.1), cuerpo, 20, tapas=False)
    lente = u.torno(np.array([(0.0, 0.0), (radio * 0.96, 0.0)]) - (0, 0.045 * radio / 0.1), material, 24, tapas=False)
    for pieza in (caja, lente):
        u.apuntar(u.poner(pieza), lugar, hacia)


def _focos_del_lado(lado):
    """La fila de focos sobre el público, cruzados hacia la pasarela, y el rastro que dejan en el aire."""
    acero, negro = u.pintura("acero", 0.10, 0.45, 0.8), u.pintura("carcasa", 0.015, 0.5)
    lente, rastro = u.luminoso("lente", BLANCO, 22, alumbra=0), u.neblina("rastro", FRIO, 0.7)
    x, z = lado * 4.7, 4.55
    _estructura((x, -9.5, z), (x, FONDO - 0.3, z), acero)
    for i, y in enumerate(np.arange(-8.4, FONDO - 0.6, 1.4)):
        aqui = (x, y, z - 0.42)
        hacia = (-lado * 0.5, y + (0.9 if i % 2 else -0.9), 0)
        u.caja((x, y, z - 0.24), (0.05, 0.05, 0.28), negro)
        _proyector(aqui, hacia, 0.085, lente, negro)
        # Solo hacia los extremos: a los lados del avatar taparía al público con un velo gris.
        if abs(y) > 8:
            u.haz(aqui, hacia, 0.08, 9, 5.2, rastro)


def _gente():
    r = lambda asia, europa, africa: {"asian": asia, "caucasian": europa, "african": africa}  # noqa: E731

    def cuerpo(sexo, edad, peso, alto, raza):
        return {"gender": sexo, "age": edad, "muscle": 0.5, "weight": peso, "height": alto, "proportions": 0.6, "race": raza}

    europea, asiatica, africana = r(0.1, 0.9, 0), r(0.9, 0.1, 0), r(0, 0.15, 0.85)
    return [
        Persona(cuerpo(0, 0.45, 0.4, 0.55, europea), "cruzado", "melena", "corta", True, True),
        Persona(cuerpo(1, 0.5, 0.5, 0.5, europea), "atento", "corto", holgura=1.2),
        Persona(cuerpo(0, 0.5, 0.45, 0.5, asiatica), "cruzado", "melena", holgura=1.5),
        Persona(cuerpo(1, 0.6, 0.6, 0.55, africana), "inclinado", "nada", abierta=False, gafas=True),
        Persona(cuerpo(0, 0.6, 0.55, 0.45, africana), "recostado", "volumen"),
        Persona(cuerpo(1, 0.45, 0.35, 0.6, asiatica), "recostado", "corto", holgura=1.7),
        Persona(cuerpo(0, 0.7, 0.5, 0.5, europea), "atento", "mono", abierta=False, holgura=1.4),
        Persona(cuerpo(1, 0.7, 0.55, 0.55, europea), "cruzado", "gorro", gafas=True, holgura=1.4),
        Persona(cuerpo(0, 0.45, 0.4, 0.5, europea), "graba", "volumen", abierta=False),
        Persona(cuerpo(1, 0.5, 0.45, 0.55, africana), "mira el móvil", "corto"),
    ]


ROPA = np.array([
    (0.012, 0.012, 0.014), (0.012, 0.012, 0.014), (0.02, 0.024, 0.036), (0.05, 0.05, 0.055), (0.03, 0.02, 0.018),
    (0.16, 0.10, 0.055), (0.42, 0.40, 0.37), (0.20, 0.018, 0.022), (0.05, 0.065, 0.05), (0.11, 0.11, 0.125),
])
CUANTA = np.array([4, 4, 3, 3, 2, 1.2, 1.2, 0.5, 1, 2])
PIELES = np.array([(0.50, 0.31, 0.22), (0.40, 0.23, 0.155), (0.22, 0.115, 0.07), (0.09, 0.045, 0.028)])
PELOS = np.array([(0.012, 0.009, 0.008), (0.03, 0.017, 0.010), (0.10, 0.055, 0.025), (0.26, 0.17, 0.08), (0.22, 0.22, 0.23)])


def _tenir(objeto, persona, azar):
    """Colores al azar: así una misma malla parece otra persona."""
    africana = persona.macros["race"]["african"] > 0.5
    clara = 0.0 if africana else 0.75
    colores = {
        "piel": PIELES[azar.integers(2, 4) if africana else azar.integers(0, 2)],
        "pelo": PELOS[azar.integers(0, 2) if africana or azar.random() > clara else azar.integers(0, 5)],
        "torso": ROPA[azar.choice(len(ROPA), p=CUANTA / CUANTA.sum())],
        "piernas": ROPA[azar.integers(0, 5)],
        "camisa": ROPA[azar.choice([0, 0, 6, 6, 9])],
        "zapatos": ROPA[azar.choice([0, 0, 0, 6])],
    }
    for nombre, color in colores.items():
        objeto[nombre] = (color * azar.uniform(0.8, 1.25)).tolist()


def _publico():
    azar = np.random.default_rng(11)
    gente = _gente()
    mallas = list(publico.formas(gente, CUELLOS))
    # Los del móvil, los justos: una pantalla por cada diez personas.
    peso = np.array([1, 1, 1, 1, 1, 1, 1, 1, 0.55, 0.45])
    antes = -1
    for lado in (-1, 1):
        for fila in range(FILAS):
            for y in np.arange(-8.5, 13.0, 0.6) + azar.uniform(0, 0.3):
                if azar.random() < 0.05:
                    continue
                x = LADO + 0.42 + ENTRE_FILAS * fila + azar.normal(0, 0.03)
                y += azar.normal(0, 0.05)
                suyo = peso * (np.arange(len(gente)) != antes)
                antes = azar.choice(len(gente), p=suyo / suyo.sum())
                vuelve = lado * np.degrees(np.arctan2(y, x)) + azar.normal(0, 8)
                cual = int(np.abs(np.array(CUELLOS) - 0.85 * vuelve).argmin())
                giro = -90 * lado + 0.15 * np.clip(vuelve, -60, 60)
                lugar = (lado * x, y, ESCALON * fila)
                objeto = u.poner(mallas[antes][cual], lugar, giro, azar.uniform(0.96, 1.05))
                _tenir(objeto, gente[antes], azar)


def _fotografos():
    """Tres filas de cámaras frente al portal, con sus focos de trabajo encima."""
    azar = np.random.default_rng(4)
    r = {"asian": 0.2, "caucasian": 0.6, "african": 0.2}
    cuerpo = lambda sexo, peso, alto: {  # noqa: E731
        "gender": sexo, "age": 0.55, "muscle": 0.5, "weight": peso, "height": alto, "proportions": 0.5, "race": r,
    }
    gente = [
        Persona(cuerpo(1, 0.55, 0.5), "dispara", "corto", abierta=False, holgura=1.2),
        Persona(cuerpo(0, 0.5, 0.5), "dispara", "mono", abierta=False),
        Persona(cuerpo(1, 0.6, 0.55), "dispara", "gorro", abierta=False, holgura=1.4),
        Persona(cuerpo(0, 0.45, 0.45), "dispara sentado", "volumen", abierta=False),
        Persona(cuerpo(1, 0.5, 0.6), "espera", "corto", holgura=1.3),
    ]
    mallas = list(publico.formas(gente, (-12, 12)))
    tarima = u.pintura("tarima", 0.03, 0.8)
    for fila, (y, z) in enumerate(((-10.9, 0.0), (-11.7, 0.42), (-12.5, 0.9))):
        if fila:
            u.caja((0, y - 0.1, z / 2), (7.2, 0.8, z), tarima)
        for x in np.arange(-3.1, 3.2, 0.56) + 0.2 * (fila % 2):
            cual = 3 if fila == 0 else azar.choice([0, 1, 2, 4], p=[0.34, 0.24, 0.3, 0.12])
            giro = 180 + np.degrees(np.arctan2(x, -y)) * 0.8 + azar.normal(0, 3)
            objeto = u.poner(mallas[cual][azar.integers(2)], (x + azar.normal(0, 0.05), y, z), giro, azar.uniform(0.97, 1.04))
            _tenir(objeto, gente[cual], azar)
    acero, negro = u.pintura("acero", 0.10, 0.45, 0.8), u.pintura("carcasa", 0.015, 0.5)
    lente = u.luminoso("lente grande", BLANCO, 26, alumbra=0)
    _estructura((-5, -9.4, 4.55), (5, -9.4, 4.55), acero)
    for x in (-3.3, -2.0, -0.7, 0.7, 2.0, 3.3):
        u.caja((x, -9.4, 4.3), (0.05, 0.05, 0.3), negro)
        _proyector((x, -9.35, 4.08), (x * 0.3, 2, 0.4), 0.13, lente, negro)


def _luces():
    """Las que iluminan de verdad. La principal y los dos contraluces dan al avatar lo que se ve en su lente."""
    negro, acero = u.pintura("carcasa", 0.015, 0.5), u.pintura("acero", 0.10, 0.45, 0.8)
    marca = np.array([0, 0, 1.6])
    # Por encima de las líneas del techo, para no cortarlas.
    _estructura((-3.4, -3.6, 5.45), (3.4, -3.6, 5.45), acero)
    _estructura((-3.4, 8.4, 5.3), (3.4, 8.4, 5.3), acero)
    for lugar, radio, llega, color, abre in (
        ((2.6, -3.6, 4.9), 0.20, 2.4, BLANCO, 34),
        ((-1.3, 8.4, 4.35), 0.13, 1.6, FRIO, 30),
        ((1.3, 8.4, 4.35), 0.13, 1.6, FRIO, 30),
    ):
        lejos = np.linalg.norm(marca - lugar)
        se_ve = u.luminoso("lente viva", color, llega * lejos**2 / (np.pi * radio**2), alumbra=0)
        _proyector(lugar, marca, radio, se_ve, negro)
        u.caja((lugar[0], lugar[1], (lugar[2] + 5.4) / 2 + 0.1), (0.05, 0.05, 5.2 - lugar[2]), negro)
        u.foco(lugar, (0, 0, 1.0), llega, color, abre, radio)
    # El público recibe lo que rebota de la pasarela, y por detrás, la cornisa le recorta el pelo.
    for lado in (-1, 1):
        u.panel((lado * 0.4, 2, 4.4), (lado * 3.4, 2, 0.9), (0.8, 23), 2.2, FRIO)
    u.panel((0, -6.5, 4.4), (0, -11.6, 1.6), (6, 0.8), 3.0, FRIO)
