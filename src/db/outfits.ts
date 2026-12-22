import type { Puesto } from '@/catalog/vestir';
import { base } from './base';

export type Outfit = {
  id: string;
  nombre: string;
  /** Fechas ISO. */
  creado: string;
  actualizado: string;
  articulos: Puesto;
};

export const LARGO_NOMBRE = 40;

export const limpiarNombre = (nombre: string) =>
  nombre.replace(/\s+/g, ' ').trim().slice(0, LARGO_NOMBRE).trim();

/** Del más nuevo al más antiguo. */
export const ordenar = (outfits: readonly Outfit[]) =>
  outfits.toSorted((a, b) => b.creado.localeCompare(a.creado));

export async function leerOutfits(): Promise<Outfit[]> {
  return ordenar(await (await base()).getAll('outfits'));
}

export async function guardarOutfit(outfit: Outfit): Promise<void> {
  await (await base()).put('outfits', outfit);
}

/** Lee y escribe en la misma transacción. `undefined` si ya no existe: no se vuelve a crear. */
export async function cambiarOutfit(
  id: string,
  cambios: Partial<Outfit>,
): Promise<Outfit | undefined> {
  const tx = (await base()).transaction('outfits', 'readwrite');
  const anterior = await tx.store.get(id);
  const outfit = anterior && { ...anterior, ...cambios };
  if (outfit) await tx.store.put(outfit);
  await tx.done;
  return outfit;
}

export async function borrarOutfit(id: string): Promise<void> {
  await (await base()).delete('outfits', id);
}
