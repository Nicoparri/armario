"""Genera privado/salida/mi-cabeza.glb a partir de las tres fotos de privado/cabeza/.

Uso: blender --background --factory-startup --python tools/blender/procesar_cabeza.py
Necesita MPFB, `privado/medidas.json`, `privado/cabeza/puntos.json` y haber ejecutado `maniqui.py`.
Las texturas y las imágenes de revisión se quedan en `privado/salida/`.

La cara es la de ICT-FaceKit llevada a las fotos (`retrato`), esculpida (`escultura`) y cosida al cuello del maniquí
(`remallar`). La cabeza de MPFB solo da el cráneo, que el pelo tapa en las fotos, y la referencia para el tamaño de la
gorra y las gafas.
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
import maniqui  # noqa: E402
import revision  # noqa: E402
from cabeza import mirada, ojos, oreja, retrato, tez  # noqa: E402
from cabeza.ajuste import FOTOS, PUNTOS, Ajuste, cargar_objetivos  # noqa: E402
from cabeza.escena import material, objeto, pieza  # noqa: E402
from cabeza.escultura import CARA, GLOBO, LABIOS, MEDIA, PARPADEO, Escultura, iris_a_un_lado, rematar  # noqa: E402
from cabeza.geometria import ESPEJO, arbol_de, aristas_de, normales, triangular  # noqa: E402
from cabeza.ict import Ict  # noqa: E402
from cabeza.imagen import a_srgb, guardar, leer  # noqa: E402
from cabeza.parpadeo import Parpadeo  # noqa: E402
from cabeza.pelo import Nacimiento, Peinado, acabar, tono_del_pelo  # noqa: E402
from cabeza.textura import Texeles, de_las_fotos  # noqa: E402
from cuerpo import Cuerpo, activar_mpfb, perimetro  # noqa: E402
from glb import Glb  # noqa: E402
from piel import reflejo  # noqa: E402

FUENTE = maniqui.RAIZ / "privado/cabeza"
SALIDA = maniqui.RAIZ / "privado/salida/mi-cabeza.glb"
TEXTURAS = SALIDA.parent / "texturas"
PAGINAS = (("piel_cabeza", 2048), ("piel_nuca", 1024))  # la cara, y la nuca con el cuello
BRILLO = 0.4  # el de la piel del maniquí
PELO = 0.012  # lo que añade el pelo a la cinta con la que se mide la cabeza, en metros
OREJA = 0.012  # lo que empieza la oreja por delante del lóbulo, en metros


def anclas(*cabezas):
    """Las de mi cabeza, con la escala que necesitan los accesorios hechos para la del maniquí, que va después.

    De cada una: vértices, aristas, altura de los ojos y profundidad de las orejas.
    """
    salen = []
    for v, aristas, los_ojos, orejas in cabezas:
        gorra, gafas = (maniqui.anclas_de_la_cabeza(v, aristas, los_ojos)[f"anchor_{k}"] for k in ("gorra", "gafas"))
        (cinta, _), (_, paso) = (Cuerpo.corte(v, p * [0, 0, 1], (0, 0, 1), aristas) for p in (gorra, gafas))
        ancho = np.ptp(paso[paso[:, 1] < orejas - OREJA, 0])  # por donde pasan las patillas
        salen.append({"anchor_gorra": (gorra, perimetro(cinta)), "anchor_gafas": (gafas, ancho)})
    mias, suyas = salen
    return {k: (sitio, float(mide / suyas[k][1])) for k, (sitio, mide) in mias.items()}


def forma_de_las_fotos(cuerpo, partida, corte, marcas, fotos):
    """Cabeza ajustada a las fotos, junto con el ajuste que la produjo."""
    tamanos = {f: foto.shape[1::-1] for f, foto in fotos.items()}
    controles = cargar_objetivos(cuerpo, partida)
    ajuste = Ajuste(cuerpo, partida, marcas, tamanos, controles, corte)
    v = ajuste.ejecutar()
    print("Error medio de los puntos, en píxeles:", ajuste.errores(v))
    return v, ajuste


def cara(ict, camaras, marcas, piezas, sitio, corte):
    """La cara de ICT ajustada a las fotos, con sus cámaras; y ya esculpida, la malla que se exporta.

    `sitio` es lo que pide `Retrato.colocar`: las orejas y los ojos del maniquí, y el contorno de mi cabeza.
    """
    suyos = np.unique(piezas.cuadros[np.isin(piezas.zona, ["cabeza", "cuello"])])
    ajuste = retrato.Retrato(ict, marcas, camaras, (piezas.v[suyos], piezas.n[suyos]), corte)
    fiel = ajuste.colocar(ajuste.ajustar(), *sitio)
    print("Error medio de los puntos en la cara nueva, en píxeles:", ajuste.errores(fiel))
    camaras = {f: ajuste.camara(f) for f in FOTOS}
    anillo = maniqui.borde_del_cuello(piezas)
    cuello = piezas.v[anillo], corte
    escultura = Escultura(ict, fiel, ajuste.postura, iris_a_un_lado(ict, camaras["frente"], marcas["frente"]["iris"], fiel), cuello)
    malla, cosidos = rematar(ict, escultura, fiel, cuello, piezas.n[anillo])
    triangulos = triangular(malla.cuadros)
    malla.normales = lambda capa: normales(malla.capas[capa], triangulos)
    arbol = arbol_de(malla.capas[MEDIA])
    malla.pareja = np.array([arbol.find(p)[1] for p in malla.capas[MEDIA] * ESPEJO])
    oreja.esculpir(malla, CARA, camaras["perfil"], marcas["perfil"])
    # En la unión, las del maniquí: así no se nota.
    malla.n = malla.normales(CARA)
    malla.n[cosidos] = piezas.n[anillo]
    return escultura, malla, camaras


def pintar(ict, malla, escultura, piezas, corte, camaras, fotos, nace, estilo):
    """Las texturas de las dos páginas de la piel, y su tono en color lineal."""
    globos = [(centro, GLOBO * escultura.talla) for centro in escultura.centros.values()]
    partes = tez.comunes(malla, malla.n, corte, piezas, globos, leer(maniqui.TEXTURAS / "piel.jpg"))
    contorno = [*LABIOS, *(int(ict.pareja[i]) for i in LABIOS[::-1] if ict.pareja[i] != i)]
    partes.labios, partes.nace, partes.pelo = ict.en_la_textura(np.array(contorno)), nace, np.log(tono_del_pelo(estilo))
    for pagina, (nombre, lado) in enumerate(PAGINAS):
        t, foto = Texeles(malla, pagina, lado), None
        if pagina == 0:
            foto = de_las_fotos(t, malla, camaras, fotos, nace.ojos)
            partes.tono_foto = tez.tono_de_las_fotos(*foto, t.de(malla.capas[MEDIA]))
            partes.tono = partes.tono_foto + (tez.NEUTRO - partes.tono_foto) * tez.HACIA_EL_NEUTRO
        for que, imagen in zip(("color", "relieve", "mapa"), tez.Tez(t, malla, partes, foto).imagenes()):
            guardar(imagen, TEXTURAS / f"{nombre}-{que}.jpg", calidad=90 if que == "color" else 94)
    return np.exp(partes.tono), partes.oreja > 0


def peinar(malla, orejas, piezas, nace, marcas, camaras):
    """Las texturas del pelo y sus mechones, que se apoyan en mi cabeza y en el cuello del maniquí."""
    suyos, cuello = np.unique(piezas.cuadros[piezas.zona == "cuello"], return_inverse=True)
    apoyo = SimpleNamespace(
        v=np.r_[malla.capas[CARA], piezas.v[suyos]], n=np.r_[malla.n, piezas.n[suyos]],
        cuadros=np.r_[malla.cuadros, cuello.reshape(-1, 4) + len(malla.n)],
        zona=np.repeat(["cabeza", "cuello"], [len(malla.cuadros), cuello.size // 4]),
    )
    peinado = Peinado(nace, apoyo, malla.capas[CARA][orejas], marcas, camaras)
    color, opaco = peinado.atlas()
    guardar(a_srgb(color), TEXTURAS / "pelo.png", opaco)
    guardar(np.zeros((4, 64, 3)), TEXTURAS / "pelo-brillo.png", np.tile(np.linspace(0, 1, 64), (4, 1)))
    return peinado.peinar()


def montar(ict, escultura, malla, pelo, foto, iris, tono, accesorios):
    """Los nodos del contrato, y en el archivo, lo que Blender no sabe exportar."""
    v, triangulos, parpadeo = malla.capas[CARA], triangular(malla.cuadros), Parpadeo()
    cerrada = v + malla.capas[PARPADEO]
    parpadeo.anotar(PAGINAS[0][0], v, cerrada, normales(cerrada, triangulos) - malla.normales(CARA))
    piel = []
    for pagina, (nombre, _) in enumerate(PAGINAS):
        color, relieve, mapa = (TEXTURAS / f"{nombre}-{que}.jpg" for que in ("color", "relieve", "mapa"))
        suyos = malla.pagina == pagina
        m = material(nombre, color, relieve=relieve, mapa=mapa, brillo=BRILLO)
        piel.append(pieza(m, v, malla.cuadros[suyos], malla.n, malla.uv[suyos]))
    m_pelo = material(
        "pelo", TEXTURAS / "pelo.png", mate=TEXTURAS / "pelo-brillo.png",
        rugosidad=0.5, brillo=0.05, alfa="recorte", doble=True,
    )

    def mechones(cuadros):
        return pieza(m_pelo, pelo.v, cuadros, pelo.n, pelo.uv[cuadros.ravel()])

    de_los_ojos, globos = mirada.montar(ict, escultura, foto, iris, TEXTURAS, parpadeo)
    ojos.colgar(globos, [escultura.centros[lado] for lado in ("der", "izq")])
    cabeza = objeto("cabeza", [*piel, *de_los_ojos, mechones(pelo.cuadros[~pelo.tapada])])
    objeto("pelo_superior", [mechones(pelo.cuadros[pelo.tapada])])
    cabeza["tono_piel"] = "#" + bytes((a_srgb(tono) * 255).round().astype(np.uint8)).hex()
    for nombre, (posicion, escala) in accesorios.items():
        maniqui.ancla(nombre, Matrix.Translation(posicion) @ Matrix.Scale(escala, 4))
    bpy.ops.export_scene.gltf(filepath=str(SALIDA), export_format="GLB", export_yup=True, export_extras=True)
    acabar(SALIDA, pelo)
    parpadeo.guardar(SALIDA)
    poner_la_luz(SALIDA)
    print(f"{SALIDA.relative_to(maniqui.RAIZ)}: {SALIDA.stat().st_size} bytes")


def poner_la_luz(ruta):
    """El rojo del mapa de rugosidad es la luz del ambiente que llega a cada sitio.

    Blender rehace ese mapa al exportar y borra el rojo: aquí se vuelve a poner el original.
    """
    archivo = Glb(ruta)
    for m in archivo.json["materials"]:
        mapa = m["pbrMetallicRoughness"].get("metallicRoughnessTexture")
        if mapa:
            imagen = archivo.json["images"][archivo.json["textures"][mapa["index"]]["source"]]
            imagen["mimeType"] = "image/jpeg"
            archivo.trozos[imagen["bufferView"]] = (TEXTURAS / f"{m['name']}-mapa.jpg").read_bytes()
            m["occlusionTexture"] = {"index": mapa["index"]}
    reflejo(archivo.json)
    archivo.guardar(ruta)


def main():
    medidas = json.loads((maniqui.RAIZ / "privado/medidas.json").read_text(encoding="utf-8"))
    marcas = json.loads((FUENTE / "puntos.json").read_text(encoding="utf-8"))
    TEXTURAS.mkdir(parents=True, exist_ok=True)

    # 1. Forma.
    activar_mpfb()
    cuerpo, partida = maniqui.mejor_cuerpo({k: cm / 100 for k, cm in medidas.items()})
    cortes = maniqui.planos(cuerpo, partida)
    corte = cortes[0]["cabeza"]
    fotos = {f: leer(FUENTE / marcas[f]["foto"]) for f in FOTOS}
    craneo, ajuste = forma_de_las_fotos(cuerpo, partida, corte, marcas, fotos)
    orejas, los_ojos = partida[PUNTOS["oreja_lobulo_izq"], 1], partida[PUNTOS["ojo_int_izq"], 2]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    piezas, ict = maniqui.construir(cuerpo, craneo, *cortes), Ict()
    sitio = orejas, los_ojos, medidas["contorno_cabeza"] / 100 - PELO
    escultura, malla, camaras = cara(ict, {f: ajuste.camara(f) for f in FOTOS}, marcas, piezas, sitio, corte)
    v, triangulos = malla.capas[CARA], triangular(malla.cuadros)
    accesorios = anclas(
        (v, aristas_de(malla.cuadros)[0], escultura.centros["izq"][2], orejas),
        (partida, cuerpo.aristas_tronco, cuerpo.articulacion(partida, "l-eye")[2], orejas),
    )

    # 2. Color.
    nace = Nacimiento(
        SimpleNamespace(v=v, triangulos=triangulos), marcas["perfil"]["linea_pelo"], camaras["perfil"], los_ojos,
        marcas["peinado"]["nacimiento_frente"],
    )
    tono, de_oreja = pintar(ict, malla, escultura, piezas, corte, camaras, fotos, nace, marcas["peinado"])

    # 3. Pelo, separado en lo que taparía una gorra y lo que no.
    pelo = peinar(malla, de_oreja, piezas, nace, marcas, camaras)

    # 4. Nodos del contrato.
    montar(ict, escultura, malla, pelo, fotos["frente"], marcas["frente"]["iris"], tono, accesorios)
    revision.cabeza(maniqui.REVISION, SALIDA, maniqui.SALIDA, tono, camaras, fotos)


if __name__ == "__main__":
    main()
