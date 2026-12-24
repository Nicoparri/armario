import {
  Bone,
  BoxGeometry,
  Group,
  Matrix4,
  Mesh,
  MeshStandardMaterial,
  Skeleton,
  SkinnedMesh,
  Vector3,
} from 'three';

import { DEDOS, HUESOS, nodoDe, type Hueso } from './movimiento/huesos';

type Sitio = readonly [padre: string, x: number, y: number, z: number];

/** Un cuerpo inventado, con medidas redondas. */
const CENTRO: Record<string, Sitio> = {
  raiz: ['', 0, 0, 0],
  cadera: ['raiz', 0, 0.95, 0],
  columna_1: ['cadera', 0, 1.03, -0.02],
  columna_2: ['columna_1', 0, 1.09, -0.02],
  columna_3: ['columna_2', 0, 1.15, -0.02],
  pecho: ['columna_3', 0, 1.28, -0.02],
  vientre: ['columna_1', 0, 1.03, -0.02],
  cuello: ['columna_3', 0, 1.5, 0.01],
  cabeza: ['cuello', 0, 1.6, 0.04],
};
/** El lado izquierdo; el derecho es su reflejo. */
const IZQUIERDA: Record<string, Sitio> = {
  clavicula: ['columna_3', 0.02, 1.42, 0.02],
  brazo: ['clavicula', 0.2, 1.4, 0.02],
  antebrazo: ['brazo', 0.25, 1.13, 0.01],
  mano: ['antebrazo', 0.29, 0.88, 0.07],
  muslo: ['cadera', 0.1, 0.93, 0],
  pierna: ['muslo', 0.11, 0.5, 0],
  pie: ['pierna', 0.12, 0.07, 0],
  punta: ['pie', 0.12, 0.03, 0.13],
};
DEDOS.forEach((dedo, i) => {
  const z = 0.13 - 0.022 * i;
  IZQUIERDA[`${dedo}_1`] = ['mano', 0.29, 0.8, z];
  IZQUIERDA[`${dedo}_2`] = [`${dedo}_1`, 0.285, 0.76, z];
  IZQUIERDA[`${dedo}_3`] = [`${dedo}_2`, 0.27, 0.735, z];
});

function sitioDe(hueso: Hueso) {
  if (hueso in CENTRO) return { sitio: CENTRO[hueso], lado: '', signo: 1 };
  const [, nombre, lado] = /^(.+)(_izq|_der)$/.exec(hueso)!;
  return { sitio: IZQUIERDA[nombre], lado, signo: lado === '_izq' ? 1 : -1 };
}

function lugarDe(hueso: Hueso): Vector3 {
  const { sitio, signo } = sitioDe(hueso);
  return new Vector3(sitio[1] * signo, sitio[2], sitio[3]);
}

function crearHuesos(): Bone[] {
  const huesos = new Map<string, Bone>();
  for (const hueso of HUESOS) {
    const nodo = new Bone();
    nodo.name = nodoDe(hueso);
    nodo.position.copy(lugarDe(hueso));
    const { sitio, lado } = sitioDe(hueso);
    if (sitio[0]) {
      const padre = (sitio[0] in CENTRO ? sitio[0] : sitio[0] + lado) as Hueso;
      nodo.position.sub(lugarDe(padre));
      huesos.get(padre)!.add(nodo);
    }
    huesos.set(hueso, nodo);
  }
  return [...huesos.values()];
}

/** Una caja a esa altura, con los vértices ya en su sitio, como en los modelos. */
const caja = (y: number) => new BoxGeometry(0.1, 0.1, 0.3).translate(0, y, 0);

/** De las que siguen a los huesos. */
export function pieza(nombre: string, y = 1, material = new MeshStandardMaterial()) {
  const nodo = new SkinnedMesh(caja(y), material);
  nodo.name = nombre;
  return nodo;
}

export function piezaRigida(nombre: string, y = 1, material = new MeshStandardMaterial()) {
  const nodo = new Mesh(caja(y), material);
  nodo.name = nombre;
  return nodo;
}

export function ancla(nombre: string, y: number, escala = 1) {
  const nodo = new Group();
  nodo.name = nombre;
  nodo.position.set(0, y, 0);
  nodo.scale.setScalar(escala);
  return nodo;
}

/** Junta unas piezas con los huesos, como las deja `GLTFLoader`. */
export function crearModelo(...piezas: (Mesh | Group)[]): Group {
  const huesos = crearHuesos();
  const modelo = new Group().add(huesos[0], ...piezas);
  modelo.updateMatrixWorld(true);
  const armazon = new Skeleton(huesos);
  for (const suya of piezas) {
    if (suya instanceof SkinnedMesh) suya.bind(armazon, new Matrix4());
  }
  return modelo;
}
