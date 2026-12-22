import type { Puesto } from '@/catalog/vestir';
import { base } from './base';

/** Lo que lleva puesto el avatar y el outfit guardado del que viene. */
export type Sesion = { puesto: Puesto; outfitId: string | null };

const CLAVE = 'actual';

export async function leerSesion(): Promise<Sesion | undefined> {
  return (await base()).get('sesion', CLAVE);
}

export async function guardarSesion(sesion: Sesion): Promise<void> {
  await (await base()).put('sesion', sesion, CLAVE);
}
