"""Parpadeo: adónde va cada punto al cerrar los ojos y cómo se guarda en el GLB."""

import numpy as np
from esqueleto import a_la_app, de_la_app
from glb import Glb

from .geometria import arbol_de, escalon, normales

NOMBRE = "parpadeo"  # el que busca la app
SUBE = 0.2  # parte de la abertura que cierra el párpado de abajo
ESQUINA = 0.004  # junto a las esquinas cierran a medias: ahí la piel no se mueve
ALCANCE = 0.011  # hasta dónde se estira la piel alrededor de la abertura
REPISA = 0.0012  # lo más ancho que puede ser el canto del párpado de abajo
ABULTA = 0.0010  # lo más que se aleja del ojo el de arriba para montar sobre él
RECOGE = 0.0008  # lo que se mete detrás del de arriba, ya cerrado, lo que hay en la abertura
SOLAPE = 0.0002  # lo que el párpado de arriba monta sobre ese canto
HOLGURA = 0.0001  # entre los párpados y el globo, y entre uno y otro
GRUESO = 0.0012  # de la piel que cubre el globo


def _angulo(p):
    """Altura de un punto alrededor del eje horizontal que pasa por el centro del ojo."""
    return np.arctan2(p[..., 2], -p[..., 1])


def _radio(p):
    """Distancia a ese eje."""
    return np.hypot(p[..., 1], p[..., 2])


def _girar(p, angulo, separa=0.0):
    """Gira hacia arriba alrededor de ese eje, y aleja de él."""
    c, s, y, z = np.cos(angulo), np.sin(angulo), p[..., 1], p[..., 2]
    lejos = 1 + separa / _radio(p)
    return np.stack([p[..., 0], (y * c + z * s) * lejos, (z * c - y * s) * lejos], -1)


def _separacion(p, angulo, radio):
    """Cuánto hay que alejar cada punto, ya girado, para que no se hunda en el globo por el camino.

    La app lo lleva en línea recta de abierto a cerrado, y el globo es redondo.
    """
    libre = np.minimum(np.linalg.norm(p, axis=1), radio + HOLGURA) - 1e-6
    camino, falta, paso = np.linspace(0, 1, 13)[1:, None, None], np.zeros(len(p)), 0.00005
    for separa in np.arange(0, 0.004, paso):
        lejos = np.linalg.norm(p + (_girar(p, angulo, separa) - p) * camino, axis=-1)
        falta[(lejos < libre).any(0)] = separa + paso
    return falta


def _perfiles(piel, x):
    """Dónde corta las aristas de la piel el plano de cada `x`: (planos, aristas, 3), con NaN si no las corta.

    `piel` son los triángulos de alrededor, desde el centro del ojo.
    """
    a, b = (np.roll(piel, -k, axis=1).reshape(-1, 3) for k in range(2))
    a, b = (q[np.abs(b[:, 0] - a[:, 0]) > 1e-9] for q in (a, b))
    parte = ((x[:, None] - a[:, 0]) / (b[:, 0] - a[:, 0]))[..., None]
    return np.where((parte < 0) | (parte > 1), np.nan, a + (b - a) * parte)


def _labios(perfiles, medio):
    """Punto más bajo del párpado de arriba y más alto del de abajo, girando alrededor del ojo.

    `medio` es un ángulo que cae dentro de la abertura.
    """
    sobra = _angulo(perfiles) - medio[:, None]
    cuales = (np.nanargmin(np.where(sobra > 0, sobra, np.nan), 1), np.nanargmax(np.where(sobra <= 0, sobra, np.nan), 1))
    return [perfiles[np.arange(len(medio)), cual] for cual in cuales]


def _repisa(perfiles, labio, tope):
    """Arista de fuera del canto del párpado de abajo: lo que más sobresale hacia arriba y hacia delante.

    `tope` es el radio al que llega el párpado de arriba.
    """
    cerca = (np.linalg.norm(perfiles - labio[:, None], axis=-1) < REPISA) & (_radio(perfiles) < tope[:, None])
    sobresale = np.where(cerca, perfiles[..., 2] - perfiles[..., 1], -np.inf)
    p = perfiles[np.arange(len(labio)), sobresale.argmax(1)]
    for _ in range(8):  # los saltos de un vértice de la malla al siguiente
        p[1:-1] = (p[:-2] + 2 * p[1:-1] + p[2:]) / 4
    return p


