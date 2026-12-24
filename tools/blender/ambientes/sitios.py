"""Los ambientes que salen de un panorama y cómo se ha fotografiado cada uno."""

from dataclasses import dataclass

from . import optica


@dataclass(frozen=True)
class Sitio:
    """Los ángulos van en grados y las distancias en metros."""

    hdri: str  # identificador en Poly Haven; el de un plató propio, el del archivo que lo construye
    huellas: dict[str, str]  # MD5 de los tamaños 4k y 8k, en formato .hdr; vacío en los platós propios
    giro: float  # azimut del panorama que queda detrás del avatar; 0 es el centro de la imagen original
    captura: tuple[float, float, float]  # dónde estaba la cámara del panorama: a la derecha, altura y hacia delante de la marca
    radio: float = 10  # de la esfera sobre la que se proyecta lo que no es suelo
    # En vez de la esfera, una caja: a qué distancia de la marca están las paredes de la izquierda, la
    # derecha, detrás y delante del avatar (con la cámara de frente) y a qué altura el techo.
    paredes: tuple[float, float, float, float, float] | None = None
    disco: float = 1.1  # diámetro del círculo que deja una luz lejana desenfocada
    clave: float = 0.8  # luz que le llega al avatar de frente; con 1, un gris medio sale gris medio
    balance: tuple[float, float, float] = (1, 1, 1)
    saturacion: float = 1
    # Lo que solo cambia la foto y no la luz que recibe el avatar. Filtro del cielo: luminancia desde la que
    # oscurece y margen que deja por encima. Sombras: ganancia de lo más oscuro.
    cielo: tuple[float, float] = (0.35, 0.2)
    sombras: tuple[float, float, float] = (1, 1, 1)
    # Luces que se sacan del entorno: radio de cada una y, si no es la más fuerte que queda, su azimut y
    # su elevación en el panorama. La primera es la que da sombra.
    luces: tuple[tuple[float, ...], ...] = ((5,),)
    tope: float = 3  # lo más claro que puede ser el círculo de una luz; el blanco es 1
    resplandor: float = 1
    lado: float = 5  # del cuadrado de suelo nítido
    # Metros de suelo alrededor de la marca sin nada de desenfoque. Con pocos, uno de mucho dibujo (hojas,
    # arena) parece barrido hacia fuera en cuanto se mira de lado.
    nitido: float = optica.NITIDO
    # Para suelos con relieve: a cuántos metros de la cámara del panorama deja de valer su dibujo, hasta dónde
    # se rehace con el de dentro y, si hay que alisarlo, qué parte del relieve se deja.
    tapiz: tuple[float, ...] | None = None
    letrero: tuple[float, float, float, float] | None = None  # el que se deja en blanco: ver `letreros.borrar`
    brillo: float = 0  # reflejo del suelo a incidencia normal

    @property
    def es_plato(self):
        return not self.huellas

    @property
    def envolvente(self):
        if not self.paredes:
            return {"tipo": "esfera", "radio": self.radio}
        izquierda, derecha, detras, delante, techo = self.paredes
        return {"tipo": "caja", "min": [-izquierda, 0, -detras], "max": [derecha, techo, delante]}


