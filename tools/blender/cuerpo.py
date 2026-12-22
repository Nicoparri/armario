"""Cuerpo de MakeHuman (MPFB) ajustado a unas medidas y puesto en pose A.

Trabaja con matrices de numpy: los ajustes de MPFB son sumas de desplazamientos, así que
no hace falta que Blender recalcule la malla en cada prueba. Longitudes en metros, Z hacia
arriba y el frente hacia -Y, como en Blender. Aquí no hay ninguna medida personal.
"""

import json
import math
from pathlib import Path

import addon_utils
import bpy
import numpy as np

MPFB = "bl_ext.blender_org.mpfb"

# Cada ajuste suma los objetivos de MPFB indicados, en su versión `incr` o `decr` según el signo.
AJUSTES = {
    "pecho": ["measure-bust-circ"],
    "torax": ["measure-underbust-circ"],
    "cintura": ["measure-waist-circ"],
    "cadera": ["measure-hips-circ"],
    "hombros": ["measure-shoulder-dist"],
    "espalda": ["torso-vshape"],
    "torso": ["torso-scale-vert"],
    "brazo": ["measure-upperarm-length"],
    "antebrazo": ["measure-lowerarm-length"],
    "muslo": ["measure-upperleg-height"],
    "pierna": ["measure-lowerleg-height"],
    "muneca": ["measure-wrist-circ"],
    "pie": ["l-foot-scale", "r-foot-scale"],
    "cabeza": ["head-scale-horiz", "head-scale-depth", "head-scale-vert"],
}

# Retoque fijo, igual para cualquier medida: MPFB hace las orejas despegadas, los ojos cerrados
# y la mandíbula blanda.
RETOQUES = {"chin-jaw-drop-decr": 0.3, "chin-width-incr": 0.3, "head-fat-decr": 0.3}
for _objetivo, _peso in {
    "ear-flap-decr": 0.8, "ear-scale-decr": 0.25, "eye-height2-incr": 0.4, "eye-scale-incr": 0.3,
    "cheek-bones-incr": 0.4,
}.items():
    RETOQUES |= {f"{lado}-{_objetivo}": _peso for lado in "lr"}

DEDOS = [f"finger{d}-{f}" for d in range(1, 6) for f in range(1, 4)]
HUESOS_MANO = ["wrist", *(f"metacarpal{i}" for i in range(1, 5)), *DEDOS]
DEDOS_PIE = [f"toe{d}-{f}" for d in range(1, 6) for f in range(1, 4) if (d, f) != (1, 3)]
HUESOS_PIE = ["foot", *DEDOS_PIE]
HUESOS_ANTEBRAZO = ["lowerarm01", "lowerarm02", *HUESOS_MANO]
HUESOS_BRAZO = ["upperarm01", "upperarm02", *HUESOS_ANTEBRAZO]
HUESOS_PIERNA = ["lowerleg01", "lowerleg02", *HUESOS_PIE]
HUESOS_MUSLO = ["upperleg01", "upperleg02", *HUESOS_PIERNA]


def unidad(v):
    return np.asarray(v, float) / np.linalg.norm(v)


def perimetro(puntos):
    """Longitud de una cinta tensa alrededor de unos puntos del plano."""
    puntos = sorted(set(map(tuple, np.round(puntos, 6))))

    def media(lista):
        borde = []
        for q in lista:
            while len(borde) > 1:
                (ax, ay), (bx, by) = borde[-2], borde[-1]
                if (bx - ax) * (q[1] - ay) - (by - ay) * (q[0] - ax) > 0:
                    break
                borde.pop()
            borde.append(q)
        return borde[:-1]

    borde = media(puntos) + media(puntos[::-1])
    return sum(math.dist(borde[i], borde[i - 1]) for i in range(len(borde)))


