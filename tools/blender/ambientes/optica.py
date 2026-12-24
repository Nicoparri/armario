"""Óptica de un objetivo luminoso: desenfoque en forma de disco y resplandor de las luces fuertes.

Se trabaja con la luz lineal, antes de la curva de color: así una farola deja un círculo claro, como en
una foto, y no una mancha gris. Cada fila del panorama es un paralelo de la esfera y, a lo largo de ella,
el filtro es una convolución circular: con la transformada de Fourier, un producto. Por eso no hay
costura en los bordes y el estiramiento hacia los polos sale exacto.
"""

import numpy as np

from . import esfera, vista

NITIDO = 0.35  # metros alrededor de la marca sin nada de desenfoque
# Una mancha redonda en la foto es, tendida en el suelo, muy larga, y vista desde un lado parecería un barrido:
# se queda en estas veces su ancho, primero junto a la marca y luego al pie de la pared.
ALARGADO = 1.5, 2.2
# A partir de `ALLA` (en radios de la envolvente) se va ensanchando hasta `ANCHO` veces, para que el suelo
# llegue tan borroso como la pared y no se note dónde acaba.
ALLA, ANCHO = 0.4, 2.6
PASO = 0.3  # entre dos anillos de desenfoque, en logaritmo de la distancia a la marca (más un metro)
VELO = ((0.8, 0.004), (2.5, 0.008), (9.0, 0.012))  # del resplandor: anchura en grados y parte de la luz
PARTES = 4  # trozos en que se parte cada fila para que el borde del disco no haga dientes


