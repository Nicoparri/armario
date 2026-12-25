"""Más malla donde se nota, y el cuello cortado y cosido al del maniquí.

Trabaja con `capas`: varias formas de los mismos vértices, a las que se hace lo mismo. Un triángulo es un cuadro con
las dos últimas esquinas iguales.
"""

import numpy as np


class Remalla:
    """`capas` es (formas, vértices, 3); `uv` va por esquina y `pagina`, por cuadro."""

    def __init__(self, capas, cuadros, uv, pagina):
        self.capas, self.cuadros, self.uv, self.pagina = capas, cuadros, uv, pagina

    # --- subdivisión de Catmull-Clark ------------------------------------------------------------------

    def refinar(self, elegidos):
        """Parte en cuatro los cuadros elegidos sin mover sus vértices. Los de al lado se abren en abanico."""
        q, n = self.cuadros, self.capas.shape[1]
        lados = np.sort(np.stack([q, np.roll(q, -1, 1)], -1), -1).reshape(-1, 2)
        aristas, cual, veces = np.unique(lados, axis=0, return_inverse=True, return_counts=True)
        cual = cual.reshape(-1, 4)
        base = self.capas
        for _ in range(12):  # la subdivisión alisa: se parte de una malla algo exagerada para que quede donde estaba
            base = base + self.capas - self._vertices(base, aristas, cual, veces)
        centros = base[:, q].mean(2)
        medios = self._medios(base, centros, aristas, cual, veces)
        partida = np.zeros(len(aristas), bool)
        partida[cual[elegidos]] = True
        abanico = ~elegidos & partida[cual].any(1)
        # Vértices nuevos: los medios de las aristas partidas y los centros de los cuadros que los usan.
        de_arista, de_cuadro = np.full(len(aristas), -1), np.full(len(q), -1)
        de_arista[partida] = n + np.arange(partida.sum())
        con_centro = elegidos | abanico
        de_cuadro[con_centro] = n + partida.sum() + np.arange(con_centro.sum())
        capas = np.concatenate([self.capas, medios[:, partida], centros[:, con_centro]], 1)
        uv_medio, uv_centro = (self.uv + np.roll(self.uv, -1, 1)) / 2, self.uv.mean(1)
        cuadros, uv, pagina = [q[~con_centro]], [self.uv[~con_centro]], [self.pagina[~con_centro]]
        for i in range(4):  # cada esquina con los medios de sus dos aristas y el centro
            e, antes = np.flatnonzero(elegidos), (i - 1) % 4
            cuadros.append(np.stack([q[e, i], de_arista[cual[e, i]], de_cuadro[e], de_arista[cual[e, antes]]], 1))
            uv.append(np.stack([self.uv[e, i], uv_medio[e, i], uv_centro[e], uv_medio[e, antes]], 1))
            pagina.append(self.pagina[e])
            a, b = np.flatnonzero(abanico), (i + 1) % 4
            corta = partida[cual[a, i]]
            for quien, desde, hasta, uv_a, uv_b in (
                (a[~corta], q[a[~corta], i], q[a[~corta], b], self.uv[a[~corta], i], self.uv[a[~corta], b]),
                (a[corta], q[a[corta], i], de_arista[cual[a[corta], i]], self.uv[a[corta], i], uv_medio[a[corta], i]),
                (a[corta], de_arista[cual[a[corta], i]], q[a[corta], b], uv_medio[a[corta], i], self.uv[a[corta], b]),
            ):
                cuadros.append(np.stack([desde, hasta, de_cuadro[quien], de_cuadro[quien]], 1))
                uv.append(np.stack([uv_a, uv_b, uv_centro[quien], uv_centro[quien]], 1))
                pagina.append(self.pagina[quien])
        return Remalla(capas, *(np.concatenate(x) for x in (cuadros, uv, pagina)))

    @staticmethod
    def _sumar(donde, valores, cuantos):
        sale = np.zeros((len(valores), cuantos, 3))
        for forma, v in zip(sale, valores):
            for k in range(3):
                forma[:, k] = np.bincount(donde, v[:, k], cuantos)
        return sale

    def _medios(self, base, centros, aristas, cual, veces):
        recto = base[:, aristas].mean(2)
        de_los_centros = self._sumar(cual.ravel(), np.repeat(centros, 4, 1), len(aristas)) / veces[:, None]
        return np.where(veces[:, None] == 2, (recto + de_los_centros) / 2, recto)

    def _vertices(self, base, aristas, cual, veces):
        """Adónde llevaría la subdivisión a los vértices que ya hay."""
        q, n = self.cuadros, base.shape[1]
        centros, recto = base[:, q].mean(2), base[:, aristas].mean(2)
        caras = np.bincount(q.ravel(), minlength=n)
        media_caras = self._sumar(q.ravel(), np.repeat(centros, 4, 1), n) / np.maximum(caras, 1)[:, None]
        media_lados = self._sumar(aristas.ravel(), np.repeat(recto, 2, 1), n)
        lados = np.maximum(np.bincount(aristas.ravel(), minlength=n), 1)[:, None]
        dentro = (media_caras + 2 * media_lados / lados + (lados - 3) * base) / lados
        borde = aristas[veces == 1]
        en_el_borde = np.bincount(borde.ravel(), minlength=n)[:, None]
        media_borde = self._sumar(borde.ravel(), np.repeat(base[:, borde].mean(2), 2, 1), n)
        orilla = (media_borde / np.maximum(en_el_borde, 1) + base) / 2
        sale = np.where(en_el_borde > 0, orilla, dentro)
        return np.where((caras > 0)[:, None], sale, base)

    # --- cuello ------------------------------------------------------------------------------------------

    def cortar(self, altura):
        """Quita lo que tiene altura negativa. Devuelve la malla y el borde nuevo: (desde, hasta, página)."""
        h = altura[self.cuadros]
        entera, fuera = (h > 0).all(1), (h <= 0).all(1)
        n, nuevos, borde = self.capas.shape[1], {}, []
        cuadros, uv, pagina = [self.cuadros[entera]], [self.uv[entera]], [self.pagina[entera]]
        for k in np.flatnonzero(~entera & ~fuera):
            esquinas = [i for i in range(4) if i < 3 or self.cuadros[k, 3] != self.cuadros[k, 2]]
            poligono, corte = [], []
            for a, b in zip(esquinas, esquinas[1:] + esquinas[:1]):
                i, j = int(self.cuadros[k, a]), int(self.cuadros[k, b])
                if h[k, a] > 0:
                    poligono.append((i, self.uv[k, a]))
                if (h[k, a] > 0) != (h[k, b] > 0):
                    t = h[k, a] / (h[k, a] - h[k, b])
                    clave = (min(i, j), max(i, j))
                    if clave not in nuevos:
                        parte = t if i < j else 1 - t
                        nuevos[clave] = (n + len(nuevos), parte)
                    poligono.append((nuevos[clave][0], self.uv[k, a] * (1 - t) + self.uv[k, b] * t))
                    corte.append((h[k, a] > 0, nuevos[clave][0]))
            sale, entra = (next(i for arriba, i in corte if arriba == x) for x in (True, False))
            borde.append((sale, entra, self.pagina[k]))
            for a, b in zip(poligono[1:-1], poligono[2:]):
                tri = (poligono[0], a, b, b)
                cuadros.append(np.array([[p[0] for p in tri]]))
                uv.append(np.array([[p[1] for p in tri]]))
                pagina.append(self.pagina[k : k + 1])
        a, b = np.array(list(nuevos)).T
        parte = np.array([p for _, p in nuevos.values()])[:, None]
        capas = np.concatenate([self.capas, self.capas[:, a] * (1 - parte) + self.capas[:, b] * parte], 1)
        return Remalla(capas, *(np.concatenate(x) for x in (cuadros, uv, pagina))), np.array(borde)

    def coser(self, borde, anillo, uv_del_anillo):
        """Une el borde del corte con un anillo de puntos, dado en orden: (formas, puntos, 3).

        `uv_del_anillo(página)` da el sitio de cada punto en la textura de esa página.
        """
        sigue = {int(a): (int(b), int(p)) for a, b, p in borde}
        fila, paginas = [int(borde[0, 0])], []
        while len(paginas) < len(borde):
            siguiente, p = sigue[fila[-1]]
            fila.append(siguiente)
            paginas.append(p)
        fila, n, uv_en = fila[:-1], self.capas.shape[1], {p: uv_del_anillo(p) for p in set(paginas)}
        capas = np.concatenate([self.capas, anillo], 1)
        uv_de = {(int(i), int(p)): u for c, p, e in zip(self.cuadros, self.pagina, self.uv) for i, u in zip(c, e)}
        # Los dos recorridos, desde el mismo sitio. En cada paso avanza el que se ha quedado atrás.
        centro = anillo[0].mean(0)
        empieza = np.abs(_giro(anillo[0], capas[0][fila[0]], centro)).argmin()
        abajo = np.roll(np.arange(anillo.shape[1]), -empieza)
        largo = [_vuelta(capas[0][x], centro) for x in (fila, n + abajo)]
        if np.sign(largo[0][-1]) != np.sign(largo[1][-1]):
            raise SystemExit("El anillo del cuello va al revés que el borde de la cabeza")
        largo[1] = largo[1] + _giro(anillo[0][abajo[0]], capas[0][fila[0]], centro)
        largo = [x * np.sign(x[-1]) for x in largo]
        cuadros, uv, pagina, i, j = [], [], [], 0, 0
        while i < len(fila) or j < len(abajo):
            p = paginas[min(i, len(fila) - 1)]
            arriba, debajo = fila[i % len(fila)], abajo[j % len(abajo)]
            uv_arriba = uv_de.get((arriba, p)) if (arriba, p) in uv_de else uv_de[arriba, 1 - p]
            if j >= len(abajo) or (i < len(fila) and largo[0][i + 1] <= largo[1][j + 1]):
                otro = fila[(i + 1) % len(fila)]
                tri, u = (arriba, n + debajo, otro), (uv_arriba, uv_en[p][debajo], uv_de[otro, p])
                i += 1
            else:
                otro = abajo[(j + 1) % len(abajo)]
                tri, u = (arriba, n + debajo, n + otro), (uv_arriba, uv_en[p][debajo], uv_en[p][otro])
                j += 1
            cuadros.append([*tri, tri[-1]])
            uv.append([*u, u[-1]])
            pagina.append(p)
        return Remalla(
            capas, np.r_[self.cuadros, cuadros], np.r_[self.uv, uv], np.r_[self.pagina, pagina]
        )


