"""El público y los fotógrafos de la pasarela: gente distinta hecha con MakeHuman (MPFB).

Se ven desenfocados y en penumbra. Lo que importa es la silueta, la postura y que no haya dos iguales: la
ropa es el propio cuerpo, alisado y separado de la piel, y el pelo, el cuero cabelludo o el casco de
melena que trae la malla de MakeHuman. Todos miran hacia −Y hasta que se colocan.
"""

from dataclasses import dataclass, field

import numpy as np
from cuerpo import HUESOS_ANTEBRAZO, HUESOS_BRAZO, HUESOS_MANO, HUESOS_MUSLO, HUESOS_PIE, Cuerpo, Postura, giro, unidad

from .utileria import Nodos, luminoso, malla

COLUMNA = [f"spine0{i}" for i in (5, 4, 3, 2, 1)]
CUELLO = ["neck01", "neck02", "neck03", "head"]
# Lo que cambia de una persona a otra con la misma forma: su color va en cada objeto.
TINTES = {"piel": 0.5, "torso": 0.85, "camisa": 0.8, "piernas": 0.8, "zapatos": 0.35, "pelo": 0.45}
PARTES = [*TINTES, "negro", "pantalla", "destello"]


@dataclass(frozen=True)
class Gesto:
    """Una postura. Las direcciones son las del lado izquierdo y el derecho, que se escribe reflejado."""

    espalda: float  # grados que se echa hacia delante
    muslos: tuple  # hacia dónde va cada uno
    piernas: tuple
    brazos: tuple
    antebrazos: tuple
    cabeza: float = 0  # grados que la baja
    sostiene: str = ""  # lo que lleva entre las manos


ABAJO = (0, 0.05, -1)
SENTADO = ((0.10, -1, -0.03), (0.10, -1, -0.03)), ((0.02, 0.06, -1), (0.02, 0.10, -1))
CRUZADO = ((0.08, -1, -0.03), (-0.26, -0.95, 0.14)), ((0.02, 0.05, -1), (-0.12, -0.42, -0.9))
DE_PIE = ((0.05, 0, -1), (0.08, 0, -1)), ((0.04, 0.03, -1), (0.06, 0.04, -1))
GESTOS = {
    "atento": Gesto(4, *SENTADO, ((0.22, -0.22, -0.95),) * 2, ((-0.10, -0.95, -0.28),) * 2),
    "cruzado": Gesto(-3, *CRUZADO, ((0.24, -0.2, -0.95), (0.2, -0.3, -0.93)), ((-0.42, -0.88, -0.2), (-0.5, -0.8, -0.05))),
    "inclinado": Gesto(26, *SENTADO, ((0.18, -0.62, -0.77),) * 2, ((-0.42, -0.86, 0.12),) * 2, cabeza=-16),
    "recostado": Gesto(-9, *CRUZADO, ((0.42, -0.05, -0.9), (0.3, -0.25, -0.92)), ((-0.72, -0.66, -0.16), (-0.62, -0.75, -0.1))),
    "graba": Gesto(2, *SENTADO, ((0.24, -0.45, -0.86),) * 2, ((-0.34, -0.72, 0.62),) * 2, sostiene="movil"),
    "mira el móvil": Gesto(7, *CRUZADO, ((0.16, -0.2, -0.96),) * 2, ((-0.3, -0.92, 0.22),) * 2, cabeza=14, sostiene="pantalla"),
    "dispara": Gesto(5, *DE_PIE, ((0.42, -0.66, -0.62), (0.35, -0.72, -0.6)), ((-0.42, -0.3, 0.86), (-0.38, -0.34, 0.86)), cabeza=2, sostiene="camara"),
    "dispara sentado": Gesto(10, *SENTADO, ((0.38, -0.66, -0.64), (0.35, -0.7, -0.62)), ((-0.42, -0.36, 0.83),) * 2, sostiene="camara"),
    "espera": Gesto(0, *DE_PIE, ((0.18, -0.1, -0.97),) * 2, ((-0.55, -0.8, -0.12),) * 2, cabeza=5),
}


@dataclass(frozen=True)
class Persona:
    macros: dict = field(hash=False)  # las de MakeHuman
    gesto: str
    pelo: str  # corto, volumen, melena, mono, gorro o nada
    pierna: str = "larga"  # o corta: falda por la rodilla
    abierta: bool = True  # la chaqueta deja ver la camisa
    gafas: bool = False
    holgura: float = 1  # de la prenda de arriba: 1 es una chaqueta; 1.8, un abrigo ancho


