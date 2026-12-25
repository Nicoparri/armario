"""De la tela simulada a la prenda: bordes con grosor, cara interior, UV y zonas."""

from dataclasses import dataclass, replace

import bpy
import numpy as np
from cabeza.escena import material, objeto, pieza
from cabeza.geometria import arbol_de, normales
from esqueleto import de_la_app, poner
from glb import Glb
from piel import oclusion

from .patron import distancia_a
from .tela import aristas_de

VUELTA = (np.pi / 3, 2 * np.pi / 3)  # filas intermedias del canto redondo
SOMBRA_DENTRO = 0.45  # luz que llega a la cara de dentro


@dataclass
class Trozo:
    """Caras sueltas con lo que necesita cada esquina."""

    v: np.ndarray
    n: np.ndarray
    caras: np.ndarray  # (m, 3)
    plano: np.ndarray  # (m, 3, 2)
    panel: np.ndarray  # (m,)
    dentro: bool = False  # es la cara que da al cuerpo
    luz: np.ndarray = None  # color que multiplica al del material en cada vértice, si la sombra no va en la textura

    def solo(self, cuales):
        return replace(self, caras=self.caras[cuales], plano=self.plano[cuales], panel=self.panel[cuales])


def suavizar(x, caras, vueltas=2, guias=()):
    """Quita el temblor de la simulación sin encoger la prenda (Taubin).

    Los bordes solo se alisan a lo largo, para que no se retiren hacia dentro. También las `guias`, que son líneas
    de vértices: los triángulos desiguales que hay a cada lado de una costura la harían ondular.
    """
    aristas, de_cara, _ = aristas_de(caras)
    clase = np.zeros(len(aristas), int)
    if guias:
        tramos = np.sort(np.concatenate([np.stack([g[:-1], g[1:]], 1) for g in guias]), 1)
        clase[np.isin(aristas @ [len(x), 1], tramos @ [len(x), 1])] = 1
    clase[de_cara[:, 1] < 0] = 2
    # De cada vértice tiran sus vecinos de la línea en la que está; de los demás, todos.
    suya = np.zeros(len(x), int)
    for k in (1, 2):
        suya[aristas[clase == k]] = k
    a, b = np.r_[aristas, aristas[:, ::-1]].T
    tira = np.tile(clase, 2) == suya[a]
    a, b = a[tira], b[tira]
    veces = np.maximum(np.bincount(a, minlength=len(x)), 1)[:, None]
    for _ in range(vueltas):
        for paso in (0.45, -0.47):
            media = np.stack([np.bincount(a, x[b, k], len(x)) for k in range(3)], 1) / veces
            x = x + paso * (media - x)
    return x


def separar(x, campo, holgura):
    """Aparta lo que tras alisar haya quedado demasiado cerca del cuerpo."""
    for _ in range(8):
        d, n = campo(x)
        x = x + np.maximum(holgura - d, 0)[:, None] * n
    return x


def sombra(x, caras):
    """Luz que llega a cada vértice: 1 es la de la tela lisa.

    Las sombras del visor no llegan a los pliegues pequeños: sin esto no se verían.
    """
    n, a, b = normales(x, caras), *aristas_de(caras)[0].T
    veces = np.maximum(np.bincount(np.r_[a, b], minlength=len(x)), 1)

    def alisar(valor, vueltas):
        for _ in range(vueltas):
            valor = (np.bincount(a, valor[b], len(x)) + np.bincount(b, valor[a], len(x))) / veces
        return valor

    # Lo que cada punto sobresale de la forma general: los lomos aclaran y los surcos oscurecen.
    sale = ((x - np.stack([alisar(x[:, i], 14) for i in range(3)], 1)) * n).sum(1)
    sale = np.tanh((sale - alisar(sale, 80)) / 0.004)
    cuadros = caras[:, [0, 1, 2, 2]]
    lejos, cerca = oclusion(x, cuadros, n), oclusion(x, cuadros, n, alcance=0.05)
    # El surco ya lo oscurece la oclusión: con la misma fuerza que el lomo parecería una mancha.
    relieve = 1 + np.where(sale > 0, 0.17, 0.06) * sale
    return (1 - 0.45 * (1 - lejos)) * (1 - 0.5 * (1 - cerca)) * relieve