class Cuerpo:
    """Malla base de MPFB con sus ajustes, pesos y articulaciones."""

    def __init__(self, macros):
        from bl_ext.blender_org.mpfb.services.humanservice import HumanService
        from bl_ext.blender_org.mpfb.services.locationservice import LocationService
        from bl_ext.blender_org.mpfb.services.targetservice import TargetService

        info = TargetService.get_default_macro_info_dict()
        info.update(macros)
        objeto = HumanService.create_human(mask_helpers=False, scale=0.1, macro_detail_dict=info)
        malla = objeto.data
        n = len(malla.vertices)

        def leer(clave):
            datos = np.empty(n * 3)
            clave.data.foreach_get("co", datos)
            return datos.reshape(-1, 3)

        claves = malla.shape_keys.key_blocks
        referencia = leer(claves[0])
        self.base = referencia + sum(c.value * (leer(c) - referencia) for c in claves[1:])

        def delta(nombre):
            if nombre not in malla.shape_keys.key_blocks:
                ruta = TargetService.target_full_path(nombre)
                TargetService.load_target(objeto, ruta, weight=0.0, name=nombre)
            return leer(malla.shape_keys.key_blocks[nombre]) - referencia

        self.base += sum(peso * delta(nombre) for nombre, peso in RETOQUES.items())
        self.deltas = {
            (ajuste, signo): sum(delta(f"{objetivo}-{signo}") for objetivo in objetivos)
            for ajuste, objetivos in AJUSTES.items()
            for signo in ("incr", "decr")
        }

        grupos = {g.index: g.name for g in objeto.vertex_groups}
        self.grupos = {}
        for v in malla.vertices:
            for g in v.groups:
                self.grupos.setdefault(grupos[g.group], []).append(v.index)
        self.caras = [tuple(p.vertices) for p in malla.polygons]
        self.aristas = np.array([tuple(a.vertices) for a in malla.edges])
        uv = np.empty(len(malla.loops) * 2)
        malla.uv_layers[0].data.foreach_get("uv", uv)
        self.uv = uv.reshape(-1, 4, 2)  # una fila por esquina de cada cara

        datos = Path(LocationService.get_mpfb_data("rigs")) / "standard/weights.default.json"
        pesos = json.loads(datos.read_text())["weights"]
        self.pesos = {}
        for hueso, lista in pesos.items():
            w = np.zeros(n)
            for indice, peso in lista:
                w[indice] = peso
            self.pesos[hueso] = w
        total = sum(self.pesos.values())
        self.pesos = {h: w / np.where(total > 0, total, 1) for h, w in self.pesos.items()}

        cuerpo = self.mascara("body")
        brazos = self.peso(HUESOS_BRAZO, "L") + self.peso(HUESOS_BRAZO, "R") > 0.5
        self.de_cuerpo = cuerpo
        self.aristas_cuerpo = self.aristas[cuerpo[self.aristas].all(1)]
        self.aristas_tronco = self.aristas[(cuerpo & ~brazos)[self.aristas].all(1)]
        bpy.data.objects.remove(objeto)

    def mascara(self, grupo):
        m = np.zeros(len(self.base), bool)
        m[self.grupos[grupo]] = True
        return m

    def peso(self, huesos, lado):
        return sum(self.pesos[f"{h}.{lado}"] for h in huesos)

    def articulacion(self, v, nombre):
        return v[self.grupos[f"joint-{nombre}"]].mean(0)

    def forma(self, pesos, escala):
        v = self.base.copy()
        for ajuste, w in pesos.items():
            v += abs(w) * self.deltas[ajuste, "incr" if w >= 0 else "decr"]
        v *= escala
        v[:, 2] -= v[self.de_cuerpo, 2].min()
        return v

    def fina(self, v):
        """Piel del cuerpo subdividida una vez: vértices, cuadros y uv por esquina."""
        caras = np.array(self.caras)
        piel = self.de_cuerpo[caras].all(1)
        malla = bpy.data.meshes.new("fina")
        malla.from_pydata(v.tolist(), [], caras[piel].tolist())
        malla.uv_layers.new(name="UVMap").data.foreach_set("uv", self.uv[piel].ravel())
        objeto = bpy.data.objects.new("fina", malla)
        bpy.context.scene.collection.objects.link(objeto)
        objeto.modifiers.new("suave", "SUBSURF").levels = 1
        lisa = objeto.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        p = np.empty(len(lisa.vertices) * 3)
        esquinas = np.empty(len(lisa.loops), int)
        uv = np.empty(len(lisa.loops) * 2)
        lisa.vertices.foreach_get("co", p)
        lisa.loops.foreach_get("vertex_index", esquinas)
        lisa.uv_layers[0].data.foreach_get("uv", uv)
        bpy.data.objects.remove(objeto)
        bpy.data.meshes.remove(malla)
        cuadros, uv = esquinas.reshape(-1, 4), uv.reshape(-1, 4, 2)
        usados, cuadros = np.unique(cuadros, return_inverse=True)
        return p.reshape(-1, 3)[usados], cuadros.reshape(-1, 4), uv

    # --- medidas ---------------------------------------------------------------------------

    def corte(self, v, punto, normal, aristas):
        """Puntos donde un plano corta la malla, en coordenadas del propio plano."""
        normal = unidad(normal)
        d = (v - punto) @ normal
        a, b = aristas[(d[aristas[:, 0]] > 0) != (d[aristas[:, 1]] > 0)].T
        t = (d[a] / (d[a] - d[b]))[:, None]
        p = v[a] + t * (v[b] - v[a])
        eje = unidad(np.cross(normal, [0, 1, 0] if abs(normal[1]) < 0.9 else [1, 0, 0]))
        return np.c_[(p - punto) @ eje, (p - punto) @ np.cross(normal, eje)], p

    def contorno(self, v, z):
        return perimetro(self.corte(v, np.array([0, 0, z]), (0, 0, 1), self.aristas_tronco)[0])

    def alturas(self, v):
        """Alturas de referencia, sacadas de la forma del cuerpo."""
        _, medio = self.corte(v, np.zeros(3), (1, 0, 0), self.aristas_tronco)
        entrepierna = medio[:, 2].min()
        pecho = v[self.grupos["nipple"], 2].mean()
        candidatas = np.linspace(entrepierna + 0.10, pecho - 0.10, 25)
        contornos = [self.contorno(v, z) for z in candidatas]
        return {
            "entrepierna": entrepierna,
            "pecho": pecho,
            "cintura": candidatas[int(np.argmin(contornos))],
            "cejas": self.articulacion(v, "l-eye")[2] + 0.035,
        }

    def medir(self, v):
        """Las mismas medidas que `medidas.json`, tomadas sobre el modelo."""
        z = self.alturas(v)
        hombro, codo, muneca = (self.articulacion(v, f"l-{n}") for n in ("shoulder", "elbow", "hand"))
        antebrazo = unidad(muneca - codo)

        zona = self.peso(HUESOS_BRAZO, "L") > 0.5
        aristas_brazo = self.aristas[(self.de_cuerpo & zona)[self.aristas].all(1)]
        cinta, _ = self.corte(v, muneca - antebrazo * 0.02, antebrazo, aristas_brazo)

        pie = v[self.de_cuerpo & (self.peso(HUESOS_PIE, "L") > 0.5)][:, :2]
        direcciones = [(math.sin(a), math.cos(a)) for a in np.linspace(0, math.pi, 90)]
        cadera = np.linspace(z["entrepierna"] + 0.01, z["cintura"] - 0.03, 15)
        return {
            "altura": np.ptp(v[self.de_cuerpo, 2]),
            "pecho": self.contorno(v, z["pecho"]),
            "cintura": self.contorno(v, z["cintura"]),
            "cadera": max(self.contorno(v, h) for h in cadera),
            # De hueso a hueso (2 cm por fuera de cada articulación), con la cinta por la espalda,
            # que se curva y mide en torno a un 5 % más que en línea recta.
            "hombros": 2 * (hombro[0] + 0.02) * 1.05,
            # Del hueso del hombro, unos 2 cm por encima de la articulación, a la muñeca.
            "largo_brazo": math.dist(hombro, codo) + math.dist(codo, muneca) + 0.02,
            "largo_pierna": z["entrepierna"],
            "contorno_cabeza": self.contorno(v, z["cejas"]),
            "contorno_muneca": perimetro(cinta),
            "largo_pie": max(np.ptp(pie @ np.array(d)) for d in direcciones),
        }

    # --- pose ------------------------------------------------------------------------------

    def posar(self, v, apertura_brazos=35, separacion_pies=0.25):
        """Pose A: brazos rectos a `apertura_brazos` grados de la vertical y piernas casi rectas."""
        nuevo = v.copy()
        for lado, s in (("l", 1), ("r", -1)):
            letra = lado.upper()
            punto = {n: self.articulacion(v, f"{lado}-{n}") for n in
                     ("shoulder", "elbow", "hand", "upper-leg", "knee", "ankle")}
            a = math.radians(apertura_brazos)
            brazo = unidad([s * math.sin(a), 0.03, -math.cos(a)])
            antebrazo = unidad([s * math.sin(a), -0.06, -math.cos(a)])
            self._doblar(nuevo, v, letra, [
                (HUESOS_BRAZO, punto["shoulder"], punto["elbow"], brazo),
                (HUESOS_ANTEBRAZO, punto["elbow"], punto["hand"], antebrazo),
            ])
            cadera, largo = punto["upper-leg"], punto["upper-leg"][2] - punto["ankle"][2]
            pierna = unidad([s * separacion_pies / 2 - cadera[0], 0, -largo])
            self._doblar(nuevo, v, letra, [
                (HUESOS_MUSLO, cadera, punto["knee"], pierna),
                (HUESOS_PIERNA, punto["knee"], punto["ankle"], pierna),
                (HUESOS_PIE, punto["ankle"], None, None),
            ])
        nuevo[:, 2] -= nuevo[self.de_cuerpo, 2].min()
        return nuevo

    def _doblar(self, nuevo, v, letra, cadena):
        """Gira una cadena de huesos. Cada tramo apunta a su dirección; sin ella, solo se traslada."""
        transformaciones = []
        origen_movido = cadena[0][1]
        for _, origen, fin, direccion in cadena:
            giro = np.eye(3) if fin is None else rotacion(unidad(fin - origen), direccion)
            transformaciones.append((giro, origen, origen_movido))
            if fin is not None:
                origen_movido = origen_movido + giro @ (fin - origen)
        # El peso de cada tramo es el de sus huesos menos el de los tramos siguientes.
        for i, (giro, origen, destino) in enumerate(transformaciones):
            w = self.peso(cadena[i][0], letra)
            if i + 1 < len(cadena):
                w = w - self.peso(cadena[i + 1][0], letra)
            # Los vértices auxiliares de las articulaciones tienen su propio peso en MPFB.
            nuevo += w[:, None] * ((v - origen) @ giro.T + destino - v)


