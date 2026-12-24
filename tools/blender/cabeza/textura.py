"""Textura de la piel: proyecta las tres fotos, iguala la luz, las mezcla y rellena lo que falta."""

import numpy as np
from piel import MEDIA

from .geometria import ESPEJO, arbol_de, dibujar, escalon
from .imagen import a_lineal, a_srgb, con_margen, desenfocar, muestrear
from .mechones import trazar

LADO = 2048
OCLUSION = 4  # las sombras de visibilidad se calculan a un cuarto de resolución


class Texeles:
    """Punto de la cabeza y normal que corresponden a cada píxel de la textura.

    Con `parejas` (el vértice opuesto a cada uno) el reflejo de un punto es el que ocupa su mismo
    sitio en el otro lado de la cara, aunque los dos lados no sean iguales.
    """

    def __init__(self, malla, lado=LADO, parejas=None):
        self.lado = lado
        xy = np.c_[malla.uv[:, 0], 1 - malla.uv[:, 1]] * lado - 0.5
        cual, pesos, _ = dibujar(xy, np.zeros(len(xy)), malla.esquinas, lado, lado)
        self.dentro = cual >= 0
        self.triangulo = cual[self.dentro]
        self.vertices = vertices = malla.triangulos[self.triangulo]
        self.pesos = w = pesos[self.dentro][..., None]

        def interpolar(vertices):
            n = (malla.n[vertices] * w).sum(1)
            return (malla.v[vertices] * w).sum(1), n / np.linalg.norm(n, axis=1, keepdims=True)

        self.p, self.n = interpolar(vertices)
        if parejas is None:
            self.p_reflejo, self.n_reflejo = self.p * ESPEJO, self.n * ESPEJO
        else:
            self.p_reflejo, self.n_reflejo = interpolar(parejas[vertices])
        self.uv_cuerpo = None
        if malla.uv_cuerpo is not None:
            esquinas = malla.esquinas[self.triangulo]
            self.uv_cuerpo = (malla.uv_cuerpo.reshape(-1, 2)[esquinas] * w).sum(1)

    def imagen(self, valores):
        sale = np.zeros((self.lado, self.lado, *valores.shape[1:]), np.float32)
        sale[self.dentro] = valores
        return sale

    def suavizar(self, valores, peso, radio):
        """Media ponderada en la textura, calculada a un cuarto de resolución."""
        capas = self.imagen(np.c_[valores * peso[:, None], peso])
        capas = capas.reshape(self.lado // 4, 4, self.lado // 4, 4, -1).mean((1, 3))
        fila, columna = np.nonzero(self.dentro)
        capas = desenfocar(capas, radio / 4)
        capas = muestrear(capas, (columna + 0.5) / 4 - 0.5, (fila + 0.5) / 4 - 0.5)
        return capas[:, :-1] / np.maximum(capas[:, -1:], 1e-6)


class Vista:
    """Lo que una foto aporta a cada texel, tal cual o reflejada para el lado que no se ve."""

    def __init__(self, camara, foto, fondo, texeles, reflejada, margen):
        p, self.n = texeles.p, texeles.n
        if reflejada:
            p, self.n = texeles.p_reflejo, texeles.n_reflejo
        pixel, z = camara.proyectar(p)
        mirada = camara.posicion - p
        mirada /= np.linalg.norm(mirada, axis=1, keepdims=True)
        self.coseno = np.clip((mirada * self.n).sum(1), 0, 1)
        alto, ancho = fondo.shape
        i = np.clip((pixel / OCLUSION).round().astype(int), 0, [ancho - 1, alto - 1])
        dentro = (pixel > 2).all(1) & (pixel < np.array(camara.tamano) - 3).all(1)
        self.visible = dentro & (self.coseno > 0) & (z < fondo[i[:, 1], i[:, 0]] + margen)
        self.color = a_lineal(muestrear(foto, pixel[:, 0], pixel[:, 1])).astype(np.float32)


def fondo_de(camara, v, triangulos):
    pixel, z = camara.proyectar(v)
    ancho, alto = camara.tamano
    return dibujar(pixel / OCLUSION, z, triangulos, ancho // OCLUSION + 1, alto // OCLUSION + 1)[2]


def _armonicos(n):
    x, y, z = n.T
    uno = np.ones_like(x)
    return np.stack([uno, x, y, z, x * y, y * z, z * x, x * x - y * y, 3 * z * z - 1], 1)


def quitar_luz(vistas, muestras):
    """Resta la mitad de la luz de cada foto e iguala el tono de todas al de la primera."""
    azar = np.random.default_rng(0)
    objetivo = None
    for vista, zona in zip(vistas, muestras):
        medio = np.median(np.log(vista.color[zona]), 0)
        objetivo = medio if objetivo is None else objetivo
        base = _armonicos(vista.n)
        brillo = np.log(vista.color[zona].mean(1))
        i = azar.choice(len(brillo), min(60_000, len(brillo)), replace=False)
        a = base[zona][i]
        freno = np.diag(np.r_[0, np.full(8, 900.0)])
        luz = base @ np.linalg.solve(a.T @ a + freno, a.T @ (brillo[i] - brillo.mean()))
        luz = np.clip(luz - np.median(luz[zona]), -0.7, 0.7)
        vista.color *= np.exp(-0.5 * luz)[:, None] * np.exp(np.clip(objetivo - medio, -0.5, 0.5))


def mezclar(vistas, pesos, texeles):
    """El tono se funde despacio y el detalle sale de la mejor foto. Devuelve logaritmos."""
    pesos = np.array(pesos, np.float32)
    afilados = pesos**5
    afilados /= np.maximum(afilados.sum(0), 1e-20)
    hay = pesos > 1e-4
    unos = np.ones(pesos.shape[1], np.float32)
    suaves = np.array([texeles.suavizar(w[:, None], unos, 14)[:, 0] * h for w, h in zip(pesos, hay)])
    suaves /= np.maximum(suaves.sum(0), 1e-9)
    total = np.zeros_like(texeles.p)
    for vista, detalle, tono, h in zip(vistas, afilados, suaves, hay):
        color = np.log(np.maximum(vista.color, 1e-3))
        fondo = texeles.suavizar(color, h.astype(np.float32), 18)
        total += tono[:, None] * fondo + detalle[:, None] * (color - fondo)
    return total, pesos.sum(0) > 1e-4


def es_piel(color, minimo=0.10):
    r, g, b = color.T
    return (color.mean(1) > minimo) & (r > g * 1.15) & (g > b * 1.02)


class Piel:
    """Color de la piel en la textura, junto con el tono medio y el color del pelo."""

    def __init__(
        self, malla, camaras, fotos, zona_oreja, referencias, corte, del_cuerpo, parejas, tono_pelo, nacimiento
    ):
        self.texeles = t = Texeles(malla, parejas=parejas)
        self.referencias, self.tono_pelo = referencias, tono_pelo / tono_pelo.mean()
        self.bajo_el_pelo, self.de_perfil = nacimiento(t.p), nacimiento.de_perfil(t.p)
        # Difuminada, porque sigue los cuadros de la malla y el borde saldría dentado.
        oreja = (zona_oreja[t.vertices] * t.pesos[..., 0]).sum(1)
        self.oreja = t.suavizar(oreja[:, None], np.ones(len(oreja), np.float32), 14)[:, 0] > 0.5
        self.interior = np.tile(malla.cuenca | malla.boca, 2)[t.triangulo]
        x, y, z = t.p.T
        ojos = referencias["ojo_int_der"][2]
        vistas = []
        for nombre, camara in camaras.items():
            fondo = fondo_de(camara, malla.v, malla.triangulos)
            for reflejada in (False, True):
                vista = Vista(camara, fotos[nombre], fondo, t, reflejada, 0.004)
                vista.visible &= (vista.coseno > 0.12) & ~self.interior
                vistas.append(vista)

        cara = (y < -0.06) & (z < ojos + 0.045) & ~self.oreja & ~self.interior
        quitar_luz(vistas, [v.visible & cara & es_piel(v.color) & (v.coseno > 0.4) for v in vistas])
        self.color, self.hay = mezclar(vistas, self._pesos(vistas, x, y, z, ojos), t)
        self._rellenar(corte, del_cuerpo)
        self._igualar()
        self._aplanar_la_nariz()
        self._limpiar_el_pelo()
        self._rapar_las_sienes()
        self._rematar_las_cejas(vistas)

    def _pesos(self, vistas, x, y, z, ojos):
        """El frente manda en los rasgos; el perfil, en las orejas; lo reflejado, solo donde falta."""
        rasgos = (1 - escalon(np.abs(x), 0.050, 0.066)) * (1 - escalon(y, -0.10, -0.075))
        rasgos = rasgos * (z < ojos + 0.2)
        lateral = 1 + 2 * escalon(y, -0.07, -0.03)
        zonas = [
            1 + 30 * rasgos,
            0.002,
            np.where(x < 0.01, 0.7, 0.014),
            np.where(-x < 0.01, 0.7, 0.014),
            np.where(x < -0.02, lateral, 0),
            np.where(-x < -0.02, lateral, 0),
        ]
        pesos = []
        for i, (vista, zona) in enumerate(zip(vistas, zonas)):
            c = vista.coseno
            w = vista.visible * escalon(c, 0.25, 0.6) * c**2 * zona
            en_oreja = vista.visible * np.clip(c, 0.05, 1) if i >= 4 else 0
            pesos.append(np.where(self.oreja, en_oreja, w))
        return pesos

    def _rellenar(self, corte, del_cuerpo):
        t, r = self.texeles, self.referencias
        x, y, z = t.p.T
        ojos, oreja = r["ojo_int_der"][2], r["oreja_arriba_der"]
        azar = np.random.default_rng(1)
        visto = self.hay
        # El borde de lo que ve cada foto es poco fiable: se descarta.
        seguro = t.imagen(visto[:, None].astype(np.float32))[..., 0] > 0
        for _ in range(3):
            for eje in (0, 1):
                seguro = seguro & np.roll(seguro, 1, eje) & np.roll(seguro, -1, eje)
        hay = seguro[t.dentro]
        dudoso = ~hay

        color = np.exp(self.color)
        brillo, piel = color.mean(1), es_piel(color, 0.12)
        self.tono = np.median(color[hay & piel & (z < ojos - 0.02) & (y < -0.05) & (np.abs(x) > 0.03)], 0)
        self.pelo = np.median(color[hay & ~piel & (brillo < 0.06) & (z > ojos + 0.03)], 0)

        # Piel que falta: la más cercana. En la oreja no se copia el pelo que la tapa.
        detras = y > oreja[1]
        self.cuero = cuero = ((detras & (self.bajo_el_pelo > 0)) | (z > ojos + 0.075)) & ~self.oreja
        todo = np.ones(len(z), np.float32)
        # Con margen, porque alrededor de cada pelo queda su sombra.
        pelos = (hay & self.oreja & (~piel | (brillo < 0.09))).astype(float)
        cerca = t.suavizar(pelos[:, None], self.oreja.astype(float), 6)[:, 0] > 0.15
        tapada = self.oreja & (cerca | ~piel | ~hay)
        hay &= ~tapada
        self._copiar(~hay & ~cuero & ~tapada, hay & (piel | (z > ojos + 0.03)), azar)
        foto = self.color[tapada]
        self._copiar(tapada, self.oreja & hay & piel & (brillo > 0.14), azar)
        # Donde la oreja se une a la sien, el pelo de la foto es de verdad: ahí se funden.
        adentro = t.suavizar(self.oreja[:, None].astype(float), todo, 8)[tapada, 0]
        adentro = np.maximum(escalon(adentro, 0.5, 0.95), escalon(y[tapada] - oreja[1], 0, 0.008))
        lisa = t.suavizar(self.color, self.oreja.astype(np.float32), 5)[tapada]
        self.color[tapada] = foto + (lisa - foto) * np.where(visto[tapada], adentro, 1)[:, None]
        self.pelo = self.pelo.mean() * self.tono_pelo
        pelo = np.log(self.pelo) + azar.normal(0, 0.12, (len(z), 1))
        self.color[cuero & ~hay] = pelo[cuero & ~hay]
        # Ondas muy juntas a lo ancho y largas a lo alto: el nacimiento del flequillo se deshace en pelos.
        ondas = azar.normal(0, [[3500], [600]], (2, 24))
        flecos = 0.0006 * np.sin(np.c_[y, z] @ ondas + azar.uniform(0, 6.3, 24)).sum(1)
        puntas = (y < -0.06) * escalon(z + flecos, ojos + 0.050, ojos + 0.060)
        self.color += (pelo - self.color) * (puntas * (self.color.mean(1) > pelo.mean()))[:, None]

        # Huecos oscuros: cuencas, boca, fosas nasales y unión de los labios.
        cuenca = (np.abs(z - ojos) < 0.02)[:, None]
        interior = np.log(np.where(cuenca, [0.13, 0.05, 0.04], [0.05, 0.012, 0.01]))
        self.color[self.interior] = interior[self.interior]
        nariz = (np.abs(x) < 0.02) & (np.abs(z - r["subnasal"][2]) < 0.02)
        fosas = t.suavizar((dudoso & ~cuero & nariz)[:, None].astype(float), todo, 7)
        self.color += (interior[-1] - self.color) * 0.85 * escalon(fosas, 0.2, 0.6)
        boca, centro = z - r["boca_centro"][2], np.abs(x) < 0.012
        arriba, abajo = (
            np.median(self.color[visto & centro & (boca > a) & (boca < b)], 0)
            for a, b in ((0.0015, 0.005), (-0.008, -0.003))
        )
        # La cara de abajo del labio superior no sale en las fotos, y al mirar desde abajo se ve.
        labios = (np.abs(x) < 0.034) & (np.abs(boca) < 0.012) & ~visto & (y < r["boca_der"][1] + 0.03)
        hondo = escalon(y[labios] - r["boca_centro"][1], 0.002, 0.010)
        self.color[labios] = arriba - 0.1 - 1.8 * hondo[:, None]

        # Los cantos que se tocan al cerrar la boca, sin la línea oscura que la foto pinta en ellos.
        canto = escalon(np.abs(t.n[:, 2]), 0.6, 0.85) * (np.abs(x) < 0.034) * (np.abs(boca) < 0.007)
        sombra = 0.4 * (1 - escalon(boca, 0.0, 0.0022))[:, None]
        labio = np.where(t.n[:, 2:] < 0, arriba + 0.15 - sombra, abajo - 0.3)
        self.color += (labio - self.color) * canto[:, None]

        # Hacia el cuello, la misma piel que el cuerpo del maniquí con mi tono.
        punto, normal, _ = corte
        altura = (t.p - punto) @ (np.asarray(normal) / np.linalg.norm(normal))
        x, y = t.uv_cuerpo.T * [[del_cuerpo.shape[1]], [-del_cuerpo.shape[0]]]
        cuerpo = a_lineal(muestrear(del_cuerpo, x - 0.5, y + del_cuerpo.shape[0] - 0.5)) / MEDIA
        cuerpo = np.log(np.maximum(cuerpo * self.tono, 1e-3))
        # Solo lo pegado al corte tiene que ser idéntico; más arriba se funde con las fotos.
        menton = r["menton_frente"][1]
        alcance = 0.004 + 0.032 * escalon(t.p[:, 1], menton + 0.025, menton + 0.055)
        # Debajo de la mandíbula las fotos solo dan sombra y ropa.
        debajo = escalon(-t.n[:, 2], 0.30, 0.75) * (z < r["surco_menton"][2]) * (t.p[:, 1] < oreja[1])
        debajo = t.suavizar(debajo[:, None], todo, 16)[:, 0]
        # Detrás de la oreja proyectan trozos de la propia oreja: ahí también va la piel del cuerpo y, encima, el pelo.
        fuera = 1 - t.suavizar(self.oreja[:, None].astype(float), todo, 6)[:, 0]
        nuca = escalon(t.p[:, 1], oreja[1], oreja[1] + 0.010) * escalon(fuera, 0.4, 0.9)
        nuca = nuca * (1 - escalon(z, oreja[2] - 0.012, oreja[2] + 0.002))
        mezcla = np.maximum.reduce([1 - escalon(altura / alcance, 0.1, 1), debajo, nuca])
        self.color += (cuerpo - self.color) * mezcla[:, None]
        self.color += (pelo - self.color) * (nuca * escalon(self.bajo_el_pelo, -0.002, 0.009))[:, None]

    def _igualar(self, simetria=0.4, uniforme=0.15):
        """Quita la luz desigual que queda: acerca cada lado de la cara al otro y al tono medio."""
        t = self.texeles
        piel = es_piel(np.exp(self.color), 0.08) & ~self.interior
        ancho = t.suavizar(self.color, piel.astype(np.float32), 44)
        imagen = t.imagen(np.c_[ancho, piel])
        espejo = imagen[:, ::-1][t.dentro]
        ambos = piel & (espejo[:, 3] > 0.5)
        cambio = np.where(ambos[:, None], (espejo[:, :3] - ancho) * simetria, 0)
        brillo = np.log(self.tono).mean() - (ancho + cambio).mean(1, keepdims=True)
        cambio += np.clip(brillo, -0.4, 0.4) * uniforme * (t.p[:, 1:2] < -0.02) * piel[:, None]
        # Se aplica con suavidad para que cejas, barba y pelo no dejen un borde.
        self.color += t.suavizar(cambio, np.ones(len(cambio), np.float32), 24)

    def _aplanar_la_nariz(self, cuanto=0.65):
        """Quita la sombra que la foto pinta a los lados de la nariz: ya la pone la luz de la app."""
        t, r = self.texeles, self.referencias
        x, _, z = np.abs(t.p.T)
        base = r["subnasal"][2]
        abajo = 1 - escalon(z, base + 0.022, base + 0.032)
        zona = (1 - escalon(x, 0.014 + 0.006 * abajo, 0.026 + 0.006 * abajo)) * escalon(z, base, base + 0.008)
        zona *= 1 - escalon(z, r["entrecejo"][2] - 0.012, r["entrecejo"][2])
        piel = (es_piel(np.exp(self.color), 0.08) & ~self.interior).astype(np.float32)
        cerca, lejos = (t.suavizar(self.color, piel, radio) for radio in (16, 90))
        # En las aletas se juntan trozos de varias fotos: también se borra el detalle.
        aleta = (0.8 * escalon(x, 0.009, 0.014) * abajo)[:, None]
        cambio = cuanto * (lejos - cerca) + aleta * (cerca - self.color)
        self.color += cambio * (zona * piel)[:, None]

    def _limpiar_el_pelo(self):
        """Devuelve el color al flequillo y al degradado, que las fotos dan lavados y grises."""
        t, ojos = self.texeles, self.referencias["ojo_int_der"][2]
        x, y, z = t.p.T
        color = np.exp(self.color)
        piel = es_piel(color, 0.12) & ~self.interior
        fondo = np.exp(t.suavizar(self.color, piel.astype(np.float32), 40))
        cubre = np.log(np.maximum(fondo.mean(1), 1e-3) / np.maximum(color.mean(1), 1e-3))
        cubre = np.clip(cubre / 1.3, 0, 1)[:, None]
        medio, brillo = self.pelo.mean(), color.mean(1, keepdims=True)
        pelo = self.tono_pelo * np.clip(brillo, 0.6 * medio, 1.8 * medio)
        frente = escalon(z, ojos + 0.026, ojos + 0.034) * escalon(-y, 0.075, 0.095)
        lados = escalon(y, -0.115, -0.100) * escalon(z, ojos - 0.045, ojos - 0.02)
        zona = (np.maximum(np.maximum(frente, lados), self.cuero) * ~self.oreja * ~self.interior)[:, None]
        oscuro = zona * np.maximum(escalon(cubre, 0.15, 0.45) * frente[:, None], escalon(cubre, 0.6, 0.9))
        color += (fondo * (1 - cubre) + pelo * cubre - color) * oscuro

        # En las sienes, los reflejos del pelo corto parecerían canas.
        tono = pelo + (self.tono - pelo) * (1 - cubre)
        rojo = color[:, :1] / np.maximum(color[:, 2:], 1e-3) / (self.tono[0] / self.tono[2])
        gris = zona * (1 - escalon(rojo, 0.55, 0.95)) * (1 - oscuro)
        color += (brillo * (1 - 0.25 * gris) * tono / tono.mean(1, keepdims=True) - color) * gris * 0.8
        self.color = np.log(np.maximum(color, 1e-3))
        self.mate = np.maximum((zona * escalon(cubre, 0.2, 0.6))[:, 0], self.interior)

    def _rapar_las_sienes(self):
        """Pelo rapado alrededor de las orejas, cada vez más ralo al alejarse del largo.

        En la foto de lado brilla con la ventana y sale gris, como una calva: se oscurece lo que enseña la de tres
        cuartos y se le vuelven a dibujar los pelos.
        """
        t, oreja, azar = self.texeles, self.referencias["oreja_arriba_der"], np.random.default_rng(4)
        x, y, z = t.p.T
        libre = (~self.oreja & ~self.interior).astype(np.float32)
        suave = t.suavizar(self.color, libre, 12)
        fondo = np.median(self.color[es_piel(np.exp(self.color), 0.2) & (y < -0.09) & (z < oreja[2] - 0.02)], 0)
        # Cuánto tapa el pelo a cada distancia de donde empieza el largo. Pegado a la oreja, por detrás, es más espeso.
        tapa = np.interp(-self.de_perfil, [0, 0.008, 0.016, 0.026, 0.045], [0.74, 0.58, 0.40, 0.27, 0.12])
        atras = escalon(y, -0.070, -0.048)
        tapa = tapa + (0.76 - tapa) * atras * 0.7
        # Por delante acaba donde acaba en la foto; por detrás, donde empieza la piel de la nuca.
        ralo = t.suavizar(np.clip(fondo.mean() - suave.mean(1), 0, 1)[:, None], libre, 10)[:, 0]
        donde = np.maximum(escalon(ralo, 0.03, 0.16), atras) * escalon(y, -0.112, -0.100)
        donde = donde * escalon(z - oreja[2], -0.048 + 0.034 * atras, 0.004 - 0.010 * atras)
        donde = donde * (np.abs(x) > 0.04) * (1 - escalon(self.de_perfil, 0.012, 0.022)) * libre
        donde = t.suavizar(donde[:, None], np.ones(len(z), np.float32), 5)[:, 0] * libre
        detalle = np.clip((self.color - suave).mean(1), -0.45, 0.2) * (1 - 0.7 * tapa)
        meta = np.exp(fondo) * (1 - tapa[:, None]) + self.pelo * tapa[:, None]
        # Entre pelos la piel se ve menos rosada.
        meta += (meta.mean(1, keepdims=True) * [1.22, 0.96, 0.82] - meta) * 0.6 * tapa[:, None]
        self.color += (np.log(meta) + detalle[:, None] - self.color) * donde[:, None]
        sin_oreja = escalon(t.suavizar(libre[:, None], np.ones(len(z), np.float32), 5)[:, 0], 0.25, 0.75)
        for cuantos, tono, fuerza in ((8000, 0.8, 0.6), (3000, 2.2, 0.3)):
            pelos = self._pelos_cortos(donde * tapa, cuantos, fuerza, azar)
            self.color += (np.log(self.pelo * tono) - self.color) * (pelos * sin_oreja)[:, None]
        self.mate = np.maximum(self.mate, donde * tapa)

    def _pelos_cortos(self, donde, cuantos, fuerza, azar):
        """Pelos de unos milímetros que caen hacia abajo y adelante, dibujados en la textura: su opacidad."""
        t = self.texeles
        fila, columna = (x.astype(int) for x in np.nonzero(t.dentro))
        i = azar.choice(len(donde), cuantos, p=donde / donde.sum())
        sitio, borde = t.imagen(t.p), t.lado - 2
        f, c = np.clip(fila[i], 1, borde), np.clip(columna[i], 1, borde)
        ancho, alto = (sitio[f, c + 1] - sitio[f, c - 1]) / 2, (sitio[f + 1, c] - sitio[f - 1, c]) / 2
        n = t.n[i]
        hacia = azar.normal([0, -0.45, -1.0], 0.22, (cuantos, 3))
        hacia -= (hacia * n).sum(1, keepdims=True) * n
        hacia *= azar.uniform(0.0025, 0.0055, (cuantos, 1)) / np.linalg.norm(hacia, axis=1, keepdims=True)
        # Cuántos píxeles son esos milímetros en cada sitio.
        a, b, d = (ancho**2).sum(1), (ancho * alto).sum(1), (alto**2).sum(1)
        u, v, mide = (hacia * ancho).sum(1), (hacia * alto).sum(1), np.maximum(a * d - b * b, 1e-16)
        dx, dy = (u * d - v * b) / mide, (v * a - u * b) / mide
        bien = np.hypot(dx, dy) < 90
        s = np.linspace(0, 1, 4)
        dibujo = np.zeros((t.lado, t.lado), np.float32)
        curva = azar.normal(0, 0.12, (cuantos, 1)) * s**2
        trazar(
            dibujo, (c[:, None] + dx[:, None] * s - dy[:, None] * curva)[bien],
            (f[:, None] + dy[:, None] * s + dx[:, None] * curva)[bien],
            azar.uniform(0.4, 0.8, cuantos)[bien], fuerza * azar.uniform(0.5, 1.0, cuantos)[bien], 64,
        )
        return dibujo[t.dentro]

    def _rematar_las_cejas(self, vistas):
        """Dibuja las colas con los pelos de las fotos de lado: la de frente las corta en seco.

        La ceja izquierda solo sale de frente: su cola es la otra reflejada y corrida hasta empalmar.
        """
        t = self.texeles
        fila, columna = np.nonzero(t.dentro)
        izquierda = t.p[:, 0] > 0
        todo = np.ones(len(fila), np.float32)

        def separar(color, zona):
            """La piel que hay bajo los pelos y cuánto la oscurecen ellos."""
            claro = color.mean(1) - t.suavizar(color, zona, 40).mean(1)
            piel = t.suavizar(color, zona * (claro > -0.05) * (claro < 0.4), 18)
            return piel, piel.mean(1) - color.mean(1)

        pelos = [separar(np.log(np.maximum(v.color, 1e-3)), todo)[1] for v in vistas[2:]]
        pelos = np.where(izquierda, pelos[1::2], pelos[::2]).T
        # Largo de la ceja, desde el centro de la cara, y su ancho, desde el eje de la cola.
        largo = np.abs(fila - 984)
        a, b = largo - 28 * izquierda, columna - 36 * izquierda
        pelos = muestrear(t.imagen(pelos), b, fila + 28 * izquierda)
        # La de tres cuartos tiene los pelos más nítidos; la de perfil ve mejor la punta.
        punta = escalon(a, 296, 346)
        pelos = pelos[:, 0] * (1 - 0.2 * punta) + pelos[:, 1] * punta * np.where(izquierda, 0.65, 0.38)
        finos = pelos - desenfocar(t.imagen(pelos[:, None]), 2)[t.dentro][:, 0]
        pelos += 1.2 * finos * np.clip(pelos / 0.4, 0, 1)

        piel, antes = separar(self.color, (~self.interior).astype(np.float32))
        ancho = b - np.interp(a, [246, 326, 346, 386, 426, 466], [618, 657, 668, 708, 744, 782])
        zona = escalon(largo - 32 * izquierda, 286, 338) * (1 - escalon(a, 426, 466))
        zona = zona * (1 - escalon(np.abs(ancho), 30, 46))
        # La piel sin pelos, ni de los nuevos ni de los de antes, se queda como estaba.
        zona *= escalon(t.suavizar(np.maximum(pelos, antes)[:, None], todo, 5)[:, 0], 0.03, 0.12)
        castano = [0.92, 1.04, 1.05]
        self.color += (piel - pelos[:, None] * castano - self.color) * zona[:, None]

    def _copiar(self, destino, fuente, azar, vecinos=6):
        p = self.texeles.p
        i = np.flatnonzero(fuente)
        i = azar.choice(i, min(len(i), 40_000), replace=False)
        arbol = arbol_de(p[i])
        celdas, cual = np.unique(np.round(p[destino] * 1000), axis=0, return_inverse=True)
        colores = np.empty((len(celdas), 3))
        for k, celda in enumerate(celdas / 1000):
            cercanos = arbol.find_n(celda, vecinos)
            w = np.array([1 / (d + 0.001) for _, _, d in cercanos])
            colores[k] = w @ self.color[i[[j for _, j, _ in cercanos]]] / w.sum()
        self.color[destino] = colores[cual.ravel()]

    def brillo(self, menos=4):
        """Dónde brilla la piel: en el pelo pintado sobre ella, el reflejo parecería una placa gris."""
        lado = self.texeles.lado // menos
        mate = self.texeles.imagen(self.mate).reshape(lado, menos, lado, menos).mean((1, 3))
        return 1 - mate

    def imagen(self):
        color = self.texeles.imagen(a_srgb(np.exp(self.color)))
        return con_margen(color, self.texeles.dentro, a_srgb(self.tono))
