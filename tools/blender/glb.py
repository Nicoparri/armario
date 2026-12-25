"""Abre, retoca y vuelve a guardar los GLB que exporta Blender."""

import json

import numpy as np

TIPOS = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
CODIGOS = {np.dtype(tipo): codigo for codigo, tipo in TIPOS.items()}
COLUMNAS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
NOMBRES = {n: nombre for nombre, n in COLUMNAS.items()}
CUANTIZADO = "KHR_mesh_quantization"


class Glb:
    """El JSON del archivo (`json`) y los bytes de cada una de sus vistas (`trozos`)."""

    def __init__(self, ruta):
        datos = ruta.read_bytes()
        corte = 20 + int.from_bytes(datos[12:16], "little")
        self.json, binario = json.loads(datos[20:corte]), datos[corte + 8 :]
        self.trozos = [binario[t.get("byteOffset", 0) :][: t["byteLength"]] for t in self.json["bufferViews"]]

    def nodos_con_malla(self):
        """Nombre, nodo y primitivas de cada nodo que dibuja algo."""
        for nodo in self.json["nodes"]:
            if "mesh" in nodo:
                yield nodo["name"], nodo, self.json["meshes"][nodo["mesh"]]["primitives"]

    def leer(self, i):
        """Los valores de un `accessor`, uno por fila y en su escala real."""
        lector = self.json["accessors"][i]
        tipo, columnas = np.dtype(TIPOS[lector["componentType"]]), COLUMNAS[lector["type"]]
        paso = self.json["bufferViews"][lector["bufferView"]].get("byteStride", tipo.itemsize * columnas)
        bytes_ = np.frombuffer(self.trozos[lector["bufferView"]], np.uint8)[lector.get("byteOffset", 0) :]
        filas = np.lib.stride_tricks.as_strided(bytes_, (lector["count"], tipo.itemsize * columnas), (paso, 1))
        valores = filas.copy().view(tipo).reshape(-1, columnas)
        return valores / np.iinfo(tipo).max if lector.get("normalized") else valores

    def poner(self, valores, normalizado=False):
        """Añade un `accessor` con un valor por vértice y devuelve su número."""
        lector = {"count": len(valores), "type": NOMBRES[valores.shape[1]], "componentType": CODIGOS[valores.dtype]}
        if normalizado:
            lector["normalized"] = True
        self.trozos.append(b"")
        self.json["bufferViews"].append({"buffer": 0})
        self.json["accessors"].append(lector)
        self._escribir(len(self.json["accessors"]) - 1, len(self.trozos) - 1, valores)
        return len(self.json["accessors"]) - 1

    def _escribir(self, lector, vista, valores):
        # Cada vértice empieza en un múltiplo de cuatro bytes.
        sobra = -valores.shape[1] * valores.itemsize % 4 // valores.itemsize
        valores = np.pad(valores, ((0, 0), (0, sobra)))
        self.trozos[vista] = valores.tobytes()
        self.json["accessors"][lector]["bufferView"] = vista
        if valores.dtype != np.float32 or valores.shape[1] < 16:
            self.json["bufferViews"][vista].update(byteStride=valores.shape[1] * valores.itemsize, target=34962)

    def compactar(self, atributos=("NORMAL", "TEXCOORD_0")):
        """Guarda las normales en 8 bits y el lugar en la textura en 16: se ve igual y cada vértice ocupa un tercio menos.

        Donde la textura se repite, su lugar pasa de uno: ahí solo se pueden compactar las normales. Las posiciones siguen en metros, como pide el contrato.
        """
        primitivas = [p["attributes"] for malla in self.json["meshes"] for p in malla["primitives"]]
        for atributo, tipo, tope in (("NORMAL", np.int8, 127), ("TEXCOORD_0", np.uint16, 65535)):
            for i in {a[atributo] for a in primitivas if atributo in a and atributo in atributos}:
                valores, menor = self.leer(i), -1 if tope == 127 else 0
                if valores.min() < menor - 1e-3 or valores.max() > 1 + 1e-3:
                    raise SystemExit(f"{atributo} se sale de lo que admite el formato compacto")
                valores = np.clip(valores, menor, 1)
                lector = self.json["accessors"][i]
                lector.update(componentType=CODIGOS[np.dtype(tipo)], normalized=True)
                lector.pop("min", None), lector.pop("max", None)
                self._escribir(i, lector["bufferView"], np.round(valores * tope).astype(tipo))
        for clave in ("extensionsUsed", "extensionsRequired"):
            self.json[clave] = sorted({*self.json.get(clave, []), CUANTIZADO})

    def guardar(self, ruta):
        for imagen in self.json.get("images", []):
            if imagen["mimeType"] == "image/png":
                self.trozos[imagen["bufferView"]] = _sin_metadatos(self.trozos[imagen["bufferView"]])
        binario = bytearray()
        for vista, trozo in zip(self.json["bufferViews"], self.trozos):
            vista.update(byteOffset=len(binario), byteLength=len(trozo))
            binario += trozo + bytes(-len(trozo) % 4)
        self.json["buffers"][0]["byteLength"] = len(binario)
        texto = json.dumps(self.json, separators=(",", ":")).encode()
        texto += b" " * (-len(texto) % 4)
        bloques = b"".join(
            len(bloque).to_bytes(4, "little") + tipo + bloque
            for tipo, bloque in ((b"JSON", texto), (b"BIN\0", bytes(binario)))
        )
        cabecera = b"glTF" + (2).to_bytes(4, "little") + (12 + len(bloques)).to_bytes(4, "little")
        ruta.write_bytes(cabecera + bloques)


def _sin_metadatos(png):
    """Las imágenes que Blender vuelve a guardar llevan un bloque EXIF con la resolución: el contrato no lo admite."""
    limpio, i = png[:8], 8
    while i < len(png):
        fin = i + 12 + int.from_bytes(png[i : i + 4], "big")
        if png[i + 4 : i + 8] not in (b"eXIf", b"tEXt", b"iTXt", b"zTXt", b"tIME"):
            limpio += png[i:fin]
        i = fin
    return limpio
