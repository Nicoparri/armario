/** Huecos del avatar: cada uno admite un solo artículo. */
export const HUECOS = [
  'exterior',
  'superior',
  'cuerpo',
  'inferior',
  'calzado',
  'cabeza',
  'cara',
  'muneca_izq',
  'muneca_der',
] as const;
export type Hueco = (typeof HUECOS)[number];

export const CATEGORIAS = {
  camiseta: { nombre: 'Camisetas', hueco: 'superior' },
  camisa: { nombre: 'Camisas', hueco: 'superior' },
  jersey: { nombre: 'Jerséis', hueco: 'superior' },
  sudadera: { nombre: 'Sudaderas', hueco: 'superior' },
  pantalon: { nombre: 'Pantalones', hueco: 'inferior' },
  pantalon_corto: { nombre: 'Pantalones cortos', hueco: 'inferior' },
  falda: { nombre: 'Faldas', hueco: 'inferior' },
  vestido: { nombre: 'Vestidos', hueco: 'cuerpo' },
  mono: { nombre: 'Monos', hueco: 'cuerpo' },
  chaqueta: { nombre: 'Chaquetas', hueco: 'exterior' },
  abrigo: { nombre: 'Abrigos', hueco: 'exterior' },
  zapatillas: { nombre: 'Zapatillas', hueco: 'calzado' },
  zapatos: { nombre: 'Zapatos', hueco: 'calzado' },
  botas: { nombre: 'Botas', hueco: 'calzado' },
  sandalias: { nombre: 'Sandalias', hueco: 'calzado' },
  gorra: { nombre: 'Gorras', hueco: 'cabeza' },
  gorro: { nombre: 'Gorros', hueco: 'cabeza' },
  gafas_vista: { nombre: 'Gafas de vista', hueco: 'cara' },
  gafas_sol: { nombre: 'Gafas de sol', hueco: 'cara' },
  reloj: { nombre: 'Relojes', hueco: 'muneca_izq' },
  pulsera: { nombre: 'Pulseras', hueco: 'muneca_der' },
} as const satisfies Record<string, { nombre: string; hueco: Hueco }>;
export type Categoria = keyof typeof CATEGORIAS;

export const COLORES = {
  negro: { nombre: 'Negro', muestra: '#1c1c1e' },
  gris: { nombre: 'Gris', muestra: '#8e8e93' },
  blanco: { nombre: 'Blanco', muestra: '#ffffff' },
  beige: { nombre: 'Beige', muestra: '#d9c7a8' },
  marron: { nombre: 'Marrón', muestra: '#7a5238' },
  rojo: { nombre: 'Rojo', muestra: '#b3142f' },
  naranja: { nombre: 'Naranja', muestra: '#e8772e' },
  amarillo: { nombre: 'Amarillo', muestra: '#edc13a' },
  verde: { nombre: 'Verde', muestra: '#6f8a6a' },
  azul: { nombre: 'Azul', muestra: '#24479e' },
  morado: { nombre: 'Morado', muestra: '#7d6a80' },
  rosa: { nombre: 'Rosa', muestra: '#e3a1b3' },
} as const;
export type Color = keyof typeof COLORES;

export const TEMPORADAS = {
  primavera: 'Primavera',
  verano: 'Verano',
  otono: 'Otoño',
  invierno: 'Invierno',
} as const;
export type Temporada = keyof typeof TEMPORADAS;

export const OCASIONES = {
  casual: 'Casual',
  trabajo: 'Trabajo',
  formal: 'Formal',
  deporte: 'Deporte',
  casa: 'Casa',
} as const;
export type Ocasion = keyof typeof OCASIONES;

const LADOS = ['izq', 'der'] as const;
const porLado = <T extends string>(...zonas: T[]) =>
  zonas.flatMap((zona) => LADOS.map((lado) => `${zona}_${lado}` as const));

/** Nodos del maniquí que una prenda puede ocultar. */
export const ZONAS_CUERPO = [
  'cuello',
  'torso',
  'cadera',
  ...porLado('mano', 'brazo', 'antebrazo', 'muslo', 'pierna', 'pie'),
] as const;

export const ZONAS_SUPERIOR = ['prenda_torso', ...porLado('prenda_manga')] as const;
export const ZONAS_INFERIOR = ['prenda_cadera', ...porLado('prenda_pernera')] as const;
export const ZONAS_CALZADO = porLado('calzado');

/** Nodos de una prenda que otra puesta encima puede ocultar. */
export const ZONAS_PRENDA = [...ZONAS_SUPERIOR, ...ZONAS_INFERIOR] as const;

export type Zona = (typeof ZONAS_CUERPO)[number] | (typeof ZONAS_PRENDA)[number];

export type Articulo = {
  /** No se reutiliza nunca, aunque el artículo se retire. */
  id: string;
  name: string;
  category: Categoria;
  /** De 1 a 3, el principal primero. */
  colors: Color[];
  seasons: Temporada[];
  occasions: Ocasion[];
  /** Ruta dentro de `public/`. */
  model: string;
  /** Ruta dentro de `public/`. */
  thumb: string;
  /** Zonas del cuerpo o de la prenda de debajo que tapa por completo. */
  hides: Zona[];
  /** Versión de la app en la que se añadió. */
  addedIn: string;
};