def formas(gente, cabezas=(0,)):
    """Las mallas de cada persona, una por cada giro de la cabeza (en grados)."""
    materiales = _materiales()
    cuerpos = {}
    for persona in gente:
        clave = repr(sorted(persona.macros.items(), key=str))
        cuerpo = cuerpos.get(clave) or cuerpos.setdefault(clave, Cuerpo(persona.macros))
        yield [_montar(cuerpo, persona, grados, materiales) for grados in cabezas]


def _materiales():
    lista = []
    for nombre, rugosidad in TINTES.items():
        n = Nodos(nombre)
        suyo = n("Attribute", salida="Color", attribute_type="OBJECT", attribute_name=nombre)
        lista.append(n.superficie(n("BsdfPrincipled", {"Base Color": suyo, "Roughness": rugosidad})))
    n = Nodos("negro")
    lista.append(n.superficie(n("BsdfPrincipled", {"Base Color": 0.012, "Roughness": 0.35})))
    lista.append(luminoso("pantalla", (0.72, 0.86, 1), 2.6, alumbra=1.6))
    lista.append(luminoso("destello", (0.9, 0.95, 1), 14, alumbra=0))
    return lista


# --- postura -----------------------------------------------------------------------------------


def _posar(cuerpo, gesto, mira):
    """Lleva el cuerpo a la postura. Devuelve los puntos y cómo se mueve la cabeza."""
    v = cuerpo.base
    pose = Postura(cuerpo, v)
    junta = lambda nombre: cuerpo.articulacion(v, nombre)  # noqa: E731
    for hueso in COLUMNA:
        pose.girar(hueso, giro([1, 0, 0], gesto.espalda / len(COLUMNA)) @ giro([0, 0, 1], 0.25 * mira / len(COLUMNA)))
    # Compensa con el cuello lo que se inclina la espalda: la vista queda al frente.
    baja = gesto.cabeza - 0.55 * gesto.espalda
    for hueso in CUELLO:
        pose.girar(hueso, giro([1, 0, 0], baja / len(CUELLO)) @ giro([0, 0, 1], 0.75 * mira / len(CUELLO)))
    for i, (l, letra, s) in enumerate((("l", "L", 1), ("r", "R", -1))):
        hacia = lambda d: unidad(np.multiply(d, (s, 1, 1)))  # noqa: E731
        pose.apuntar(f"upperleg01.{letra}", junta(f"{l}-knee"), hacia(gesto.muslos[i]))
        pose.apuntar(f"lowerleg01.{letra}", junta(f"{l}-ankle"), hacia(gesto.piernas[i]))
        # El pie sigue plano, salvo el que queda en el aire.
        planta = giro([1, 0, 0], 28 if gesto.piernas[i][2] > -0.95 else 0)
        pose.girar(f"foot.{letra}", planta @ pose._movimiento(f"lowerleg02.{letra}")[0].T)
        pose.apuntar(f"upperarm01.{letra}", junta(f"{l}-elbow"), hacia(gesto.brazos[i]))
        pose.apuntar(f"lowerarm01.{letra}", junta(f"{l}-hand"), hacia(gesto.antebrazos[i]))
    nueva = pose.aplicar()
    nueva[:, 2] -= nueva[cuerpo.de_cuerpo, 2].min()
    return nueva


# --- ropa --------------------------------------------------------------------------------------


def _alisar(v, caras, veces):
    a = np.concatenate([caras, np.roll(caras, -1, 1)], 1).reshape(-1, 2, caras.shape[1]).transpose(0, 2, 1).reshape(-1, 2)
    a = np.concatenate([a, a[:, ::-1]])
    cuantos = np.maximum(np.bincount(a[:, 0], minlength=len(v)), 1)[:, None]
    for _ in range(veces):
        media = np.stack([np.bincount(a[:, 0], v[a[:, 1], k], len(v)) for k in range(3)], -1) / cuantos
        v = 0.4 * v + 0.6 * media
    return v


def _normales(v, caras):
    c = v[caras]
    de_cara = np.cross(c[:, 2] - c[:, 0], c[:, 3] - c[:, 1])
    suma = np.stack([np.bincount(caras.ravel(), de_cara[:, k].repeat(4), len(v)) for k in range(3)], -1)
    return suma / np.maximum(np.linalg.norm(suma, axis=1, keepdims=True), 1e-9)


def _pliegues(v, azar):
    """Ondas suaves en varias direcciones, entre −1 y 1."""
    ejes = azar.normal(size=(5, 3)) * (22, 22, 34)
    return np.sin(v @ ejes.T + azar.uniform(0, 6.3, 5)).mean(1)


def _prenda(v, caras, dentro, holgura, veces, azar, arruga=0.004):
    """La piel de una zona, alisada y separada del cuerpo."""
    suyas = caras[dentro[caras].all(1)]
    usados, suyas = np.unique(suyas, return_inverse=True)
    suyas = suyas.reshape(-1, 4)
    p = _alisar(v[usados], suyas, veces)
    p += _normales(p, suyas) * (holgura + arruga * _pliegues(p, azar))[:, None]
    return p, suyas


