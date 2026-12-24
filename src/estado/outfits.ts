import { create } from 'zustand';

import type { Puesto } from '@/catalog/vestir';
import { pedirPersistencia } from '@/db/base';
import { etiquetasPorUso, limpiarEtiquetas } from '@/db/etiquetas';
import * as guardados from '@/db/outfits';
import { OutfitBorrado, type Outfit } from '@/db/outfits';
import { mostrarPortada, olvidarPortada } from './portadas';
import { useVestidor, vincularOutfit } from './vestidor';

export { OutfitBorrado };

type Detalles = Pick<Outfit, 'favorito' | 'etiquetas' | 'ambiente'>;
type Estado = { outfits: Outfit[]; leidos: boolean };

/**
 * Copia en memoria de la base: primero se escribe allí y solo si va bien cambia aquí. Mientras no
 * estén `leidos`, que no haya ninguno no significa nada.
 */
export const useOutfits = create<Estado>(() => ({ outfits: [], leidos: false }));

const cambiar = (outfits: Outfit[]) => useOutfits.setState({ outfits: guardados.ordenar(outfits) });
const actuales = () => useOutfits.getState().outfits;

/**
 * Todas las etiquetas, de la más usada a la menos. Un componente le pasa los outfits de
 * `useOutfits`, pero no dentro del selector: da una lista nueva cada vez y se repintaría sin fin.
 */
export const etiquetasEnUso = (outfits: readonly Outfit[] = actuales()) => etiquetasPorUso(outfits);

/** Las de un outfit, escritas igual que en los demás. */
const unificar = (etiquetas: readonly string[], id?: string) =>
  limpiarEtiquetas(etiquetas, etiquetasPorUso(actuales().filter((otro) => otro.id !== id)));

export async function cargarOutfits() {
  cambiar(await guardados.leerOutfits());
  useOutfits.setState({ leidos: true });
}

export async function crearOutfit(
  nombre: string,
  articulos: Puesto,
  { favorito = false, etiquetas = [], ambiente = null }: Partial<Detalles> = {},
): Promise<void> {
  const ahora = new Date().toISOString();
  const outfit: Outfit = {
    id: crypto.randomUUID(),
    nombre,
    creado: ahora,
    actualizado: ahora,
    articulos,
    favorito,
    etiquetas: unificar(etiquetas),
    ambiente,
  };
  await guardados.guardarOutfit(outfit);
  cambiar([...actuales(), outfit]);
  vincularOutfit(outfit.id);
  pedirPersistencia();
}

/** Marcarlo como favorito o etiquetarlo no cambia la fecha: ver el tipo `Outfit`. */
export async function cambiarOutfit(
  id: string,
  cambios: Partial<Pick<Outfit, 'nombre' | 'articulos'> & Detalles>,
): Promise<void> {
  const { nombre, articulos, ambiente, etiquetas } = cambios;
  const esOtro = [nombre, articulos, ambiente].some((valor) => valor !== undefined);
  const outfit = await guardados.cambiarOutfit(id, {
    ...cambios,
    etiquetas: etiquetas && unificar(etiquetas, id),
    actualizado: esOtro ? new Date().toISOString() : undefined,
  });
  if (!outfit) throw new OutfitBorrado();
  cambiar(actuales().map((otro) => (otro.id === id ? outfit : otro)));
}

/** Al revés de como se ve aquí: si ya se había marcado en otra pestaña, no lo desmarca. */
export const alternarFavorito = (id: string): Promise<void> =>
  cambiarOutfit(id, { favorito: !actuales().find((outfit) => outfit.id === id)?.favorito });

/** Devuelve el nuevo. Lo que se lleva puesto sigue siendo del original. */
export async function duplicarOutfit(id: string): Promise<Outfit> {
  const copia = await guardados.duplicarOutfit(id);
  if (!copia) throw new OutfitBorrado();
  if (copia.portada) mostrarPortada(copia.outfit.id, copia.portada);
  cambiar([...actuales(), copia.outfit]);
  return copia.outfit;
}

export async function eliminarOutfit(id: string): Promise<void> {
  await guardados.borrarOutfit(id);
  cambiar(actuales().filter((outfit) => outfit.id !== id));
  olvidarPortada(id);
  if (useVestidor.getState().outfitId === id) vincularOutfit(null);
}
