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
