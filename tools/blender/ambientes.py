"""Genera los ambientes de la app que parten de un panorama HDR de Poly Haven.

Uso: blender --background --factory-startup --python tools/blender/ambientes.py -- <id> [<id>...] | todos [--borrador]
     … -- --explorar <panorama> [giro]   para ver un panorama por los cuatro lados antes de quedarse con él
"""

import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ambientes import esfera, fuentes, guardar, letreros, luces, optica, platos, revelado, suelo, tapiz, vista  # noqa: E402
from ambientes.explorar import explorar  # noqa: E402
from ambientes.sitios import SITIOS  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
IMAGENES = RAIZ / "public/ambientes"
DATOS = RAIZ / "src/ambientes/datos"
REVISION = fuentes.CACHE / "revision"

LADO_SUELO = 2048
MINIATURA = (360, 480)
# Campo en grados de la foto de la que sale la miniatura y lo que tiene de más por abajo. Al quitárselo queda
# como hecha con un objetivo descentrado: menos suelo y más sitio, sin que se tuerzan las paredes.
ENCUADRE = 52, 1.25
FORMATOS = (45, 278, 600), (30, 1000, 600)  # móvil y ordenador en la hoja de revisión: campo, ancho y alto
PESOS = {"fondo": 390_000, "suelo": 320_000, "miniatura": 32_000}  # bytes como mucho
PESO_TOTAL = 1_000_000

FRENTE = [(np.sin(a), 0, np.cos(a)) for a in np.radians((-40, 0, 40))]
CARAS = [(0, 1, 0), (0, 0, -1), (1, 0, 0), (0, 0, 1), (-1, 0, 0)]
TOLERANCIA = 0.03  # lo que pueden apartarse las luces separadas de las del panorama
SALTO = 3  # niveles, de 0 a 255, que pueden diferir las dos texturas donde se funden


def exposicion_de(panorama, clave):
    """La que elegiría un fotógrafo para la persona, no para el sitio."""
    de_frente = esfera.irradiancia(panorama, FRENTE) @ esfera.LUMINANCIA
    return clave * np.pi / de_frente.mean()


def iluminar(panorama, sitio, ruta):
    """Separa las luces, guarda lo que queda como entorno y devuelve las luces y la sombra de la primera."""
    total = esfera.irradiancia(panorama, CARAS)
    halladas = []
    for radio, *lugar in sitio.luces:
        if lugar:
            centro = esfera.direccion(*np.radians((lugar[0] - sitio.giro, lugar[1])))
        else:
            centro = luces.mas_fuerte(esfera.reducir(panorama, 2), radio)
        halladas.append(luces.sacar(panorama, centro, radio))
    guardar.hdr(ruta, luces.entorno(panorama))
    comprobar_luz(total, guardar.leer(ruta), halladas)
    sombra = 1 - luces.aportacion(halladas[0], CARAS[0]) / total[0] if halladas else None
    return halladas, sombra


def comprobar_luz(total, entorno, halladas):
    """Entorno y luces tienen que iluminar lo mismo que el panorama original."""
    suma = esfera.irradiancia(entorno, CARAS)
    for luz in halladas:
        suma += [luces.aportacion(luz, n) for n in CARAS]
    error = np.abs(suma / total - 1).max()
    print(f"  irradiancia: se aparta un {error:.2%} como mucho")
    if error > TOLERANCIA:
        raise SystemExit("Las luces y el entorno no suman lo mismo que el panorama")


def foto_del_fondo(base, revelador, sitio):
    alto, ancho = base.shape[:2]
    # Donde el visor pone encima el suelo nítido no hace falta detalle: ese peso es para lo que se ve.
    vaga = esfera.reducir(base, 16)
    foto = np.empty(base.shape, np.float16)
    for i in range(0, alto, 128):
        u, v = np.broadcast_arrays((np.arange(ancho) + 0.5) / ancho, ((np.arange(i, i + 128) + 0.5) / alto)[:, None])
        luz = base[i : i + 128].astype(np.float32)
        tapado = suelo.tapado(u, v, sitio.captura, sitio.lado)
        if tapado.any():
            luz += (esfera.muestrear(vaga, u, v) - luz) * tapado
        foto[i : i + 128] = revelador(luz, u, v)
    return revelado.limar(foto)


def foto_del_suelo(base, primera, alto, lado, revelador, sitio):
    foto = np.empty((lado, lado, 3), np.uint8)
    for trozo, u, v in suelo.cenital(sitio.captura, sitio.lado, lado):
        foto[trozo] = revelado.a_8_bits(revelador(esfera.muestrear(base, u, v, primera, alto), u, v))
    return foto


