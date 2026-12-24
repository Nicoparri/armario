"""Genera las prendas de tela del catálogo en public/models/prendas/.

Uso: blender --background --factory-startup --python tools/blender/prendas.py -- <id>
Necesita public/models/maniqui.glb, las fotos y las marcas de privado/ropa/ y, si la prenda va
encima de otra, el modelo de esa otra: genera antes la de debajo. Las texturas y las imágenes de
revisión se quedan en privado/salida/. Al final comprueba que no atraviesa nada de lo que se lleva con ella.
La prenda se cose con los brazos del maniquí abiertos, cae con ellos hasta su pose de reposo y lleva su esqueleto.
Tarda unos cuatro minutos.

Para añadir una prenda:
1. Sus marcas en privado/ropa/marcas.json: por cada foto (`delante` y `detras`), el archivo, la
   gravedad que anotó el móvil, dos parejas de puntos simétricos y los tramos del contorno de media
   prenda en píxeles de la foto original. Las costuras y los dibujos, igual. Si un bordado sale demasiado
   pequeño en su foto, `bordado_de` dice en qué otra prenda está el mismo y `bordado`, dónde va en esta.
2. Un módulo en ropa/ con lo mismo que los que ya hay: `ENCUADRE`, `ESCALA`, `PASO` y `TEJIDO`; `trazos`,
   que pasa las marcas a metros; `patron`, que cose los paneles; `simular`, que los deja caer, y `montar`,
   que pinta y crea los nodos. `tela.colocar` pone solo el delante y el detrás: con más paneles hay que
   darle el lugar y el lado de cada punto, como en ropa/sudadera.py.
   ropa/chandal.py tiene lo común a las prendas del chándal gris: color, tejidos, bordado y cordones.
3. Su línea en PRENDAS, con las prendas sobre las que cae.
"""

import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cabeza.geometria import normales  # noqa: E402
from esqueleto import Muneco  # noqa: E402
from ropa import camiseta, conjuntos, malla, pantalon, revisar, sudadera, tela  # noqa: E402
from ropa.probador import Probador  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
MODELOS = RAIZ / "public/models"
MANIQUI = MODELOS / "maniqui.glb"
FOTOS = RAIZ / "privado/ropa"
SALIDA = RAIZ / "privado/salida"

# Módulo de cada prenda y las que lleva debajo.
PRENDAS = {
    "camiseta-entrenamiento-fcb": (camiseta, ["pantalon-nike-just-do-it"]),
    "pantalon-nike-just-do-it": (pantalon, []),
    "sudadera-nike-just-do-it": (sudadera, ["pantalon-nike-just-do-it"]),
}


def main():
    ident = sys.argv[sys.argv.index("--") + 1]
    modulo, debajo = PRENDAS[ident]
    prendas = [ident, *debajo]
    modelos = [MODELOS / f"prendas/{p}.glb" for p in prendas]
    todas = json.loads((FOTOS / "marcas.json").read_text(encoding="utf-8"))
    marcas = todas[ident]
    if "bordado_de" in marcas:
        marcas["bordado_de"] = todas[marcas["bordado_de"]]
    texturas = SALIDA / f"texturas-{ident}"
    texturas.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    probador = Probador(Muneco(MANIQUI), [Muneco(ruta) for ruta in modelos[1:]])
    lineas = modulo.trazos(marcas)
    simulada, x, pesos = modulo.simular(lineas, probador)
    x = malla.suavizar(x, simulada.caras, 4, simulada.guias)
    tejida = modulo.patron(lineas, modulo.PASO)
    pesos = tela.pasar_a(tejida, simulada, pesos)
    x = tela.pasar_a(tejida, simulada, x, normales(x, simulada.caras))
    # Otra vez en la malla final: el paso de una a otra deja dientes en las costuras y en los bordes.
    x = malla.separar(malla.suavizar(x, tejida.caras, 4, tejida.guias), probador.campo, modulo.TEJIDO.grosor)
    modulo.montar(tejida, x, lineas, marcas, FOTOS, texturas)
    malla.exportar(modelos[0], probador.muneco.donde, x, pesos)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    print(f"{ident}: {modelos[0].stat().st_size} bytes, a {revisar.holgura(modelos[0], probador.campo) * 1000:.1f} mm")

    catalogo = json.loads((RAIZ / "src/catalog/catalog.json").read_text(encoding="utf-8"))
    ocultas = {articulo["id"]: articulo["hides"] for articulo in catalogo}
    revisar.revisar(
        SALIDA / "revision/ropa", ident, modulo, marcas, FOTOS, MANIQUI, modelos, [ocultas[p] for p in prendas],
        SALIDA / "mi-cabeza.glb",
    )
    conjuntos.comprobar(ident)


if __name__ == "__main__":
    main()