def _arrastre(p, puntos, mueve):
    """Lo que hace moverse a cada punto el borde de un párpado, menos cuanto más lejos está: giro, separación y salto.

    Todos recorren lo mismo, no el mismo ángulo: la piel más gruesa no se descuelga por debajo del borde.
    """
    lejos = np.linalg.norm(p[:, None] - puntos, axis=-1)
    pesos = 1 / (lejos**2 + 0.0003**2) ** 2
    sigue = 1 - escalon(lejos.min(1), 0, ALCANCE)
    recorre, *resto = (pesos @ mueve).T * sigue / pesos.sum(1)
    return np.stack([recorre / _radio(p), *resto])


class Cierre:
    """Cómo se cierra un ojo. Todo se mide desde el centro del globo.

    `bordes` son los de la abertura vista de frente y `canto`, el borde de dentro de cada párpado, que va pegado al
    globo; en los dos casos, primero el de arriba y de izquierda a derecha.
    """

    def __init__(self, malla, centro, bordes, canto, radio):
        self.centro, self.canto, self.radio = centro, canto, radio
        self.x = np.linspace(bordes[0][0, 0], bordes[0][-1, 0], 90)
        vistos, cantos = (
            [np.stack([np.interp(self.x, b[:, 0], b[:, k]) for k in range(3)], -1) for b in par]
            for par in (bordes, canto)
        )
        self.medio = _angulo((vistos[0] + vistos[1]) / 2)
        piel = malla.v[malla.triangulos[~np.tile(malla.cuenca, 2)]] - centro
        perfiles = _perfiles(piel[np.abs(piel).max((1, 2)) < 0.025], self.x)
        arriba, abajo = _labios(perfiles, self.medio)
        hasta_la_esquina = np.minimum(self.x - self.x[0], self.x[-1] - self.x)
        sube = 0.5 + (SUBE - 0.5) * escalon(hasta_la_esquina, 0, ESQUINA)
        junta = _angulo(abajo) + sube * (_angulo(arriba) - _angulo(abajo))
        self.abajo = self._parpado(abajo, cantos[1], junta, junta, 0)
        # El de arriba tapa todo el canto del de abajo, que si no se vería como una raya clara sobre las pestañas.
        repisa = _repisa(perfiles, abajo, np.maximum(_radio(arriba) + ABULTA, _radio(abajo) + 1e-6))
        repisa = _girar(repisa, *_arrastre(repisa, *self.abajo)[:2])
        dentro = escalon(hasta_la_esquina, 0, ESQUINA / 3)
        hasta = junta + np.minimum(_angulo(repisa) - junta, 0) * dentro - SOLAPE / radio
        separa = np.maximum(_radio(repisa) + HOLGURA - _radio(arriba), 0) * dentro
        self.arriba = self._parpado(arriba, cantos[0], hasta, junta, separa)

    def _parpado(self, labio, canto, hasta, junta, separa):
        """Los puntos de un párpado que arrastran a los demás, y lo que recorre y se separa cada uno.

        Los cantos de los dos acaban a la misma altura, la `junta`: quedan pegados y no hay rendija.
        """
        puntos = np.r_[labio, canto, self.canto[0][[0, -1]]]  # las esquinas no se mueven
        gira = np.r_[hasta - _angulo(labio), junta - _angulo(canto), 0, 0]
        mueve = np.c_[gira * _radio(puntos), 0 * gira]
        falta = _separacion(canto, _arrastre(canto, puntos, mueve)[0], self.radio)
        mueve[:, 1] = np.r_[np.maximum(falta, separa), falta, 0, 0]
        return puntos, np.c_[mueve, _girar(puntos, gira, mueve[:, 1]) - puntos]

    def _cuanto(self, p):
        """Giro, separación y salto de cada punto."""
        fuera = np.maximum(np.maximum(self.x[0] - p[:, 0], p[:, 0] - self.x[-1]), 0)
        # Pasadas las esquinas, lo que baja y lo que sube se funden poco a poco: si no, harían un pliegue.
        banda = 0.02 + fuera / self.radio
        de_arriba = escalon(_angulo(p) - np.interp(p[:, 0], self.x, self.medio), -banda, banda)
        arriba, abajo = (_arrastre(p, *parpado) for parpado in (self.arriba, self.abajo))
        return (abajo + (arriba - abajo) * de_arriba) * (1 - escalon(fuera, 0, ESQUINA))

    def __call__(self, p, raiz=None):
        """Sitio de cada punto con el ojo cerrado. Las pestañas se mueven lo mismo que su `raiz`."""
        p = p - self.centro
        raiz = p if raiz is None else raiz - self.centro
        gira, separa, *salto = self._cuanto(raiz)
        girado = _girar(p, gira, separa)
        # Junto al borde, la piel gira con él; más lejos cae recta, porque girando se hincharía bajo la ceja.
        borde = np.r_[self.arriba[0], self.abajo[0]]
        recta = escalon(np.linalg.norm(raiz[:, None] - borde, axis=-1).min(1), 0.002, 0.007)[:, None]
        cerrado = girado + (p + np.stack(salto, -1) - girado) * recta
        lejos = np.linalg.norm(cerrado, axis=1)
        cabe = np.minimum(np.linalg.norm(p, axis=1), self.radio + GRUESO)
        return cerrado * np.maximum(cabe / lejos, 1)[:, None] + self.centro

    def entre_los_parpados(self, p):
        """Lo mismo para lo que hay en la abertura: se pliega con ellos."""
        p = p - self.centro
        alto, bajo = (np.interp(p[:, 0], c[:, 0], c[:, 2]) for c in self.canto)
        arriba, abajo = (np.interp(p[:, 0], c[:, 0], self._cuanto(c)[0]) for c in self.canto)
        parte = np.clip((p[:, 2] - bajo) / np.maximum(alto - bajo, 1e-5), 0, 1)
        gira = abajo + (arriba + RECOGE / self.radio - abajo) * parte
        return _girar(p, gira, _separacion(p, gira, self.radio)) + self.centro


