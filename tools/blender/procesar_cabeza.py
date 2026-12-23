"""Genera privado/salida/mi-cabeza.glb a partir de las tres fotos de privado/cabeza/.

Uso: blender --background --factory-startup --python tools/blender/procesar_cabeza.py
Necesita MPFB, `privado/medidas.json`, `privado/cabeza/puntos.json` y haber ejecutado `maniqui.py`.
Las texturas y las imágenes de revisión se quedan en `privado/salida/`.
"""

import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix
from mathutils.kdtree import KDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import maniqui  # noqa: E402
import revision  # noqa: E402
from cabeza import ojos, parpados  # noqa: E402
from cabeza.ajuste import FOTOS, PUNTOS, Ajuste, cargar_objetivos  # noqa: E402
from cabeza.escena import material, objeto, pieza, tapon  # noqa: E402
from cabeza.geometria import ESPEJO  # noqa: E402
from cabeza.imagen import a_srgb, guardar, leer  # noqa: E402
from cabeza.malla import cerrar_la_boca, malla_de_la_cabeza  # noqa: E402
from cabeza.pelo import SOLAPE, Peinado, tono_del_pelo  # noqa: E402
from cabeza.textura import Piel  # noqa: E402
from cuerpo import activar_mpfb  # noqa: E402

FUENTE = maniqui.RAIZ / "privado/cabeza"
SALIDA = maniqui.RAIZ / "privado/salida/mi-cabeza.glb"
TEXTURAS = SALIDA.parent / "texturas"
PARECIDO = 0.75  # 1 deja la cara tal como sale de las fotos; 0, la ideal del maniquí
# Cambios a gusto sobre la cara de las fotos: el mentón algo más marcado y los labios más llenos.
RETOQUES = {
    "chin-prominent-incr": 0.31,
    "chin-prognathism-incr": 0.12,
    "mouth-upperlip-volume-incr": 0.55,
    "mouth-upperlip-height-incr": 0.4,
    "mouth-lowerlip-volume-incr": 0.45,
    "mouth-lowerlip-height-incr": 0.2,
}


def zona_de_oreja(cuerpo, v, malla, corte_z):
    """Vértices de la malla fina que pertenecen a las orejas."""
    cerca = np.flatnonzero(cuerpo.de_cuerpo & (v[:, 2] > corte_z))
    arbol = KDTree(len(cerca))
    for i in cerca:
        arbol.insert(v[i], int(i))
    arbol.balance()
    oreja = cuerpo.mascara("ears")
    return np.array([oreja[arbol.find(p)[1]] for p in malla.v])


def anclas(cuerpo, partida, v, puntos):
    """Las del maniquí, recolocadas en mi cabeza y con la escala que necesitan los accesorios."""

    def contorno(forma, posicion):
        return cuerpo.contorno(forma, posicion["anchor_gorra"][2])

    def ancho(forma, posicion):
        """El mayor ancho por donde pasan las patillas, del puente a la oreja."""
        puente, oreja = posicion["anchor_gafas"], forma[puntos["trago_izq"], 1]
        paso = np.abs(forma[:, 2] - puente[2]) < 0.012
        paso &= cuerpo.de_cuerpo & (forma[:, 1] < oreja - 0.008)
        return np.ptp(forma[paso, 0])

    suyas, mias = (maniqui.anclas_de_la_cabeza(cuerpo, forma) for forma in (partida, v))
    escala = {
        "anchor_gorra": contorno(v, mias) / contorno(partida, suyas),
        "anchor_gafas": ancho(v, mias) / ancho(partida, suyas),
    }
    return {k: (mias[k], float(escala[k])) for k in mias}


def forma_de_las_fotos(cuerpo, partida, corte, marcas, fotos):
    """Cabeza ajustada a las fotos, junto con el ajuste que la produjo."""
    tamanos = {f: foto.shape[1::-1] for f, foto in fotos.items()}
    controles = cargar_objetivos(cuerpo, partida)
    ajuste = Ajuste(cuerpo, partida, marcas, tamanos, controles, corte)
    v = ajuste.ejecutar()
    print("Error medio de los puntos, en píxeles:", ajuste.errores(v))
    return v, ajuste


def iris_en(camara, iris, antes, despues):
    """Lleva el iris de las fotos a la cara final, a la misma altura en los dos ojos."""
    esquinas = ("ojo_int", "ojo_ext", "parpado_sup", "parpado_inf")
    ajustados = []
    for lado, punto in zip(ojos.LADOS, ojos.segun_la_foto(camara, iris, antes)):
        medio = [np.mean([r[f"{e}_{lado}"] for e in esquinas], axis=0) for r in (antes, despues)]
        ajustados.append(punto - medio[0] + medio[1])
    der, izq = ajustados
    der = (der + izq * ESPEJO) / 2
    return [der, der * ESPEJO]


def lagrimales(referencias):
    return [referencias[f"ojo_int_{lado}"] for lado in ojos.LADOS]


