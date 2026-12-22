import { create } from 'zustand';

import type { Puesto } from '@/catalog/vestir';
import { pedirPersistencia } from '@/db/base';
import * as guardados from '@/db/outfits';
import type { Outfit } from '@/db/outfits';
import { useVestidor, vincularOutfit } from './vestidor';

/**
 * Copia en memoria de la base: primero se escribe allí y solo si va bien cambia aquí. Mientras no se
 * han `leidos`, que no haya ninguno no significa nada.
 */
export const useOutfits = create<{ outfits: Outfit[]; leidos: boolean }>(() => ({
  outfits: [],
  leidos: false,
}));

const cambiar = (outfits: Outfit[]) => useOutfits.setState({ outfits: guardados.ordenar(outfits) });
const actuales = () => useOutfits.getState().outfits;

/** Lo que se ve aquí puede haberse borrado en otra pestaña. Su mensaje está listo para mostrarse. */
export class OutfitBorrado extends Error {}

export async function cargarOutfits() {
  cambiar(await guardados.leerOutfits());
  useOutfits.setState({ leidos: true });
}

export async function crearOutfit(nombre: string, articulos: Puesto): Promise<void> {
  const ahora = new Date().toISOString();
  const outfit = { id: crypto.randomUUID(), nombre, creado: ahora, actualizado: ahora, articulos };
  await guardados.guardarOutfit(outfit);
  cambiar([...actuales(), outfit]);
  vincularOutfit(outfit.id);
  pedirPersistencia();
}

export async function cambiarOutfit(
  id: string,
  cambios: Partial<Pick<Outfit, 'nombre' | 'articulos'>>,
): Promise<void> {
  const actualizado = new Date().toISOString();
  const outfit = await guardados.cambiarOutfit(id, { ...cambios, actualizado });
  if (!outfit) throw new OutfitBorrado('Este outfit ya no existe: se ha borrado en otra pestaña.');
  cambiar(actuales().map((otro) => (otro.id === id ? outfit : otro)));
}

export async function eliminarOutfit(id: string): Promise<void> {
  await guardados.borrarOutfit(id);
  cambiar(actuales().filter((outfit) => outfit.id !== id));
  if (useVestidor.getState().outfitId === id) vincularOutfit(null);
}
