import { create } from 'zustand';

import type { Articulo } from '@/catalog/tipos';
import { alternar, articulosDe, sinRetirados, type Puesto } from '@/catalog/vestir';
import type { Outfit } from '@/db/outfits';
import { guardarSesion, leerSesion, type Sesion } from '@/db/sesion';
import { avisar, cerrarAviso, useAvisos } from './avisos';

export const useVestidor = create<Sesion>(() => ({ puesto: {}, outfitId: null }));

const { getState: leer, setState: cambiar } = useVestidor;

export const hayRopa = (puesto: Puesto) => Object.keys(puesto).length > 0;

/** Sin ropa se deja de editar el outfit abierto. */
const vestir = (puesto: Puesto) =>
  cambiar(hayRopa(puesto) ? { puesto } : { puesto, outfitId: null });

/** Pone o quita. */
export const tocar = (articulo: Articulo) => vestir(alternar(leer().puesto, articulo));

export const quitar = (ids: readonly string[]) =>
  vestir(Object.fromEntries(Object.entries(leer().puesto).filter(([, id]) => !ids.includes(id))));

export const quitarTodo = () => vestir({});

let oferta: { id: number; anterior: Sesion } | undefined;

/**
 * Ofrece volver a lo que llevaba antes. La oferta se retira en cuanto se cambia de ropa por otra
 * vía: volver borraría lo nuevo.
 */
export function ofrecerVolver(anterior: Sesion, texto: string, accion: string) {
  const id = avisar(texto, { texto: accion, alPulsar: () => cambiar(anterior) });
  oferta = { id, anterior };
  const dejar = useVestidor.subscribe(() => {
    dejar();
    cerrarAviso(id);
  });
}

/** Lo que se puede recuperar, mientras se ofrece. */
export const ofrecido = () =>
  oferta?.id === useAvisos.getState().aviso?.id ? oferta?.anterior : undefined;

/** Devuelve cuántos artículos del outfit ya no están en el catálogo. */
export function abrirOutfit({ id, articulos }: Outfit): number {
  cambiar({ puesto: sinRetirados(articulos), outfitId: id });
  return articulosDe(articulos).faltan;
}

export const vincularOutfit = (outfitId: string | null) => cambiar({ outfitId });

let dejarDeGuardar = () => {};

/**
 * Recupera lo que llevaba puesto y, desde ese momento, guarda cada cambio: si no se ha podido leer,
 * guardar lo borraría. Si no se puede guardar, avisa solo la primera vez: la app sigue funcionando y
 * repetirlo en cada toque molesta.
 */
export async function iniciarVestidor(alFallar: () => void) {
  let avisado = false;
  const fallar = () => {
    if (!avisado) alFallar();
    avisado = true;
  };
  const guardar = ({ puesto, outfitId }: Sesion) => {
    guardarSesion({ puesto, outfitId }).catch(fallar);
  };
  const sesion = await leerSesion();
  dejarDeGuardar();
  dejarDeGuardar = useVestidor.subscribe(guardar);
  // Lo que se haya puesto mientras no se podía leer es lo más reciente.
  if (hayRopa(leer().puesto)) guardar(leer());
  else if (sesion) cambiar({ puesto: sinRetirados(sesion.puesto), outfitId: sesion.outfitId });
}
