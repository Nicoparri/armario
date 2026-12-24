import { create } from 'zustand';

import type { Hueco } from '@/catalog/tipos';
import type { Puesto } from '@/catalog/vestir';
import { platoActual } from '@/viewer/en-escena';
import type { Pose } from '@/viewer/movimiento/posturas';
import { SIN_MARGENES, type Margenes } from '@/viewer/orbita';

/** Lo que se ve además de la ropa. No se guarda: al abrir la app se empieza por el avatar entero. */
type Escena = {
  /** Parte del avatar que se está mirando de cerca. */
  hueco: Hueco | null;
  /** Solo para las fotos; `null`, se mueve a su aire. */
  pose: Pose | null;
  /** Dos outfits lado a lado, en lugar de lo que lleva puesto. */
  comparados: readonly [Puesto, Puesto] | null;
  /** Lo que tapa la interfaz por cada lado: el avatar se centra en lo que queda libre. */
  margenes: Margenes;
  /** Prendas que van por el aire, de la percha al cuerpo: hasta que llegan no se ven puestas. */
  volando: number;
};

export const useEscena = create<Escena>(() => ({
  hueco: null,
  pose: null,
  comparados: null,
  margenes: SIN_MARGENES,
  volando: 0,
}));

/** Acerca la cámara a una parte, aunque ya fuera la elegida: puede haberse movido a mano. */
export function mirar(hueco: Hueco | null) {
  useEscena.setState({ hueco });
  platoActual()?.mirar(hueco);
}

/** Si se estaba mirando una parte, vuelve al avatar entero. Lo que se haya acercado a mano se queda. */
export function dejarDeMirar() {
  if (useEscena.getState().hueco) mirar(null);
}

export const tapar = (cambios: Partial<Margenes>) =>
  useEscena.setState(({ margenes }) => ({ margenes: { ...margenes, ...cambios } }));
