"""De la cara de las fotos a la que se exporta: simétrica, más cerca de la media y esculpida a gusto.

Las medidas de los retoques van en los ejes de la cabeza (`x` es hacia fuera, `y` hacia atrás y `z` hacia arriba) y en
milímetros de una cabeza `TALLA` veces la media: después se lleva a su tamaño.
"""

import numpy as np

from .geometria import ESPEJO, arbol_de, escalon, girar, triangular
from .remallar import Remalla, mas_cercano

TALLA = 1.1515
PARECIDO = 0.88  # 1 deja la cara de las fotos; 0, la media con sus proporciones. Los ojos no se tocan
# Vértice o punto de la cara media (en cm, con la Y arriba), desplazamiento y radio, igual en los tres ejes o no.
RETOQUES = (
    (968, (0, -3.0, -0.6), 15),  # mentón
    (966, (0, -2.0, -0.8), 14),
    (964, (0, -2.4, 0.2), 12),
    (8, (0, -1.0, 0), (12, 12, 7)),
    (5528, (0, 1.9, 0), (16, 12, 6)),  # surco entre el labio y el mentón, igual de hondo a los lados
    ((0.75, -5.35, 10.8), (0, -0.9, 0), (5.5, 12, 6)),
    ((1.9, -6.6, 10.0), (0.7, -0.9, -0.4), 9),
    ((6.5, -4.4, 3.4), (1.4, 0.3, -0.8), 17),  # ángulo de la mandíbula
    ((4.6, -6.4, 7.6), (0.6, -0.4, -0.5), 14),
    ((5.3, 1.0, 8.0), (1.0, -0.9, 0.4), 13),  # pómulo, y la mejilla de debajo
    ((4.7, -2.4, 8.3), (-1.5, 1.1, 0), 13),
    ((3.2, -4.6, 9.7), (0.6, -1.0, -0.2), 14),  # debajo de la comisura, que en las fotos es liso
    ((2.6, 5.0, 10.5), (0, -0.7, 0), 13),  # arco de la ceja
    (4857, (0, 0.2, -2.2), 10),  # punta de la nariz, columela y borde de las aletas: enseñan menos los orificios
    (4555, (0, 0, -1.0), 7),
    ((1.15, -0.45, 11.6), (-0.3, -0.2, -1.4), 6),
    ((0.80, -0.20, 12.0), (0, 0.2, -3.1), (6, 6, 5)),
    ((0.55, -2.3, 12.0), (0, -0.35, 0), (2.8, 9, 7)),  # crestas del surco de encima del labio
    ((0, -2.3, 12.0), (0, 0.2, 0), (2.6, 9, 6)),
)
# Lo mismo sobre los labios ya formados: las dos almohadillas del de abajo y el tubérculo del de arriba.
VOLUMEN = (
    (5945, (0, 0.2, 0), 3),
    ((0.65, -4.1, 11.5), (0, -1.2, 0), (6, 9, 4.5)),
    (5523, (0, -0.4, -0.2), 4),
)

ALISA = 0.018  # metros en los que se reparte lo que las mejillas cambian respecto a la media

# --- labios: la malla los rodea con anillos; estos son sus vértices del centro y el siguiente a cada uno ---
ANILLOS = (
    (5525, 6334), (5524, 6317), (5523, 6302), (5522, 6285), (5527, 6263), (5526, 6284), (5533, 6301),
    (5532, 6315), (5531, 6316), (5534, 6333), (5513, 6319),
)
CONTACTO = 7  # anillo en el que se tocan
SOLAPE = 0.4  # milímetros que el labio de arriba queda por delante del de abajo en la comisura
COMISURA, CENTRO_ABAJO = 22, 37  # puesto en cada anillo
BORDE = (0, 2412, 2594, 4263, 4275, 2395, 2392, 2393)  # borde de arriba; después sigue por los dos primeros anillos
# Contorno de lo rojo, en la mitad izquierda: de la media a la comisura por arriba y de vuelta por abajo.
LABIOS = (
    *BORDE, 6225, 6200, 6170, 6142, 6105, 6106, 6395, 6300, 6313, 6331, 6346, 6357, 6375, 6475, 6461, 6480, 6508, 6386, 6438, 5518,
)
# Línea en la que se tocan los labios, por la distancia al centro: cuánto se adelanta y su altura.
LINEA_X = (0, 3, 6, 9, 13, 17, 21, 24.5)
LINEA_Y = (-1.3, -1.2, -0.7, 0.7, 3.4, 6.7, 10.0, 13.2)
LINEA_Z = (0.05, 0.25, 0.6, 0.85, 0.85, 0.75, 0.8, 1.0)

