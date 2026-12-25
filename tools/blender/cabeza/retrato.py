"""Lleva la cara de ICT a las tres fotos: a la vez las cámaras, la postura y las formas de identidad.

Después, un campo suave quita el error que queda. El cráneo y el cuello, que en las fotos tapan el pelo y la ropa,
salen de la cabeza de MPFB que ya encajaba con el maniquí.
"""

import numpy as np

from cuerpo import Cuerpo, perimetro

from .geometria import Camara, aristas_de, girar, vector_de_giro

FOTOS = ("frente", "tres_cuartos", "perfil")

# Vértices de la malla de ICT en la mitad izquierda de la cara, o en el medio.
PUNTOS = {
    "nariz_punta": 4857, "subnasal": 1147, "boca_centro": 5517, "labio_sup": 0, "labio_inf": 5518, "entrecejo": 977,
    "surco_menton": 7, "menton_frente": 968, "boca_izq": 6213, "ojo_ext_izq": 3721, "ojo_int_izq": 3742,
    "aleta_izq": 5214, "oreja_arriba_izq": 8451, "oreja_atras_izq": 6836, "oreja_lobulo_izq": 6735,
}
SIN_USAR = ("ojo_ext_der", "ojo_ext_izq", "menton_frente")  # mandan los contornos
LABIOS = {
    "arriba": (0, 2412, 2594, 4263, 4275, 2395, 2392, 2393, 6225, 6200),
    "abajo": (5518, 6438, 6386, 6508, 6480, 6461, 6475, 6375, 6357, 6346, 6331, 6313),
}
PARPADOS = {
    "arriba": (3760, 3759, 4133, 3758, 3757, 3756, 3755, 3754, 4162, 4190, 3752, 4130, 3751, 3750, 3749, 3748, 3747),
    "abajo": (3722, 3723, 3724, 3725, 3726, 3727, 3728, 3729, 3730, 3731, 3732, 3733, 3734, 3735, 3736),
}
# Contornos marcados: foto, nombre, si es de la oreja, error admitido y alcance, en píxeles.
CONTORNOS = (
    ("frente", "contorno", False, 5, 110), ("tres_cuartos", "contorno", False, 5, 110),
    ("perfil", "silueta", False, 3, 110), ("frente", "contorno_lados", False, 6, 110),
    ("frente", "contorno_oreja", True, 6, 45), ("perfil", "oreja", True, 5, 110),
)
# Formas de identidad, cuánto cuesta alejarse de la media y vueltas, de lo general a lo particular.
PASOS = ((20, 6.0, 4), (60, 2.5, 5), (100, 1.6, 8))
POSTURA = np.array([1, 0, 0, 0, 1, 1, 1])  # solo cabecea, sube, avanza y crece: el resto lo ponen las cámaras
CEJAS = 0.035  # de los ojos a donde se pasa la cinta, en metros


def _tolerancia(punto):
    return 7 if punto.startswith("oreja") else 2 if punto.startswith("ojo") else 4


def _nucleo(p, q):
    """Cuánto arrastra cada punto de `q` a los de `p`: mucho de cerca y algo de lejos."""
    sale = np.empty((len(p), len(q)))
    for i in range(0, len(p), 2000):
        d2 = ((p[i : i + 2000, None] - q[None]) ** 2).sum(-1) * 1e6
        sale[i : i + 2000] = sum(peso * np.exp(-d2 / 2 / r**2) for peso, r in ((0.42, 6), (0.33, 15), (0.25, 40)))
    return sale


