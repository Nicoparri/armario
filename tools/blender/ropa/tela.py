"""Simulación de telas: muelles casi rígidos, doblez, roce con el cuerpo y choque consigo misma.

Es XPBD (dinámica basada en posiciones) con pasos muy cortos. Las ligaduras se agrupan por
colores: las de un color no comparten vértices y se resuelven a la vez con numpy.
"""

from dataclasses import dataclass

import numpy as np

GRAVEDAD = np.array([0, 0, -9.81])


@dataclass
class Tejido:
    peso: float = 0.15  # kg/m²
    estirado: float = 900.0  # N/m: lo que cuesta alargarlo
    doblez: float = 1.5e-5  # N·m: lo que cuesta doblarlo
    roce: float = 0.4
    grosor: float = 0.003  # separación con el cuerpo
    cede: float = 0.004  # cuánto puede alargarse de lejos: un punto grueso cede en diagonal y no se quiebra


def colorear(grupos, total):
    """Reparte las ligaduras en grupos que no comparten vértices."""
    usados, colores = [0] * total, np.empty(len(grupos), int)
    for i, grupo in enumerate(grupos.tolist()):
        ocupado = 0
        for v in grupo:
            ocupado |= usados[v]
        libre = ~ocupado & (ocupado + 1)
        colores[i] = libre.bit_length() - 1
        for v in grupo:
            usados[v] |= libre
    return [np.flatnonzero(colores == c) for c in range(colores.max() + 1)]


def aristas_de(caras):
    """Aristas únicas y, por cada una, sus dos caras (-1 en el borde) y la esquina opuesta."""
    lados = np.concatenate([caras[:, [1, 2]], caras[:, [2, 0]], caras[:, [0, 1]]])
    cara = np.tile(np.arange(len(caras)), 3)
    opuesta = np.repeat(np.arange(3), len(caras))
    lados = np.sort(lados, 1)
    unicas, de = np.unique(lados, axis=0, return_inverse=True)
    orden = np.argsort(de, kind="stable")
    primero = np.r_[True, np.diff(de[orden]) > 0]
    de_cara, de_esquina = np.full((len(unicas), 2), -1), np.full((len(unicas), 2), -1)
    for hueco, cuales in ((0, orden[primero]), (1, orden[~primero])):
        de_cara[de[cuales], hueco], de_esquina[de[cuales], hueco] = cara[cuales], opuesta[cuales]
    return unicas, de_cara, de_esquina