class Parpadeo:
    """El movimiento de todo lo que se cierra, por materiales."""

    def __init__(self):
        self.cierres, self.cambios = [], {}

    def anotar(self, material, v, cerrado, normal=None):
        """`normal` es lo que cambian las normales, si se nota."""
        normal = np.zeros_like(v) if normal is None else normal
        antes = self.cambios.get(material, [np.empty((0, 3))] * 3)
        self.cambios[material] = [np.r_[a, b] for a, b in zip(antes, (v, cerrado - v, normal))]

    def piel(self, material, malla):
        """Los párpados. Lo de dentro de la cuenca se queda donde está: no se ve."""
        dentro = np.ones(len(malla.v), bool)
        dentro[malla.cuadros[~malla.cuenca]] = False
        v = self.sobre_la_piel(malla.v, ~dentro)
        self.anotar(material, malla.v, v, normales(v, malla.triangulos) - normales(malla.v, malla.triangulos))

    def sobre_la_piel(self, v, cuales=True):
        """Puntos de la piel, o pegados a ella, con los ojos cerrados."""
        v = v.copy()
        for cierre in self.cierres:
            cerca = cuales & (np.linalg.norm(v - cierre.centro, axis=1) < 0.035)
            v[cerca] = cierre(v[cerca])
        return v

    def guardar(self, ruta, nodo="cabeza"):
        """Añade el movimiento a la malla de un nodo del GLB. Casi todo está quieto: solo se guarda lo que se mueve."""
        archivo = Glb(ruta)
        gltf = archivo.json
        malla = gltf["meshes"][next(n["mesh"] for n in gltf["nodes"] if n.get("name") == nodo)]
        for primitiva in malla["primitives"]:
            puntos = de_la_app(archivo.leer(primitiva["attributes"]["POSITION"]).astype(float))
            nombre, destino = gltf["materials"][primitiva["material"]]["name"], [np.zeros_like(puntos)]
            if nombre in self.cambios:
                v, *cambios = self.cambios[nombre]
                arbol = arbol_de(v)
                i = [arbol.find(p)[1] for p in puntos]
                destino = [a_la_app(c[i]) for c in cambios if np.abs(c).max() > 1e-6]
            primitiva["targets"] = [
                {atributo: _disperso(archivo, d) for atributo, d in zip(("POSITION", "NORMAL"), destino)}
            ]
        malla["weights"], malla["extras"] = [0], {"targetNames": [NOMBRE]}
        archivo.guardar(ruta)


def _disperso(archivo, valores):
    """`accessor` con solo las filas que no son cero."""
    valores = valores.astype(np.float32)
    filas = np.flatnonzero(np.abs(valores).max(1) > 1e-6)
    gltf = archivo.json
    lector = {
        "componentType": 5126, "count": len(valores), "type": "VEC3",
        "min": valores.min(0).tolist(), "max": valores.max(0).tolist(),
    }
    if len(filas):
        for datos in (filas.astype(np.uint16), valores[filas]):
            archivo.trozos.append(datos.tobytes())
            gltf["bufferViews"].append({"buffer": 0})
        ultima = len(gltf["bufferViews"]) - 1
        lector["sparse"] = {
            "count": len(filas),
            "indices": {"bufferView": ultima - 1, "componentType": 5123}, "values": {"bufferView": ultima},
        }
    gltf["accessors"].append(lector)
    return len(gltf["accessors"]) - 1
