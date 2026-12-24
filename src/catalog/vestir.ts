import { buscarArticulo } from './catalogo';
import { CATEGORIAS, HUECOS, type Articulo, type Hueco } from './tipos';

/** Identificador del artículo que ocupa cada hueco. */
export type Puesto = Partial<Record<Hueco, string>>;

/** Uno de cuerpo entero ocupa también el superior y el inferior. */
const INCOMPATIBLES: Partial<Record<Hueco, Hueco[]>> = {
  cuerpo: ['superior', 'inferior'],
  superior: ['cuerpo'],
  inferior: ['cuerpo'],
};

export const huecoDe = ({ category }: Articulo): Hueco => CATEGORIAS[category].hueco;

/** Qué va por encima de qué: la piel es la 0. */
const CAPAS: Partial<Record<Hueco, number>> = {
  calzado: 1,
  inferior: 1,
  cuerpo: 2,
  superior: 2,
  exterior: 3,
};

export const capaDe = (articulo: Articulo) => CAPAS[huecoDe(articulo)] ?? 0;

export const estaPuesto = (puesto: Puesto, articulo: Articulo) =>
  puesto[huecoDe(articulo)] === articulo.id;

/** Pone el artículo en su hueco, o lo quita si ya estaba puesto. */
export function alternar(puesto: Puesto, articulo: Articulo): Puesto {
  const hueco = huecoDe(articulo);
  const sobran = estaPuesto(puesto, articulo) ? [hueco] : (INCOMPATIBLES[hueco] ?? []);
  const siguiente = { ...puesto, [hueco]: articulo.id };
  for (const otro of sobran) delete siguiente[otro];
  return siguiente;
}

/** Artículos puestos que siguen en el catálogo, y cuántos ya no están. */
export function articulosDe(
  puesto: Puesto,
  buscar: (id: string) => Articulo | undefined = buscarArticulo,
) {
  const ids = HUECOS.flatMap((hueco) => puesto[hueco] ?? []);
  const articulos = ids.flatMap((id) => buscar(id) ?? []);
  return { articulos, faltan: ids.length - articulos.length };
}

/** Deja solo lo que se puede poner: un artículo retirado no ocupa hueco. */
export function sinRetirados(puesto: Puesto, buscar?: (id: string) => Articulo | undefined): Puesto {
  const { articulos } = articulosDe(puesto, buscar);
  return Object.fromEntries(articulos.map((articulo) => [huecoDe(articulo), articulo.id]));
}

export const mismaRopa = (a: Puesto, b: Puesto) => HUECOS.every((hueco) => a[hueco] === b[hueco]);

/** Si lleva puesto justo lo guardado, sin contar lo que ya no está en el catálogo. */
export const llevaPuesto = (puesto: Puesto, guardado: Puesto) =>
  mismaRopa(puesto, sinRetirados(guardado));

/**
 * Nodos que no se ven porque otro artículo los tapa. Sin `propio` son los del cuerpo; con él, los
 * de ese artículo, que nunca se oculta a sí mismo aunque comparta nombres de zona con otro.
 */
export function nodosOcultos(articulos: readonly Articulo[], propio?: Articulo): string[] {
  const otros = articulos.filter(({ id }) => id !== propio?.id);
  const pelo = otros.some((otro) => huecoDe(otro) === 'cabeza') ? ['pelo_superior'] : [];
  return [...new Set([...otros.flatMap(({ hides }) => hides), ...pelo])];
}