# --- ojos ---
GLOBO = 0.016  # radio que piden los párpados de esta malla
CIERRA = 0.16  # parte del recorrido que baja ya el párpado de arriba: relajado, tapa algo del iris
HOLGURA = 0.00012  # entre los párpados y el globo
MONTA = 0.0005  # lo que el párpado de arriba, cerrado, tapa del de abajo
PLIEGUE = 0.0007  # lo que se hunde el pliegue del párpado
CUELGA = (0.0006, 0.0007)  # lo que sale y lo que baja la piel de encima, que monta sobre él
FILO, CANTO = 1, 2  # filas de `Ict.parpado`

CUELLO = (0.000, 0.030)  # altura sobre el corte hasta la que el cuello es el del maniquí y a la que ya es el mío


def _suave(x, puntos, valores):
    """Curva suave por unos puntos: pendiente media en cada uno."""
    puntos, valores = np.asarray(puntos, float), np.asarray(valores, float)
    m = np.gradient(valores, puntos)
    x = np.clip(x, puntos[0], puntos[-1])
    k = np.clip(np.searchsorted(puntos, x) - 1, 0, len(puntos) - 2)
    ancho = puntos[k + 1] - puntos[k]
    t = (x - puntos[k]) / ancho
    return (
        (1 + 2 * t) * (1 - t) ** 2 * valores[k] + t * (1 - t) ** 2 * ancho * m[k]
        + t * t * (3 - 2 * t) * valores[k + 1] + t * t * (t - 1) * ancho * m[k + 1]
    )


def _bezier(p0, p1, p2, p3, t):
    t = t[:, None]
    return (1 - t) ** 3 * p0 + 3 * t * (1 - t) ** 2 * p1 + 3 * t * t * (1 - t) * p2 + t**3 * p3


def repartir(ict, v, movidos, cambio, alcance):
    """Lleva unos vértices a su sitio y reparte el cambio por la piel de alrededor, hasta `alcance` metros.

    Lo que queda en medio se dobla lo menos posible, sin escalones en ninguno de los dos extremos.
    """
    piel = np.unique(ict.cuadros[ict.cara])
    lejos = np.full(len(v), np.inf)
    for trozo in np.array_split(piel, 8):
        lejos[trozo] = np.linalg.norm(v[trozo, None] - v[movidos][None], axis=-1).min(1)
    d = np.zeros_like(v)
    d[movidos] = cambio
    quieto = np.ones(len(v), bool)
    quieto[piel] = lejos[piel] > alcance
    libres = np.setdiff1d(np.flatnonzero(~quieto), movidos)
    filas = np.unique(np.r_[libres, movidos])
    todos = np.unique(np.r_[filas, [j for i in filas for j in ict.vecinos[int(i)]]])
    puesto = np.full(len(v), -1)
    puesto[todos] = np.arange(len(todos))
    L = np.zeros((len(filas), len(todos)))
    for k, i in enumerate(filas):
        vecinos = np.fromiter(ict.vecinos[int(i)], int)
        peso = 1 / np.maximum(np.linalg.norm(v[vecinos] - v[i], axis=1), 1e-5)
        L[k, puesto[vecinos]] = peso / peso.sum()
        L[k, puesto[i]] -= 1
    incognita, sabidos = puesto[libres], np.setdiff1d(np.arange(len(todos)), puesto[libres])
    A, b = L[:, incognita], -L[:, sabidos] @ d[todos[sabidos]]
    d[libres] = np.linalg.solve(A.T @ A + 1e-9 * np.eye(len(libres)), A.T @ b)
    return v + d


def iris_a_un_lado(ict, camara, iris, fiel):
    """Distancia de los iris de la foto al medio de su ojo, en metros y hacia fuera: la media de los dos."""
    filo, salen = ict.parpado()[:, FILO], []
    for lado, forma in (("izq", fiel), ("der", fiel[ict.pareja])):
        p, rayo, origen = forma[filo], camara.rayo(iris[lado]), camara.posicion
        x = (origen + rayo * (p[[8, 12, 30, 34], 1].mean() - origen[1]) / rayo[1])[0]
        salen.append(abs(x) - np.abs(p[[0, 20], 0]).mean())
    return float(np.mean(salen))


