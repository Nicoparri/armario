import { huecoDe } from '@/catalog/vestir';
import type { Articulo, Color, Hueco } from '@/catalog/tipos';
import { oklch } from './color';

/**
 * El papel de fondo toma el tono de lo que llevas puesto. Todos los tonos comparten claridad e
 * intensidad (OKLCH), así que cualquier prenda se ve igual de bien sobre cualquiera de ellos.
 */
export const MATIZ: Partial<Record<Color, number>> = {
  beige: 80,
  marron: 60,
  rojo: 15,
  naranja: 50,
  amarillo: 98,
  verde: 150,
  azul: 258,
  morado: 318,
  rosa: 355,
};

const MATIZ_NEUTRO = 265;

type Capa = { claridad: number; intensidad: number };
const CAPAS: Record<'claro' | 'oscuro', { centro: Capa; borde: Capa; ficha: Capa }> = {
  claro: {
    centro: { claridad: 0.965, intensidad: 0.014 },
    borde: { claridad: 0.865, intensidad: 0.036 },
    ficha: { claridad: 0.88, intensidad: 0.045 },
  },
  oscuro: {
    centro: { claridad: 0.62, intensidad: 0.03 },
    borde: { claridad: 0.3, intensidad: 0.028 },
    ficha: { claridad: 0.8, intensidad: 0.05 },
  },
};

export type Papel = { centro: string; borde: string; ficha: string };

export function crearPapel(tono: Color | null, oscuro: boolean): Papel {
  const capas = CAPAS[oscuro ? 'oscuro' : 'claro'];
  const matiz = tono ? MATIZ[tono] : undefined;
  const pintar = ({ claridad, intensidad }: Capa) =>
    oklch(claridad, matiz === undefined ? intensidad * 0.2 : intensidad, matiz ?? MATIZ_NEUTRO);
  return {
    centro: pintar(capas.centro),
    borde: pintar(capas.borde),
    ficha: pintar(capas.ficha),
  };
}

/** Primero lo que más se ve. */
const PRIORIDAD: Hueco[] = ['exterior', 'cuerpo', 'superior', 'inferior', 'calzado'];

/** El primer color con tono de la prenda que más se ve; `null` si todo es negro, gris o blanco. */
export function tonoDe(articulos: readonly Articulo[]): Color | null {
  const colores = PRIORIDAD.flatMap(
    (hueco) => articulos.find((articulo) => huecoDe(articulo) === hueco)?.colors ?? [],
  );
  return colores.find((color) => MATIZ[color] !== undefined) ?? null;
}