SITIOS = {
    "plaza": Sitio(
        hdri="quattro_canti",
        huellas={"4k": "5035f770d461e49dcd6dda04a2a3333a", "8k": "5c63c208e33cddbf06992cfb8da61526"},
        giro=-27,
        captura=(0.9, 1.65, 0.6),
        radio=8.2,
        clave=0.85,
        balance=(1.12, 1, 0.76),
        cielo=(0.5, 0.35),
        luces=((25,),),
    ),
    "otono": Sitio(
        hdri="autumn_forest_04",
        huellas={"4k": "216c3a9937cfd2aa9951ab28f74ad599", "8k": "336420c2282e3da08f4587ff7c1671ef"},
        giro=45.5,
        captura=(0, 1.6, 0),
        radio=5.5,
        clave=0.38,
        balance=(1, 1, 0.88),
        saturacion=0.9,
        sombras=(1.5, 1.45, 1.4),
        tope=40,
        nitido=1.3,
        tapiz=(1.25, 5.3),
    ),
    "noche": Sitio(
        hdri="vignaioli_night",
        huellas={"4k": "c0c04a194f078da2dfff895e916bc364", "8k": "ccdd6acddaadc9b1c96aef81faae0f4f"},
        giro=11.5,
        captura=(0, 1.35, 0),
        radio=11,
        disco=1.4,
        clave=0.85,
        balance=(0.97, 0.97, 1.12),
        saturacion=0.92,
        sombras=(2.2, 2.6, 4.6),
        luces=((3, -140.3, 13.4), (3, -88.9, 10.5), (3, 21.1, 11)),
        tope=8,
        brillo=0.04,
    ),
    "pasarela": Sitio(
        hdri="pasarela",
        huellas={},
        giro=0,
        captura=(0, 1.6, 0),
        paredes=(2.3, 2.3, 14, 10.5, 5),
        disco=1.0,
        clave=0.7,
        cielo=(1.0, 0.6),
        luces=((5, 144, 37), (4, -9, 18), (4, 9, 18)),
        tope=6,
        brillo=0.05,
    ),
    "neon": Sitio(
        hdri="neon",
        huellas={},
        giro=0,
        captura=(0, 1.6, 0),
        paredes=(2.8, 2.8, 7.5, 9, 5.5),
        disco=1.0,
        clave=0.87,
        cielo=(1.0, 0.6),
        sombras=(1.5, 1.35, 1.7),
        resplandor=2,
        luces=((5, 162, 39), (4, -42, 33), (4, 42, 33)),
        tope=8,
        brillo=0.06,
    ),
    "callejon": Sitio(
        hdri="urban_alley_01",
        huellas={"4k": "0578da98dd759811e447375378fe2416", "8k": "2b1ead7def7222e54e7afd42ff2d3d36"},
        giro=-84,
        captura=(0, 1.6, 0.5),
        paredes=(9, 9, 1.7, 3.75, 7),
        disco=1.2,
        luces=(),
        letrero=(-2.38, 1.245, 0.686, 1.022),
    ),
    # La pared de la derecha es el pretil: así la ciudad queda detrás de él y no pintada en el suelo.
    "azotea": Sitio(
        hdri="sunset_jhbcentral",
        huellas={"4k": "20a622af5c6bd9a1e8a3ea7ee749627b", "8k": "e7cbbfcce30ce165b74824faedef9a74"},
        giro=-76.5,
        captura=(1.6, 1.6, 0),
        paredes=(12, 2.8, 12, 12, 30),
        clave=0.6,
        balance=(1.06, 0.98, 1.04),
        luces=(),
    ),
    # Las paredes de los lados están en el borde del andén.
    "metro": Sitio(
        hdri="metro_vijzelgracht",
        huellas={"4k": "5e413212871bf2baf3aaed28e7c915ec", "8k": "453cc39a1a67e30fb904e740137fbbab"},
        giro=24,
        captura=(0, 1.6, 0),
        paredes=(5.8, 5.8, 14, 14, 5.5),
        clave=0.7,
        balance=(0.92, 0.98, 1.14),
        luces=(),
        brillo=0.03,
    ),
    "nieve": Sitio(
        hdri="snowy_forest_path_01",
        huellas={"4k": "bf68552edf01ac342af29761af654a77", "8k": "64ebdc3e2d33e64935503a0d2635ac70"},
        giro=-45,
        captura=(0, 1.6, 0),
        radio=6,
        clave=0.75,
        luces=(),
    ),
    "playa": Sitio(
        hdri="umhlanga_sunrise",
        huellas={"4k": "2fb4edf98487fc268b30c643a667916d", "8k": "f17b4423c26647eb516280949ce1e5cf"},
        giro=41.5,
        captura=(0, 1.6, 2.5),
        radio=14,
        clave=0.6,
        balance=(1.07, 1, 0.89),
        saturacion=0.9,
        tope=2000,
        nitido=1.3,
        tapiz=(1.25, 6),
    ),
    "navidad": Sitio(
        hdri="blaubeuren_church_square",
        huellas={"4k": "ed508b013f3ab7a160708d8c1a8b9eb4", "8k": "f29828347b1912bd56e663607cab257f"},
        giro=-22,
        captura=(-1, 1.6, 0),
        radio=9,
        disco=1.3,
        clave=0.7,
        balance=(0.83, 0.97, 1.28),
        saturacion=0.85,
        cielo=(0.25, 0.12),
        luces=((4, -93.1, 17.8), (4, 173, 7.5), (4, -48.3, 7.1)),
        tope=8,
        tapiz=(1.25, 5, 0.45),
    ),
    "loft": Sitio(
        hdri="photo_studio_loft_hall",
        huellas={"4k": "eea88b864ed4133dcefc79880e8e4865", "8k": "1c5b2178f3ea0bc7cadda772011e0eaf"},
        giro=-12,
        captura=(-0.5, 1.6, -1.35),
        paredes=(3.2, 2.3, 3.45, 3.6, 3.3),
        clave=0.5,
        balance=(0.95, 0.98, 1.12),
        saturacion=0.8,
        sombras=(1.3, 1.3, 1.3),
        luces=(),
    ),
}