def _zonas(cuerpo):
    """Qué puntos cubre cada prenda. Los bajos se cortan a una altura con el cuerpo de pie."""
    de = lambda huesos: cuerpo.peso(huesos, "L") + cuerpo.peso(huesos, "R")  # noqa: E731
    pie, muslo, mano, brazo = de(HUESOS_PIE), de(HUESOS_MUSLO), de(HUESOS_MANO), de(HUESOS_BRAZO)
    # La cara tiene sus propios huesos: es lo que no pertenece a nada más.
    tronco = sum(cuerpo.pesos[h] for h in COLUMNA) + de(["pelvis", "clavicle", "shoulder01", "breast"]) + cuerpo.pesos["root"]
    cabeza = 1 - (tronco + muslo + brazo)
    alto = cuerpo.base[:, 2]
    talle, ingle = (cuerpo.articulacion(cuerpo.base, junta)[2] for junta in ("spine-4", "l-upper-leg"))
    return {
        "pie": pie > 0.5,
        "pierna": (alto < talle) & (brazo < 0.5) & (pie < 0.6),
        "rodilla": de(HUESOS_MUSLO[2:]) - pie > 0.8,
        "tronco": ((alto > ingle - 0.07) & (brazo < 0.5) & (cabeza < 0.6)) | (brazo - mano > 0.5),
        # Entra un poco por debajo de la ropa: si no, se vería un hueco en el cuello y en los puños.
        "piel": (cabeza > 0.03) | (mano > 0.02) | (de(HUESOS_ANTEBRAZO[1:]) > 0.6) | ((pie > 0.02) & (pie < 0.98)),
    }


def _montar(cuerpo, persona, mira, materiales):
    """La persona entera, en una sola malla."""
    gesto = GESTOS[persona.gesto]
    azar = np.random.default_rng(len(persona.pelo) * 7 + len(persona.gesto) * 31 + int(mira) + 200)
    v = _posar(cuerpo, gesto, mira)
    caras = np.array(cuerpo.caras)
    zonas = {k: z & cuerpo.de_cuerpo for k, z in _zonas(cuerpo).items()}
    pierna = zonas["pierna"] & ~zonas["rodilla"] if persona.pierna == "corta" else zonas["pierna"]
    piel = zonas["piel"] | (zonas["rodilla"] if persona.pierna == "corta" else False)
    trozos = [
        ("piel", *_prenda(v, caras, piel, 0, 0, azar, 0)),
        ("piernas", *_prenda(v, caras, pierna, 0.022, 7, azar, 0.009)),
        ("torso", *_prenda(v, caras, zonas["tronco"], 0.032 * persona.holgura, 12, azar, 0.011 * persona.holgura)),
        ("zapatos", *_prenda(v, caras, zonas["pie"], 0.013, 14, azar, 0)),
        *_peinar(cuerpo, v, caras, persona.pelo, azar),
        *_objetos(cuerpo, v, persona, gesto),
    ]
    vertices, todas, cual, van = [], [], [], 0
    for nombre, p, c in trozos:
        suyo = np.full(len(c), PARTES.index(nombre))
        if nombre == "torso" and persona.abierta:
            suyo[_escote(cuerpo, v, p, c)] = PARTES.index("camisa")
        vertices.append(p), todas.append(c + van), cual.append(suyo)
        van += len(p)
    todas = np.concatenate(todas)
    return malla("persona", np.concatenate(vertices), todas, *materiales, suave=True, de_cada=np.concatenate(cual))


def _escote(cuerpo, v, p, caras):
    """Las caras del pecho que deja ver una chaqueta abierta: un triángulo con la punta en la cintura."""
    cuello, talle = cuerpo.articulacion(v, "neck"), cuerpo.articulacion(v, "spine-4")
    centro = p[caras].mean(1)
    eje = cuello - talle
    alto = (centro - talle) @ eje / (eje @ eje)
    lado = np.abs((centro - talle - alto[:, None] * eje)[:, 0])
    delante = centro[:, 1] < (talle + alto[:, None] * eje)[:, 1]
    return delante & (lado < 0.075 * np.clip(alto, 0, 1)) & (alto > 0.15) & (alto < 1.2)