def rotacion(desde, hasta):
    """Giro mínimo que lleva una dirección a otra."""
    eje, coseno = np.cross(desde, hasta), float(desde @ hasta)
    x, y, z = eje
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + k + k @ k / (1 + coseno)


def ajustar(cuerpo, objetivo, iteraciones=14, regularizacion=0.25):
    """Busca los ajustes más suaves que cumplen las medidas, ya en pose A."""
    nombres = list(AJUSTES)
    medidas = list(objetivo)
    meta = np.array([objetivo[m] for m in medidas])

    def evaluar(x):
        v = cuerpo.posar(cuerpo.forma(dict(zip(nombres, x)), x[-1]))
        m = cuerpo.medir(v)
        return v, np.array([m[k] for k in medidas])

    x = np.zeros(len(nombres) + 1)
    x[-1] = objetivo["altura"] / cuerpo.medir(cuerpo.posar(cuerpo.forma({}, 1)))["altura"]
    limite = np.r_[np.ones(len(nombres)), np.inf]
    freno = np.diag(np.r_[np.full(len(nombres), regularizacion), 0])
    for _ in range(iteraciones):
        _, actual = evaluar(x)
        jacobiano = np.empty((len(medidas), len(x)))
        for i in range(len(x)):
            paso = 0.05 if i < len(nombres) else 0.01
            y = x.copy()
            y[i] += paso if x[i] <= 0.9 or i == len(nombres) else -paso
            jacobiano[:, i] = (evaluar(y)[1] - actual) / (y[i] - x[i])
        # Mínimos cuadrados en centímetros, con penalización a los ajustes extremos.
        a = np.r_[jacobiano * 100, freno]
        b = np.r_[(meta - actual) * 100, -freno @ x]
        x = np.clip(x + 0.8 * np.linalg.lstsq(a, b, rcond=None)[0], -limite, limite)
    v, final = evaluar(x)
    coste = float(np.sum(((meta - final) * 100) ** 2) + np.sum((freno @ x) ** 2))
    return v, dict(zip(medidas, final)), dict(zip([*nombres, "escala"], x)), coste


def activar_mpfb():
    """Activa MPFB solo en esta ejecución, sin tocar las preferencias guardadas."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if addon_utils.enable(MPFB, default_set=True) is None:
        raise SystemExit("Falta la extensión MPFB en Blender.")
