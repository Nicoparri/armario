import { Box3, Group, MeshStandardMaterial, type Object3D } from 'three';

import type { Hueco } from '@/catalog/tipos';
import { rutaPublica } from '@/utils/ruta-publica';
import { cargarModelo, materialesDe } from './modelos';

export const MANIQUI = rutaPublica('models/maniqui.glb');

/** Los accesorios se modelan respecto a su ancla; la ropa y el calzado, respecto al maniquí. */
export const ANCLAS = {
  cabeza: 'anchor_gorra',
  cara: 'anchor_gafas',
  muneca_izq: 'anchor_muneca_izq',
  muneca_der: 'anchor_muneca_der',
} as const satisfies Partial<Record<Hueco, string>>;
type Ancla = (typeof ANCLAS)[keyof typeof ANCLAS];

type Pieza = { id: string; modelo: string; ancla?: Ancla; ocultos: string[] };

/** Todo lo que hay que mostrar, con direcciones de modelos: solo datos serializables. */
export type Avatar = {
  maniqui: string;
  cabeza: string | null;
  /** Nodos del cuerpo y de la cabeza tapados por la ropa. */
  ocultos: string[];
  piezas: Pieza[];
};

export type AvatarCargado = {
  avatar: Avatar;
  maniqui: Object3D;
  cabeza: Object3D | null;
  piezas: (Pieza & { escena: Object3D })[];
};

export const urlsDe = ({ maniqui, cabeza, piezas }: Avatar) =>
  new Set([maniqui, ...(cabeza ? [cabeza] : []), ...piezas.map(({ modelo }) => modelo)]);

/** Falla solo si no se puede abrir el maniquí. Lo demás se muestra sin la pieza y se indica. */
export async function cargarAvatar(avatar: Avatar) {
  const intentar = (url: string) => cargarModelo(url).catch(() => null);
  const [maniqui, cabeza, escenas] = await Promise.all([
    cargarModelo(avatar.maniqui),
    avatar.cabeza ? intentar(avatar.cabeza) : null,
    Promise.all(avatar.piezas.map(({ modelo }) => intentar(modelo))),
  ]);
  const piezas = avatar.piezas.flatMap((pieza, i) => {
    const escena = escenas[i];
    return escena ? [{ ...pieza, escena }] : [];
  });
  const fallos = avatar.piezas.filter((_, i) => !escenas[i]).map(({ id }) => id);
  if (avatar.cabeza && !cabeza) fallos.push('cabeza');
  const cargado: AvatarCargado = { avatar, maniqui, cabeza, piezas };
  return { cargado, fallos };
}

/** Decide cada nodo de nuevo: el modelo es compartido y no puede quedar rastro de lo anterior. */
function mostrar(escena: Object3D, ocultos: readonly string[]) {
  escena.traverse((nodo) => {
    if (nodo !== escena && nodo.name) nodo.visible = !ocultos.includes(nodo.name);
  });
}

/** Tono de la cabeza importada, o el del maniquí si no hay. Ver el contrato de modelos. */
function pintarPiel(maniqui: Object3D, tono: string | undefined) {
  for (const material of materialesDe(maniqui)) {
    if (material.name !== 'piel' || !(material instanceof MeshStandardMaterial)) continue;
    const { userData, color } = material;
    userData.colorOriginal ??= color.clone();
    if (tono) color.set(tono).multiplyScalar(1 / (userData.color_medio ?? 1));
    else color.copy(userData.colorOriginal);
  }
}

function colgar(escena: Object3D, ancla: Object3D | undefined): Object3D {
  if (!ancla) return escena;
  const percha = new Group();
  percha.position.copy(ancla.position);
  percha.quaternion.copy(ancla.quaternion);
  percha.scale.copy(ancla.scale);
  return percha.add(escena);
}

/** Junta las piezas cargadas en un grupo nuevo, listo para la escena. */
export function componer({ avatar, maniqui, cabeza, piezas }: AvatarCargado): Group {
  mostrar(maniqui, cabeza ? [...avatar.ocultos, 'cabeza'] : avatar.ocultos);
  pintarPiel(maniqui, cabeza?.getObjectByName('cabeza')?.userData.tono_piel);
  if (cabeza) mostrar(cabeza, avatar.ocultos);

  const figura = new Group().add(maniqui);
  if (cabeza) figura.add(cabeza);
  for (const { escena, ancla, ocultos } of piezas) {
    mostrar(escena, ocultos);
    // La cabeza importada trae sus anclas; las muñecas son siempre del maniquí.
    const sitio =
      ancla && (cabeza?.getObjectByName(ancla) ?? maniqui.getObjectByName(ancla));
    figura.add(colgar(escena, sitio));
  }
  return figura;
}

export type Apoyo = { suelo: number; pies: Box3[] };

/** Punto más bajo de lo visible y la huella de cada pie, calzado o no. */
export function medirApoyo(figura: Object3D): Apoyo {
  figura.updateMatrixWorld(true);
  const todo = new Box3();
  const pies = ['izq', 'der'].map((lado) => {
    const caja = new Box3();
    figura.traverseVisible((nodo) => {
      if (nodo.name === `pie_${lado}` || nodo.name === `calzado_${lado}`) caja.expandByObject(nodo);
    });
    return caja;
  });
  figura.traverseVisible((nodo) => {
    if (nodo.type === 'Mesh') todo.expandByObject(nodo);
  });
  return { suelo: todo.isEmpty() ? 0 : todo.min.y, pies: pies.filter((pie) => !pie.isEmpty()) };
}
