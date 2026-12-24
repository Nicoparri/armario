import type { Puesto } from '@/catalog/vestir';
import { enUnaLinea, recortar } from '@/utils/texto';
import { base, enTransaccion } from './base';
import { claveDe } from './etiquetas';
import type { ArchivoPortada } from './portadas';

export type Outfit = {
  id: string;
  nombre: string;
  /** Fechas ISO. Marcarlo como favorito o etiquetarlo es ordenarlo: no cuenta como actualizarlo. */
  creado: string;
  actualizado: string;
  articulos: Puesto;
  favorito: boolean;
  /** En el orden en que se pusieron. Sus reglas están en `etiquetas.ts`. */
  etiquetas: string[];
  /** Ambiente en el que se guardó; `null`, el que haya puesto. */
  ambiente: string | null;
};

/** Lo que se ve aquí puede haberse borrado en otra pestaña. Su mensaje ya se puede mostrar. */
export class OutfitBorrado extends Error {
  constructor(mensaje = 'Este outfit ya no existe: se ha borrado en otra pestaña.') {
    super(mensaje);
  }
}

export const LARGO_NOMBRE = 40;

export const limpiarNombre = (nombre: string) => enUnaLinea(nombre, LARGO_NOMBRE);

/**
 * «Paseo (copia)» y, si ya hay uno, «Paseo (copia 2)». Duplicar una copia da la siguiente, no una
 * copia de la copia. El nombre se recorta para que quepa el final.
 */
export function nombreDuplicado(nombre: string, usados: readonly string[]): string {
  const original = nombre.replace(/ \(copia(?: \d+)?\)$/, '');
  for (let numero = 1; ; numero++) {
    const final = numero === 1 ? ' (copia)' : ` (copia ${numero})`;
    const propuesto = recortar(original, LARGO_NOMBRE - final.length) + final;
    if (!usados.includes(propuesto)) return propuesto;
  }
}

/** Los favoritos, delante. En cada grupo, del más nuevo al más antiguo. */
export const ordenar = (outfits: readonly Outfit[]) =>
  outfits.toSorted(
    (a, b) => Number(b.favorito) - Number(a.favorito) || b.creado.localeCompare(a.creado),
  );

export type FiltroOutfits = { favoritos: boolean; etiquetas: string[] };

export const SIN_FILTRO: FiltroOutfits = { favoritos: false, etiquetas: [] };

/** Los que cumplen todo lo elegido: con varias etiquetas, los que las llevan todas. */
export function filtrarOutfits(outfits: readonly Outfit[], filtro: FiltroOutfits): Outfit[] {
  const elegidas = filtro.etiquetas.map(claveDe);
  return outfits.filter(({ favorito, etiquetas }) => {
    const propias = etiquetas.map(claveDe);
    return (favorito || !filtro.favoritos) && elegidas.every((clave) => propias.includes(clave));
  });
}

export async function leerOutfits(): Promise<Outfit[]> {
  return ordenar(await (await base()).getAll('outfits'));
}

export async function guardarOutfit(outfit: Outfit): Promise<void> {
  await (await base()).put('outfits', outfit);
}

/** Un campo con `undefined` se deja como estaba: guardado así, la copia no se podría restaurar. */
const sinVacios = (cambios: Partial<Outfit>): Partial<Outfit> =>
  Object.fromEntries(Object.entries(cambios).filter(([, valor]) => valor !== undefined));

/** `undefined` si ya no existe: no se vuelve a crear. */
export const cambiarOutfit = (id: string, cambios: Partial<Outfit>): Promise<Outfit | undefined> =>
  enTransaccion(['outfits'], async (tx) => {
    const outfits = tx.objectStore('outfits');
    const anterior = await outfits.get(id);
    const outfit = anterior && { ...anterior, ...sinVacios(cambios) };
    if (outfit) await outfits.put(outfit);
    return outfit;
  });

/**
 * `undefined` si el original ya no existe. Como lleva la misma ropa, sirve también su portada, pero
 * no si la eligió el usuario: esa no caduca, y seguiría ahí después de cambiar la copia.
 */
export const duplicarOutfit = (
  id: string,
): Promise<{ outfit: Outfit; portada?: ArchivoPortada } | undefined> =>
  enTransaccion(['outfits', 'portadas'], async (tx) => {
    const outfits = await tx.objectStore('outfits').getAll();
    const original = outfits.find((otro) => otro.id === id);
    if (!original) return undefined;
    const nombre = nombreDuplicado(
      original.nombre,
      outfits.map((otro) => otro.nombre),
    );
    const ahora = new Date().toISOString();
    const nuevo = { id: crypto.randomUUID(), nombre, creado: ahora, actualizado: ahora };
    const outfit = { ...original, ...nuevo, favorito: false };
    await tx.objectStore('outfits').put(outfit);

    const portada = await tx.objectStore('portadas').get(id);
    if (!portada || portada.propia) return { outfit };
    await tx.objectStore('portadas').put(portada, outfit.id);
    return { outfit, portada };
  });

/** Con su portada. */
export const borrarOutfit = (id: string): Promise<void> =>
  enTransaccion(['outfits', 'portadas'], async (tx) => {
    await tx.objectStore('outfits').delete(id);
    await tx.objectStore('portadas').delete(id);
  });
