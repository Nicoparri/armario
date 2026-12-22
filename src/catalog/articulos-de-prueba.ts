import type { Articulo, Categoria } from './tipos';

/** Artículo mínimo para los tests. */
export const articulo = (
  id: string,
  category: Categoria,
  resto: Partial<Articulo> = {},
): Articulo => ({
  id,
  name: id,
  category,
  colors: ['negro'],
  seasons: ['verano'],
  occasions: ['casual'],
  model: `models/prendas/${id}.glb`,
  thumb: `thumbs/${id}.webp`,
  hides: [],
  addedIn: '1.0.0',
  ...resto,
});
