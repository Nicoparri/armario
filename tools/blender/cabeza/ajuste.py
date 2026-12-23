"""Ajusta a la vez las tres cámaras y la forma de la cabeza a los puntos marcados en las fotos."""

from pathlib import Path

import bpy
import numpy as np
from cuerpo import activar_mpfb, unidad
from mathutils.kdtree import KDTree

from .geometria import ESPEJO, Camara, escalon, vector_de_giro

FOTOS = {"frente": 0, "tres_cuartos": 32, "perfil": 88}  # giro aproximado de cada una, en grados
CONTORNOS = [
    ("frente", "contorno"),
    ("tres_cuartos", "contorno"),
    ("perfil", "contorno"),
    ("frente", "contorno_lados"),
    ("frente", "contorno_oreja"),
]
CATEGORIAS = "head forehead eyebrows eyes nose mouth ears chin cheek".split()
OPUESTOS = [
    ("incr", "decr"),
    ("up", "down"),
    ("forward", "backward"),
    ("out", "in"),
    ("convex", "concave"),
    ("uncompress", "compress"),
]

# Vértice de MPFB que corresponde a cada punto marcado en las fotos.
PUNTOS = {
    "nariz_punta": 5134,
    "entrecejo": 169,
    "subnasal": 317,
    "surco_menton": 724,
    "menton_frente": 5211,
    "boca_centro": 523,
    "labio_sup": 362,
    "labio_inf": 5337,
    "ojo_ext_der": 6780,
    "ojo_int_der": 4869,
    "parpado_sup_der": 1,
    "parpado_inf_der": 6774,
    "aleta_der": 336,
    "boca_der": 429,
    "oreja_arriba_der": 5413,
    "oreja_atras_der": 5419,
    "oreja_lobulo_der": 5743,
    "trago_der": 5616,
    "ojo_ext_izq": 13376,
    "ojo_int_izq": 11487,
    "parpado_sup_izq": 6785,
    "parpado_inf_izq": 13370,
    "aleta_izq": 7098,
    "boca_izq": 7189,
    "oreja_arriba_izq": 12012,
    "oreja_atras_izq": 12018,
    "oreja_lobulo_izq": 12340,
    "trago_izq": 12213,
}

RIGIDEZ = 1.6  # cuánto cuesta alejarse de la cabeza de partida
LIMITE = 1.3  # valor máximo de un control facial


def cargar_objetivos(cuerpo, v):
    """Controles faciales de MPFB, con signo: (nombre, desplazamiento positivo, negativo o None)."""
    activar_mpfb()
    from bl_ext.blender_org.mpfb.services.humanservice import HumanService
    from bl_ext.blender_org.mpfb.services.locationservice import LocationService
    from bl_ext.blender_org.mpfb.services.targetservice import TargetService

    objeto = HumanService.create_human(mask_helpers=False, scale=0.1)
    claves = objeto.data.shape_keys.key_blocks

    def leer(clave):
        datos = np.empty(len(v) * 3, np.float32)
        clave.data.foreach_get("co", datos)
        return datos.reshape(-1, 3)

    escala = np.ptp(v[cuerpo.de_cuerpo, 2]) / np.ptp(cuerpo.base[cuerpo.de_cuerpo, 2])
    referencia, deltas = leer(claves[0]), {}
    for categoria in CATEGORIAS:
        carpeta = Path(LocationService.get_mpfb_data("targets")) / categoria
        for ruta in sorted(carpeta.glob("*.target.gz")):
            nombre = ruta.name.removesuffix(".target.gz")
            if nombre.startswith("head-age"):
                continue
            TargetService.load_target(objeto, str(ruta), weight=0.0, name=nombre)
            deltas[nombre] = (leer(claves[nombre]) - referencia) * escala

    controles = []
    while deltas:
        nombre = next(iter(deltas))
        raiz, _, final = nombre.rpartition("-")
        pareja = next((p for p in OPUESTOS if final in p and all(f"{raiz}-{x}" in deltas for x in p)), None)
        if pareja:
            mas, menos = (deltas.pop(f"{raiz}-{x}") for x in pareja)
            controles.append((f"{raiz}-{pareja[0]}", mas, -menos))
        else:
            controles.append((nombre, deltas.pop(nombre), None))

    bpy.data.objects.remove(objeto)
    return controles


