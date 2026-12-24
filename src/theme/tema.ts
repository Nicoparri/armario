import type { Ambiente } from '@/ambientes/tipos';
import type { Color } from '@/catalog/tipos';
import { aOklch, oklch } from './color';
import { MATIZ } from './papel';

/** Matiz del estudio con ropa sin color. */
const MATIZ_DEL_ESTUDIO = 292;

export type Tema = {
  /** Si el sitio pide una interfaz clara o una oscura. */
  luz: 'dia' | 'noche';
  superficie: string;
  relieve: string;
  linea: string;
  tinta: string;
  tintaSuave: string;
  /** El de las etiquetas: es lo único con color de la interfaz. */
  acento: string;
  sobreAcento: string;
  peligro: string;
};

type Capa = readonly [claridad: number, intensidad: number];
type Capas = Record<'superficie' | 'relieve' | 'linea' | 'tinta' | 'tintaSuave', Capa>;

const CAPAS: Record<Tema['luz'], Capas> = {
  dia: {
    superficie: [0.968, 0.008],
    relieve: [0.918, 0.013],
    linea: [0.845, 0.018],
    tinta: [0.235, 0.03],
    tintaSuave: [0.455, 0.03],
  },
  noche: {
    superficie: [0.218, 0.03],
    relieve: [0.292, 0.034],
    linea: [0.395, 0.036],
    tinta: [0.972, 0.008],
    tintaSuave: [0.795, 0.022],
  },
};

/** La interfaz toma la luz del sitio: su color de fondo la tiñe y su acento pinta las etiquetas. */
export function crearTema(
  { id, fondo, acento, tinta }: Pick<Ambiente, 'id' | 'fondo' | 'acento' | 'tinta'>,
  oscuro: boolean,
  tono: Color | null,
): Tema {
  const deNoche = tinta === 'sistema' ? oscuro : tinta === 'clara';
  const luz = deNoche ? 'noche' : 'dia';
  // En el estudio no hay más color que el de la ropa, como en su papel.
  const enElEstudio = id === 'estudio';
  const suyo = aOklch(enElEstudio ? acento : fondo);
  const matiz = enElEstudio ? ((tono && MATIZ[tono]) ?? MATIZ_DEL_ESTUDIO) : suyo.matiz;
  const viveza = Math.min(1, suyo.intensidad / 0.03);
  const pintar = ([claridad, intensidad]: Capa) => oklch(claridad, intensidad * viveza, matiz);
  const deEtiqueta = enElEstudio ? oklch(0.865, 0.082, matiz) : acento;
  const { superficie, relieve, linea, tinta: texto, tintaSuave } = CAPAS[luz];
  return {
    luz,
    superficie: pintar(superficie),
    relieve: pintar(relieve),
    linea: pintar(linea),
    tinta: pintar(texto),
    tintaSuave: pintar(tintaSuave),
    acento: deEtiqueta,
    sobreAcento: oklch(0.21, 0.045, aOklch(deEtiqueta).matiz),
    peligro: deNoche ? '#ffa59b' : '#a8201a',
  };
}

/** Las propiedades de CSS que usan las hojas de estilo. */
export const variablesDe = (tema: Tema) => ({
  '--superficie': tema.superficie,
  '--relieve': tema.relieve,
  '--linea': tema.linea,
  '--tinta': tema.tinta,
  '--tinta-suave': tema.tintaSuave,
  '--acento': tema.acento,
  '--sobre-acento': tema.sobreAcento,
  '--peligro': tema.peligro,
});