def acabar(patron, x, grosor, dobladillo, luz=None):
    """La cara de fuera, el canto de cada borde y el dobladillo por dentro.

    `grosor` puede ser uno por vértice y `dobladillo`, uno por panel. `luz` es la de cada vértice, para `Trozo`.
    """
    grosor = np.broadcast_to(np.reshape(grosor, (-1, 1)), (len(x), 1))
    n = normales(x, patron.caras)
    fuera = Trozo(x, n, patron.caras, patron.plano, patron.panel, luz=luz)
    trozos = [fuera]

    lados = np.concatenate([patron.caras[:, [i, (i + 1) % 3]] for i in range(3)])
    cara, esquina = np.tile(np.arange(len(patron.caras)), 3), np.repeat(np.arange(3), len(patron.caras))
    clave = np.sort(lados, 1) @ [len(x), 1]
    _, primero, cuantos = np.unique(clave, return_index=True, return_counts=True)
    borde = primero[cuantos == 1]
    a, b = lados[borde].T
    # Hacia fuera de la tela, en su mismo plano: media de las dos aristas de cada vértice.
    sale = np.zeros_like(x)
    avance = x[b] - x[a]
    for i in (a, b):
        np.add.at(sale, i, np.cross(avance, n[i]))
    sale /= np.maximum(np.linalg.norm(sale, axis=1, keepdims=True), 1e-12)

    filas = [(x, n)]
    for angulo in VUELTA:
        normal = np.cos(angulo) * n + np.sin(angulo) * sale
        filas.append((x + (normal - n) * grosor / 2, normal))
    filas.append((x - n * grosor, -n))
    puntos, giros = (np.concatenate(f) for f in zip(*filas))
    plano = np.stack([
        patron.plano[cara[borde], esquina[borde]], patron.plano[cara[borde], (esquina[borde] + 1) % 3]
    ], 1)
    cantos = None if luz is None else np.tile(luz, (len(filas), 1))
    for k in range(len(filas) - 1):
        a0, b0, a1, b1 = a + k * len(x), b + k * len(x), a + (k + 1) * len(x), b + (k + 1) * len(x)
        for caras, cual in (((b0, a0, a1), (1, 0, 0)), ((b0, a1, b1), (1, 0, 1))):
            trozos.append(Trozo(puntos, giros, np.stack(caras, 1), plano[:, cual], patron.panel[cara[borde]], luz=cantos))

    # Por dentro, la tela vuelta: las caras que quedan cerca de algún borde de su panel.
    cerca = np.zeros(len(patron.caras), bool)
    for panel in np.unique(patron.panel):
        suyas = np.flatnonzero(patron.panel == panel)
        lejos = np.full((len(suyas), 3), np.inf)
        for p, q in plano[patron.panel[cara[borde]] == panel]:
            lejos = np.minimum(lejos, distancia_a((p, q), patron.plano[suyas]))
        cerca[suyas] = (lejos < (dobladillo[panel] if isinstance(dobladillo, dict) else dobladillo)).all(1)
    trozos.append(Trozo(
        x - n * grosor, -n, patron.caras[cerca][:, ::-1], patron.plano[cerca][:, ::-1], patron.panel[cerca], True,
        None if luz is None else luz * SOMBRA_DENTRO,
    ))
    return trozos


def tubo(camino, radio, tapa=True, lados=8):
    """Cordón redondo que sigue un camino de puntos. `radio` puede cambiar a lo largo."""
    camino = np.asarray(camino, float)
    radio = np.broadcast_to(radio, len(camino))
    avance = np.gradient(camino, axis=0)
    avance /= np.linalg.norm(avance, axis=1, keepdims=True)
    lado = np.cross(avance, [0, 1, 0])
    lado /= np.linalg.norm(lado, axis=1, keepdims=True)
    otro = np.cross(avance, lado)
    t = np.linspace(0, 2 * np.pi, lados, endpoint=False)[:, None, None]
    n = (np.cos(t) * lado + np.sin(t) * otro).transpose(1, 0, 2)
    v = (camino[:, None] + n * radio[:, None, None]).reshape(-1, 3)
    n = n.reshape(-1, 3)
    i, j = np.meshgrid(np.arange(len(camino) - 1), np.arange(lados), indexing="ij")
    a, b = i * lados + j, i * lados + (j + 1) % lados
    c, d = a + lados, b + lados
    caras = np.concatenate([np.stack([a, b, d], -1).reshape(-1, 3), np.stack([a, d, c], -1).reshape(-1, 3)])
    if tapa:
        k = len(v)
        v = np.r_[v, camino[[0, -1]]]
        n = np.r_[n, -avance[:1], avance[-1:]]
        vuelta = np.arange(lados)
        ultimo = (len(camino) - 1) * lados
        caras = np.r_[
            caras, np.stack([np.full(lados, k), (vuelta + 1) % lados, vuelta], 1),
            np.stack([np.full(lados, k + 1), ultimo + vuelta, ultimo + (vuelta + 1) % lados], 1),
        ]
    a, b, c = (v[caras[:, k]] for k in range(3))
    al_reves = (np.cross(b - a, c - a) * n[caras[:, 0]]).sum(1) < 0
    caras[al_reves] = caras[al_reves][:, ::-1]
    return v, n, caras


