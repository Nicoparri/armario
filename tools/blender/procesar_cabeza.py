"""Genera privado/salida/mi-cabeza.glb a partir de las tres fotos de privado/cabeza/.

Uso: blender --background --factory-startup --python tools/blender/procesar_cabeza.py
Necesita MPFB, `privado/medidas.json`, `privado/cabeza/puntos.json` y `public/models/maniqui.glb`.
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
from cabeza import ojos  # noqa: E402
from cabeza.ajuste import FOTOS, Ajuste, cargar_objetivos  # noqa: E402
from cabeza.escena import material, objeto, pieza, tapon  # noqa: E402
from cabeza.geometria import normales, triangular  # noqa: E402
from cabeza.imagen import a_srgb, guardar, leer  # noqa: E402
from cabeza.malla import recortar  # noqa: E402
from cabeza.pelo import SOLAPE, Peinado  # noqa: E402
from cabeza.textura import Piel  # noqa: E402
from cuerpo import activar_mpfb, unidad  # noqa: E402

FUENTE = maniqui.RAIZ / "privado/cabeza"
SALIDA = maniqui.RAIZ / "privado/salida/mi-cabeza.glb"
TEXTURAS = SALIDA.parent / "texturas"


def zona_de_oreja(cuerpo, v, malla, corte_z):
    """Vértices de la malla fina que pertenecen a las orejas."""
    cerca = np.flatnonzero(cuerpo.de_cuerpo & (v[:, 2] > corte_z))
    arbol = KDTree(len(cerca))
    for i in cerca:
        arbol.insert(v[i], int(i))
    arbol.balance()
    oreja = cuerpo.mascara("ears")
    return np.array([oreja[arbol.find(p)[1]] for p in malla.v])


def normales_del_cuello(cuerpo, partida, malla, corte, alto=0.012):
    """Cerca del corte copia las normales del maniquí, para que la unión no se vea."""
    punto, normal = np.asarray(corte[0]), unidad(corte[1])
    caras = np.array(cuerpo.caras)
    del_cuerpo = normales(partida, triangular(caras[cuerpo.de_cuerpo[caras].all(1)]))
    franja = np.abs((partida - punto) @ normal) < 0.03
    vecinos = np.flatnonzero(cuerpo.de_cuerpo & franja & (np.abs(partida[:, 0]) < 0.12))
    altura, n = (malla.v - punto) @ normal, malla.n.copy()
    for i in np.flatnonzero(altura < alto):
        d = ((partida[vecinos] - malla.v[i]) ** 2).sum(1)
        cerca = np.argsort(d)[:4]
        copiada = unidad((del_cuerpo[vecinos[cerca]] / (d[cerca, None] + 1e-7)).sum(0))
        t = np.clip(1 - altura[i] / alto, 0, 1)
        n[i] = unidad(n[i] * (1 - t) + copiada * t)
    return n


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


def main():
    medidas = json.loads((maniqui.RAIZ / "privado/medidas.json").read_text(encoding="utf-8"))
    marcas = json.loads((FUENTE / "puntos.json").read_text(encoding="utf-8"))
    TEXTURAS.mkdir(parents=True, exist_ok=True)

    # 1. Forma: el mismo cuerpo que el maniquí, con la cabeza ajustada a las fotos.
    activar_mpfb()
    cuerpo, partida = maniqui.mejor_cuerpo({k: cm / 100 for k, cm in medidas.items()})
    corte = maniqui.planos(cuerpo, partida)[0]["cabeza"]
    controles, uv = cargar_objetivos(cuerpo, partida)
    fotos = {f: leer(FUENTE / marcas[f]["foto"]) for f in FOTOS}
    tamanos = {f: foto.shape[1::-1] for f, foto in fotos.items()}
    ajuste = Ajuste(cuerpo, partida, marcas, tamanos, controles, corte)
    v = ajuste.ejecutar()
    print("Error medio de los puntos, en píxeles:", ajuste.errores(v))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    malla = recortar(cuerpo, partida, v, uv, corte)
    camaras = {f: ajuste.camara(f) for f in FOTOS}
    referencias = {nombre: v[i] for nombre, i in ajuste.puntos.items()}

    # 2. Color.
    orejas = zona_de_oreja(cuerpo, v, malla, corte[0][2] - 0.05)
    piel = Piel(malla, camaras, fotos, orejas, referencias, corte)
    guardar(piel.imagen(), TEXTURAS / "piel.jpg")
    iris = marcas["frente"]["iris"]
    guardar(ojos.textura(fotos["frente"], iris), TEXTURAS / "ojos.jpg")

    # 3. Pelo, separado en lo que taparía una gorra y lo que no.
    peinado = Peinado(malla, marcas, camaras["perfil"], referencias, v[cuerpo.grupos["ears"]])
    volumen, origen = peinado.volumen()
    color = peinado.textura_del_volumen(volumen, camaras, fotos)
    lado = color.shape[0] // 2
    guardar(color.reshape(lado, 2, lado, 2, 3).mean((1, 3)), TEXTURAS / "pelo-base.jpg")
    color, opaco = peinado.atlas()
    guardar(color, TEXTURAS / "pelo.png", opaco)
    tiras, uv_tiras, n_tiras, cuadros_tiras, raices = peinado.mechones()

    # 4. Nodos del contrato.
    m_piel = material("piel_cabeza", TEXTURAS / "piel.jpg", rugosidad=0.62)
    m_ojos = material("ojos", TEXTURAS / "ojos.jpg", rugosidad=0.2, brillo=0.3)
    m_pestanas = material("pestanas", color=(0.012, 0.009, 0.008), rugosidad=0.8, doble=True)
    m_boca = material("boca", color=(0.13, 0.042, 0.038), rugosidad=0.9, brillo=0, doble=True)
    m_base = material("pelo_base", TEXTURAS / "pelo-base.jpg", rugosidad=0.8, brillo=0.2)
    m_pelo = material(
        "pelo", TEXTURAS / "pelo.png", rugosidad=0.78, brillo=0.25, recorte=True, doble=True
    )

    def pelo(base, cuales_base, cuales_tiras):
        cuadros = cuadros_tiras[cuales_tiras]
        uv_base = base.uv.reshape(-1, 4, 2)[cuales_base].reshape(-1, 2)
        return [
            pieza(m_base, base.v, base.cuadros[cuales_base], base.n, uv_base),
            pieza(m_pelo, tiras, cuadros, n_tiras, uv_tiras[cuadros.ravel()]),
        ]

    centros = ojos.colocar(camaras["frente"], malla, iris, referencias)
    malla = ojos.despejar(malla, centros)
    globos, cuadros_globos, uv_globos = ojos.globos(malla, centros)
    pelitos, cuadros_pelitos = ojos.pestanas(malla, centros)
    n_cuello = normales_del_cuello(cuerpo, partida, malla, corte)
    altura_base, tapadas = peinado.sobre_la_gorra(origen), peinado.sobre_la_gorra(raices) > -SOLAPE
    cabeza = objeto("cabeza", [
        pieza(m_piel, malla.v, malla.cuadros, n_cuello, malla.uv),
        pieza(
            m_ojos, globos, cuadros_globos,
            normales(globos, triangular(cuadros_globos)), uv_globos[cuadros_globos.ravel()],
        ),
        pieza(m_pestanas, pelitos, cuadros_pelitos, np.tile([0.0, -1.0, 0.0], (len(pelitos), 1))),
        tapon(m_boca, referencias["boca_izq"], referencias["boca_der"]),
        *pelo(peinado.bajo_la_gorra(volumen), altura_base < 0.01, ~tapadas),
    ])
    objeto("pelo_superior", pelo(volumen, altura_base > -SOLAPE - 0.012, tapadas))
    cabeza["tono_piel"] = "#" + bytes((a_srgb(piel.tono) * 255).round().astype(np.uint8)).hex()
    for nombre, (posicion, escala) in anclas(cuerpo, partida, v, ajuste.puntos).items():
        maniqui.ancla(nombre, Matrix.Translation(posicion) @ Matrix.Scale(escala, 4))

    bpy.ops.export_scene.gltf(
        filepath=str(SALIDA), export_format="GLB", export_yup=True, export_extras=True
    )
    print(f"{SALIDA.relative_to(maniqui.RAIZ)}: {SALIDA.stat().st_size} bytes")
    revision.cabeza(maniqui.REVISION, SALIDA, maniqui.SALIDA, piel.tono, camaras, fotos)


if __name__ == "__main__":
    main()
