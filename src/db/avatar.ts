import { validarCabeza } from '@/viewer/validar-glb';
import { base } from './base';

export type ArchivoCabeza = { nombre: string; datos: ArrayBuffer };

export const CLAVE_CABEZA = 'cabeza';

/** La versión 0.1 admitía cualquier modelo: uno que no sea una cabeza es como si no estuviera. */
export async function leerCabeza(): Promise<ArchivoCabeza | undefined> {
  const archivo = await (await base()).get('avatar', CLAVE_CABEZA);
  return archivo && !validarCabeza(archivo.datos) ? archivo : undefined;
}

export async function guardarCabeza(archivo: ArchivoCabeza): Promise<void> {
  await (await base()).put('avatar', archivo, CLAVE_CABEZA);
}

export async function borrarCabeza(): Promise<void> {
  await (await base()).delete('avatar', CLAVE_CABEZA);
}
