import datos from './catalog.json';
import type { Articulo } from './tipos';

/** Solo lectura. Lo comprueba `validar-catalogo.test.ts`. */
export const CATALOGO: readonly Articulo[] = datos as Articulo[];

const porId = new Map(CATALOGO.map((articulo) => [articulo.id, articulo]));

export const buscarArticulo = (id: string): Articulo | undefined => porId.get(id);
