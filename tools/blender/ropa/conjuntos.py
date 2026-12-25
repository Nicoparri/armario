"""Comprueba que los artículos del catálogo que se llevan juntos no se atraviesan.

Lo hacen al terminar prendas.py y zapatillas.py. También se puede lanzar solo:
blender --background --factory-startup --python-exit-code 1 --python tools/blender/ropa/conjuntos.py
"""

import json
import sys
from itertools import product
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "tools/blender"))
from ropa.colision import importar, malla_de  # noqa: E402

INFERIOR = ("pantalon", "pantalon_corto", "falda")
CALZADO = ("zapatillas", "zapatos", "botas", "sandalias")
JUNTAS = (
    (("camiseta", "camisa", "jersey", "sudadera"), INFERIOR),
    (INFERIOR, CALZADO),
)


def _abrir(articulo, ocultas):
    """Lo que se ve de un artículo: su árbol de triángulos y puntos repartidos por ellos."""
    piezas = [o for o in importar(RAIZ / "public" / articulo["model"]) if o.name.split(".")[0] not in ocultas]
    v, t = malla_de(piezas)
    return BVHTree.FromPolygons(v.tolist(), t.tolist()), np.r_[v, v[t].mean(1)]


def comprobar(ident=None):
    """Escribe lo más cerca que queda cada pareja, o solo las de un artículo, y falla si alguna se corta."""
    catalogo = json.loads((RAIZ / "src/catalog/catalog.json").read_text(encoding="utf-8"))
    hechos = [a for a in catalogo if (RAIZ / "public" / a["model"]).exists()]
    malas = []
    for arriba, abajo in JUNTAS:
        for a, b in product(*([x for x in hechos if x["category"] in cuales] for cuales in (arriba, abajo))):
            if ident not in (None, a["id"], b["id"]):
                continue
            bpy.ops.wm.read_factory_settings(use_empty=True)
            (uno, puntos), (otro, suyos) = _abrir(a, b["hides"]), _abrir(b, a["hides"])
            cortes = len(uno.overlap(otro))
            hueco = min(arbol.find_nearest(p)[3] for arbol, donde in ((otro, puntos), (uno, suyos)) for p in donde)
            print(f"{a['id']} con {b['id']}: {cortes} cruces, a {hueco * 1000:.1f} mm")
            malas += [f"{a['id']} y {b['id']}"] * bool(cortes)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if malas:
        raise SystemExit(f"Se atraviesan: {', '.join(malas)}")


if __name__ == "__main__":
    comprobar()