class Transformadas:
    """Las de las filas de un panorama: se calculan al pedirlas y se olvidan al pasar de largo."""

    def __init__(self, imagen, sitio=512):
        self.imagen = imagen
        self.sitio = sitio
        ancho = imagen.shape[1]
        self.guardadas = np.zeros((sitio, ancho // 2 + 1, 3), np.complex64)
        self.cual = np.full(sitio, -1)

    def __getitem__(self, filas):
        lugares = filas % self.sitio
        faltan = self.cual[lugares] != filas
        if faltan.any():
            nuevas = self.imagen[filas[faltan]].astype(np.float32)
            self.guardadas[lugares[faltan]] = np.fft.rfft(nuevas, axis=1)
            self.cual[lugares[faltan]] = filas[faltan]
        return self.guardadas[lugares]


class MediasMoviles:
    """Transformada de una media móvil circular. El ancho puede no ser un número entero de píxeles."""

    def __init__(self, ancho):
        self.ancho = ancho  # potencia de 2
        self.q = np.arange(ancho // 2 + 1)
        self.seno = np.sin(np.pi * np.arange(2 * ancho) / ancho).astype(np.float32)
        self.coseno = np.cos(2 * np.pi * np.arange(ancho) / ancho).astype(np.float32)
        with np.errstate(divide="ignore"):
            self.inverso = (1 / np.sin(np.pi * self.q / ancho)).astype(np.float32)
        self.inverso[0] = 0

    def __call__(self, medios):
        """Una fila por cada medio ancho. La suma del filtro es su ancho en píxeles."""
        medios = np.clip(medios, 0, self.ancho / 2)
        m = np.floor(medios + 0.5).astype(np.int64)
        resto = (medios + 0.5 - m).astype(np.float32)[:, None]
        # Los píxeles enteros y, a cada lado, uno que solo cuenta en parte.
        filtro = self.seno[(2 * m - 1)[:, None] * self.q & (2 * self.ancho - 1)] * self.inverso
        filtro += 2 * resto * self.coseno[m[:, None] * self.q & (self.ancho - 1)]
        filtro[:, 0] = 2 * medios
        estrechas = medios < 0.5
        filtro[estrechas] = 2 * medios[estrechas, None]
        return filtro


class Enfoque:
    """Tamaño y forma del desenfoque en cada punto del sitio.

    `disco` es el diámetro del círculo que deja una luz lejana, en grados de la foto. El de cada punto
    depende de lo lejos que esté de la marca, que es lo enfocado. Se supone la cámara al otro lado de la
    marca, que es desde donde se ve casi siempre. El suelo se queda sin nada de desenfoque hasta `nitido`
    metros de ella; al pie de la pared llega con el de siempre.
    """

    def __init__(self, disco, captura, envolvente, nitido, minimo=0.0):
        self.disco = np.radians(disco)
        self.captura = np.array(captura, float)
        self.envolvente = envolvente
        self.nitido = nitido
        self.minimo = minimo  # metros: ningún punto del suelo queda más nítido

    def perfil(self, elevacion, radio):
        """Distancia en horizontal y altura del punto que se ve con cada elevación desde la captura."""
        alto = self.captura[1]
        pisa = -np.sin(elevacion) * radio > alto
        with np.errstate(divide="ignore"):
            lejos = np.where(pisa, alto / np.tan(-elevacion), radio * np.cos(elevacion))
        return np.maximum(lejos, 0), np.where(pisa, 0, alto + radio * np.sin(elevacion))

    def circulo(self, r, nitido=NITIDO):
        """Radio del círculo de desenfoque a `r` metros de la marca, en radianes de la foto."""
        return self.disco / 2 * np.maximum(r - nitido, 0) / (vista.DISTANCIA + r)

    def anillos(self, elevacion, azimut):
        """Cómo desenfocar una fila: a qué distancia están la envolvente y la marca y qué píxeles lo usan.

        Si la distancia cambia a lo largo de la fila hay varios desenfoques, y cada píxel mezcla los dos
        más parecidos al suyo.
        """
        d = esfera.direccion(azimut, elevacion)
        radio = vista.salida(self.captura, d, self.captura, self.envolvente) + np.zeros(len(d))
        lejos, sube = self.perfil(elevacion, radio)
        r = np.hypot(self.captura[0] + lejos * np.sin(azimut), self.captura[2] - lejos * np.cos(azimut))
        lugar = np.log(r + 1)
        for zona in (sube == 0, sube != 0):
            if not zona.any():
                continue
            menor, mayor = lugar[zona].min(), lugar[zona].max()
            tramos = int(np.ceil((mayor - menor) / PASO - 1e-3))
            escala = (lugar - menor) / max(mayor - menor, 1e-9) * tramos
            for k in range(tramos + 1):
                peso = zona * np.maximum(1 - np.abs(escala - k), 0)
                if peso.any():
                    yield radio @ peso / peso.sum(), r @ peso / peso.sum(), peso.astype(np.float32)[:, None]

    def medios_anchos(self, elevacion, radio, r, bordes):
        """Medio ancho del disco (radianes de azimut) en cada trozo de fila y lo alto que se ve cada trozo.

        `bordes` son las elevaciones que separan los trozos.
        """
        lejos, sube = self.perfil(elevacion, radio)
        z = vista.DISTANCIA + r
        distancia = np.hypot(z, sube - vista.ALTURA)

        def en_la_foto(e):
            d, y = self.perfil(e, radio)
            return np.arctan2(y - vista.ALTURA, z + d - lejos)

        a_lo_ancho = a_lo_alto = self.circulo(r)
        if sube == 0:
            t = np.clip((r / radio - ALLA) / (1 - ALLA), 0, 1)
            t = t * t * (3 - 2 * t)
            a_lo_ancho = self.circulo(r, self.nitido + (NITIDO - self.nitido) * t) * (1 + (ANCHO - 1) * t)
            largo = ALARGADO[0] + (ALARGADO[1] - ALARGADO[0]) * t
            a_lo_alto = a_lo_ancho * min(largo * vista.ALTURA / distancia, 1)
            a_lo_ancho = np.hypot(a_lo_ancho, self.minimo / distancia)
            a_lo_alto = np.hypot(a_lo_alto, self.minimo * vista.ALTURA / distancia**2)
        cortes = en_la_foto(bordes)
        centros = (cortes[:-1] + cortes[1:]) / 2 - en_la_foto(elevacion)
        cuerda = a_lo_ancho * np.sqrt(np.maximum(1 - (centros / max(a_lo_alto, 1e-9)) ** 2, 0))
        with np.errstate(divide="ignore"):
            giro = 2 * np.arcsin(np.minimum(cuerda * distancia / (2 * lejos), 1))
        return giro, np.abs(np.diff(cortes))


def desenfocar(imagen, enfoque, primera=0, alto=None):
    """Panorama visto con un objetivo luminoso.

    `imagen` puede ser una franja que empieza en la fila `primera` de un panorama de `alto` filas.
    """
    franja, ancho = imagen.shape[:2]
    alto = alto or franja
    salida = np.empty((franja, ancho, 3), np.float16)
    transformadas, medias = Transformadas(imagen), MediasMoviles(ancho)
    azimut = esfera.azimutes(ancho)
    for j in range(primera, primera + franja):
        elevacion = (0.5 - (j + 0.5) / alto) * np.pi
        suma = 0
        for radio, r, peso in enfoque.anillos(elevacion, azimut):
            filas, giro, altura = _alcance(enfoque, elevacion, radio, r, j, alto)
            dentro = (filas >= primera) & (filas < primera + franja)
            filtro = medias(giro[dentro] * ancho / (2 * np.pi)) * altura[dentro][:, None]
            filtro /= filtro[:, 0].sum()
            fila = np.einsum("iq,iqc->qc", filtro, transformadas[filas[dentro] - primera])
            suma = suma + np.fft.irfft(fila, ancho, axis=0) * peso
        salida[j - primera] = np.maximum(suma, 0)
    return salida


def _alcance(enfoque, elevacion, radio, r, j, alto):
    """Filas que toca el disco de un píxel de la fila `j`, con su medio ancho y la altura de cada una."""
    cuantas = 4
    while True:
        a, b = max(j - cuantas, 0), min(j + cuantas + 1, alto)
        bordes = (0.5 - np.linspace(a, b, (b - a) * PARTES + 1) / alto) * np.pi
        giro, altura = enfoque.medios_anchos(elevacion, radio, r, bordes)
        giro, altura = giro.reshape(-1, PARTES), altura.reshape(-1, PARTES)
        toca = giro.any(1)
        if not toca.any():
            # Más nítido que un píxel: se queda como está.
            return np.array([j]), np.array([np.pi / (2 * alto)]), np.ones(1)
        if (a == 0 or not toca[0]) and (b == alto or not toca[-1]):
            break
        cuantas *= 2
    total = altura.sum(1)
    medio = (giro * altura).sum(1) / np.maximum(total, 1e-12)
    return np.arange(a, b)[toca], medio[toca], total[toca]


def medir_freno(imagen, enfoque, tope):
    """Cuánto hay que bajar cada punto para que ninguna luz deje un círculo más claro que `tope`.

    Sin esto una farola, miles de veces más clara que el blanco, daría un disco recortado y con dientes.
    Las luces pequeñas, cuyo círculo ya sale tenue, no cambian. Se calcula a la mitad de tamaño.
    """
    claro = desenfocar(esfera.reducir(imagen, 2), enfoque).max(-1).astype(np.float32)
    codo = 0.6 * tope
    bajo = tope - (tope - codo) ** 2 / np.maximum(claro - 2 * codo + tope, tope - codo)
    return np.where(claro < codo, 1, bajo / np.maximum(claro, codo)).astype(np.float32)


def frenar(imagen, freno, primera=0, alto=None):
    """Aplica el freno a un panorama, o a una franja suya, por partes para no llenar la memoria."""
    veces = (alto or len(imagen)) // len(freno)
    for i in range(0, len(imagen), 256):
        filas = (np.arange(i, min(i + 256, len(imagen))) + primera) // veces
        imagen[i : i + 256] *= freno[filas].repeat(veces, 1)[..., None]


def resplandor(imagen, cantidad):
    """Velo que dejan las luces fuertes al repartirse por las lentes. Se suma a la foto."""

    def nucleo(angulo):
        return sum(
            parte / (2 * np.pi * np.radians(s) ** 2) * np.exp(-0.5 * (angulo / np.radians(s)) ** 2)
            for s, parte in VELO
        )

    return cantidad * esparcir(imagen, nucleo, np.radians(3.5 * VELO[-1][0]))


def esparcir(imagen, nucleo, alcance):
    """Convolución en la esfera con un filtro redondo. `nucleo` recibe ángulos en radianes.

    El resultado es la suma de cada píxel por su ángulo sólido y por el filtro.
    """
    alto, ancho = imagen.shape[:2]
    elevacion, pesos = esfera.elevaciones(alto), esfera.angulos_solidos(alto, ancho)
    transformada = np.fft.rfft(imagen * pesos[:, None, None].astype(np.float32), axis=1)
    coseno = np.cos(2 * np.pi * np.arange(ancho // 2 + 1) / ancho)
    limite = int(np.ceil(alcance / np.pi * alto)) + 1
    salida = np.empty_like(imagen)
    for j in range(alto):
        filas = np.arange(max(j - limite, 0), min(j + limite + 1, alto))
        cerca = np.sin(elevacion[j]) * np.sin(elevacion[filas])[:, None]
        cerca = cerca + np.cos(elevacion[j]) * np.cos(elevacion[filas])[:, None] * coseno
        filtro = nucleo(np.arccos(np.clip(cerca, -1, 1)))
        # Es simétrico: basta media vuelta.
        filtro = np.fft.irfft(filtro, ancho, axis=1, norm="forward")[:, : ancho // 2 + 1]
        salida[j] = np.fft.irfft(np.einsum("iq,iqc->qc", filtro.astype(np.float32), transformada[filas]), ancho, axis=0)
    return salida