class Tela:
    def __init__(self, patron, x, tejido, campo, escala=None, rigidez=None):
        """Las dos funciones reciben (panel, lugar en el plano) y dan un factor por punto.

        `escala` devuelve cuánto cambia el largo de reposo a lo ancho y a lo alto: así fruncen los
        elásticos. `rigidez` devuelve cuánto más cuestan de estirar y de doblar los dobladillos.
        """
        self.x, self.tejido, self.campo = x.copy(), tejido, campo
        self.v = np.zeros_like(x)
        self.caras, n = patron.caras, len(x)
        a, b, c = (patron.reposo[:, i] for i in range(3))
        area = np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]) / 2
        masa = np.zeros(n)
        for i in range(3):
            np.add.at(masa, self.caras[:, i], area * tejido.peso / 3)
        self.w = 1 / np.maximum(masa, masa.mean() * 0.3)
        aristas, de_cara, de_esquina = aristas_de(self.caras)
        self.aristas = aristas

        # Largo de reposo: el del plano; en las costuras, la media de los dos paneles.
        largo, suma = np.zeros(len(aristas)), np.zeros(len(aristas))
        for hueco in (0, 1):
            hay = np.flatnonzero(de_cara[:, hueco] >= 0)
            cara, esquina = de_cara[hay, hueco], de_esquina[hay, hueco]
            p, q = patron.reposo[cara, (esquina + 1) % 3], patron.reposo[cara, (esquina + 2) % 3]
            lugar = patron.plano[cara].sum(1) - patron.plano[cara, esquina]
            factor = escala(patron.panel[cara], lugar / 2) if escala else 1
            largo[hay] += np.linalg.norm((p - q) * factor, axis=1)
            suma[hay] += 1
        largo /= suma
        self.largo = largo
        centro = patron.plano[de_cara[:, 0]].sum(1) - patron.plano[de_cara[:, 0], de_esquina[:, 0]]
        estirado, doblez = np.ones(len(aristas)), np.ones(len(aristas))
        if rigidez:
            estirado, doblez = rigidez(patron.panel[de_cara[:, 0]], centro / 2)
        ligera = 1 / (tejido.estirado * estirado)
        self.estirar = [
            (aristas[g, 0], aristas[g, 1], largo[g], ligera[g]) for g in colorear(aristas, n)
        ]

        self.tirantes = [
            (i, j, l) for paso in (4, 12) for i, j, l in self._tender(patron, paso * float(np.median(largo)), escala)
        ]

        # Doblez cuadrático: el laplaciano de los dos triángulos que comparten cada arista.
        hay = np.flatnonzero((de_cara >= 0).all(1))
        i0, i1 = aristas[hay].T
        k = np.zeros((len(hay), 4))
        superficie = np.zeros(len(hay))
        cuatro = np.stack([i0, i1, *(self.caras[de_cara[hay, h], de_esquina[hay, h]] for h in (0, 1))], 1)
        for h in (0, 1):
            cara, esquina = de_cara[hay, h], de_esquina[hay, h]
            o, p, q = (patron.reposo[cara, (esquina + j) % 3] for j in range(3))
            al_reves = self.caras[cara, (esquina + 1) % 3] != i0
            p[al_reves], q[al_reves] = q[al_reves], p[al_reves].copy()
            doble = np.abs((p - o)[:, 0] * (q - o)[:, 1] - (p - o)[:, 1] * (q - o)[:, 0])
            cot0 = ((q - p) * (o - p)).sum(1) / doble
            cot1 = ((p - q) * (o - q)).sum(1) / doble
            k[:, 0] += cot1
            k[:, 1] += cot0
            k[:, 2 + h] = -(cot0 + cot1)
            superficie += doble / 2
        ligera = superficie / (3 * tejido.doblez * doblez[hay])
        self.doblar = [(cuatro[g], k[g][..., None], ligera[g]) for g in colorear(cuatro, n)]

        vecinos = np.r_[aristas, cuatro[:, 2:]]
        vecinos = np.sort(vecinos, 1)
        self.cercanos = np.unique(vecinos @ [n, 1])
        self.separacion = 0.8 * float(np.median(largo))
        self.parejas = np.empty((0, 2), int)

    def _tender(self, patron, paso, escala):
        """Tirantes entre puntos alejados de un panel: la tela no puede estirarse más que ellos.

        Llevan la tensión de punta a punta en pocos pasos; sin ellos la malla fina cede como goma.
        """
        halladas = []
        for nombre in np.unique(patron.panel):
            suyas = np.flatnonzero(patron.panel == nombre)
            quien, primera = np.unique(patron.caras[suyas], return_index=True)
            plano, reposo = (a[suyas].reshape(-1, 2)[primera] for a in (patron.plano, patron.reposo))
            # Un vértice por celda de una red de triángulos equiláteros.
            fila = np.round(plano[:, 1] / (paso * 0.866))
            columna = np.round(plano[:, 0] / paso - 0.5 * (fila % 2))
            centro = np.stack([(columna + 0.5 * (fila % 2)) * paso, fila * paso * 0.866], 1)
            orden = np.lexsort((np.linalg.norm(plano - centro, axis=1), columna, fila))
            nuevo = np.r_[True, (np.diff(fila[orden]) != 0) | (np.diff(columna[orden]) != 0)]
            nudos = orden[nuevo]
            d = np.linalg.norm(plano[nudos][:, None] - plano[nudos], axis=2)
            a, b = np.nonzero(np.triu(d < paso * 1.45, 1))
            a, b = nudos[a], nudos[b]
            # Solo valen los que van por dentro de la tela.
            bien, holgura = np.ones(len(a), bool), np.ones((len(a), 2))
            for t in (0.2, 0.35, 0.5, 0.65, 0.8):
                medio = plano[a] * (1 - t) + plano[b] * t
                for tanda in np.array_split(np.arange(len(a)), max(1, len(a) // 500)):
                    lejos = np.linalg.norm(medio[tanda][:, None] - plano, axis=2).min(1)
                    bien[tanda] &= lejos < float(np.median(self.largo)) * 0.9
                if escala:
                    holgura = np.maximum(holgura, escala(np.full(len(a), nombre), medio))
            a, b, holgura = a[bien], b[bien], holgura[bien]
            largo = np.linalg.norm((reposo[a] - reposo[b]) * holgura, axis=1)
            halladas.append((np.stack([quien[a], quien[b]], 1), largo))
        parejas, largo = (np.concatenate(p) for p in zip(*halladas))
        largo *= 1 + self.tejido.cede
        return [(parejas[g, 0], parejas[g, 1], largo[g]) for g in colorear(parejas, patron.total)]

    def buscar_parejas(self, margen=1.6):
        """Vértices que podrían chocar entre sí en los próximos pasos."""
        n, d = len(self.x), self.separacion * margen
        celda = np.floor((self.x - self.x.min(0)) / d).astype(np.int64) + 1
        dims = celda.max(0) + 2
        saltos = np.array([dims[1] * dims[2], dims[2], 1])
        clave = celda @ saltos
        orden = np.argsort(clave)
        ordenada = clave[orden]
        halladas = []
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for k in (-1, 0, 1):
                    if (i, j, k) < (0, 0, 0):
                        continue
                    otra = clave + np.array([i, j, k]) @ saltos
                    desde = np.searchsorted(ordenada, otra)
                    cuantos = np.searchsorted(ordenada, otra, "right") - desde
                    a = np.repeat(np.arange(n), cuantos)
                    resto = np.arange(len(a)) - np.repeat(np.cumsum(cuantos) - cuantos, cuantos)
                    b = orden[np.repeat(desde, cuantos) + resto]
                    bien = a < b if (i, j, k) == (0, 0, 0) else np.ones(len(a), bool)
                    a, b = a[bien], b[bien]
                    cerca = ((self.x[a] - self.x[b]) ** 2).sum(1) < d * d
                    halladas.append(np.stack([a[cerca], b[cerca]], 1))
        parejas = np.sort(np.concatenate(halladas), 1)
        clave = parejas @ [n, 1]
        lugar = np.minimum(np.searchsorted(self.cercanos, clave), len(self.cercanos) - 1)
        self.parejas = parejas[self.cercanos[lugar] != clave]

    def _normales(self, x):
        """Normal de cada vértice, con el área que le toca como longitud."""
        a, b, c = (x[self.caras[:, i]] for i in range(3))
        cruz = np.cross(b - a, c - a) / 6
        return np.stack([
            np.bincount(self.caras.T.ravel(), np.tile(cruz[:, i], 3), len(x)) for i in range(3)
        ], 1)

    def _separar(self, x):
        a, b = self.parejas.T
        d = x[a] - x[b]
        l = np.sqrt((d * d).sum(1))
        toca = l < self.separacion
        if not toca.any():
            return
        a, b, d, l = a[toca], b[toca], d[toca], np.maximum(l[toca], 1e-6)
        empuje = d * (0.5 * (self.separacion - l) / l)[:, None]
        # El roce entre capas: se frena la mitad de lo que resbalan.
        resbalon = (x[a] - self.antes[a]) - (x[b] - self.antes[b])
        normal = d / l[:, None]
        resbalon -= (resbalon * normal).sum(1)[:, None] * normal
        empuje -= 0.15 * resbalon
        n = len(x)
        veces = np.bincount(a, minlength=n) + np.bincount(b, minlength=n)
        suma = np.stack([
            np.bincount(a, empuje[:, i], n) - np.bincount(b, empuje[:, i], n) for i in range(3)
        ], 1)
        x += suma / np.maximum(veces, 1)[:, None]

    def _chocar(self, x):
        if self.fondo < 1:
            d, normal = self.campo.aplastado(x, self.fondo)
        else:
            d, normal = self.campo(x)
        dentro = np.flatnonzero(d < self.tejido.grosor)
        hondo, normal = self.tejido.grosor - d[dentro], normal[dentro]
        x[dentro] += hondo[:, None] * normal
        desliza = x[dentro] - self.antes[dentro]
        desliza -= (desliza * normal).sum(1)[:, None] * normal
        largo = np.sqrt((desliza * desliza).sum(1))
        freno = np.minimum(self.tejido.roce * hondo / np.maximum(largo, 1e-9), 1)
        x[dentro] -= desliza * freno[:, None]

    def simular(self, pasos, dt=0.001, freno=2.0, gravedad=1.0, ligar=None, velocidad=2.0, hinchar=False, presion=0):
        """Avanza `pasos` pasos. `freno` es la parte de la velocidad que se pierde por segundo.

        `presion` (Pa) infla la prenda y abre los pliegues o, si es negativa, la arrima al cuerpo. Se va
        quitando a lo largo de la tanda o, si son dos valores, pasa de uno a otro.
        Con `hinchar` el cuerpo empieza plano y crece durante la tanda.
        """
        x, w = self.x, self.w
        empieza, acaba = presion if isinstance(presion, tuple) else (presion, 0)
        caida = GRAVEDAD * gravedad * dt * dt
        queda = np.exp(-freno * dt)
        estirar = []
        for i, j, largo, ligera in self.estirar:
            suma = w[i] + w[j] + ligera / dt**2
            estirar.append((i, j, largo, w[i] / suma, w[j] / suma))
        doblar = []
        for cuatro, k, ligera in self.doblar:
            wk = w[cuatro][..., None] * k
            doblar.append((cuatro, k, wk / ((wk * k).sum(1) + (ligera / dt**2)[:, None])[:, None]))
        for paso in range(pasos):
            self.fondo = 0.12 + 0.88 * (paso + 1) / pasos if hinchar else 1
            if paso % 10 == 0:
                self.buscar_parejas()
            self.antes = x.copy()
            x += self.v * dt + caida
            if empieza or acaba:
                sopla = empieza + (acaba - empieza) * paso / pasos
                x += self._normales(x) * (sopla * dt * dt * w)[:, None]
            for i, j, largo, wi, wj in estirar:
                d = x[i] - x[j]
                l = np.sqrt(np.einsum("ij,ij->i", d, d))
                d *= ((l - largo) / np.maximum(l, 1e-9))[:, None]
                x[i] -= d * wi[:, None]
                x[j] += d * wj[:, None]
            for i, j, largo in self.tirantes:
                d = x[i] - x[j]
                l = np.sqrt(np.einsum("ij,ij->i", d, d))
                tensa = l > largo
                i, j, d = i[tensa], j[tensa], d[tensa] * (0.5 - 0.5 * largo[tensa] / l[tensa])[:, None]
                x[i] -= d
                x[j] += d
            for cuatro, k, reparto in doblar:
                x[cuatro] -= reparto * (x[cuatro] * k).sum(1, keepdims=True)
            if ligar:
                ligar(x)
            self._separar(x)
            self._chocar(x)
            self.v = (x - self.antes) / dt * queda
            rapidez = np.sqrt((self.v**2).sum(1))
            self.v *= np.minimum(1, velocidad / np.maximum(rapidez, 1e-9))[:, None]
        return self


def colocar(patron, lugar, campo, signo=None, hueco=0.02):
    """Los paneles casi planos, uno a cada lado del plano medio del cuerpo.

    `lugar` es (x, z) de cada vértice; los de las costuras quedan en el propio plano. `signo` dice si
    van delante (-1) o detrás (1); si falta, lo dan los nombres de los paneles.
    Para vestir al cuerpo se simula con `hinchar`, que le da fondo desde dentro de la prenda.
    """
    if signo is None:
        signo = np.zeros(len(lugar))
        for panel, sentido in (("delante", -1), ("detras", 1)):
            signo[np.unique(patron.caras[patron.panel == panel])] += sentido
    return np.stack([lugar[:, 0], campo.medio(lugar[:, 1]) + signo * hueco, lugar[:, 1]], 1)


def _encajar(patron, panel, puntos):
    """Vértices del triángulo del plano en el que cae cada punto y cuánto pesa cada uno."""
    caras = np.flatnonzero(patron.panel == panel)
    a, b, c = (patron.plano[caras, i] for i in range(3))
    det = (b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]
    esquinas, pesos = np.empty((len(puntos), 3), int), np.empty((len(puntos), 3))
    for tanda in np.array_split(np.arange(len(puntos)), max(1, len(puntos) // 1000)):
        q = np.asarray(puntos)[tanda][:, None] - a
        u = (q[..., 0] * (c - a)[:, 1] - q[..., 1] * (c - a)[:, 0]) / det
        v = ((b - a)[:, 0] * q[..., 1] - (b - a)[:, 1] * q[..., 0]) / det
        todos = np.stack([1 - u - v, u, v], -1)
        mejor = todos.min(-1).argmax(1)
        peso = np.clip(todos[np.arange(len(tanda)), mejor], 0, None)
        esquinas[tanda], pesos[tanda] = patron.caras[caras[mejor]], peso / peso.sum(1, keepdims=True)
    return esquinas, pesos


def sobre(patron, x, panel, puntos):
    """Lugar en el espacio de unos puntos del plano de un panel."""
    esquinas, pesos = _encajar(patron, panel, puntos)
    return (x[esquinas] * pesos[..., None]).sum(1)


def pasar_a(fino, grueso, x, normales=None):
    """Lleva la forma de una malla basta, u otros valores de sus vértices, a otra más fina del mismo patrón.

    Los puntos de paneles que la basta no tiene quedan sin lugar (nan).
    Con las `normales` de la basta, los puntos nuevos salen de sus triángulos y la curva queda redonda.
    """
    plano, panel = fino.por_vertice()
    salida = np.full((fino.total, x.shape[1]), np.nan)
    for nombre in np.intersect1d(panel, grueso.panel):
        suyos = panel == nombre
        esquinas, pesos = _encajar(grueso, nombre, plano[suyos])
        p = (x[esquinas] * pesos[..., None]).sum(1)
        if normales is not None:
            # Se acerca a los planos tangentes de las tres esquinas.
            n = normales[esquinas]
            lejos = ((p[:, None] - x[esquinas]) * n).sum(-1)
            p = p - 0.75 * (n * (lejos * pesos)[..., None]).sum(1)
        salida[suyos] = p
    return salida
