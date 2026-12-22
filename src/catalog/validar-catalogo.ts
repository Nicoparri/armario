import {
  CATEGORIAS,
  COLORES,
  OCASIONES,
  TEMPORADAS,
  ZONAS_CUERPO,
  ZONAS_INFERIOR,
  ZONAS_PRENDA,
  ZONAS_SUPERIOR,
  type Hueco,
} from './tipos';

const CAMPOS = [
  'id',
  'name',
  'category',
  'colors',
  'seasons',
  'occasions',
  'model',
  'thumb',
  'hides',
  'addedIn',
];
const ZONAS = [...ZONAS_CUERPO, ...ZONAS_PRENDA] as readonly string[];
/** Una prenda interior no puede ocultar a otra de su mismo hueco: solo se lleva una. */
const PROPIAS: Partial<Record<Hueco, readonly string[]>> = {
  superior: ZONAS_SUPERIOR,
  inferior: ZONAS_INFERIOR,
  cuerpo: ZONAS_PRENDA,
};

function problemasDeLista(
  valor: unknown,
  permitidos: readonly string[],
  minimo: number,
  maximo = permitidos.length,
): boolean {
  return (
    !Array.isArray(valor) ||
    valor.length < minimo ||
    valor.length > maximo ||
    new Set(valor).size !== valor.length ||
    valor.some((opcion) => !permitidos.includes(opcion))
  );
}

function problemasDeArticulo(articulo: Record<string, unknown>): string[] {
  const { id, name, category, colors, seasons, occasions, model, thumb, hides, addedIn } = articulo;
  const problemas: string[] = [];
  const exigir = (cumple: boolean, problema: string) => {
    if (!cumple) problemas.push(`${String(id)}: ${problema}`);
  };

  const campos = Object.keys(articulo);
  exigir(campos.length === CAMPOS.length && CAMPOS.every((c) => campos.includes(c)), 'campos');
  exigir(typeof id === 'string' && /^[a-z0-9]+(-[a-z0-9]+)*$/.test(id), 'id');
  exigir(typeof name === 'string' && name.trim() === name && name !== '', 'name');
  exigir(typeof category === 'string' && Object.hasOwn(CATEGORIAS, category), 'category');
  exigir(!problemasDeLista(colors, Object.keys(COLORES), 1, 3), 'colors');
  exigir(!problemasDeLista(seasons, Object.keys(TEMPORADAS), 1), 'seasons');
  exigir(!problemasDeLista(occasions, Object.keys(OCASIONES), 1), 'occasions');
  exigir(model === `models/prendas/${String(id)}.glb`, 'model');
  exigir(thumb === `thumbs/${String(id)}.webp`, 'thumb');
  exigir(typeof addedIn === 'string' && /^\d+\.\d+\.\d+$/.test(addedIn), 'addedIn');

  const hueco = CATEGORIAS[category as keyof typeof CATEGORIAS]?.hueco;
  const propias = PROPIAS[hueco] ?? [];
  exigir(
    !problemasDeLista(hides, ZONAS, 0) && !(hides as string[]).some((z) => propias.includes(z)),
    'hides',
  );
  return problemas;
}

/** Devuelve los problemas encontrados: una lista vacía si el catálogo es correcto. */
export function validarCatalogo(datos: unknown): string[] {
  if (!Array.isArray(datos)) return ['El catálogo no es una lista'];
  const ids = datos.map(({ id }) => id);
  const repetidos = ids.filter((id, i) => ids.indexOf(id) !== i);
  return [...repetidos.map((id) => `${id}: repetido`), ...datos.flatMap(problemasDeArticulo)];
}
