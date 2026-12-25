"""Cara paramétrica de ICT-FaceKit: la malla media, sus formas de identidad y el parpadeo.

Sale de escaneos de estudio del USC Institute for Creative Technologies (licencia MIT). Los párpados tienen grosor,
los labios siguen por dentro y las pestañas y la línea húmeda del ojo vienen colocadas y se cierran con él.
"""

import numpy as np
from recursos import recurso

NUCA_HASTA = 11248  # de aquí en adelante, «M_BackHead» es la boca por dentro y las cuencas: no se ven
MODOS = 100
PRIMERO_DEL_OJO, COLUMNAS_DEL_OJO = 6548, 42  # vértice de la sien en el borde de dentro del párpado izquierdo


def _a_la_cabeza(v):
    """De centímetros con la Y arriba a metros con la Z arriba, mirando hacia -Y."""
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1).astype(float) * 0.01


class Ict:
    """`v` es la cara media; `modos`, lo que cambia con cada forma de identidad; `parpadeo`, con los ojos cerrados.

    `uv` va por esquina de cada cuadro. La cara llena un mapa y la nuca con el cuello, otro: `cara` dice cuáles van
    en el primero.
    """

    def __init__(self):
        datos = np.load(recurso("ict.npz"))
        media = datos["generic_neutral_mesh"]
        self.v = _a_la_cabeza(media)
        self.modos = np.stack([_a_la_cabeza(datos[f"identity{i:03d}"] - media) for i in range(MODOS)])
        self.parpadeo = sum(_a_la_cabeza(datos[f"eyeBlink_{lado}"] - media) for lado in "LR")
        self.cuadros, self.uv = datos["cuadros"], datos["uv"][datos["cuadros_uv"]].astype(float)
        self.uv[..., 0] %= 1
        self.material = datos["materiales"][datos["material"]]
        self.cara = self.material == "M_Face"
        self.piel = self.cara | ((self.material == "M_BackHead") & (self.cuadros < NUCA_HASTA).all(1))
        self.pareja = self._parejas()
        self._vecinos()

    def cuadros_de(self, *materiales):
        return np.isin(self.material, materiales)

    def vertices_de(self, *materiales):
        return np.unique(self.cuadros[self.cuadros_de(*materiales)])

    def cerca_de(self, x, y, z):
        """Vértice de la cara más cercano a un punto de la malla media, en centímetros y con la Y arriba."""
        d = self.v[: self.cuadros[self.cara].max() + 1] - _a_la_cabeza(np.array([x, y, z]))
        return int(np.linalg.norm(d, axis=1).argmin())

    def _parejas(self):
        """Vértice opuesto a cada uno. La malla media es simétrica."""
        pareja = np.arange(len(self.v))
        for grupo in (("M_Face", "M_BackHead"), ("M_ScleraLeft", "M_ScleraRight"), ("M_IrisLeft", "M_IrisRight"),
                      ("M_LacrimalFluid",), ("M_EyeBlend",), ("M_EyeOcclusion",), ("M_EyeLashes",)):
            i = self.vertices_de(*grupo)
            p, reflejo = self.v[i], self.v[i] * [-1, 1, 1]
            for trozo in np.array_split(np.arange(len(i)), len(i) // 1500 + 1):
                pareja[i[trozo]] = i[((reflejo[trozo, None] - p[None]) ** 2).sum(-1).argmin(1)]
        return pareja

    def _vecinos(self):
        self.vecinos, self._caras = {}, {}
        for k, cuadro in enumerate(self.cuadros[self.piel].tolist()):
            for a, b in zip(cuadro, cuadro[1:] + cuadro[:1]):
                for x, y in ((a, b), (b, a)):
                    self.vecinos.setdefault(x, set()).add(y)
                    self._caras.setdefault((x, y), set()).add(k)

    def bucle(self, a, b, tope=400):
        """Fila de vértices que empieza en `a`, sigue por `b` y cruza recta los cuadros."""
        fila = [a, b]
        while len(fila) < tope and len(self.vecinos[b]) == 4:
            sigue = [c for c in self.vecinos[b] if c != a and not self._caras[a, b] & self._caras[b, c]]
            if len(sigue) != 1 or sigue[0] == fila[0]:
                break
            a, b = b, sigue[0]
            fila.append(b)
        return fila

    def parpado(self, hasta=9):
        """Columnas de la malla que salen del ojo izquierdo hacia fuera: (columnas, `hasta` filas), de sien a nariz por
        arriba y de vuelta por abajo. La fila 0 queda escondida tras el párpado, la 1 y la 4 son los filos de su canto
        y la 7, el pliegue de arriba. Donde una columna se acaba antes, repite su último vértice.
        """
        lados = np.concatenate([self.cuadros[self.cara][:, [i, (i + 1) % 4]] for i in range(4)])
        lados, veces = np.unique(np.sort(lados, 1), axis=0, return_counts=True)
        sigue = {}
        for a, b in lados[veces == 1].tolist():
            sigue.setdefault(a, []).append(b)
            sigue.setdefault(b, []).append(a)
        borde = [PRIMERO_DEL_OJO, min(sigue[PRIMERO_DEL_OJO], key=lambda i: -self.v[i, 2])]
        while len(borde) < COLUMNAS_DEL_OJO:
            borde += [i for i in sigue[borde[-1]] if i != borde[-2]]
        salen = []
        for i in borde:
            fila = self.bucle(i, next(j for j in self.vecinos[i] if j not in borde), hasta)
            salen.append(fila + fila[-1:] * (hasta - len(fila)))
        return np.array(salen)

    def en_la_textura(self, vertices):
        """Sitio en la página de la cara de unos vértices que no estén en su borde."""
        q, uv = self.cuadros[self.cara].ravel(), self.uv[self.cara].reshape(-1, 2)
        orden = np.argsort(q, kind="stable")
        return uv[orden[np.searchsorted(q[orden], vertices)]]

    def simetrica(self, v):
        """La media entre una forma y su reflejo."""
        return (v + v[self.pareja] * [-1, 1, 1]) / 2
