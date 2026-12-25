"""Distancia con signo al cuerpo y a las prendas de debajo, guardada en una rejilla."""

import bpy
import numpy as np
import openvdb

MINIMO, MAXIMO = np.array([-0.64, -0.34, -0.02]), np.array([0.64, 0.34, 1.76])
ALCANCE = 0.10
ESQUINAS = np.array([[i, j, k] for i in (0, 1) for j in (0, 1) for k in (0, 1)])


def malla_de(objetos):
    """Vértices y triángulos de varios objetos juntos."""
    vertices, triangulos, k = [], [], 0
    for objeto in objetos:
        malla = objeto.data
        malla.calc_loop_triangles()
        v = np.empty(len(malla.vertices) * 3)
        malla.vertices.foreach_get("co", v)
        t = np.empty(len(malla.loop_triangles) * 3, np.int64)
        malla.loop_triangles.foreach_get("vertices", t)
        giro = np.array(objeto.matrix_world)
        vertices.append(v.reshape(-1, 3) @ giro[:3, :3].T + giro[:3, 3])
        triangulos.append(t.reshape(-1, 3) + k)
        k += len(malla.vertices)
    return np.concatenate(vertices), np.concatenate(triangulos)


def importar(ruta):
    """Las mallas de un GLB."""
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ruta), disable_bone_shape=True)
    return [o for o in bpy.data.objects if o not in antes and o.type == "MESH"]


def soldar(v, t):
    """Une los vértices repetidos: un GLB los parte en cada costura de la textura."""
    _, primero, de = np.unique(np.round(v / 2e-5).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    t = de.ravel()[t]
    distintos = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])
    return v[primero], t[distintos]


def tapar(v, t):
    """Cierra los agujeros de una prenda para que lo que queda dentro cuente como interior."""
    lados = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    clave = np.sort(lados, 1) @ [len(v), 1]
    _, primero, cuantos = np.unique(clave, return_index=True, return_counts=True)
    siguiente = {b: a for a, b in lados[primero[cuantos == 1]].tolist()}
    v, tapas = [v], []
    while siguiente:
        inicio, i = next(iter(siguiente.items()))
        borde = [inicio]
        siguiente.pop(inicio)
        while i in siguiente:
            borde.append(i)
            i = siguiente.pop(i)
        centro = sum(map(len, v))
        v.append(v[0][borde].mean(0)[None])
        tapas += [(a, b, centro) for a, b in zip(borde, np.roll(borde, -1))]
    return np.concatenate(v), np.r_[t, np.array(tapas).reshape(-1, 3)]


def horma_de(calzados, paso=0.004, rumbos=64):
    """Un bulto liso por pie en el que caben todos los modelos de calzado: sobre él caen los bajos de un pantalón."""
    angulo = np.linspace(0, 2 * np.pi, rumbos, endpoint=False)
    hacia = np.stack([np.cos(angulo), np.sin(angulo)], 1)
    vertices, triangulos, cuantos = [], [], 0
    for lado in (-1, 1):
        cotas = np.arange(0.002, max(c.v[:, 2].max() for c in calzados), paso)
        eje, radio = None, np.zeros((len(cotas), rumbos))
        for calzado in calzados:
            suyo = (calzado.v[calzado.t][:, :, 0] * lado > 0).all(1)
            a = calzado.v[calzado.t[suyo]]
            if eje is None:
                arriba = a.reshape(-1, 3)
                arriba = arriba[arriba[:, 2] > arriba[:, 2].max() - 0.01]
                eje = (arriba[:, :2].max(0) + arriba[:, :2].min(0)) / 2
            b = np.roll(a, -1, 1)
            for i, z in enumerate(cotas):
                corta = (a[..., 2] - z) * (b[..., 2] - z) < 0
                if not corta.any():
                    continue
                p, q = a[corta], b[corta]
                corte = (p + (q - p) * ((z - p[:, 2]) / (q[:, 2] - p[:, 2]))[:, None])[:, :2] - eje
                # Contorno convexo: en cada rumbo, hasta donde deja la recta de apoyo más cercana.
                apoyo = (corte @ hacia.T).max(0)
                coseno = hacia @ hacia.T
                with np.errstate(divide="ignore"):
                    hasta = np.where(coseno > 0.05, apoyo / np.maximum(coseno, 0.05), np.inf).min(1)
                radio[i] = np.maximum(radio[i], hasta)
        capas = [np.c_[eje + hacia * r[:, None], np.full(rumbos, z)] for r, z in zip(radio, cotas) if r.min() > 0]
        v = np.concatenate([*capas, [[*eje, capas[0][0, 2]], [*eje, capas[-1][0, 2] + paso / 2]]])
        i, j = np.meshgrid(np.arange(len(capas) - 1), np.arange(rumbos), indexing="ij")
        a, b = (i * rumbos + j).ravel(), (i * rumbos + (j + 1) % rumbos).ravel()
        vuelta, ultima = np.arange(rumbos), (len(capas) - 1) * rumbos
        otra = (vuelta + 1) % rumbos
        t = np.concatenate([
            np.stack([a, b, b + rumbos], 1), np.stack([a, b + rumbos, a + rumbos], 1),
            np.stack([otra, vuelta, np.full(rumbos, len(v) - 2)], 1),
            np.stack([ultima + vuelta, ultima + otra, np.full(rumbos, len(v) - 1)], 1),
        ])
        vertices.append(v), triangulos.append(t + cuantos)
        cuantos += len(v)
    return np.concatenate(vertices), np.concatenate(triangulos)


