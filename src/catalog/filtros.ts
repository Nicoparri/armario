import {
  CATEGORIAS,
  COLORES,
  OCASIONES,
  TEMPORADAS,
  type Articulo,
  type Categoria,
  type Color,
  type Ocasion,
  type Temporada,
} from './tipos';

export type Filtros = {
  category: Categoria[];
  colors: Color[];
  seasons: Temporada[];
  occasions: Ocasion[];
};
export type Filtro = keyof Filtros;

export const SIN_FILTROS: Filtros = { category: [], colors: [], seasons: [], occasions: [] };

const nombresDe = (tabla: Record<string, { nombre: string }>) =>
  Object.fromEntries(Object.entries(tabla).map(([clave, { nombre }]) => [clave, nombre]));

/** Nombre de cada filtro y de sus opciones, en el orden en que se muestran. */
export const FILTROS: Record<Filtro, { nombre: string; opciones: Record<string, string> }> = {
  category: { nombre: 'Categoría', opciones: nombresDe(CATEGORIAS) },
  colors: { nombre: 'Color', opciones: nombresDe(COLORES) },
  seasons: { nombre: 'Temporada', opciones: TEMPORADAS },
  occasions: { nombre: 'Ocasión', opciones: OCASIONES },
};
export const NOMBRES_FILTRO = Object.keys(FILTROS) as Filtro[];

const valores = (articulo: Articulo, filtro: Filtro): string[] => [articulo[filtro]].flat();

/** Dentro de un filtro las opciones se suman; entre filtros se cruzan. */
export function filtrar(articulos: readonly Articulo[], filtros: Filtros): Articulo[] {
  return articulos.filter((articulo) =>
    NOMBRES_FILTRO.every((filtro) => {
      const elegidas: string[] = filtros[filtro];
      return !elegidas.length || valores(articulo, filtro).some((v) => elegidas.includes(v));
    }),
  );
}

/** Solo las opciones que tiene algún artículo: las demás nunca darían resultados. */
export function opcionesDe(articulos: readonly Articulo[], filtro: Filtro): string[] {
  const usadas = new Set(articulos.flatMap((articulo) => valores(articulo, filtro)));
  return Object.keys(FILTROS[filtro].opciones).filter((opcion) => usadas.has(opcion));
}

export function alternarOpcion(filtros: Filtros, filtro: Filtro, opcion: string): Filtros {
  const elegidas: string[] = filtros[filtro];
  const nuevas = elegidas.includes(opcion)
    ? elegidas.filter((otra) => otra !== opcion)
    : [...elegidas, opcion];
  return { ...filtros, [filtro]: nuevas };
}

export const hayFiltros = (filtros: Filtros) => NOMBRES_FILTRO.some((f) => filtros[f].length > 0);
