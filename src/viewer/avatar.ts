import type { Object3D } from 'three';

import type { Hueco } from '@/catalog/tipos';
import { articulosDe, capaDe, huecoDe, nodosOcultos, type Puesto } from '@/catalog/vestir';
import { rutaPublica } from '@/utils/ruta-publica';
import { matizar } from './matices';
import { cargarModelo, materialesDe } from './modelos';

export const MANIQUI = rutaPublica('models/maniqui.glb');

/** Los accesorios se modelan respecto a su ancla; la ropa y el calzado, respecto al maniquí. */
const ANCLAS = {
  cabeza: 'anchor_gorra',
  cara: 'anchor_gafas',
  muneca_izq: 'anchor_muneca_izq',
  muneca_der: 'anchor_muneca_der',
} as const satisfies Partial<Record<Hueco, string>>;
type Ancla = (typeof ANCLAS)[keyof typeof ANCLAS];

type Pieza = {
  id: string;
  hueco: Hueco;
  modelo: string;
  ancla?: Ancla;
  /** Cuántas capas de ropa hay hasta ella, contándola: la de más arriba tapa a las demás. */
  capa: number;
  ocultos: string[];
};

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

/** Lo que hay que cargar para ver al avatar con una ropa. `cabeza`, la dirección de la propia. */
export function describirAvatar(puesto: Puesto, cabeza: string | null): Avatar {
  const { articulos } = articulosDe(puesto);
  return {
    maniqui: MANIQUI,
    cabeza,
    ocultos: nodosOcultos(articulos),
    piezas: articulos.map((articulo) => {
      const hueco = huecoDe(articulo);
      return {
        id: articulo.id,
        hueco,
        modelo: rutaPublica(articulo.model),
        ancla: (ANCLAS as Partial<Record<Hueco, Ancla>>)[hueco],
        capa: capaDe(articulo),
        ocultos: nodosOcultos(articulos, articulo),
      };
    }),
  };
}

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
  // A la ropa no: unas zapatillas también pueden tener un material que se llame «piel».
  for (const modelo of [maniqui, cabeza]) if (modelo) materialesDe(modelo).forEach(matizar);
  const piezas = avatar.piezas.flatMap((pieza, i) => {
    const escena = escenas[i];
    return escena ? [{ ...pieza, escena }] : [];
  });
  const fallos = avatar.piezas.filter((_, i) => !escenas[i]).map(({ id }) => id);
  if (avatar.cabeza && !cabeza) fallos.push('cabeza');
  const cargado: AvatarCargado = { avatar, maniqui, cabeza, piezas };
  return { cargado, fallos };
}