def main():
    medidas = json.loads((maniqui.RAIZ / "privado/medidas.json").read_text(encoding="utf-8"))
    marcas = json.loads((FUENTE / "puntos.json").read_text(encoding="utf-8"))
    TEXTURAS.mkdir(parents=True, exist_ok=True)

    # 1. Forma: la del cuerpo del maniquí con la cabeza ajustada a las fotos. Con ella se
    # proyectan los colores; la que se exporta es algo más regular.
    activar_mpfb()
    cuerpo, partida = maniqui.mejor_cuerpo({k: cm / 100 for k, cm in medidas.items()})
    cortes = maniqui.planos(cuerpo, partida)
    corte = cortes[0]["cabeza"]
    fotos = {f: leer(FUENTE / marcas[f]["foto"]) for f in FOTOS}
    fiel, ajuste = forma_de_las_fotos(cuerpo, partida, corte, marcas, fotos)
    v = ajuste.retocar(ajuste.armonizar(fiel, PARECIDO), RETOQUES)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    malla_fiel, malla = (
        cerrar_la_boca(
            malla_de_la_cabeza(maniqui.construir(cuerpo, forma, *cortes)).con_mapa_propio(),
            forma[PUNTOS["boca_centro"]], forma[PUNTOS["boca_izq"]],
        )
        for forma in (fiel, v)
    )
    camaras = {f: ajuste.camara(f) for f in FOTOS}
    ref_fiel, referencias = ({k: forma[i] for k, i in PUNTOS.items()} for forma in (fiel, v))
    iris = marcas["frente"]["iris"]
    en_la_foto = ojos.segun_la_foto(camaras["frente"], iris, ref_fiel)
    en_la_cara = iris_en(camaras["frente"], iris, ref_fiel, referencias)
    centros_fiel = parpados.centrar(en_la_foto, ref_fiel["entrecejo"])
    centros = parpados.centrar(en_la_cara, referencias["entrecejo"])
    aberturas = parpados.aberturas_de_la_foto(camaras["frente"], marcas["frente"]["parpados"], iris, centros_fiel)
    malla_fiel = parpados.cenir(malla_fiel, centros_fiel, lagrimales(ref_fiel), aberturas)
    malla = parpados.cenir(malla, centros, lagrimales(referencias), parpados.igualar(aberturas))

    # 2. Color.
    orejas = zona_de_oreja(cuerpo, fiel, malla_fiel, corte[0][2] - 0.05)
    del_cuerpo = leer(maniqui.TEXTURAS / "piel.jpg")
    tono_pelo = tono_del_pelo(marcas["peinado"])
    piel = Piel(malla_fiel, camaras, fotos, orejas, ref_fiel, corte, del_cuerpo, malla.parejas(), tono_pelo)
    guardar(piel.imagen(), TEXTURAS / "piel.jpg")
    brillo = piel.brillo()
    guardar(np.zeros((*brillo.shape, 3)), TEXTURAS / "piel-brillo.png", brillo)

    # 3. Pelo, separado en lo que taparía una gorra y lo que no.
    peinado = Peinado(malla_fiel, marcas, camaras["perfil"], ref_fiel, fiel[cuerpo.grupos["ears"]])
    color = peinado.textura_del_volumen(peinado.volumen()[0], camaras, fotos)
    lado = color.shape[0] // 2
    guardar(color.reshape(lado, 2, lado, 2, 3).mean((1, 3)), TEXTURAS / "pelo-base.jpg")
    peinado = Peinado(malla, marcas, camaras["perfil"], referencias, v[cuerpo.grupos["ears"]])
    volumen, origen = peinado.volumen()
    color, opaco = peinado.atlas()
    guardar(color, TEXTURAS / "pelo.png", opaco)
    tiras, uv_tiras, n_tiras, cuadros_tiras, raices = peinado.mechones()

    # 4. Nodos del contrato.
    m_piel = material(
        "piel_cabeza", TEXTURAS / "piel.jpg", mate=TEXTURAS / "piel-brillo.png", rugosidad=0.62
    )
    m_boca = material("boca", color=(0.20, 0.065, 0.06), rugosidad=0.9, brillo=0, doble=True)
    m_base = material("pelo_base", TEXTURAS / "pelo-base.jpg", rugosidad=0.8, brillo=0.2)
    m_pelo = material(
        "pelo", TEXTURAS / "pelo.png", rugosidad=0.78, brillo=0.25, alfa="recorte", doble=True
    )

    def pelo(base, cuales_base, cuales_tiras):
        cuadros = cuadros_tiras[cuales_tiras]
        uv_base = base.uv.reshape(-1, 4, 2)[cuales_base].reshape(-1, 2)
        return [
            pieza(m_base, base.v, base.cuadros[cuales_base], base.n, uv_base),
            pieza(m_pelo, tiras, cuadros, n_tiras, uv_tiras[cuadros.ravel()]),
        ]

    n_cuello = malla.n
    malla = ojos.despejar(malla, centros)
    discos = ojos.sombrear(ojos.textura(fotos["frente"], iris), malla, centros)
    globos = ojos.pieza_de_los_globos(malla, centros, discos, TEXTURAS)
    altura_base, tapadas = peinado.sobre_la_gorra(origen), peinado.sobre_la_gorra(raices) > -SOLAPE
    cabeza = objeto("cabeza", [
        pieza(m_piel, malla.v, malla.cuadros, n_cuello, malla.uv),
        globos,
        ojos.pestanas(malla, centros, TEXTURAS),
        tapon(m_boca, referencias["boca_izq"], referencias["boca_der"]),
        *pelo(peinado.bajo_la_gorra(volumen), altura_base < 0.01, ~tapadas),
    ])
    objeto("pelo_superior", pelo(volumen, altura_base > -SOLAPE - 0.012, tapadas))
    cabeza["tono_piel"] = "#" + bytes((a_srgb(piel.tono) * 255).round().astype(np.uint8)).hex()
    for nombre, (posicion, escala) in anclas(cuerpo, partida, v, PUNTOS).items():
        maniqui.ancla(nombre, Matrix.Translation(posicion) @ Matrix.Scale(escala, 4))

    bpy.ops.export_scene.gltf(
        filepath=str(SALIDA), export_format="GLB", export_yup=True, export_extras=True
    )
    print(f"{SALIDA.relative_to(maniqui.RAIZ)}: {SALIDA.stat().st_size} bytes")
    revision.cabeza(maniqui.REVISION, SALIDA, maniqui.SALIDA, piel.tono, camaras, fotos)


if __name__ == "__main__":
    main()