def hacer(ident, sitio, borrador):
    inicio = time.time()
    veces = 2 if borrador else 1
    carpeta = (REVISION if borrador else IMAGENES) / ident
    carpeta.mkdir(parents=True, exist_ok=True)
    if sitio.es_plato:
        lejos, cerca, pulido = platos.fotografiar(sitio.hdri, sitio, borrador)
    else:
        lejos, cerca = (fuentes.panorama(sitio.hdri, t, sitio.huellas[t]) for t in ("4k", "4k" if borrador else "8k"))

    matriz = revelado.ajuste(sitio.balance, sitio.saturacion)
    imagen, _ = fuentes.leer(lejos, sitio.giro, matriz, veces=veces)
    if sitio.letrero:
        letreros.borrar(imagen, sitio.letrero)
    pequena = esfera.reducir(imagen, 4 // veces)
    exposicion = exposicion_de(pequena, sitio.clave)
    print(f"{ident}: exposición {exposicion:.3f}")
    imagen *= exposicion
    pequena = pequena * exposicion
    revelador = revelado.Revelador(platos.sin_deslumbrar(pequena, sitio) if sitio.es_plato else pequena, sitio)
    datos = reunir_datos(sitio, *iluminar(pequena, sitio, carpeta / "entorno.hdr"))

    lado = LADO_SUELO // veces
    enfoque = optica.Enfoque(sitio.disco, sitio.captura, sitio.envolvente, sitio.nitido, minimo=0.6 * sitio.lado / lado)
    alisar(imagen, sitio)
    freno = optica.medir_freno(imagen, enfoque, sitio.tope)
    optica.frenar(imagen, freno)
    foto = foto_del_fondo(optica.desenfocar(imagen, enfoque), revelador, sitio)
    if sitio.es_plato:
        foto = platos.templar(foto)
    del imagen
    calidad = guardar.webp(carpeta / "fondo.webp", foto, PESOS["fondo"])
    print(f"  fondo.webp: calidad {calidad}, {time.time() - inicio:.0f} s")

    desde = suelo.desde_que_altura(sitio.captura, sitio.lado)
    imagen, primera = fuentes.leer(cerca, sitio.giro, matriz * exposicion, desde, tipo=np.float16)
    alto = imagen.shape[1] // 2
    alisar(imagen, sitio, primera, alto)
    optica.frenar(imagen, freno, primera, alto)
    foto = foto_del_suelo(optica.desenfocar(imagen, enfoque, primera, alto), primera, alto, lado, revelador, sitio)
    del imagen
    if sitio.es_plato:
        # En el alfa, cuánto brilla cada punto: el reflejo lo calcula el visor.
        foto = np.concatenate([foto, revelado.a_8_bits(platos.leer_brillo(pulido, lado))], -1)
    calidad = guardar.webp(carpeta / "suelo.webp", foto, PESOS["suelo"])
    print(f"  suelo.webp: calidad {calidad}, {time.time() - inicio:.0f} s")

    guardar.datos((carpeta if borrador else DATOS) / f"{ident}.json", datos)
    revisar(ident, carpeta, datos)
    print(f"  terminado en {time.time() - inicio:.0f} s")


def alisar(imagen, sitio, primera=0, alto=None):
    """Quita los estirones del suelo en los sitios que lo piden."""
    if sitio.tapiz:
        tapiz.tejer(imagen, sitio.captura[1], *sitio.tapiz, primera=primera, alto=alto)


def reunir_datos(sitio, halladas, sombra):
    """El contenido del JSON que lee la app."""
    r = guardar.redondear
    sencillas = [{"direccion": r(luz["direccion"]), "color": r(luz["color"])} for luz in halladas]
    return {
        "captura": r(sitio.captura),
        "envolvente": sitio.envolvente,
        "suelo": {"lado": sitio.lado},
        "sol": {**sencillas[0], "sombra": r(sombra), "radio": round(float(halladas[0]["radio"]), 4)} if halladas else None,
        "luces": sencillas[1:],
        "brillo": sitio.brillo,
    }


def revisar(ident, carpeta, datos):
    """Abre los archivos como hará la app: hace la miniatura, una hoja para mirarlos y las últimas comprobaciones."""
    fondo, cerca = guardar.leer(carpeta / "fondo.webp"), guardar.leer(carpeta / "suelo.webp")
    telon = vista.telon
    if cerca.shape[-1] == 4:
        cerca, telon = platos.leer_suelo(carpeta / "suelo.webp"), platos.telon
    cerca = esfera.reducir(cerca, len(cerca) // 512)
    ancho, alto = MINIATURA
    campo, sobra = ENCUADRE
    grande = telon(fondo, cerca, datos, 0, campo, 3 * ancho, round(3 * alto * sobra))[: 3 * alto]
    guardar.webp(carpeta / "miniatura.webp", revelado.a_8_bits(esfera.reducir(grande, 3)), PESOS["miniatura"])

    hoja = [
        np.concatenate([telon(fondo, cerca, datos, a, *formato) for a in azimutes for formato in FORMATOS], 1)
        for azimutes in ((0, 90), (180, 270))
    ]
    REVISION.mkdir(parents=True, exist_ok=True)
    guardar.jpg(REVISION / f"{ident}.jpg", revelado.a_8_bits(np.concatenate(hoja)))

    salto = vista.salto(fondo, cerca[..., :3], datos)
    peso = sum((carpeta / nombre).stat().st_size for nombre in ("fondo.webp", "suelo.webp", "entorno.hdr", "miniatura.webp"))
    print(f"  del suelo al fondo, {salto:.1f} niveles de diferencia; en total, {peso / 1000:.0f} KB")
    if salto > SALTO or peso > PESO_TOTAL:
        raise SystemExit("El suelo no casa con el fondo o los archivos pesan demasiado")


def main():
    pedidos = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    if pedidos[:1] == ["--explorar"] and len(pedidos) > 1:
        return explorar(pedidos[1], float(pedidos[2]) if len(pedidos) > 2 else 0.0, REVISION / f"explorar-{pedidos[1]}.jpg")
    borrador = "--borrador" in pedidos
    pedidos = [p for p in pedidos if p != "--borrador"]
    if not pedidos or not all(p in SITIOS or p == "todos" for p in pedidos):
        raise SystemExit(f"Di qué ambientes: {', '.join(SITIOS)} o todos")
    for ident in SITIOS if "todos" in pedidos else pedidos:
        hacer(ident, SITIOS[ident], borrador)


if __name__ == "__main__":
    main()