class Escultura:
    """`v` es la cara que se exporta; `parpadeo`, lo que cambia al cerrar los ojos, y `centros`, los de los globos.

    `talla` es su tamaño respecto al de los retoques: también el de los ojos, que se hacen en otro archivo.
    `fiel` es la cara de las fotos y `postura`, la que la coloca sobre los hombros. `iris` es la distancia de cada iris
    al medio de su ojo en la foto, y `cuello`, el borde del cuello del maniquí con el punto y la normal de su corte.
    """

    def __init__(self, ict, fiel, postura, iris, cuello):
        self.ict = ict
        self.anillos = np.array([ict.bucle(a, b, 60)[: CENTRO_ABAJO + 1] for a, b in ANILLOS])
        giro, self.talla = girar(postura[:3]), np.exp(postura[6]) / TALLA
        self.media = TALLA * ict.v @ giro.T
        regular, v = self._regular(ict.simetrica(fiel) / self.talla)
        self.v = v @ giro
        self._retocar(RETOQUES)
        self._labios()
        self._comisuras()
        self._retocar(VOLUMEN)
        self._mejillas(regular @ giro)
        self.v = self.v @ giro.T
        self.parpadeo = TALLA * ict.parpadeo @ giro.T
        self._ojos(iris / self.talla)
        self.v, self.parpadeo = self.v * self.talla, self.parpadeo * self.talla
        self.centros = {lado: centro * self.talla for lado, centro in self.centros.items()}
        self._cuello(*cuello)
        self.v = ict.simetrica(self.v)

    def _regular(self, v):
        """La cara media, con el tamaño y las proporciones de la de las fotos, y una entre las dos."""
        cara = self.ict.vertices_de("M_Face")
        escala = v[cara].std(0) / self.media[cara].std(0)
        media = (self.media - self.media[cara].mean(0)) * escala + v[cara].mean(0)
        ojos = v[[3756, self.ict.pareja[3756]]]
        lejos = np.linalg.norm(v[:, None] - ojos[None], axis=-1).min(1)
        parecido = 1 - (1 - PARECIDO) * escalon(lejos, 0.022, 0.05)
        return media, media + (v - media) * parecido[:, None]

    def _retocar(self, retoques):
        """Bultos suaves, cada uno con su reflejo si no está en el medio."""
        for donde, mm, radio in retoques:
            centro = self.v[donde if isinstance(donde, int) else self.ict.cerca_de(*donde)]
            for lado in [np.ones(3)] if abs(centro[0]) < 1e-5 else [np.ones(3), ESPEJO]:
                lejos = np.linalg.norm((self.v - centro * lado) / np.asarray(radio), axis=1) * 1e3
                self.v = self.v + np.exp(-(lejos**2))[:, None] * lado * mm * 1e-3

    def _mejillas(self, media):
        """Las mejillas se apartan de la media poco a poco, de la nariz y la boca a las orejas y la mandíbula.

        Las fotos no dan ahí detalle: cada bulto que deja el ajuste se vería como una mancha en la piel.
        """
        ict, p = self.ict, self.ict.v
        x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
        boca = np.hypot(np.maximum(x - 0.024, 0), z + 0.034)
        ojo = np.linalg.norm(np.c_[x, y, z] - p[3756], axis=1)
        cuanto = escalon(x, 0.014, 0.027) * escalon(boca, 0.010, 0.022) * escalon(ojo, 0.024, 0.040)
        cuanto *= escalon(-z, -0.022, -0.006) * escalon(z, -0.078, -0.064) * escalon(-y, 0.022, 0.040)
        # Lo que cuenta para la media de alrededor: cada vértice por su trozo de piel, y ninguno de un rasgo.
        cuadros, area = ict.cuadros[ict.cara], np.zeros(len(p))
        a, b, c, d = (p[cuadros[:, i]] for i in range(4))
        for i in range(4):
            np.add.at(area, cuadros[:, i], np.linalg.norm(np.cross(c - a, d - b), axis=1))
        area[(boca < 0.009) | (ojo < 0.022) | (y > -0.012)] = 0
        cuenta, cambio = np.flatnonzero(area), self.v - media
        for i in np.flatnonzero(cuanto > 1e-3):
            peso = area[cuenta] * np.exp(-((p[cuenta] - p[i]) ** 2).sum(1) / ALISA**2)
            self.v[i] += cuanto[i] * (peso @ cambio[cuenta] / peso.sum() - cambio[i])

    # --- labios --------------------------------------------------------------------------------------

    def _labios(self):
        """Cada columna de la malla sigue una curva, del borde del labio a la línea en la que se tocan.

        Los cambios se calculan en la mitad izquierda, en milímetros y desde el centro de la boca.
        """
        origen, anillos = self.v[5517].copy(), self.anillos
        p = (self.v - origen) * 1000
        cambio = {}
        for k in range(COMISURA + 1):
            columna = anillos[:, k]
            borde = 0 if k < len(BORDE) else 1 if k < 13 else 2
            if k < len(BORDE):
                columna = np.r_[BORDE[k], columna]
            else:
                columna = columna[borde - 1:]
            contacto = CONTACTO + 1 - borde
            self._columna(p, columna, contacto, 1, cambio)
        for m in range(CENTRO_ABAJO - COMISURA):
            self._columna(p, anillos[2:, CENTRO_ABAJO - m], CONTACTO - 2, -1, cambio)
        self._mover(np.array(list(cambio)), np.array(list(cambio.values())), 0.020)

    def _comisuras(self):
        """Cierra el final de la boca: suaviza el pico del labio de arriba y saca el de abajo, que quedaba metido."""
        puestos = self.anillos[:, 8:33]
        p = (self.v[puestos] - self.v[5517]) * 1000
        q, cerca = p.copy(), escalon(p[..., 0], 16, 21)[..., None]
        for _ in range(6):
            q[:, 1:-1] += cerca[:, 1:-1] * (q[:, :-2] - 2 * q[:, 1:-1] + q[:, 2:]) / 4
        medio = COMISURA - 8
        filo = q[3, :medio]  # el del labio de arriba, de dentro afuera
        metido = q[3:6, :, 1] - np.interp(q[3:6, :, 0], filo[:, 0], filo[:, 1])
        sale = np.clip(metido.mean(0) - SOLAPE, 0, 3) * cerca[4, :, 0]
        sale[:medio] = 0
        for _ in range(5):
            sale[1:-1] = (sale[:-2] + 2 * sale[1:-1] + sale[2:]) / 4
        q[1:, :, 1] -= sale
        self._mover(puestos.ravel(), (q - p).reshape(-1, 3), 0.012)

    def _mover(self, i, mm, alcance):
        """Mueve unos vértices de la mitad izquierda y sus reflejos, y reparte el cambio por la piel de alrededor."""
        d, fuera = mm / 1000, np.abs(self.v[i, 0]) >= 1e-5
        d[~fuera, 0] = 0
        movidos, cambios = np.r_[i, self.ict.pareja[i[fuera]]], np.r_[d, d[fuera] * ESPEJO]
        self.v = repartir(self.ict, self.v, movidos, cambios, alcance)

    @staticmethod
    def _linea(x):
        """Punto de la línea de contacto y hacia dónde es delante en él, visto desde arriba."""
        y, z = (_suave(np.array([x]), LINEA_X, valores)[0] for valores in (LINEA_Y, LINEA_Z))
        paso = _suave(np.array([x + 0.05, x - 0.05]), LINEA_X, LINEA_Y)
        delante = np.array([(paso[0] - paso[1]) / 0.1, -1, 0])
        return np.array([x, y, z]), delante / np.linalg.norm(delante)

    def _columna(self, p, columna, contacto, arriba, cambio):
        """`arriba` es 1 en el labio de arriba y -1 en el de abajo."""
        antes = p[columna]
        toca, delante = self._linea(min(antes[contacto, 0], LINEA_X[-1]))
        borde = antes[0] + self._borde(antes[0, 0], arriba)
        alto = abs(borde[2] - toca[2])
        sube = np.array([0, 0, 1.0])
        if arriba > 0:
            p1 = borde + delante * 0.10 * alto - sube * 0.40 * alto
            p2 = toca + delante * 0.80 * alto
        else:
            p1 = borde + delante * 0.36 * alto + sube * 0.40 * alto
            p2 = toca + delante * 0.48 * alto
        tramo = np.r_[0, np.cumsum(np.linalg.norm(np.diff(antes[: contacto + 1], axis=0), axis=1))]
        curva = _bezier(borde, p1, p2, toca, tramo / tramo[-1])
        # Lo de dentro sigue recto hacia atrás, pegado al otro labio.
        dentro = antes[contacto + 1:] - antes[contacto]
        hondo = np.linalg.norm(dentro, axis=1)[:, None]
        curva = np.r_[curva, toca - delante * hondo - sube * arriba * 0.12 * np.minimum(hondo, 1)]
        # En la comisura los anillos dan la vuelta: allí solo se suben.
        junto = 1 - escalon(antes[contacto, 0], 18.5, 23.7)
        esquina = np.array([0, 0, toca[2] - antes[contacto, 2]])
        for i, d in zip(columna, (curva - antes) * junto + esquina * (1 - junto)):
            cambio[int(i)] = d

    @staticmethod
    def _borde(x, arriba):
        """Lo que se mueve el borde de cada labio: el de abajo, más adelante, y los dos con algo más de carne."""
        centro = np.exp(-((x / 13) ** 2))
        return np.array([0, 0.0, 0.2]) * centro if arriba > 0 else np.array([0, -2.2, 0.4]) * centro

    # --- ojos ----------------------------------------------------------------------------------------

    def _ojos(self, iris):
        """Relaja los párpados, busca el globo que mejor apoya en ellos y los separa de él."""
        parpado = self.ict.parpado()
        relaja = CIERRA * self._baja()[:, None] * self.parpadeo
        self.v, self.parpadeo = self.v + relaja, self.parpadeo - relaja
        filo = self.v[parpado[:, FILO]]
        esquinas = filo[[0, 20]]
        x = esquinas[:, 0].mean() + iris
        z = (filo[4:14, 2].mean() + filo[26:36, 2].mean()) / 2
        lejos = np.sqrt(GLOBO**2 - (filo[:, 0] - x) ** 2 - (filo[:, 2] - z) ** 2)
        centro = np.array([x, np.median(filo[:, 1] + lejos + HOLGURA), z])
        self.centros = {"izq": centro, "der": centro * ESPEJO}
        self._cerrar(parpado)
        self._apoyar(parpado, centro)

    def _baja(self):
        """1 en lo que baja al parpadear, que es el párpado de arriba, y 0 en lo que sube o se queda quieto."""
        return escalon(-self.parpadeo[:, 2], 0.0002, 0.0015)

    def _cerrar(self, parpado):
        """El parpadeo de la cara media, corregido para que el párpado de arriba llegue justo al de abajo."""
        arriba, abajo = parpado[1:18, CANTO], parpado[23:41, CANTO]
        meta = (self.v + self.parpadeo)[abajo]
        orden = np.argsort(meta[:, 0])
        x, baja = self.v[arriba, 0], self.parpadeo[arriba, 2]
        llega = np.interp(x, meta[orden, 0], meta[orden, 2]) - MONTA
        cuanto = np.clip((llega - self.v[arriba, 2]) / np.minimum(baja, -1e-4), 0.5, 1.4)
        ajuste = np.polyfit(x, cuanto, 3, w=np.abs(baja))
        lado = np.abs(self.v[:, 0])
        factor = np.polyval(ajuste, np.clip(lado, x.min(), x.max()))
        self.parpadeo = self.parpadeo * (1 + (factor - 1) * self._baja())[:, None]

    def _apoyar(self, parpado, centro):
        """Saca de dentro del globo lo que se hunda, con el ojo abierto y con él cerrado, y marca el pliegue."""
        piel, ict = np.unique(self.ict.cuadros[self.ict.cara]), self.ict
        escondida = np.r_[parpado[:, 0], ict.pareja[parpado[:, 0]]]
        suyos = np.setdiff1d(piel, escondida)
        suyos = suyos[np.linalg.norm(self.v[suyos] - centro, axis=1) < 0.03]
        for paso in (0, 1):
            d = self.v[suyos] + paso * self.parpadeo[suyos] - centro
            r = np.linalg.norm(d, axis=1)
            sale = (d * (np.maximum(GLOBO + HOLGURA - r, 0) / r)[:, None])
            if paso:
                self.parpadeo[suyos] += sale
            else:
                self.v[suyos] += sale
        pliegue, encima = parpado[2:17, 7], parpado[2:17, 8]
        cuanto = np.sin(np.linspace(0.12, 0.92, len(pliegue)) * np.pi)[:, None]
        for fila, sale, baja in ((pliegue, -PLIEGUE, 0), (encima, *CUELGA)):
            d = self.v[fila] - centro
            self.v[fila] += (d / np.linalg.norm(d, axis=1, keepdims=True) * sale - [0, 0, baja]) * cuanto
        for forma in (self.v, self.parpadeo):
            der = ict.pareja[np.r_[suyos, pliegue, encima]]
            forma[der] = forma[ict.pareja[der]] * ESPEJO

    # --- cuello --------------------------------------------------------------------------------------

    def _cuello(self, anillo, corte):
        """Lleva el cuello al del maniquí: lo que les separa en el corte se reparte hacia arriba, cada vez menos.

        Buscar en cada altura el punto más cercano no sirve: bajo la barbilla son dos formas distintas.
        """
        punto, normal = np.asarray(corte[0]), np.asarray(corte[1]) / np.linalg.norm(corte[1])
        ejes = np.array([[1, 0, 0], [0, normal[2], -normal[1]]])  # de lado y hacia atrás, dentro del plano del corte
        cuadros = self.ict.cuadros[self.ict.piel]

        def en_el_plano(p):
            """Hacia dónde queda cada punto y a qué distancia del eje, vistos desde arriba."""
            x, y = ((p - punto) @ ejes.T).T
            return np.arctan2(x, -y), np.hypot(x, y)

        lados = np.unique(np.sort(np.concatenate([cuadros[:, [i, (i + 1) % 4]] for i in range(4)]), 1), axis=0)
        ha, hb = ((self.v[lados[:, i]] - punto) @ normal for i in (0, 1))
        cruza = (ha > 0) != (hb > 0)
        parte = (ha / (ha - hb + 1e-12))[cruza, None]
        a, b = (self.v[lados[cruza, i]] for i in (0, 1))

        cuales = np.unique(cuadros)
        altura = (self.v[cuales] - punto) @ normal
        cuales, altura = cuales[np.abs(altura) < 0.045], altura[np.abs(altura) < 0.045]
        giro = en_el_plano(self.v[cuales])[0]
        mio, suyo = (
            np.interp(giro, angulo[orden := np.argsort(angulo)], radio[orden], period=2 * np.pi)
            for angulo, radio in map(en_el_plano, (a + (b - a) * parte, anillo))
        )
        hacia = np.c_[np.sin(giro), -np.cos(giro)] @ ejes
        self.v[cuales] += hacia * ((suyo - mio) * (1 - escalon(altura, *CUELLO)))[:, None]


