"""Ajusta a la vez las tres cámaras y la forma de la cabeza a los puntos marcados en las fotos."""

from pathlib import Path

import bpy
import numpy as np
from cuerpo import activar_mpfb, unidad

from .geometria import Camara, escalon, normales, triangular, vector_de_giro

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

# Dónde está cada punto en la cabeza de partida: vista y milímetros desde el punto medio de los
# ojos, hacia la izquierda (de frente) o hacia delante (de perfil) y hacia arriba.
SEPARACION = 34.6  # del centro a cada ojo, en la cabeza con la que se tomaron
EN_EL_CENTRO = {
    "nariz_punta": ("perfil", 40.2, -37.1),
    "entrecejo": ("perfil", 22.2, 4.9),
    "subnasal": ("perfil", 31.2, -49.1),
    "surco_menton": ("perfil", 24.2, -89.1),
    "menton_frente": ("perfil", 23.2, -102.1),
    "boca_centro": ("frente", 0, -70.5),
}
A_LOS_LADOS = {
    "ojo_ext": ("frente", 50, -2.1),
    "ojo_int": ("frente", 20, -3.6),
    "parpado_sup": ("frente", 37, 1.9),
    "parpado_inf": ("frente", 36, -5.3),
    "aleta": ("frente", 21.3, -40.1),
    "boca": ("frente", 26.5, -71.6),
    "oreja_arriba": ("perfil", -80.8, 6.9),
    "oreja_atras": ("perfil", -96.3, -12.1),
    "oreja_lobulo": ("perfil", -74.8, -47.1),
    "trago": ("perfil", -70.8, -25.1),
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

    malla = objeto.data
    uv = np.empty(len(malla.loops) * 2)
    malla.uv_layers[0].data.foreach_get("uv", uv)
    bpy.data.objects.remove(objeto)
    return controles, uv.reshape(-1, 4, 2)


def puntos_de_la_malla(cuerpo, v):
    """Vértice de la malla que corresponde a cada punto marcado en las fotos.

    Las posiciones, en milímetros, son las de la cabeza de partida: se refieren al ojo y a la
    nariz para que sirvan con cualquier estatura.
    """
    ojos = (cuerpo.articulacion(v, "l-eye") + cuerpo.articulacion(v, "r-eye")) / 2
    mm = (v - [0, ojos[1], ojos[2]]) * 1000
    k = (cuerpo.articulacion(v, "l-eye")[0] - ojos[0]) * 1000 / SEPARACION
    cuadros = np.array([f for f in cuerpo.caras if cuerpo.de_cuerpo[list(f)].all()])
    n = normales(v, triangular(cuadros))
    piel = cuerpo.de_cuerpo & (mm[:, 2] > -170)

    def cerca(vista, a, z, lado=0):
        a, z = a * k, z * k
        if vista == "frente":
            distancia, fondo = np.hypot(mm[:, 0] - a, mm[:, 2] - z), mm[:, 1]
            validos = n[:, 1] < 0.3
        else:
            distancia, fondo = np.hypot(-mm[:, 1] - a, mm[:, 2] - z), -np.abs(mm[:, 0])
            validos = mm[:, 0] * lado > 0 if lado else np.abs(mm[:, 0]) < 1
        i = np.flatnonzero(piel & validos & (distancia < 7))
        return i[np.argmin(distancia[i] + 0.3 * (fondo[i] - fondo[i].min()))]

    labios = np.array(cuerpo.grupos["lips"])
    labios = labios[np.abs(mm[labios, 0]) < 1]
    puntos = {nombre: cerca(*donde) for nombre, donde in EN_EL_CENTRO.items()}
    puntos["labio_sup"] = labios[np.argmax(mm[labios, 2])]
    puntos["labio_inf"] = labios[np.argmin(mm[labios, 2])]
    for lado, s in (("der", -1), ("izq", 1)):
        for nombre, (vista, a, z) in A_LOS_LADOS.items():
            puntos[f"{nombre}_{lado}"] = cerca(vista, a * s if vista == "frente" else a, z, s)
    return puntos


def es_oreja(punto):
    return punto.startswith(("oreja", "trago"))


class Ajuste:
    """Cámaras de las fotos y forma de la cabeza, del cuello hacia arriba."""

    def __init__(self, cuerpo, v, marcas, tamanos, controles, corte):
        self.cuerpo, self.partida, self.marcas, self.controles = cuerpo, v, marcas, controles
        self.fotos = list(FOTOS)
        self.puntos = puntos_de_la_malla(cuerpo, v)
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
        self.libertad[np.unique(caras[cortadas])] = 0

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
            r.append((error / [[9 if es_oreja(k) else 4] for k in marcados]).ravel())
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
                tiron = (self.camara(foto), np.array(pixel, float), None, 2 if es_oreja(nombre) else 1)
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
        return self._suavizar(v)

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

    def errores(self, v):
        """Error medio de los puntos en cada foto, en píxeles."""
        sale = {}
        for foto in self.fotos:
            marcados = self.marcas[foto]["puntos"]
            u = self.camara(foto).proyectar(v[[self.puntos[k] for k in marcados]])[0]
            error = ((u - np.array(list(marcados.values()))) ** 2).sum(1)
            sale[foto] = round(float(np.sqrt(error.mean())), 1)
        return sale