class Campo:
    def __init__(self, v, t, paso=0.005):
        self.paso = paso
        self.minimo = np.floor(MINIMO / paso).astype(int)
        self.forma = np.ceil(MAXIMO / paso).astype(int) - self.minimo + 1
        rejilla = openvdb.FloatGrid.createLevelSetFromPolygons(
            np.asarray(v, float), triangles=t.astype(np.uint32),
            transform=openvdb.createLinearTransform(paso), halfWidth=ALCANCE / paso,
        )
        distancia = np.empty(self.forma, np.float32)
        rejilla.copyToArray(distancia, ijk=tuple(self.minimo.tolist()))
        self._preparar(distancia)

    def _preparar(self, distancia):
        pendiente = np.gradient(distancia, self.paso)
        self.celdas = np.stack([distancia, *pendiente], -1).reshape(-1, 4)
        self.saltos = np.array([self.forma[1] * self.forma[2], self.forma[2], 1])
        # Fondo medio del cuerpo a cada altura: el plano que separa el delante del detrás.
        y = (np.arange(self.forma[1]) + self.minimo[1]) * self.paso
        lleno = (distancia < 0).sum(0)
        cuantos = lleno.sum(0)
        medio = (lleno * y[:, None]).sum(0) / np.maximum(cuantos, 1)
        z = (np.arange(self.forma[2]) + self.minimo[2]) * self.paso
        hay = (cuantos > 0) & (z > 0.09)
        medio = np.interp(z, z[hay], medio[hay])
        suave = np.convolve(np.pad(medio, 12, "edge"), np.ones(25) / 25, "valid")
        self._alturas, self._medios = z, suave

    def medio(self, z):
        return np.interp(z, self._alturas, self._medios)

    def unir(self, otro):
        """Añade otro cuerpo: queda la distancia al más cercano."""
        junta = np.minimum(self.celdas[:, 0], otro.celdas[:, 0]).reshape(self.forma)
        self._preparar(junta)
        return self

    def aplastado(self, p, fondo):
        """Como si el cuerpo tuviera solo una parte de su `fondo`, de delante a atrás."""
        medio = self.medio(p[:, 2])
        d, n = self(np.c_[p[:, 0], medio + (p[:, 1] - medio) / fondo, p[:, 2]])
        n[:, 1] /= fondo
        largo = np.maximum(np.linalg.norm(n, axis=1), 1e-9)
        return d / largo, n / largo[:, None]

    def __call__(self, p):
        """Distancia y dirección hacia fuera en cada punto."""
        q = np.clip(p / self.paso - self.minimo, 0, self.forma - 1.001)
        i = q.astype(np.int64)
        f = q - i
        base = i @ self.saltos
        valor = np.zeros((len(p), 4))
        for e in ESQUINAS:
            peso = np.where(e, f, 1 - f).prod(1)
            valor += peso[:, None] * self.celdas[base + e @ self.saltos]
        largo = np.sqrt((valor[:, 1:] ** 2).sum(1))
        return valor[:, 0], valor[:, 1:] / np.maximum(largo, 1e-9)[:, None]