class Retrato:
    """`cabeza` son los vértices y normales de la de MPFB, y `corte`, el de su cuello."""

    def __init__(self, ict, marcas, camaras, cabeza, corte):
        self.ict, self.marcas, (self.suya, self.sus_normales) = ict, marcas, cabeza
        self.focal, self.tamano = ({f: getattr(camaras[f], k) for f in FOTOS} for k in ("focal", "tamano"))
        self.camaras = np.array([camaras[f].parametros for f in FOTOS])
        self.punto, self.normal = np.asarray(corte[0]), np.asarray(corte[1]) / np.linalg.norm(corte[1])
        self.puntos = PUNTOS | {
            k.replace("_izq", "_der"): int(ict.pareja[i]) for k, i in PUNTOS.items() if k.endswith("_izq")
        }
        self._partes()

    def _partes(self):
        """Qué vértices pueden formar cada contorno y cuáles son el cráneo y el cuello."""
        x, y, z = (self.ict.v * 100).T
        de_cara = np.zeros(len(x), bool)
        de_cara[self.ict.vertices_de("M_Face")] = True
        self.fuera = np.zeros(len(x), bool)
        self.fuera[np.unique(self.ict.cuadros[self.ict.piel])] = True
        self.oreja = de_cara & (np.abs(x) > 7.65) & (y > -1.55) & (y < 1.9) & (z > -2.15) & (z < 3.75)
        self.medio = np.abs(x) < 1.8
        craneo = np.flatnonzero(self.fuera & ~self.oreja & ((z > 7.5) | (y > -2)))
        self.craneo = np.random.default_rng(0).choice(craneo, 700, replace=False)

    def forma(self, postura, pesos, cuales=slice(None)):
        v = self.ict.v[cuales] + np.tensordot(pesos, self.ict.modos[: len(pesos), cuales], 1)
        return np.exp(postura[6]) * v @ girar(postura[:3]).T + postura[3:6]

    def _proyectar(self, p, foto, parametros=None):
        parametros = self.camaras[FOTOS.index(foto)] if parametros is None else parametros
        return Camara(parametros, self.focal[foto], self.tamano[foto]).proyectar(p)[0]

    # --- condiciones: foto, vértice, píxel, normal (o None) y error admitido -------------------

    def condiciones(self, v):
        salen = []
        for foto in FOTOS:
            for nombre, pixel in self.marcas[foto]["puntos"].items():
                if nombre in self.puntos and nombre not in SIN_USAR:
                    salen.append((foto, self.puntos[nombre], pixel, None, _tolerancia(nombre)))
        for foto in FOTOS[:2]:
            for lado, bordes in self.marcas[foto]["parpados"].items():
                salen.append((foto, self.puntos[f"ojo_ext_{lado}"], bordes["arriba"][-1], None, 3))
                for borde, vertices in PARPADOS.items():
                    vertices = np.array(vertices) if lado == "izq" else self.ict.pareja[list(vertices)]
                    salen += self._sobre_la_curva(v, foto, vertices, bordes[borde], 1.6)
            for borde, vertices in LABIOS.items():
                vertices = np.r_[vertices, self.ict.pareja[list(vertices[1:])]]
                salen += self._sobre_la_curva(v, foto, vertices, self.marcas[foto]["labios"][borde], 3)
        for contorno in CONTORNOS:
            salen += self._silueta(v, *contorno)
        return salen

    def _sobre_la_curva(self, v, foto, vertices, curva, tolera):
        """Lleva unos vértices al punto más cercano de una línea marcada."""
        a, b = np.array(curva[:-1], float), np.array(curva[1:], float)
        u = self._proyectar(v[vertices], foto)
        t = np.clip(((u[:, None] - a) * (b - a)).sum(-1) / ((b - a) ** 2).sum(-1), 0, 1)
        p = a + t[..., None] * (b - a)
        k = ((u[:, None] - p) ** 2).sum(-1).argmin(1)
        n = (b - a)[k][:, ::-1] * [1, -1]
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        return [(foto, int(i), p[j, k[j]], n[j], tolera) for j, i in enumerate(vertices)]

    def _silueta(self, v, foto, cual, oreja, tolera, alcance):
        """Lleva a cada punto de un contorno el vértice que forma la silueta a su altura."""
        curva = np.array(self.marcas[foto][cual], float)
        t = np.gradient(curva, axis=0) if len(curva) > 2 else np.tile([0.0, 1.0], (len(curva), 1))
        n = t[:, ::-1] * [1, -1] / np.linalg.norm(t, axis=1, keepdims=True)
        dentro = self.puntos["oreja_atras_der"] if cual == "oreja" else None
        centro = v[[dentro]] - [0, 0.02, 0] if dentro else v[[self.puntos["boca_centro"], self.puntos["ojo_int_der"]]]
        lado = ((curva - self._proyectar(centro, foto).mean(0)) * n).sum(1)
        n = n * np.sign(lado.sum() if len(curva) > 2 else lado[:, None])
        candidatos = self.fuera & (self.oreja == oreja) & (v[:, 2] > self.punto[2] - 0.045)
        candidatos = np.flatnonzero(candidatos & (self.medio | (cual != "silueta")))
        u, salen = self._proyectar(v[candidatos], foto), []
        for p, m in zip(curva, n):
            a_lo_largo, sale = np.abs((u - p) @ [-m[1], m[0]]), (u - p) @ m
            valen = (a_lo_largo < 14) & (np.abs(sale) < alcance)
            if valen.any():
                mejor = candidatos[np.argmax(np.where(valen, sale - 0.3 * a_lo_largo, -np.inf))]
                salen.append((foto, int(mejor), p, m, tolera))
        return salen

    def _volumen(self, v):
        """Vértices del cráneo y del cuello, el punto de la otra cabeza al que van, su normal y el error admitido."""
        p = v[self.craneo]
        k = np.concatenate([((t[:, None] - self.suya[None]) ** 2).sum(-1).argmin(1) for t in np.array_split(p, 4)])
        alto = (p - self.punto) @ self.normal
        vale = (alto > -0.02) & (np.linalg.norm(p - self.suya[k], axis=1) < 0.03)
        tolera = np.where(alto < 0.03, 0.002, 0.004)
        return self.craneo[vale], self.suya[k[vale]], self.sus_normales[k[vale]], tolera[vale]

    # --- cámaras, postura e identidad ----------------------------------------------------------

    def ajustar(self):
        """Forma de la cara y del resto de la malla, tal como sale en las fotos."""
        postura, pesos = self._postura_inicial(), np.zeros(0)
        for modos, freno, vueltas in PASOS:
            pesos = np.r_[pesos, np.zeros(modos - len(pesos))]
            for _ in range(vueltas):
                postura, pesos = self._paso(postura, pesos, freno)
        self.postura, self.pesos = postura, pesos
        v = self.forma(postura, pesos)
        for _ in range(5):
            v = self._corregir(v)
        return v

    def colocar(self, v, orejas, ojos, contorno):
        """Pone la cabeza sobre los hombros del maniquí, y las cámaras con ella: las fotos no dicen cómo va ni cuánto mide.

        Se inclina hasta que los ojos quedan a su altura, porque con la cara levantada se verían los orificios de la
        nariz; toma el `contorno` que le toca por encima de las cejas, y las orejas acaban a la profundidad de las suyas.
        """
        eje, ojo = v[[self.puntos["oreja_lobulo_izq"], self.puntos["oreja_lobulo_der"]]].mean(0), v[self.puntos["ojo_int_izq"]]
        delante, alto, sube = eje[1] - ojo[1], ojo[2] - eje[2], ojos - eje[2]
        Q = girar(np.array([np.arctan2(alto, delante) - np.arcsin(sube / np.hypot(delante, alto)), 0, 0]))
        v = (v - eje) @ Q.T
        cinta = Cuerpo.corte(v, np.array([0, 0, sube + CEJAS]), (0, 0, 1), aristas_de(self.ict.cuadros[self.ict.piel])[0])[0]
        escala = contorno / perimetro(cinta)
        sitio = np.array([eje[0], orejas, ojos - escala * sube])
        for c in self.camaras:
            R = girar(c[:3])
            c[3:] = R @ Q.T @ (Camara.PIVOTE - sitio) + escala * (R @ (eje - Camara.PIVOTE) + c[3:])
            c[:3] = vector_de_giro(R @ Q.T)
        lugar = escala * Q @ (self.postura[3:6] - eje) + sitio
        self.postura = np.r_[vector_de_giro(Q @ girar(self.postura[:3])), lugar, self.postura[6] + np.log(escala)]
        return escala * v + sitio

    def _postura_inicial(self):
        """La que lleva la cara media a la de MPFB, por la altura y la punta de la nariz."""
        escala = np.ptp(self.suya[:, 2]) / np.ptp(self.ict.v[self.fuera, 2]) * 1.35
        nariz = self.suya[self.suya[:, 1].argmin()]
        return np.r_[0, 0, 0, nariz * [0, 1, 1] - self.ict.v[PUNTOS["nariz_punta"]] * escala * [0, 1, 1], np.log(escala)]

    def _paso(self, postura, pesos, freno):
        """Una vuelta de Gauss-Newton. Las incógnitas: tres cámaras de seis valores, la postura y los pesos."""
        v, paso, R = self.forma(postura, pesos), 1e-5, girar(postura[:3])
        escala, total = np.exp(postura[6]), 25 + len(pesos)

        def derivadas(cuales):
            """Lo que se mueve cada punto con la postura y con cada peso: (punto, xyz, incógnita)."""
            p = v[cuales]
            suyo = (p - postura[3:6]) @ R
            d = np.zeros((len(cuales), 3, total - 18))
            for i in range(3):
                d[..., i] = (suyo @ girar(postura[:3] + np.eye(3)[i] * paso).T + postura[3:6] - p) / paso
                d[:, i, 3 + i] = 1
            d[..., 6] = p - postura[3:6]
            d[..., 7:] = escala * np.einsum("ij,kvj->vik", R, self.ict.modos[: len(pesos), cuales])
            return d

        lista, filas, errores = self.condiciones(v), [], []
        for f, foto in enumerate(FOTOS):
            suyas = [c for c in lista if c[0] == foto]
            cuales = np.array([c[1] for c in suyas])
            p, u = v[cuales], self._proyectar(v[cuales], foto)
            hacia = np.stack([(self._proyectar(p + e * paso, foto) - u) / paso for e in np.eye(3)], -1)
            j = np.zeros((len(p), 2, total))
            for i, e in enumerate(np.eye(6)):
                j[..., 6 * f + i] = (self._proyectar(p, foto, self.camaras[f] + e * paso) - u) / paso
            j[..., 18:] = np.einsum("vab,vbk->vak", hacia, derivadas(cuales))
            for (_, _, pixel, normal, tolera), fila, donde in zip(suyas, j, u):
                error = donde - pixel
                if normal is not None:
                    fila, error = normal[None] @ fila, np.array([normal @ error])
                peso = 1 / tolera / max(1, np.linalg.norm(error) / (3 * tolera))
                filas.append(fila * peso)
                errores.append(error * peso)
        cuales, meta, n, tolera = self._volumen(v)
        error = ((v[cuales] - meta) * n).sum(1)
        peso = 0.35 / tolera / np.maximum(1, np.abs(error) / (2.5 * tolera))
        fila = np.zeros((len(cuales), total))
        fila[:, 18:] = np.einsum("vbk,vb->vk", derivadas(cuales), n)
        filas.append(fila * peso[:, None])
        errores.append(error * peso)
        a, b = np.concatenate(filas), np.concatenate(errores)
        a[:, 18:25] *= POSTURA
        frena = np.r_[np.tile([0.4, 0.4, 0.4, 2, 2, 2], 3), np.full(7, 1e-3), np.full(len(pesos), freno)]
        actual = np.r_[np.zeros(25), pesos]
        cambio = np.linalg.solve(a.T @ a + np.diag(frena**2), -a.T @ b - frena**2 * actual)
        self.camaras = self.camaras + cambio[:18].reshape(3, 6)
        return postura + cambio[18:25] * POSTURA, pesos + cambio[25:]

    # --- lo que las formas de identidad no saben hacer -------------------------------------------

    def _corregir(self, v, freno=0.35):
        """Campo suave (un proceso gaussiano) que acerca cada punto a su marca."""
        vertices, hacia, falta = [], [], []
        for foto, i, pixel, normal, tolera in self.condiciones(v):
            u = self._proyectar(v[i] + np.r_[np.zeros((1, 3)), np.eye(3) * 1e-5], foto)
            fila, error, tolera = (u[1:] - u[0]).T * 100, np.asarray(pixel, float) - u[0], tolera * 0.7
            if normal is not None:
                fila, error = normal[None] @ fila, np.array([normal @ error])
            peso = 1 / tolera / max(1, np.linalg.norm(error) / (4 * tolera))
            vertices += [i] * len(fila)
            hacia += list(fila * peso)
            falta += list(error * peso)
        cuales, meta, n, tolera = self._volumen(v)
        error = ((meta - v[cuales]) * n).sum(1)
        peso = 1 / tolera / np.maximum(1, np.abs(error) / (2.5 * tolera))
        vertices, hacia = np.r_[vertices, cuales], np.r_[hacia, n * 1e-3 * peso[:, None]]
        falta = np.r_[falta, error * peso]
        usados, donde = np.unique(vertices, return_inverse=True)
        entre = _nucleo(v[usados], v[usados])[np.ix_(donde, donde)]
        fuerza = np.linalg.solve((hacia @ hacia.T) * entre + freno * np.eye(len(falta)), falta)
        tira = np.zeros((len(usados), 3))
        np.add.at(tira, donde, hacia * fuerza[:, None])
        return v + _nucleo(v, v[usados]) @ tira / 1000

    def errores(self, v):
        """Error medio en cada foto, en píxeles."""
        lista = self.condiciones(v)
        salen = {f: [] for f in FOTOS}
        for foto, i, pixel, normal, _ in lista:
            error = self._proyectar(v[[i]], foto)[0] - pixel
            salen[foto].append(np.linalg.norm(error) if normal is None else abs(normal @ error))
        return {f: round(float(np.mean(e)), 1) for f, e in salen.items()}

    def camara(self, foto):
        return Camara(self.camaras[FOTOS.index(foto)], self.focal[foto], self.tamano[foto])