def es_oreja(punto):
    return punto.startswith(("oreja", "trago"))


def tolerancia(punto):
    """Error que se admite: mucho en las orejas y casi nada en los ojos."""
    return 2.2 if es_oreja(punto) else 0.35 if punto.startswith(("parpado", "ojo")) else 1


class Ajuste:
    """Cámaras de las fotos y forma de la cabeza, del cuello hacia arriba."""

    def __init__(self, cuerpo, v, marcas, tamanos, controles, corte):
        self.cuerpo, self.partida, self.marcas, self.controles = cuerpo, v, marcas, controles
        self.fotos = list(FOTOS)
        self.puntos = PUNTOS
        self.focales = {
            f: marcas["focal_35mm"] / 43.27 * np.hypot(*tamanos[f]) for f in self.fotos
        }
        self.tamanos = tamanos

        punto, normal, _ = corte
        self.sobre_corte = (v - punto) @ unidad(normal)
        caras = np.array(cuerpo.caras)
        cortadas = (self.sobre_corte[caras].min(1) < 0) & (self.sobre_corte[caras].max(1) > 0)
        # El borde del cuello no se mueve: tiene que encajar con el maniquí.
        self.libertad = escalon(self.sobre_corte, 0.004, 0.026)
        fijos = np.zeros(len(v), bool)
        for _ in range(2):  # dos filas de caras, porque la malla se subdivide
            fijos[caras[cortadas]] = True
            cortadas = fijos[caras].any(1)
        self.libertad[fijos] = 0

        cerca = self.sobre_corte > -0.03
        ojos = cuerpo.mascara("helper-l-eye") | cuerpo.mascara("helper-r-eye")
        self.activos = np.flatnonzero((cuerpo.de_cuerpo | ojos) & cerca)
        self.indice = np.full(len(v), -1)
        self.indice[self.activos] = np.arange(len(self.activos))
        self.de_oreja = np.isin(self.activos, cuerpo.grupos["ears"])
        self.de_piel = cuerpo.de_cuerpo[self.activos] & (self.sobre_corte[self.activos] > 0.002)

        freno = self.libertad[self.activos, None]
        self.mas = np.array([a[self.activos] * freno for _, a, _ in controles])
        self.menos = np.array(
            [(a if b is None else b)[self.activos] * freno for _, a, b in controles]
        )
        nombres = [n for n, _, _ in controles]
        self.parejas = np.array(
            [(i, nombres.index("r-" + n[2:])) for i, n in enumerate(nombres) if n.startswith("l-")]
        )
        self.pesos = np.zeros(len(controles))
        self.parametros = np.array([self._camara_inicial(f) for f in self.fotos])

    def _camara_inicial(self, foto):
        a = np.radians(FOTOS[foto])
        giro = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
        de_frente = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])
        centro = np.mean(list(self.marcas[foto]["puntos"].values()), axis=0)
        lejos = 0.45
        lado = (centro - np.array(self.tamanos[foto]) / 2) / self.focales[foto] * lejos
        return np.r_[vector_de_giro(de_frente @ giro), lado, lejos]

    def camara(self, foto, parametros=None):
        parametros = self.parametros if parametros is None else parametros
        return Camara(parametros[self.fotos.index(foto)], self.focales[foto], self.tamanos[foto])

    def forma(self, pesos):
        return (
            self.partida[self.activos]
            + np.einsum("p,pvc->vc", np.maximum(pesos, 0), self.mas)
            + np.einsum("p,pvc->vc", np.minimum(pesos, 0), self.menos)
        )

    def _contorno(self, foto, cual, proyectados):
        """Puntos de un contorno marcado y su normal hacia fuera."""
        curva = np.array(self.marcas[foto][cual], float)
        t = np.gradient(curva, axis=0) if cual == "contorno" else np.tile([0.0, 1.0], (len(curva), 1))
        n = np.c_[t[:, 1], -t[:, 0]]
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        centro = proyectados[self.indice[[self.puntos["boca_centro"], self.puntos["ojo_int_der"]]]]
        return curva, n * np.sign(((curva - centro.mean(0)) * n).sum(1))[:, None]

    def _silueta(self, curva, normales_, proyectados, oreja):
        """Vértice que forma la silueta en cada punto del contorno (-1 si no hay)."""
        candidatos = np.flatnonzero(self.de_piel & (self.de_oreja == oreja))
        elegidos = []
        for p, n in zip(curva, normales_):
            d = proyectados[candidatos] - p
            a_lo_largo, fuera = np.abs(d @ [-n[1], n[0]]), d @ n
            validos = (a_lo_largo < 14) & (np.abs(fuera) < 110)
            mejor = np.argmax(np.where(validos, fuera - 0.3 * a_lo_largo, -1e9))
            elegidos.append(candidatos[mejor] if validos.any() else -1)
        return np.array(elegidos)

    def residuos(self, parametros, pesos, siluetas=None, v=None):
        v = self.forma(pesos) if v is None else v
        proyectados = {f: self.camara(f, parametros).proyectar(v)[0] for f in self.fotos}
        r = []
        for foto in self.fotos:
            marcados = self.marcas[foto]["puntos"]
            error = proyectados[foto][self.indice[[self.puntos[k] for k in marcados]]]
            error = error - np.array(list(marcados.values()))
            r.append((error / [[4 * tolerancia(k)] for k in marcados]).ravel())
        nuevas = []
        for i, (foto, cual) in enumerate(CONTORNOS):
            curva, n = self._contorno(foto, cual, proyectados[foto])
            if siluetas is None:
                elegidos = self._silueta(curva, n, proyectados[foto], cual == "contorno_oreja")
            else:
                elegidos = siluetas[i]
            nuevas.append(elegidos)
            error = ((proyectados[foto][elegidos] - curva) * n).sum(1)
            r.append(np.where(elegidos >= 0, error, 0) / 6)
        r.append(2.5 * (pesos[self.parejas[:, 0]] - pesos[self.parejas[:, 1]]))
        # Las fotos no dicen dónde está la cabeza, solo su forma: se queda donde la de partida.
        marcados = list(self.puntos.values())
        r.append((v[self.indice[marcados]] - self.partida[marcados]).mean(0) * 1000)
        return np.concatenate(r), nuevas

    def resolver(self, iteraciones, con_forma):
        """Mínimos cuadrados de Gauss-Newton con derivadas numéricas."""
        camaras = self.parametros.size
        total = camaras + (len(self.pesos) if con_forma else 0)
        freno = np.r_[np.full(camaras, 1e-6), np.full(total - camaras, RIGIDEZ)]
        minimo = np.array([-LIMITE if b is not None else 0 for _, _, b in self.controles])
        for _ in range(iteraciones):
            r, siluetas = self.residuos(self.parametros, self.pesos)
            jacobiano = np.empty((len(r), total))
            for i in range(total):
                parametros, pesos = self.parametros.copy(), self.pesos.copy()
                if i < camaras:
                    paso = 1e-5
                    parametros.flat[i] += paso
                else:
                    paso = 0.02 if pesos[i - camaras] >= 0 else -0.02
                    pesos[i - camaras] += paso
                jacobiano[:, i] = (self.residuos(parametros, pesos, siluetas)[0] - r) / paso
            actual = np.r_[np.zeros(camaras), self.pesos][:total]
            a = jacobiano.T @ jacobiano + np.diag(freno**2)
            b = -jacobiano.T @ r - freno**2 * actual
            paso = np.linalg.lstsq(a, b, rcond=None)[0]
            self.parametros = self.parametros + np.clip(paso[:camaras], -0.25, 0.25).reshape(3, 6)
            if con_forma:
                cambio = np.clip(paso[camaras:], -0.5, 0.5)
                self.pesos = np.clip(self.pesos + cambio, minimo, LIMITE)

    def corregir(self, v, peinado):
        """Reparte con suavidad el error que los controles no pueden quitar."""
        tirones = {}  # vértice: lista de (cámara, píxel, normal o None, margen)
        for foto in self.fotos:
            for nombre, pixel in self.marcas[foto]["puntos"].items():
                tiron = (self.camara(foto), np.array(pixel, float), None, tolerancia(nombre))
                tirones.setdefault(self.puntos[nombre], []).append(tiron)
        _, siluetas = self.residuos(self.parametros, self.pesos, v=v[self.activos])
        for (foto, cual), elegidos in zip(CONTORNOS, siluetas):
            camara = self.camara(foto)
            curva, normales_ = self._contorno(foto, cual, camara.proyectar(v[self.activos])[0])
            for p, n, i in zip(curva, normales_, elegidos):
                if i >= 0:
                    tirones.setdefault(self.activos[i], []).append((camara, p, n, 1.5))
        for foto in self.fotos:
            self._craneo(foto, v, peinado, tirones)

        indices, cambios = np.array(list(tirones)), []
        for i, lista in tirones.items():
            a, b = [np.eye(3) * 0.35 * self.focales["frente"] / 500], [np.zeros(3)]
            for camara, pixel, normal, margen in lista:
                vecinos = v[i] + np.r_[np.zeros((1, 3)), np.eye(3) * 1e-4]
                u = camara.proyectar(vecinos)[0]
                derivada, error = (u[1:] - u[0]).T * 10, pixel - u[0]  # píxeles por milímetro
                if normal is not None:
                    derivada, error = normal[None] @ derivada, np.array([normal @ error])
                a.append(derivada / margen)
                b.append(error / margen)
            cambios.append(np.linalg.lstsq(np.concatenate(a), np.concatenate(b), rcond=None)[0])

        def nucleo(p, q):
            d2 = ((p[:, None] - q[None]) ** 2).sum(-1) * 1e6
            return (np.exp(-d2 / 2 / 11**2) + np.exp(-d2 / 2 / 32**2)) / 2

        matriz = nucleo(v[indices], v[indices]) + 0.12 * np.eye(len(indices))
        suaves = nucleo(v[self.activos], v[indices]) @ np.linalg.solve(matriz, np.array(cambios))
        v = v.copy()
        v[self.activos] += suaves / 1000 * self.libertad[self.activos, None]
        return v

    def _craneo(self, foto, v, peinado, tirones):
        """El cráneo es la silueta del pelo menos su grosor."""
        camara = self.camara(foto)
        silueta = np.array(self.marcas[foto]["pelo"], float)
        centro = np.array([silueta[:, 0].mean(), silueta[-1, 1]])
        u, z = camara.proyectar(v[self.activos])
        arriba = ~self.de_oreja & (self.libertad[self.activos] > 0.9)
        for p in silueta[slice(*self.marcas[foto]["craneo"])]:
            d = (p - centro) / np.linalg.norm(p - centro)
            a_lo_largo = np.abs((u - centro) @ [-d[1], d[0]])
            validos = np.flatnonzero(arriba & (a_lo_largo < 45))
            i = validos[np.argmax((u[validos] - centro) @ d - 0.3 * a_lo_largo[validos])]
            grosor = peinado["grosor"] + peinado["grosor_arriba"] * max(0, -d[1])
            pixel = p - d * grosor * camara.focal / z[i]
            tirones.setdefault(self.activos[i], []).append((camara, pixel, d, 2))

    def ejecutar(self):
        self.resolver(12, con_forma=False)
        self.resolver(10, con_forma=True)
        v = self.partida.copy()
        v[self.activos] = self.forma(self.pesos)
        for _ in range(6):
            v = self.corregir(v, self.marcas["peinado"])
        return self._abombar_los_ojos(self._suavizar(v))

    def _abombar_los_ojos(self, v):
        """Devuelve a los párpados la curva de la cabeza de partida, solo en profundidad.

        De lado, el borde de un párpado no se reconoce como un punto y el ajuste los deja planos:
        el globo acabaría hundido y la mirada se perdería al girar la cabeza.
        """
        cambio, v = v[:, 1] - self.partida[:, 1], v.copy()
        delante = np.zeros(len(v), bool)
        delante[self.activos] = self.partida[self.activos, 1] < -0.09
        for lado in ("izq", "der"):
            esquinas = [self.puntos[f"ojo_{e}_{lado}"] for e in ("ext", "int")]
            d = self.partida[:, [0, 2]] - self.partida[esquinas].mean(0)[[0, 2]]
            lejos = np.hypot(*d.T)
            # El hueso de alrededor sí se ve bien en las fotos: de él sale la profundidad del ojo.
            hueso = delante & self.cuerpo.de_cuerpo & (lejos > 0.021) & (lejos < 0.032)
            recta = np.polyfit(d[hueso, 0], cambio[hueso], 1)
            ajeno = np.polyval(recta, d[:, 0]) - cambio
            v[:, 1] += 0.75 * ajeno * delante * (1 - escalon(lejos, 0.010, 0.034))
        return v

    def _suavizar(self, v):
        """Alisa el desplazamiento, no la forma: quita bultos sin borrar los rasgos."""
        a, b = self.cuerpo.aristas_cuerpo.T
        vecinos = np.bincount(np.r_[a, b], minlength=len(v))[:, None]
        mueve = (self.libertad[:, None] > 0) & (vecinos > 0)
        d = v - self.partida
        for _ in range(2):
            suma = np.zeros_like(d)
            np.add.at(suma, a, d[b])
            np.add.at(suma, b, d[a])
            d = np.where(mueve, (d + suma / np.maximum(vecinos, 1)) / 2, d)
        return self.partida + d

    def armonizar(self, v, parecido):
        """Cara simétrica y a medio camino entre la de las fotos y la ideal de partida.

        Los ojos, que son lo que más identifica, se quedan como en las fotos.
        """
        arbol = KDTree(len(v))
        for i, p in enumerate(self.cuerpo.base):
            arbol.insert(p, i)
        arbol.balance()
        pareja = np.array([arbol.find(p)[1] for p in self.cuerpo.base * ESPEJO])
        cambio = v - self.partida
        cambio = (cambio + cambio[pareja] * ESPEJO) / 2
        ojos = [self.partida[self.puntos[f"parpado_sup_{lado}"]] for lado in ("izq", "der")]
        lejos = np.min([np.linalg.norm(self.partida - ojo, axis=1) for ojo in ojos], axis=0)
        parecido = 1 - (1 - parecido) * escalon(lejos, 0.018, 0.045)
        return self.partida + parecido[:, None] * cambio

    def retocar(self, v, retoques):
        """Aplica controles faciales con el valor indicado, iguales en los dos lados."""
        v, nombres = v.copy(), [n for n, _, _ in self.controles]
        for nombre, valor in retoques.items():
            hacia = self.mas if valor > 0 else self.menos
            v[self.activos] += valor * hacia[nombres.index(nombre)]
        return v

    def errores(self, v):
        """Error medio de los puntos en cada foto, en píxeles."""
        sale = {}
        for foto in self.fotos:
            marcados = self.marcas[foto]["puntos"]
            u = self.camara(foto).proyectar(v[[self.puntos[k] for k in marcados]])[0]
            error = ((u - np.array(list(marcados.values()))) ** 2).sum(1)
            sale[foto] = round(float(np.sqrt(error.mean())), 1)
        return sale
