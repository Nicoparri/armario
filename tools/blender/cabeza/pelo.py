"""Pelo: un volumen con el pelo de las fotos y, encima, mechones sueltos con transparencia.

La forma del peinado (grosor, largo, rizo, flequillo y color) está en `puntos.json`.
"""

import math

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from .geometria import aristas_de, escalon
from .imagen import a_srgb
from .malla import Malla
from .textura import Texeles, Vista, fondo_de

FRENTE = -0.075  # por delante de este plano manda el nacimiento del pelo de la frente
COLUMNAS = 8  # del atlas: 0-3 mechones normales, 4-5 interiores y oscuros, 6-7 finos
TRAMOS = 11
SOLAPE = 0.02  # el pelo de arriba baja un poco del borde de la gorra, para tapar la unión


def unitario(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


class Peinado:
    def __init__(self, malla, marcas, camara_perfil, referencias, orejas):
        self.malla, self.estilo, self.orejas = malla, marcas["peinado"], orejas
        self.ojos = referencias["ojo_int_der"][2]
        self.arbol = BVHTree.FromPolygons(malla.v.tolist(), malla.triangulos.tolist())
        self.linea = np.array(
            [self._en_la_cabeza(camara_perfil, p) for p in marcas["perfil"]["linea_pelo"]]
        )[:, 1:]

    def _en_la_cabeza(self, camara, pixel):
        origen, rayo = camara.posicion, camara.rayo(pixel)
        choque = self.arbol.ray_cast(Vector(origen), Vector(rayo))[0]
        if choque is None:
            return origen + rayo * ((-0.05 - origen[0]) / rayo[0])
        return np.array(choque)

    def dentro(self, p):
        """Distancia con signo al borde del pelo: positiva donde hay pelo."""
        a, b = self.linea[:-1], self.linea[1:]
        q = p[:, None, 1:]
        t = np.clip(((q - a) * (b - a)).sum(-1) / ((b - a) ** 2).sum(-1), 0, 1)[..., None]
        d = np.linalg.norm(q - a - t * (b - a), axis=-1)
        k = d.argmin(1)
        tramo, v = (b - a)[k], q[:, 0] - a[k]
        lado = tramo[:, 1] * v[:, 0] - tramo[:, 0] * v[:, 1]
        lateral = d[np.arange(len(p)), k] * np.sign(lado)
        return np.where(p[:, 1] < FRENTE, p[:, 2] - self.ojos - 0.062, lateral)

    def zonas(self, p):
        """Cuánto pertenece cada punto a la parte de atrás, la de arriba, el flequillo y la nuca."""
        y, z = p[..., 1], p[..., 2] - self.ojos
        atras = escalon(y, 0.0, 0.06)
        arriba = escalon(z, 0.05, 0.10)
        flequillo = escalon(-y, 0.05, 0.10) * escalon(z, 0.04, 0.07)
        return atras, arriba, flequillo, atras * (1 - escalon(z, -0.05, 0.0))

    def corto(self, p, dentro):
        """De 0 a 1: el pelo se acorta al acercarse a su borde, menos en la frente."""
        return np.where(p[..., 1] > FRENTE, escalon(dentro, 0.0, 0.026), 1.0)

    def altura(self, p, dentro):
        e = self.estilo
        atras, arriba, flequillo, nuca = self.zonas(p)
        grosor = e["grosor"] + e["grosor_arriba"] * arriba + e["grosor_atras"] * atras
        grosor = grosor + e["grosor_flequillo"] * flequillo
        centro = 1 - escalon(np.abs(p[..., 0]), 0.035, 0.06)
        return grosor * (0.3 + 0.7 * self.corto(p, dentro)) + e["grosor_nuca"] * nuca * centro

    def sobre_la_gorra(self, p):
        """Altura sobre el borde de una gorra, que baja de la frente a la nuca."""
        borde = np.interp(p[:, 1], [-0.13, 0.10], [self.ojos + 0.045, self.ojos - 0.005])
        return p[:, 2] - borde

    def bajo_la_gorra(self, volumen):
        """El mismo volumen, aplastado contra la cabeza donde empieza la gorra."""
        t = escalon(-self.sobre_la_gorra(self.malla.v), 0.002, SOLAPE + 0.01)[:, None]
        return Malla(self.malla.v + (volumen.v - self.malla.v) * (0.1 + 0.9 * t), volumen.cuadros, volumen.uv)

    def pisa_la_oreja(self, puntos):
        """Si un mechón pasa por delante de la oreja o asoma por fuera de ella."""
        orejas = self.orejas[self.orejas[:, 0] * puntos[0, 0] > 0]
        d = puntos[:, None] - orejas[None]
        por_fuera = np.abs(puntos[:, None, 0]) > np.abs(orejas[None, :, 0]) - 0.001
        delante = por_fuera & ((d[..., 1:] ** 2).sum(-1) < 0.003**2)
        a_su_altura = puntos[:, 2] < orejas[:, 2].max() + 0.005
        asoma = a_su_altura & (np.abs(puntos[:, 0]) > np.abs(orejas[:, 0]).max() - 0.002)
        return bool(delante.any() or asoma.any())

    def lejos_de_la_oreja(self, p, distancia):
        libre = np.ones(len(p), bool)
        for i in np.flatnonzero((np.abs(p[:, 0]) > 0.06) & (p[:, 2] < self.ojos + 0.035)):
            libre[i] = ((self.orejas - p[i]) ** 2).sum(1).min() > distancia**2
        return libre

    # --- volumen ---------------------------------------------------------------------------

    def volumen(self):
        """Superficie del pelo: el cuero cabelludo, levantado según el peinado."""
        v, n = self.malla.v, self.malla.n
        dentro = self.dentro(v)
        zona = (dentro > 0.002) & (v[:, 2] > self.ojos - 0.095) & self.lejos_de_la_oreja(v, 0.006)
        elegidos = zona[self.malla.cuadros].all(1)
        cuadros = self.malla.cuadros[elegidos]
        aristas, usos = aristas_de(cuadros)
        a, b = aristas.T
        borde = np.zeros(len(v), bool)
        borde[aristas[usos == 1]] = True

        sube = self.altura(v, dentro) * (0.78 - 0.18 * escalon(v[:, 1], 0.0, 0.05))
        sube = np.where(zona, sube * escalon(dentro, 0.002, 0.020), 0)
        sube[borde] = 0.0004
        d = n * sube[:, None]
        vecinos = np.bincount(aristas.ravel(), minlength=len(v))[:, None]
        mueve = ~borde & (vecinos[:, 0] > 0)
        for _ in range(14):
            suma = np.zeros_like(d)
            np.add.at(suma, a, d[b])
            np.add.at(suma, b, d[a])
            d[mueve] = (d[mueve] + suma[mueve] / vecinos[mueve]) / 2

        azar = np.random.default_rng(5)
        ondas = zip(azar.normal(0, 170, (14, 3)), azar.uniform(0, 6, 14))
        relieve = np.mean([np.sin(v @ w + fase) for w, fase in ondas], axis=0) * 0.0055
        nuevo = v + d + n * (relieve * escalon(sube, 0.006, 0.016))[:, None]
        esquinas = np.repeat(elegidos, 4)
        return Malla(nuevo, cuadros, self.malla.uv[esquinas]), v[cuadros].mean(1)

    def textura_del_volumen(self, volumen, camaras, fotos):
        """Pelo real de las fotos; donde no se ve, trozos copiados de otra parte."""
        t = Texeles(volumen)
        x, y, _ = t.p.T
        todo = np.r_[self.malla.v, volumen.v]
        triangulos = np.r_[self.malla.triangulos, volumen.triangulos + len(self.malla.v)]
        reparto = {
            "frente": (1.3, 0.01),
            "tres_cuartos": (np.where(x < 0, 0.9, 0.05), np.where(x > 0, 0.9, 0.05)),
            "perfil": (np.where(x < 0, 1.2, 0), np.where(x > 0, 1.2, 0)),
        }
        suma, total, referencia = np.zeros_like(t.p), np.zeros(len(t.p)), None
        for nombre, camara in camaras.items():
            fondo = fondo_de(camara, todo, triangulos)
            minimo = 0.45 if nombre == "perfil" else 0.2
            for reflejada in (False, True):
                vista = Vista(camara, fotos[nombre], fondo, t, reflejada, 0.006)
                c, brillo = vista.color, vista.color.mean(1)
                # Solo pelo: oscuro y poco saturado. Así no se cuelan la piel ni la pared.
                pelo = (brillo < np.where(y > -0.01, 0.045, 0.16)) & (c[:, 0] < c[:, 2] * 2.6 + 0.02)
                ve = vista.visible & (vista.coseno > minimo) & pelo
                de_frente = ve & (vista.coseno > 0.5)
                medio = np.median(brillo[de_frente]) if de_frente.any() else referencia
                referencia = medio if referencia is None else referencia
                peso = (ve * vista.coseno**3 * reparto[nombre][int(reflejada)]) ** 4
                suma += c * (referencia / medio) ** 0.6 * peso[:, None]
                total += peso
        hay = total > 1e-6
        color = np.zeros_like(t.p)
        color[hay] = suma[hay] / total[hay][:, None]
        return a_srgb(self._completar(t, color, hay) * 1.12)

    @staticmethod
    def _completar(t, color, hay, lado=96):
        azar = np.random.default_rng(5)
        imagen = t.imagen(color)
        lleno = np.zeros((t.lado, t.lado), bool)
        lleno[t.dentro] = hay
        falta = t.dentro & ~lleno
        esquinas = azar.integers(0, t.lado - lado, (4000, 2))
        muestras = [(i, j) for i, j in esquinas if lleno[i : i + lado, j : j + lado].all()][:60]
        ventana = np.hanning(lado + 2)[1:-1]
        ventana = (ventana[:, None] * ventana[None])[..., None] ** 4
        suma, peso = np.zeros_like(imagen), np.zeros((t.lado, t.lado, 1), np.float32)
        for i in range(0, t.lado - lado, lado // 3):
            for j in range(0, t.lado - lado, lado // 3):
                hueco = np.s_[i : i + lado, j : j + lado]
                if muestras and falta[hueco].any():
                    a, b = muestras[azar.integers(len(muestras))]
                    suma[hueco] += imagen[a : a + lado, b : b + lado] * ventana
                    peso[hueco] += ventana
        medio, oscuro = np.median(color[hay], 0), np.percentile(color[hay], 38, axis=0)
        copiado = np.where(peso > 1e-6, suma / np.maximum(peso, 1e-6), medio)
        imagen = np.where(lleno[..., None], imagen, copiado)
        # Por detrás ninguna foto enseña el pelo: tono oscuro uniforme con su mismo relieve.
        y = t.p[:, 1]
        detras = np.maximum(escalon(y, 0.015, 0.045), ~hay * escalon(y, -0.03, 0.0))
        detras = t.imagen(detras)[..., None]
        relieve = np.clip(imagen.mean(-1, keepdims=True) / oscuro.mean(), 0, 1.6)
        return imagen * (1 - detras) + oscuro * (0.55 + 0.45 * relieve) * detras

    # --- mechones --------------------------------------------------------------------------

    def atlas(self, ancho=2048, alto=1024):
        """Dibuja los mechones, de la raíz (arriba) a la punta. Devuelve color y opacidad."""
        azar = np.random.default_rng(7)
        base, claro = np.array(self.estilo["color_base"]), np.array(self.estilo["color_claro"])
        w, t = ancho // COLUMNAS, np.arange(alto) / alto
        color = np.tile((base * 0.8).astype(np.float32), (alto, ancho, 1))
        opaco = np.zeros((alto, ancho), np.float32)
        for columna in range(COLUMNAS):
            fino, oscuro = columna >= 6, columna in (4, 5)
            brillo = (1.5, 1.15, 0.85, 0.7, 0.4, 0.4, 1.2, 0.8)[columna]
            puntas = azar.uniform(0.15, 0.85, 2 if fino else 5)
            hueco = np.s_[:, columna * w : (columna + 1) * w]
            for _ in range(9 if fino else 64):
                sale = np.clip(azar.normal(0.5, 0.21), 0.07, 0.93)
                llega = azar.choice(puntas) + azar.normal(0, 0.05)
                fin = azar.uniform(0.8, 1) if fino else azar.uniform(0.55, 1)
                onda = 0.035 * np.sin(t * azar.uniform(4, 9) + azar.uniform(0, 6.3)) * t
                x = np.clip(sale + (llega - sale) * t**1.6 * 0.85 + onda, 0.04, 0.96) * w
                grueso = azar.uniform(1, 1.6 if fino else 2.1) * (1 - 0.75 * escalon(t, fin - 0.35, fin))
                tono = base * (0.55 if oscuro else 0.85)
                tono = tono + (claro - base) * np.clip(azar.beta(1.1, 2.8) * brillo, 0, 1)
                luz = (0.55 + 0.45 * escalon(t, 0, 0.35)) * azar.uniform(0.85, 1.15)
                d = np.abs(np.arange(w) + 0.5 - x[:, None]) / grueso[:, None]
                m = np.clip(1.6 - 1.6 * d, 0, 1) * (t < fin)[:, None]
                pintado = tono * (luz[:, None] * (1 - 0.35 * np.clip(d, 0, 1) ** 2))[..., None]
                color[hueco] = color[hueco] * (1 - m[..., None]) + pintado * m[..., None]
                opaco[hueco] = np.maximum(opaco[hueco], m)
        return color, opaco

    def _raices(self, azar, cuantas):
        m = self.malla
        centros = m.v[m.triangulos].mean(1)
        frente = self.ojos + self.estilo["nacimiento_frente"] - 0.010 * (centros[:, 0] / 0.05) ** 2
        lateral = self.dentro(centros) > 0.004
        vale = np.where(centros[:, 1] < FRENTE, centros[:, 2] > frente, lateral)
        vale &= (centros[:, 2] > self.ojos - 0.09) & self.lejos_de_la_oreja(centros, 0.005)
        a, b, c = (m.v[m.triangulos[:, i]] for i in range(3))
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1) * vale
        t = azar.choice(len(area), cuantas * 9, p=area / area.sum())
        u = azar.random((len(t), 2))
        u = np.where(u.sum(1, keepdims=True) > 1, 1 - u, u)
        puntos = a[t] + (b - a)[t] * u[:, :1] + (c - a)[t] * u[:, 1:]

        # Reparto homogéneo: se descartan las que caen demasiado juntas.
        elegidas, separacion = [], 0.005
        for i, p in enumerate(puntos):
            if len(elegidas) >= cuantas:
                break
            ralo = p[1] < 0.012 and p[2] > self.ojos - 0.01 and azar.random() < 0.62
            if not ralo:
                if not elegidas or ((puntos[elegidas] - p) ** 2).sum(1).min() > separacion**2:
                    elegidas.append(i)
            if i % (3 * cuantas) == 3 * cuantas - 1:
                separacion *= 0.72
        return puntos[elegidas]

    def _normal(self, p):
        """Punto más cercano del cuero cabelludo y su normal hacia fuera."""
        punto, normal, *_ = self.arbol.find_nearest(Vector(p))
        punto, normal = np.array(punto), np.array(normal)
        return punto, normal * (1 if normal @ (punto - self.centro) > 0 else -1)

    def _peinar(self, raiz, rumbo, largo, alto, nuca):
        """Recorre un mechón desde la raíz, a la altura que le toca sobre la cabeza."""
        p, puntos, fuera, avance = raiz, [], [], []
        for s in np.linspace(0, 1, TRAMOS + 1):
            suelo, normal = self._normal(p)
            d = p - suelo
            sobre = np.linalg.norm(d) * (1 if d @ normal > 0 else -1)
            if sobre > 0.002:
                normal = unitario(d / abs(sobre) + normal)
            meta = alto * escalon(s, 0, 0.35) * (1 - 0.55 * escalon(s, 0.45, 1) * (1 - 0.6 * nuca))
            paso = unitario(rumbo - (rumbo @ normal) * normal)
            paso = unitario(paso + normal * np.clip((meta - sobre) / 0.007, -0.9, 1.6))
            puntos.append(p)
            fuera.append(normal)
            avance.append(paso)
            p = p + paso * largo / TRAMOS
            rumbo = rumbo + [0, 0, -0.07]
        return np.array(puntos), np.array(fuera), np.array(avance)

    def _rumbo(self, azar, raiz, remolino, atras, arriba, flequillo):
        """Hacia dónde cae: desde el remolino de la coronilla hacia fuera."""
        if flequillo > 0.3:
            return np.array([azar.normal(0.25, 0.55) + raiz[0] * 4, -1, -0.45])
        d = raiz - remolino
        if math.hypot(d[0], d[1]) < 0.03 and raiz[2] > self.ojos + 0.07:
            giro = azar.uniform(0, 2 * math.pi)
            return np.array([math.cos(giro), math.sin(giro) - 0.4, 0])
        d = unitario(d + [0, -0.05 * arriba * (1 - atras), 0])
        return d + [azar.normal(0, 0.38), azar.normal(0, 0.38), -0.35 * (1 - arriba)]

    def mechones(self, cuantos=2100):
        """Tiras rizadas: vértices, uv y normales por vértice, cuadros y raíz de cada cuadro."""
        azar, e = np.random.default_rng(7), self.estilo
        self.centro = np.array([0, -0.03, self.ojos + 0.03])
        remolino = np.array([0.008, 0.045, self.malla.v[:, 2].max() - 0.012])
        raices = self._raices(azar, cuantos)
        distancias = self.dentro(raices)
        s = np.linspace(0, 1, TRAMOS + 1)
        vertices, uv, normales_, usadas = [], [], [], []
        for i, raiz in enumerate(raices):
            delante = raiz[1] < 0.012
            capa = i % 10 / 9 * (0.6 if delante else 1) + (0.4 if delante else 0)
            atras, arriba, flequillo, nuca = self.zonas(raiz)
            corto = float(self.corto(raiz, distancias[i]))
            largo = e["largo"] + e["largo_arriba"] * arriba + 0.004 * (atras + flequillo)
            largo *= (0.35 + 0.65 * corto) * azar.uniform(0.78, 1.2)
            alto = 0.003 + (self.altura(raiz, distancias[i]) - 0.003) * capa**0.8
            alto *= 1.15 if capa > 0.7 and azar.random() < 0.10 else 1
            rumbo = self._rumbo(azar, raiz, remolino, atras, arriba, flequillo)
            # El flequillo no baja de una altura distinta para cada mechón.
            limite = self.ojos + azar.triangular(*e["flequillo"]) if raiz[1] < -0.06 else -np.inf
            salida = raiz - self._normal(raiz)[1] * 0.001
            for _ in range(6):
                puntos, fuera, avance = self._peinar(salida, rumbo, largo, alto, nuca)
                if puntos[-1][2] > limite:
                    break
                largo *= 0.84

            fase = azar.uniform(0, 2 * math.pi)
            fase = fase + azar.choice([-1, 1]) * s * largo / azar.uniform(*e["onda"]) * 2 * math.pi
            rizo = azar.uniform(*e["rizo"]) * (0.35 + 0.65 * corto) * escalon(s, 0.1, 0.7) * (1 + s / 2)
            lado = unitario(np.cross(avance, fuera))
            puntos = puntos + lado * (rizo * np.cos(fase))[:, None]
            puntos += fuera * (np.maximum(rizo * np.sin(fase), -0.4 * alto) * 0.38)[:, None]
            if self.pisa_la_oreja(puntos):
                continue
            usadas.append(raiz)
            avance = unitario(np.gradient(puntos, axis=0))
            lado = unitario(np.cross(avance, fuera))
            giro = (0.35 * np.sin(fase + 1) + azar.normal(0, 0.22))[:, None]
            lado = lado * np.cos(giro) + np.cross(avance, lado) * np.sin(giro)

            fino = capa > 0.5 and azar.random() < (0.55 if delante else 0.25)
            if fino:
                columna, ancho = azar.integers(6, 8), azar.uniform(0.004, 0.008)
            else:
                claro = azar.random() < 0.38
                columna = azar.integers(4, 6) if capa < 0.35 else azar.integers(0, 2) + 2 * (not claro)
                ancho = azar.uniform(0.004, 0.0085)
            ancho *= (0.75 + 0.25 * np.sin(math.pi * np.clip(s * 0.9 + 0.1, 0, 1))) * (0.6 + 0.4 * corto)
            borde = lado * ancho[:, None]
            cara = np.cross(lado, avance)
            cara *= np.sign((cara * fuera).sum(1))[:, None]
            vertices.append(np.stack([puntos - borde, puntos + borde], 1).reshape(-1, 3))
            normales_.append(np.repeat(unitario(fuera * 0.65 + cara * 0.35), 2, axis=0))
            x = (columna + np.array([0.02, 0.98])) / COLUMNAS
            uv.append(np.c_[np.tile(x, TRAMOS + 1), 0.995 - np.repeat(s, 2) * 0.985])
        inicio = np.arange(len(usadas))[:, None] * 2 * (TRAMOS + 1) + np.arange(TRAMOS) * 2
        cuadros = inicio.reshape(-1, 1) + [0, 1, 3, 2]
        raiz_de_cada_cuadro = np.repeat(usadas, TRAMOS, axis=0)
        piezas = (np.concatenate(x) for x in (vertices, uv, normales_))
        return (*piezas, cuadros, raiz_de_cada_cuadro)
