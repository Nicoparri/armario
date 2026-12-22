"""Lo que comparten las prendas del chándal gris: colores, tejidos, bordados y cordones."""

import numpy as np
from cabeza.escena import material
from cabeza.geometria import escalon
from cabeza.imagen import a_lineal, a_srgb, desenfocar, guardar, leer

from . import tejido
from .fotos import Foto
from .malla import material_de_tela, tubo
from .patron import curva, dentro, distancia_a
from .textura import matizar
from .tela import sobre

GROSOR = 0.003
LOSETA = 0.03  # metros que ocupa una repetición del tejido
SURCOS = 0.55  # luz que se pierde en los del canalé: sin ella, de lejos y de frente no se distinguen
RELIEVES = {"felpa": tejido.felpa, "canale": tejido.canale, "fruncido": tejido.fruncido}

# Colores con luz neutra, comparados con el blanco de la cama.
COLOR, HILO_CLARO, HILO_PLATA, HILO_OSCURO = (
    np.array(c) / 255 for c in ((134, 124, 127), (226, 218, 216), (178, 173, 173), (78, 66, 70))
)
# Color de cada hilo del bordado y entre qué claridades se reconoce, con la tela a 1.
LETRAS = ((HILO_OSCURO, -0.84, -0.55), (HILO_CLARO, 1.25, 1.95))
LOGOTIPO = ((HILO_PLATA, 1.2, 1.5), (HILO_CLARO, 2.7, 3.5))


def lisa(atlas):
    """La felpa sin costuras, en color lineal, para pintar encima."""
    return matizar(np.ones((atlas.alto, atlas.ancho, 3), np.float32) * a_lineal(COLOR), 0.03)