# Zonas con el doble de malla, en la cara media: centro y medio ancho de cada caja, en metros.
FINAS = (
    ((0.0317, -0.085, 0.035), (0.0210, 0.030, 0.0165)),  # ojos
    ((0, -0.100, -0.041), (0.0300, 0.030, 0.0210)),  # labios y el surco de debajo
    ((0, -0.115, -0.002), (0.0200, 0.030, 0.0150)),  # nariz
    ((0.083, 0.002, 0.009), (0.0120, 0.022, 0.0360)),  # orejas
)
SOBRE_EL_CORTE = 0.004  # lo que queda por encima del corte antes de coser
CODO = 0.012  # metros en los que la piel deja de seguir la dirección del cuello
CARA, FIEL, PARPADEO, MEDIA, OJO = range(5)  # capas de la malla que se exporta
LEJOS = 12  # filas alrededor del ojo que se numeran


def rematar(ict, escultura, fiel, cuello, n_cuello):
    """La malla que se exporta: más fina donde se nota, sin lo que cae por debajo del cuello y cosida al maniquí.

    Devuelve una `Remalla` con las `CAPAS` y el número de los vértices del cuello del maniquí. `cuello` son esos vértices
    en orden y el corte; `n_cuello`, sus normales.
    """
    anillo, corte = cuello
    capas = np.stack([escultura.v, fiel, escultura.parpadeo, ict.v, _alrededor_del_ojo(ict)])
    pagina = (ict.material[ict.piel] != "M_Face").astype(int)
    malla = Remalla(capas, ict.cuadros[ict.piel], ict.uv[ict.piel], pagina)
    centro = np.abs(ict.v[malla.cuadros].mean(1) * [1, 0, 0]) + ict.v[malla.cuadros].mean(1) * [0, 1, 1]
    malla = malla.refinar(np.any([(np.abs(centro - c) < medio).all(1) for c, medio in FINAS], axis=0))

    punto, normal = np.asarray(corte[0]), np.asarray(corte[1]) / np.linalg.norm(corte[1])
    altura = (malla.capas[CARA] - punto) @ normal - SOBRE_EL_CORTE
    cortada, borde = malla.cortar(altura)
    abajo = np.abs(altura[malla.cuadros]).max(1) < 0.03

    def uv_del_anillo(p):
        suyos = np.flatnonzero(abajo & (malla.pagina == p))
        triangulos, esquinas = (triangular(x) for x in (malla.cuadros[suyos], np.arange(len(suyos) * 4).reshape(-1, 4)))
        cual, pesos = mas_cercano(anillo, malla.capas[CARA], triangulos)
        return (malla.uv[suyos].reshape(-1, 2)[esquinas[cual]] * pesos[..., None]).sum(1)

    filo = np.unique(borde[:, :2])
    cerca = filo[((anillo[:, None] - cortada.capas[CARA][filo][None]) ** 2).sum(-1).argmin(1)]
    baja = anillo - cortada.capas[CARA][cerca]
    suyo = np.stack([
        anillo, cortada.capas[FIEL][cerca] + baja, 0 * anillo, cortada.capas[MEDIA][cerca] + baja, cortada.capas[OJO][cerca]
    ])
    cosida = cortada.coser(borde, suyo, uv_del_anillo)
    n = cortada.capas.shape[1]
    malla, cosidos = _compactar(cosida, np.arange(n, n + len(anillo)))
    malla.capas[CARA] = _seguir_al_cuello(malla.capas[CARA], anillo, n_cuello)
    return malla, cosidos