def material_de_tela(nombre, relieve, textura=None, color=None, rugosidad=0.85, fuerza=1.0, sombras=None, pelusa=None):
    """El relieve del tejido se repite y usa sus propias coordenadas, en la capa `tejido`.

    `sombras` es la imagen de `tejido.sombrear` y `pelusa`, el brillo rasante de la fibra: (color, rugosidad).
    """
    m = material(nombre, textura, color, relieve, rugosidad=rugosidad, brillo=0.3, doble=True)
    nodos, enlaces = m.node_tree.nodes, m.node_tree.links
    normal = next(nodo for nodo in nodos if nodo.type == "NORMAL_MAP")
    normal.inputs["Strength"].default_value = fuerza
    capa = nodos.new("ShaderNodeUVMap")
    capa.uv_map = "tejido"
    enlaces.new(capa.outputs["UV"], normal.inputs["Color"].links[0].from_node.inputs["Vector"])
    bsdf = next(nodo for nodo in nodos if nodo.type == "BSDF_PRINCIPLED")
    if sombras:
        imagen, canales = nodos.new("ShaderNodeTexImage"), nodos.new("ShaderNodeSeparateColor")
        imagen.image = bpy.data.images.load(str(sombras))
        imagen.image.colorspace_settings.name = "Non-Color"
        enlaces.new(capa.outputs["UV"], imagen.inputs["Vector"])
        enlaces.new(imagen.outputs["Color"], canales.inputs["Color"])
        enlaces.new(canales.outputs["Green"], bsdf.inputs["Roughness"])
        # El exportador busca la sombra en un grupo con este nombre.
        salida = bpy.data.node_groups.get("glTF Material Output")
        if not salida:
            salida = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
            salida.interface.new_socket("Occlusion", socket_type="NodeSocketFloat")
        grupo = nodos.new("ShaderNodeGroup")
        grupo.node_tree = salida
        enlaces.new(canales.outputs["Red"], grupo.inputs["Occlusion"])
    if pelusa:
        color, rugosidad = pelusa
        bsdf.inputs["Sheen Weight"].default_value = 1
        bsdf.inputs["Sheen Tint"].default_value = (*color, 1)
        bsdf.inputs["Sheen Roughness"].default_value = rugosidad
    return m


def con_luz(m, repetida=False):
    """Hace que el color de cada vértice multiplique al del material. `repetida` si su textura va en la capa `tejido`."""
    nodos, enlaces = m.node_tree.nodes, m.node_tree.links
    base = next(nodo for nodo in nodos if nodo.type == "BSDF_PRINCIPLED").inputs["Base Color"]
    luz, tinte = nodos.new("ShaderNodeVertexColor"), nodos.new("ShaderNodeMix")
    luz.layer_name = "luz"
    tinte.data_type, tinte.blend_type = "RGBA", "MULTIPLY"
    tinte.inputs["Factor"].default_value = 1
    a, b = (e for e in tinte.inputs if e.type == "RGBA")
    if base.links:
        origen = base.links[0].from_socket
        if repetida:
            capa = nodos.new("ShaderNodeUVMap")
            capa.uv_map = "tejido"
            enlaces.new(capa.outputs["UV"], origen.node.inputs["Vector"])
        enlaces.new(origen, a)
    else:
        a.default_value = base.default_value
    enlaces.new(luz.outputs["Color"], b)
    enlaces.new(next(s for s in tinte.outputs if s.type == "RGBA"), base)
    return m


def en_sombra(m):
    """El mismo material para la cara de dentro, adonde apenas llega luz: por las aberturas no asoma clara."""
    nombre = f"{m.name}_dentro"
    if nombre in bpy.data.materials:
        return bpy.data.materials[nombre]
    otro = m.copy()
    otro.name = nombre
    nodos, enlaces = otro.node_tree.nodes, otro.node_tree.links
    base = next(nodo for nodo in nodos if nodo.type == "BSDF_PRINCIPLED").inputs["Base Color"]
    tinte = nodos.new("ShaderNodeMix")
    tinte.data_type, tinte.blend_type = "RGBA", "MULTIPLY"
    tinte.inputs["Factor"].default_value = 1
    a, b = (e for e in tinte.inputs if e.type == "RGBA")
    enlaces.new(base.links[0].from_socket, a)
    b.default_value = (SOMBRA_DENTRO,) * 3 + (1,)
    enlaces.new(next(s for s in tinte.outputs if s.type == "RGBA"), base)
    return otro