def materiales(prenda, color, texturas):
    """Un material por tejido, todos con la misma textura de color, y los de los cordones."""
    guardar(a_srgb(np.clip(color, 0, 1)), texturas / "color.jpg")
    hechos = {
        "cordon": material("cordon", color=a_lineal(COLOR) * 0.8, rugosidad=0.9, brillo=0.3),
        "herrete": material("herrete", color=a_lineal(COLOR) * 0.6, rugosidad=0.5, brillo=0.3),
        "metal": material("metal", color=(0.60, 0.59, 0.58), rugosidad=0.32),
    }
    brillo = next(n for n in hechos["metal"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    brillo.inputs["Metallic"].default_value = 1
    for nombre, relieve in RELIEVES.items():
        guardar(relieve(LOSETA), texturas / f"{nombre}.jpg")
        sombras = texturas / "surcos.jpg" if nombre == "canale" else None
        if sombras:
            guardar(tejido.sombrear(1 - tejido.canaladuras(), SURCOS, 0.92), sombras)
        hechos[nombre] = material_de_tela(
            f"{prenda}_{nombre}", texturas / f"{nombre}.jpg", texturas / "color.jpg", rugosidad=0.92, sombras=sombras
        )
    return hechos


def bordar(lienzo, toma, foto, esquinas, tintas):
    """Un bordado: de la foto solo sale dónde hay hilo de cada color.

    `foto` da la claridad lineal y `esquinas` lo encierran, en sus píxeles. El lienzo, el de la prenda entera.
    `tintas` da cada color y entre qué claridades respecto a la tela aparece; las negativas, al oscurecer.
    """
    menor, mayor = toma.a_plano(esquinas).min(0), toma.a_plano(esquinas).max(0)
    zona = lienzo.caja(menor, mayor)
    p = lienzo.p[zona]
    # Cuánto aclara la luz de la foto de un lado a otro, sin contar el hilo.
    x, y = (g.ravel() for g in np.meshgrid(*(np.linspace(menor[i], mayor[i], 80) for i in (0, 1))))
    base, muestra = np.stack([np.ones(x.size), x, y], 1), toma.muestrear(foto, np.stack([x, y], 1))[:, 0]
    tela = muestra < np.inf
    for _ in range(8):
        plano = np.linalg.lstsq(base[tela], muestra[tela], rcond=None)[0]
        resto = muestra / (base @ plano)
        tela = np.abs(resto - np.median(resto[tela])) < 0.1
    claro = toma.muestrear(foto, p) / (plano[0] + p @ plano[1:])[..., None]
    hilos = [escalon(claro * np.sign(desde), desde, hasta) for _, desde, hasta in tintas]
    # El hilo abulta: alrededor queda una sombra fina.
    bulto = np.maximum.reduce(hilos)
    lienzo.capa[zona] *= 1 - 0.3 * np.clip(desenfocar(bulto, 0.0014 / lienzo.pixel) - bulto, 0, 1)
    for (color, *_), hilo in zip(tintas, hilos):
        lienzo.capa[zona] += hilo * (a_lineal(color) - lienzo.capa[zona])


def recomponer(foto, esquinas, retoques):
    """Borra los cordones que tapan el bordado y rehace lo que había debajo. Trabaja en píxeles de la foto.

    Devuelve la claridad de las letras y la del logotipo, cada una sin la otra, con la tela a 1.
    """
    foto = foto.mean(-1)
    (x0, y0), (x1, y1) = np.min(esquinas, 0) - 20, np.max(esquinas, 0) + 20
    trozo = foto[y0:y1, x0:x1]
    p = np.stack(np.meshgrid(np.arange(x0, x1), np.arange(y0, y1)), -1).astype(float)
    # La tela que se ve entre los hilos, para rellenar con ella.
    tela = np.abs(trozo / np.median(trozo) - 1) < 0.12
    for radio, linea in retoques["tapado"]:
        tela &= distancia_a(linea, p) > radio
    fondo = desenfocar(np.where(tela, trozo, 0), 12) / np.maximum(desenfocar(tela.astype(np.float32), 12), 1e-3)
    claro = trozo / fondo
    letra = claro.copy()
    for radio, linea in retoques["tapado"]:
        lejos = distancia_a(linea, p)
        claro = 1 + (claro - 1) * escalon(lejos, radio, radio + 1.5)
        # La sombra del cordón oscurece algo más allá, donde ya no hay letras oscuras.
        claro = np.where((lejos < radio + 9) & (p[..., 1] > retoques["bajo_las_letras"]), np.maximum(claro, 1), claro)
    # La letra tapada es la misma que cierra la línea, con otro giro.
    de, a = (np.array(retoques["letra"][k]) for k in ("de", "a"))
    giro = complex(*(de[1] - de[0])) / complex(*(a[1] - a[0]))
    q = (p - a[0]) @ np.array([[giro.real, giro.imag], [-giro.imag, giro.real]]) + de[0]
    eje = (a[1] - a[0]) / np.linalg.norm(a[1] - a[0])
    alto, ancho = (p - a[0]) @ eje, (p - a[0]) @ [-eje[1], eje[0]]
    cabe = (alto > -5) & (alto < 40) & (ancho > -10) & (ancho < 34)
    copia = Foto.leer(letra[..., None], q - [x0, y0])[..., 0]
    claro = np.where(cabe & (copia < 0.93), np.minimum(claro, copia), claro)
    ancho, linea = retoques["trazo"]
    hilo = np.percentile(claro, 99.7) * escalon(-distancia_a(curva(linea, 1.0), p), -ancho / 2 - 0.7, -ancho / 2 + 0.7)
    claro = np.maximum(claro, hilo)
    # Un suavizado mínimo: el grano de la foto haría temblar los bordes.
    for eje in (0, 1):
        claro = (np.roll(claro, 1, eje) + 2 * claro + np.roll(claro, -1, eje)) / 4
    logotipo = dentro(retoques["logotipo"], p)
    salidas = np.ones((2, *foto.shape))
    salidas[:, y0:y1, x0:x1] = np.where(logotipo, 1, claro), np.where(logotipo, claro, 1)
    return salidas


def engrosar(claro, veces):
    """Ensancha los hilos: bordado en pequeño, el dibujo es menor pero el hilo es el mismo."""
    for _ in range(veces):
        vecinos = [claro, *(np.roll(claro, salto, eje) for eje in (0, 1) for salto in (-1, 1))]
        mayor, menor = np.maximum.reduce(vecinos), np.minimum.reduce(vecinos)
        claro = np.where(mayor - 1 > 1 - menor, mayor, menor)
    return desenfocar(claro, 1) if veces else claro


def just_do_it(lienzo, toma, marcas, fotos, grueso=0):
    """El bordado del chándal. `marcas` son las de la sudadera, donde es más grande, y `toma` dice dónde va."""
    suyas = marcas["delante"]
    foto = a_lineal(leer(fotos / suyas["foto"]))
    for claro, tintas in zip(recomponer(foto, suyas["bordado"], marcas["retoques"]), (LETRAS, LOGOTIPO)):
        bordar(lienzo, toma, engrosar(claro, grueso)[..., None], suyas["bordado"], tintas)


def rematar(lienzo, y):
    """La costura de un elástico a la altura `y`: el reborde de la felpa, su sombra y el canalé, más oscuro."""
    sube = lienzo.p[..., 1] - y
    reborde = 0.09 * np.exp(-(((sube - 0.003) / 0.0018) ** 2))
    lienzo.capa *= np.where(sube > 0, 1 + reborde, 0.94 - 0.22 * np.exp(np.minimum(sube, 0) / 0.005))[..., None]
    lienzo.costura([[0, y], [0.3, y]], 0.36)
    lienzo.costura([[0, y + 0.0068], [0.3, y + 0.0068]], 0.12, 0.2, 0)


def fruncir(lienzo, costura, ancho, semilla):
    """Las arrugas de una goma: cruzan la tira y se pierden un poco más abajo.

    `costura(x)` es la altura de la costura de la tira y `ancho`, hasta qué x llega a cada lado.
    """
    azar, x = np.random.default_rng(semilla), -ancho
    while x < ancho:
        x += azar.uniform(0.005, 0.0115)
        hondo, largo, grueso, tuerce = azar.uniform([0.06, 0.008, 0.0009, -0.05], [0.30, 0.045, 0.0018, 0.05])
        zona = lienzo.caja((x - 0.012, costura(x) - 0.12), (x + 0.012, np.inf))
        p = lienzo.p[zona]
        bajo = np.maximum(costura(p[..., 0]) - p[..., 1], 0)
        d = (p[..., 0] - x - tuerce * bajo) / (grueso * (1 + bajo / 0.015))
        surco = np.exp(-(d**2)) - 0.45 * np.exp(-(((d - 2.2) / 1.4) ** 2))
        lienzo.capa[zona] *= 1 - (hondo * surco * np.exp(-((bajo / largo) ** 2)))[..., None]


def agujerear(lienzo, ojal):
    """El hueco oscuro de un ojal."""
    lejos = np.linalg.norm(lienzo.p - ojal, axis=-1)
    lienzo.capa *= (1 - 0.8 * escalon(-lejos, -0.0045, -0.003))[..., None]


def ojal(tejidos, sitio, eje):
    """La arandela de un agujero. `eje` es la dirección en la que mira."""
    a = np.linspace(0, 2 * np.pi, 21)[:, None]
    eje = eje / np.linalg.norm(eje)
    u = np.cross(eje, [0, 0, 1])
    u /= np.linalg.norm(u)
    aro = sitio + eje * 0.0008 + 0.0042 * (np.cos(a) * u + np.sin(a) * np.cross(eje, u))
    return [(tejidos["metal"], *tubo(aro, 0.0009, tapa=False, lados=6))]


def hebra(tejidos, camino, herrete=0.02):
    """Un cordón que sigue un camino, con la punta rematada."""
    recorrido = np.r_[0, np.cumsum(np.linalg.norm(np.diff(camino, axis=0), axis=1))]
    punta = int(np.searchsorted(recorrido, recorrido[-1] - herrete))
    return [
        (tejidos["cordon"], *tubo(camino[: punta + 1], 0.0021)), (tejidos["herrete"], *tubo(camino[punta:], 0.0023)),
    ]


def a_plomo(y):
    """Lo que está tirante no se mete en los pliegues de la tela: solo sale (hacia -y) o va recto."""
    for _ in range(30):
        y[1:-1] = np.minimum(y[1:-1], (y[:-2] + y[2:]) / 2)
    return y


def cordon(tejidos, tejida, x, n, plano):
    """Un cordón que sale de su ojal y cuelga por delante, siguiendo unos puntos del patrón.

    Devuelve piezas sueltas para `malla.nodo`. `tejidos` son los `materiales` y `n`, las normales.
    """
    p, normal = (sobre(tejida, a, "delante", plano) for a in (x, n))
    camino = np.c_[p[:, 0], a_plomo(p[:, 1] + normal[:, 1] * 0.0027), p[:, 2]]
    camino[0] += [0, 0.006, 0.001]
    return hebra(tejidos, camino) + ojal(tejidos, p[0], normal[0])