def _giro(p, desde, centro):
    """Ángulo alrededor del eje vertical entre un punto y otros, de -pi a pi."""
    a, b = ((x[..., 0] - centro[0]) + 1j * (x[..., 1] - centro[1]) for x in (p, np.asarray(desde)))
    return np.angle(a / b)


def _vuelta(p, centro):
    """Ángulo recorrido hasta cada punto de una vuelta cerrada, y el de la vuelta entera."""
    return np.r_[0, np.cumsum([_giro(b, a, centro) for a, b in zip(p, np.roll(p, -1, 0))])]


def en_orden(aristas):
    """Los vértices de una vuelta cerrada, uno tras otro, a partir de sus aristas orientadas."""
    sigue = dict(aristas.tolist())
    fila = [int(aristas[0, 0])]
    while len(fila) < len(aristas):
        fila.append(sigue[fila[-1]])
    return np.array(fila)


def mas_cercano(p, v, triangulos, cuantos=24):
    """Punto de una malla más cercano a cada `p`: el triángulo y sus pesos. Mira los de centro más próximo."""
    esquinas = v[triangulos]
    centros = esquinas.mean(1)
    cual, pesos = np.empty(len(p), int), np.empty((len(p), 3))
    for i, q in enumerate(p):
        cerca = np.argpartition(((centros - q) ** 2).sum(1), cuantos)[:cuantos]
        a, b, c = np.moveaxis(esquinas[cerca], 1, 0)
        u, w, d = b - a, c - a, q - a
        uu, uw, ww = (u * u).sum(1), (u * w).sum(1), (w * w).sum(1)
        du, dw, mide = (d * u).sum(1), (d * w).sum(1), np.maximum((u * u).sum(1) * (w * w).sum(1) - (u * w).sum(1) ** 2, 1e-20)
        s, t = (ww * du - uw * dw) / mide, (uu * dw - uw * du) / mide
        # Fuera del triángulo, el recorte no es el punto exacto, pero basta: el bueno es el de al lado.
        s, t = np.clip(s, 0, 1), np.clip(t, 0, 1)
        sobra = np.maximum(s + t, 1)
        s, t = s / sobra, t / sobra
        lejos = ((a + s[:, None] * u + t[:, None] * w - q) ** 2).sum(1)
        k = lejos.argmin()
        cual[i], pesos[i] = cerca[k], (1 - s[k] - t[k], s[k], t[k])
    return cual, pesos