def _seguir_al_cuello(v, anillo, n):
    """Dobla la piel junto al corte para que salga de él en la dirección del cuello: si no, se vería una raya."""
    arbol = arbol_de(anillo)
    cual, lejos = (np.array(x) for x in zip(*(arbol.find(p)[1:] for p in v)))
    sube = ((v - anillo[cual]) * n[cual]).sum(1) / np.maximum(lejos, 1e-9)  # pendiente respecto al cuello
    cerca = (lejos > 0.003) & (lejos < 0.010)
    suma, veces = (np.bincount(cual[cerca], x, len(anillo)) for x in (sube[cerca], None))
    for _ in range(12):  # la media de cada sitio con sus vecinos del anillo
        suma, veces = (np.roll(x, 1) + 2 * x + np.roll(x, -1) for x in (suma, veces))
    baja = (suma / np.maximum(veces, 1e-9))[cual] * lejos * np.exp(-lejos / CODO)
    return v - n[cual] * baja[:, None]


def _alrededor_del_ojo(ict):
    """Sitio de cada vértice alrededor de su ojo: fila de `Ict.parpado`, de 1 (arriba) a 0 (abajo), y de sien a nariz."""
    parpado = ict.parpado(LEJOS)
    sitio = np.tile([LEJOS, 0.5, 0.5], (len(ict.v), 1)).astype(float)
    vuelta = np.arange(len(parpado))
    arriba = np.clip(np.minimum(vuelta, 20 - vuelta) / 2 + 0.5, 0, 1)
    a_lo_largo = np.where(vuelta <= 20, vuelta / 20, (len(parpado) - vuelta) / (len(parpado) - 20))
    for fila in reversed(range(LEJOS)):
        for vertices in (parpado[:, fila], ict.pareja[parpado[:, fila]]):
            sitio[vertices] = np.c_[np.full(len(parpado), fila), arriba, a_lo_largo]
    return sitio


def _compactar(malla, sigue):
    """Quita los vértices que no usa ningún cuadro. `sigue` son unos vértices cuyo número nuevo hace falta."""
    usados, cuadros = np.unique(malla.cuadros, return_inverse=True)
    return Remalla(malla.capas[:, usados], cuadros.reshape(-1, 4), malla.uv, malla.pagina), np.searchsorted(usados, sigue)
