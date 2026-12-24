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

/** `uno`: como se llama a una sola prenda. */
export const CATEGORIAS = {
  camiseta: { nombre: 'Camisetas', uno: 'Camiseta', hueco: 'superior' },
  camisa: { nombre: 'Camisas', uno: 'Camisa', hueco: 'superior' },
  jersey: { nombre: 'Jerséis', uno: 'Jersey', hueco: 'superior' },
  sudadera: { nombre: 'Sudaderas', uno: 'Sudadera', hueco: 'superior' },
  pantalon: { nombre: 'Pantalones', uno: 'Pantalón', hueco: 'inferior' },
  pantalon_corto: { nombre: 'Pantalones cortos', uno: 'Pantalón corto', hueco: 'inferior' },
  falda: { nombre: 'Faldas', uno: 'Falda', hueco: 'inferior' },
  vestido: { nombre: 'Vestidos', uno: 'Vestido', hueco: 'cuerpo' },
  mono: { nombre: 'Monos', uno: 'Mono', hueco: 'cuerpo' },
  chaqueta: { nombre: 'Chaquetas', uno: 'Chaqueta', hueco: 'exterior' },
  abrigo: { nombre: 'Abrigos', uno: 'Abrigo', hueco: 'exterior' },
  zapatillas: { nombre: 'Zapatillas', uno: 'Zapatillas', hueco: 'calzado' },
  zapatos: { nombre: 'Zapatos', uno: 'Zapatos', hueco: 'calzado' },
  botas: { nombre: 'Botas', uno: 'Botas', hueco: 'calzado' },
  sandalias: { nombre: 'Sandalias', uno: 'Sandalias', hueco: 'calzado' },
  gorra: { nombre: 'Gorras', uno: 'Gorra', hueco: 'cabeza' },
  gorro: { nombre: 'Gorros', uno: 'Gorro', hueco: 'cabeza' },
  gafas_vista: { nombre: 'Gafas de vista', uno: 'Gafas', hueco: 'cara' },
  gafas_sol: { nombre: 'Gafas de sol', uno: 'Gafas de sol', hueco: 'cara' },
  reloj: { nombre: 'Relojes', uno: 'Reloj', hueco: 'muneca_izq' },
  pulsera: { nombre: 'Pulseras', uno: 'Pulsera', hueco: 'muneca_der' },
} as const satisfies Record<string, { nombre: string; uno: string; hueco: Hueco }>;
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
