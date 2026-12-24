import type { Outfit } from './outfits';

/** Outfit mínimo para los tests. */
export const outfit = (id: string, resto: Partial<Outfit> = {}): Outfit => ({
  id,
  nombre: id,
  creado: '2026-01-01T10:00:00.000Z',
  actualizado: '2026-01-01T10:00:00.000Z',
  articulos: { superior: 'sudadera-nike-just-do-it' },
  favorito: false,
  etiquetas: [],
  ambiente: null,
  ...resto,
});
