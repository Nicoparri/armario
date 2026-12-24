import { enUnaLinea } from '@/utils/texto';
import type { Outfit } from './outfits';

export const LARGO_ETIQUETA = 20;
export const MAXIMO_ETIQUETAS = 6;

/**
 * Dos etiquetas son la misma si coinciden aquí: «Día», «dia» y «DÍA». La ñ no es una n con tilde,
 * sino otra letra: «moño» y «mono» son dos etiquetas.
 */
export const claveDe = (etiqueta: string) =>
  etiqueta
    .toLowerCase()
    .normalize('NFD')
    .replace(/n\u0303/g, 'ñ')
    .replace(/[\u0300-\u036f]/g, '');

const buscar = (etiquetas: readonly string[], etiqueta: string) =>
  etiquetas.find((otra) => claveDe(otra) === claveDe(etiqueta));

export const limpiarEtiqueta = (etiqueta: string) => enUnaLinea(etiqueta, LARGO_ETIQUETA);

/**
 * La lista con la nueva al final, escrita como en `enUso` si ya está allí. Si ya la tenía, no
 * queda nada al limpiarla o no caben más, devuelve la misma lista.
 */
export function anadirEtiqueta(
  etiquetas: string[],
  nueva: string,
  enUso: readonly string[] = [],
): string[] {
  const limpia = limpiarEtiqueta(nueva);
  if (!limpia || etiquetas.length >= MAXIMO_ETIQUETAS || buscar(etiquetas, limpia))
    return etiquetas;
  return [...etiquetas, buscar(enUso, limpia) ?? limpia];
}

/** La lista que quedaría al añadirlas una a una. */
export const limpiarEtiquetas = (etiquetas: readonly string[], enUso?: readonly string[]) =>
  etiquetas.reduce<string[]>((lista, etiqueta) => anadirEtiqueta(lista, etiqueta, enUso), []);

/**
 * Las de todos los outfits, de la más usada a la menos y, si empatan, por orden alfabético. Cada
 * una sale como se escribió la primera vez: en el outfit más antiguo que la lleva.
 */
export function etiquetasPorUso(
  outfits: readonly Pick<Outfit, 'creado' | 'etiquetas'>[],
): string[] {
  const usos = new Map<string, { etiqueta: string; veces: number }>();
  for (const { etiquetas } of outfits.toSorted((a, b) => a.creado.localeCompare(b.creado))) {
    for (const etiqueta of etiquetas) {
      const clave = claveDe(etiqueta);
      const uso = usos.get(clave) ?? { etiqueta, veces: 0 };
      usos.set(clave, { ...uso, veces: uso.veces + 1 });
    }
  }
  return [...usos.values()]
    .sort((a, b) => b.veces - a.veces || a.etiqueta.localeCompare(b.etiqueta, 'es'))
    .map(({ etiqueta }) => etiqueta);
}
