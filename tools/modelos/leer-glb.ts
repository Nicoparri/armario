import { readFileSync } from 'node:fs';

type Vector = [number, number, number];
type Nodo = {
  name: string;
  mesh?: number;
  translation?: Vector;
  rotation?: number[];
  scale?: Vector;
  matrix?: number[];
  extras?: Record<string, unknown>;
  children?: number[];
};
type Gltf = {
  nodes: Nodo[];
  meshes: { primitives: { attributes: Record<string, number>; indices: number; material: number }[] }[];
  accessors: { count: number; min?: Vector; max?: Vector }[];
  materials?: {
    name: string;
    extras?: Record<string, unknown>;
    pbrMetallicRoughness?: { baseColorFactor?: number[]; baseColorTexture?: unknown };
  }[];
};

export type Caja = { min: Vector; max: Vector };

export function leerGlb(ruta: string) {
  const archivo = readFileSync(ruta);
  const json = archivo.subarray(20, 20 + archivo.readUInt32LE(12)).toString('utf8');
  const gltf = JSON.parse(json) as Gltf;

  const nodo = (nombre: string) => gltf.nodes.find(({ name }) => name === nombre);

  /** Caja de un nodo con malla, en metros. Supone que no tiene transformaciones. */
  function caja(nombre: string): Caja {
    const malla = nodo(nombre)?.mesh;
    if (malla === undefined) throw new Error(`Falta la malla ${nombre}`);
    const cajas = gltf.meshes[malla].primitives.map((p) => gltf.accessors[p.attributes.POSITION]);
    const extremo = (lado: 'min' | 'max', eje: number) =>
      Math[lado](...cajas.map((c) => c[lado]![eje]));
    return {
      min: [extremo('min', 0), extremo('min', 1), extremo('min', 2)],
      max: [extremo('max', 0), extremo('max', 1), extremo('max', 2)],
    };
  }

  const triangulos = gltf.meshes
    .flatMap((malla) => malla.primitives)
    .reduce((suma, p) => suma + gltf.accessors[p.indices].count / 3, 0);

  return { gltf, json, bytes: archivo.length, nodo, caja, triangulos };
}