def nodo(nombre, trozos, material_de, atlas, repetir, sueltas=()):
    """Un nodo del GLB. `material_de(panel, centros)` dice qué material lleva cada cara.

    `repetir` es lo que mide una loseta del tejido o, si no va recto, una función que da el lugar en ella
    a partir de (panel, plano). Sin `material_de`, esa función da también, delante, el material. `sueltas` son piezas
    sin tela: (material, vértices, normales, triángulos) y, si las llevan, su lugar en el tejido por esquina y su luz
    por vértice.
    """
    grupos = {}

    def apuntar(m, v, n, caras, uv, tejido, luz):
        # Lo que comparte material va junto: cada pieza es una llamada de dibujo.
        grupos.setdefault(m.name, (m, []))[1].append((v, n, caras, uv, tejido, np.ones((len(v), 3)) if luz is None else luz))

    for trozo in trozos:
        if material_de:
            cual, lugares = material_de(trozo.panel, trozo.plano.mean(1)), None
        else:
            cual, lugares = repetir(trozo.panel, trozo.plano)
        for m in dict.fromkeys(cual):
            suyas = np.array([c is m for c in cual])
            plano, panel = trozo.plano[suyas], trozo.panel[suyas]
            if lugares is not None:
                tejido = lugares[suyas]
            else:
                tejido = repetir(panel, plano) if callable(repetir) else plano / repetir
            m = en_sombra(m) if trozo.dentro and trozo.luz is None else m
            uv = atlas.uv(panel, plano) if atlas else np.zeros_like(plano)
            apuntar(m, trozo.v, trozo.n, trozo.caras[suyas], uv, tejido, trozo.luz)
    for m, v, n, caras, *resto in sueltas:
        nada = np.zeros((len(caras), 3, 2))
        tejido, luz = resto or (nada, None)
        apuntar(m, v, n, caras, nada, tejido, luz)

    piezas, tejidos, luces = [], [], []
    for m, partes in grupos.values():
        v, n, caras, uv, tejido, luz = zip(*partes)
        saltos = np.cumsum([0, *map(len, v)])
        caras = np.concatenate([c + s for c, s in zip(caras, saltos)])
        uv = np.concatenate(uv)[:, [0, 1, 2, 2]].reshape(-1, 2)
        piezas.append(pieza(m, np.concatenate(v), caras[:, [0, 1, 2, 2]], np.concatenate(n), uv))
        tejidos.append(np.concatenate(tejido).reshape(-1, 2))
        luces.append(np.concatenate(luz)[np.unique(caras)])  # `pieza` solo deja los vértices que se usan
    nuevo = objeto(nombre, piezas)
    capa = nuevo.data.uv_layers.new(name="tejido")
    capa.data.foreach_set("uv", np.concatenate(tejidos).astype(np.float32).ravel())
    if any(trozo.luz is not None for trozo in trozos):
        luz = np.concatenate(luces).astype(np.float32)
        nuevo.data.color_attributes.new("luz", "FLOAT_COLOR", "POINT").data.foreach_set(
            "color", np.c_[luz, np.ones(len(luz), np.float32)].ravel()
        )
    return nuevo


def pesos_de_cada_nodo(archivo, x, pesos):
    """Función que da los pesos de los puntos de un nodo: los del punto de la tela más cercano.

    Puestas, la manga y el costado se tocan: ningún nodo mira los puntos que solo están en otro.
    """
    en = {}
    for nombre, _, primitivas in archivo.nodos_con_malla():
        suyos = arbol_de(np.concatenate([de_la_app(archivo.leer(p["attributes"]["POSITION"])) for p in primitivas]))
        en[nombre] = np.array([suyos.find(p)[2] < 1e-5 for p in x])
    tapados = ~np.any(list(en.values()), 0)
    candidatos = {nombre: np.flatnonzero(suyos | tapados) for nombre, suyos in en.items()}
    arboles = {nombre: arbol_de(x[quien]) for nombre, quien in candidatos.items()}
    return lambda nombre, puntos: pesos[candidatos[nombre][[arboles[nombre].find(p)[1] for p in puntos]]]


def aligerar_luz(archivo):
    """Deja en 8 bits el color de los vértices, que Blender guarda en 16."""
    for malla in archivo.json["meshes"]:
        for atributos in (p["attributes"] for p in malla["primitives"]):
            if "COLOR_0" in atributos:
                valores = archivo.leer(atributos["COLOR_0"])
                lector = archivo.json["accessors"][atributos["COLOR_0"]]
                lector.update(componentType=5121, normalized=True)
                archivo._escribir(
                    atributos["COLOR_0"], lector["bufferView"], np.round(np.clip(valores, 0, 1) * 255).astype(np.uint8)
                )


def exportar(ruta, donde, x, pesos):
    """Guarda la prenda con el esqueleto: `pesos` es cuánto tira cada hueso de cada punto `x` de la tela."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(ruta), export_format="GLB", export_yup=True, export_image_format="AUTO",
        export_materials="EXPORT",
    )
    archivo = Glb(ruta)
    poner(archivo, donde, pesos_de_cada_nodo(archivo, x, pesos))
    aligerar_luz(archivo)
    archivo.compactar()
    archivo.guardar(ruta)
