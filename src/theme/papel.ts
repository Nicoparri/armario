import { huecoDe } from '@/catalog/vestir';
import type { Articulo, Color, Hueco } from '@/catalog/tipos';

/**
 * El papel de fondo toma el tono de lo que llevas puesto. Todos los tonos comparten claridad e
 * intensidad (OKLCH), así que cualquier prenda se ve igual de bien sobre cualquiera de ellos.
 */
const MATIZ: Partial<Record<Color, number>> = {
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

/** De OKLCH a `#rrggbb`, que entienden igual el CSS y el visor. */
export function oklch(claridad: number, intensidad: number, matiz: number): string {
  const angulo = (matiz * Math.PI) / 180;
  const a = intensidad * Math.cos(angulo);
  const b = intensidad * Math.sin(angulo);
  const l = (claridad + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (claridad - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (claridad - 0.0894841775 * a - 1.291485548 * b) ** 3;
  const lineales = [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
  const canales = lineales.map((x) => {
    const canal = x <= 0.0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - 0.055;
    const byte = Math.round(Math.min(1, Math.max(0, canal)) * 255);
    return byte.toString(16).padStart(2, '0');
  });
  return `#${canales.join('')}`;
}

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