def _peinar(cuerpo, v, caras, estilo, azar):
    if estilo == "nada":
        return
    raiz = cuerpo.mascara("scalp") & cuerpo.de_cuerpo
    p, c = _prenda(v, caras, raiz, 0, 1, azar, 0)
    # Nace a ras de la piel y coge cuerpo hacia dentro.
    veces = np.bincount(c.ravel(), minlength=len(p))
    dentro = _alisar(np.repeat((veces >= 4).astype(float)[:, None], 3, 1), c, 2)[:, 0]
    alto = {"corto": 0.014, "volumen": 0.04, "melena": 0.026, "mono": 0.012, "gorro": 0.016}[estilo]
    p += _normales(p, c) * (0.003 + alto * dentro * (1 + 0.35 * _pliegues(p, azar)))[:, None]
    yield "torso" if estilo == "gorro" else "pelo", p, c
    centro, (arriba, nuca) = p.mean(0), (p[:, 2].max(), p[:, 1].max())
    if estilo == "mono":
        yield "pelo", *_bola((centro[0], nuca + 0.012, arriba - 0.075), 0.042)
    if estilo == "melena":
        yield "pelo", *_bola((centro[0], nuca - 0.045, arriba - 0.2), (0.088, 0.05, 0.15))
        for lado in (-1, 1):
            yield "pelo", *_bola((centro[0] + lado * 0.075, centro[1] - 0.01, arriba - 0.2), (0.024, 0.055, 0.14))


# --- lo que llevan -----------------------------------------------------------------------------


def _bola(centro, radio, lados=14, anillos=8):
    a, b = np.arange(lados) / lados * 2 * np.pi, np.linspace(0, np.pi, anillos + 1)
    v = np.stack(np.broadcast_arrays(np.sin(b)[:, None] * np.cos(a), np.sin(b)[:, None] * np.sin(a), np.cos(b)[:, None]), -1)
    i, j = np.meshgrid(np.arange(anillos), np.arange(lados), indexing="ij")
    k = (j + 1) % lados
    c = np.stack([i * lados + j, (i + 1) * lados + j, (i + 1) * lados + k, i * lados + k], -1).reshape(-1, 4)
    return np.asarray(centro) + radio * v.reshape(-1, 3), c


def _bloque(centro, medidas, ejes=np.eye(3)):
    """Vértices y caras de una caja. `ejes`: sus tres direcciones, por filas."""
    e = np.array([(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]) * medidas
    c = np.array([(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    return np.asarray(centro) + e @ ejes, c


def _objetos(cuerpo, v, persona, gesto):
    ojos = [cuerpo.articulacion(v, f"{l}-eye") for l in "lr"]
    ancho = unidad(ojos[0] - ojos[1])
    frente = unidad(cuerpo.articulacion(v, "l-eye-target") - ojos[0]) if "joint-l-eye-target" in cuerpo.grupos else np.array([0, -1, 0])
    arriba = unidad(np.cross(frente, ancho)) * -1
    arriba = arriba if arriba[2] > 0 else -arriba
    medio = (ojos[0] + ojos[1]) / 2
    if persona.gafas:
        yield "negro", *_bloque(medio + frente * 0.022, (0.128, 0.012, 0.042), np.array([ancho, frente, arriba]))
    manos = (cuerpo.articulacion(v, "l-finger-3-1") + cuerpo.articulacion(v, "r-finger-3-1")) / 2
    if gesto.sostiene == "movil":
        # Lo levanta de lado para grabar: se ve su espalda, con la luz del destello.
        lugar = manos + (0, -0.02, 0.07)
        yield "negro", *_bloque(lugar, (0.158, 0.009, 0.076))
        yield "pantalla", *_bloque(lugar + (0, 0.006, 0), (0.15, 0.003, 0.068))
        yield "destello", *_bloque(lugar + (0.06, -0.007, 0.022), (0.011, 0.004, 0.011))
    elif gesto.sostiene == "pantalla":
        ejes = np.array([(1, 0, 0), (0, 0.8, -0.6), (0, 0.6, 0.8)])
        yield "negro", *_bloque(manos + (0, -0.02, 0.03), (0.08, 0.158, 0.009), ejes)
        yield "pantalla", *_bloque(manos + (0, -0.015, 0.037), (0.074, 0.15, 0.003), ejes)
    elif gesto.sostiene == "camara":
        # La pega al ojo: de frente se ve el objetivo, y encima, el flash.
        lugar = medio + (0, -0.105, -0.03)
        yield "negro", *_bloque(lugar, (0.15, 0.075, 0.105))
        yield "negro", *_bola(lugar + (0, -0.075, -0.005), 0.052)
        yield "negro", *_bloque(lugar + (0, -0.13, -0.005), (0.082, 0.15, 0.082))
        yield "negro", *_bloque(lugar + (0, 0.0, 0.115), (0.075, 0.07, 0.13))
        yield "destello", *_bloque(lugar + (0, -0.038, 0.15), (0.066, 0.006, 0.04))
