"""Zapatillas de `privado/ropa/`: genera el GLB de una a partir de sus dos fotos.

blender --background --factory-startup --python tools/blender/zapatillas.py -- <id> [--sin-cache]

Se modela la izquierda, con la forma de las fotos, y se refleja para la derecha. Lo común está en los
módulos de `calzado/`. Con `--sin-cache` se vuelven a ajustar las cámaras, que si no se guardan con las texturas.
Lo de cada modelo está en su módulo, que tiene que ofrecer:

- `TOMA` y `ASIENTO`: de qué se parte para ajustar las fotos y dónde queda el pie dentro.
- `COMPACTO`: si las normales se guardan en 8 bits (la Lightstrike es anterior y va sin ello).
- `FRANJAS`: las filas de cada foto en las que sale, para compararla al revisar.
- `dar_forma(marcas, vistas, curvas, puntos, pie)`: sus superficies, ya puestas en el pie.
- `tocan_el_pie(z)`: las que el pie no puede atravesar.
- `vestir(marcas, vistas, fotos, z, carpeta)`: el `Montaje`, con los materiales y todas las piezas.
"""

import json
import sys
from pathlib import Path

import bpy

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools/blender"))

from cabeza.imagen import leer  # noqa: E402
from calzado import court_vision, lightstrike, montaje, revisar, spezial  # noqa: E402
from esqueleto import Muneco  # noqa: E402
from ropa import conjuntos  # noqa: E402

ROPA = RAIZ / "privado/ropa"
MANIQUI = RAIZ / "public/models/maniqui.glb"
MODELOS = {
    "zapatillas-adidas-lightstrike": lightstrike,
    "zapatillas-adidas-spezial": spezial,
    "zapatillas-nike-court-vision": court_vision,
}


def hacer(ident):
    modelo, salida = MODELOS[ident], RAIZ / f"public/models/prendas/{ident}.glb"
    texturas, revision = (RAIZ / "privado/salida" / sitio / ident for sitio in ("zapatillas", "revision/zapatillas"))
    texturas.mkdir(parents=True, exist_ok=True)
    marcas = json.loads((ROPA / "marcas-zapatillas.json").read_text(encoding="utf-8"))[ident]
    fotos = [leer(ROPA / nombre) for nombre in marcas["fotos"]]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    pie = montaje.cargar_pie(MANIQUI, modelo.ASIENTO)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    centro = (fotos[0].shape[1] / 2, fotos[0].shape[0] / 2)
    vistas, puntos, curvas = montaje.reconstruir(marcas, centro, modelo.TOMA, texturas)
    z = modelo.dar_forma(marcas, vistas, curvas, puntos, pie)
    revisar.comprobar_el_pie(pie, modelo.tocan_el_pie(z))
    juntas = modelo.vestir(marcas, vistas, fotos, z, texturas)
    juntas.montar("calzado_izq", 1), juntas.montar("calzado_der", -1)
    bpy.ops.export_scene.gltf(
        filepath=str(salida), export_format="GLB", export_yup=True, export_image_format="JPEG"
    )
    montaje.poner_huesos(salida, Muneco(MANIQUI).donde, modelo.COMPACTO)
    print(f"{salida.relative_to(RAIZ)}: {salida.stat().st_size} bytes")
    revisar.todo(revision, salida, MANIQUI, vistas, fotos, modelo)
    conjuntos.comprobar(ident)


def main():
    pedidos = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    pedidos = [p for p in pedidos if not p.startswith("--")]
    if not pedidos or not set(pedidos) <= set(MODELOS):
        raise SystemExit(f"Falta decir cuál: {', '.join(MODELOS)}")
    for ident in pedidos:
        hacer(ident)


if __name__ == "__main__":
    main()
