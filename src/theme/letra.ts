import ANCHURAS from './anchuras.json';

/**
 * Letra a medida. La tipografía de la app, Anybody, puede ser estrecha o ancha de forma continua, así
 * que cada nombre se corta para llenar justo su etiqueta. Lo que ocupa cada letra se conoce de
 * antemano y crece en línea recta: no hay que medir nada en la página.
 */
export const LETRA = { peso: 800, estrecha: 50, ancha: 150 };

/** Milésimas del cuerpo que ocupa cada letra, con ese peso, en la más estrecha y en la más ancha. */
const TABLA = ANCHURAS as unknown as Record<string, readonly [number, number] | undefined>;
const CUALQUIERA = TABLA.n!;

function medir(texto: string) {
  let [estrecha, ancha] = [0, 0];
  for (const letra of texto) {
    const [a, b] = TABLA[letra] ?? CUALQUIERA;
    estrecha += a / 1000;
    ancha += b / 1000;
  }
  return { estrecha, ancha };
}

export type Linea = {
  texto: string;
  /** Tamaño de la letra, en píxeles. */
  cuerpo: number;
  /** Anchura de la letra, en el porcentaje que entiende `font-stretch`. */
  anchura: number;
};

/** Lo que mide una línea ya cortada. */
export function largoDe({ texto, cuerpo, anchura }: Linea): number {
  const { estrecha, ancha } = medir(texto);
  const parte = (anchura - LETRA.estrecha) / (LETRA.ancha - LETRA.estrecha);
  return cuerpo * (estrecha + (ancha - estrecha) * parte);
}

export type Corte = {
  /** Píxeles que hay que llenar. */
  ancho: number;
  /** Tamaño que se intenta, y hasta dónde se puede estirar o encoger. */
  cuerpo: number;
  minimo: number;
  maximo: number;
  lineas: number;
};

/** Primero cambia la anchura de la letra; si no basta, también su tamaño. */
function cortar(texto: string, { ancho, cuerpo, minimo, maximo }: Corte): Linea {
  const { estrecha, ancha } = medir(texto);
  const parte = (ancho / cuerpo - estrecha) / (ancha - estrecha);
  if (parte < 0) return { texto, cuerpo: Math.max(minimo, ancho / estrecha), anchura: LETRA.estrecha };
  if (parte > 1) return { texto, cuerpo: Math.min(maximo, ancho / ancha), anchura: LETRA.ancha };
  return { texto, cuerpo, anchura: LETRA.estrecha + parte * (LETRA.ancha - LETRA.estrecha) };
}

/** Todas las formas de repartir unas palabras en líneas, sin cambiar el orden. */
function repartir(palabras: readonly string[], lineas: number): string[][] {
  if (lineas === 1 || palabras.length === 1) return [[palabras.join(' ')]];
  const repartos = [[palabras.join(' ')]];
  for (let i = 1; i < palabras.length; i++) {
    const primera = palabras.slice(0, i).join(' ');
    for (const resto of repartir(palabras.slice(i), lineas - 1)) repartos.push([primera, ...resto]);
  }
  return repartos;
}

/** Cuánto se nota lo que ha habido que forzar la letra. */
function esfuerzo(lineas: readonly Linea[], { ancho, cuerpo }: Corte): number {
  const deCada = lineas.map((linea) => {
    const anchura = (linea.anchura - 100) / 50;
    const tamano = Math.log2(linea.cuerpo / cuerpo);
    const largo = largoDe(linea);
    // Si se sale es mucho peor que si no llega.
    const falta = largo > ancho * 1.001 ? 50 : 6 * (1 - largo / ancho);
    return anchura ** 2 + 5 * tamano ** 2 + falta;
  });
  return deCada.reduce((a, b) => a + b, 0) / lineas.length + 0.22 * (lineas.length - 1);
}

/** Reparte un texto en líneas que llenan el ancho, de la manera que menos se fuerce la letra. */
export function componerAMedida(texto: string, corte: Corte): Linea[] {
  const palabras = texto.trim().split(/\s+/);
  let mejor: { lineas: Linea[]; coste: number } | null = null;
  for (const reparto of repartir(palabras, corte.lineas)) {
    const lineas = reparto.map((linea) => cortar(linea, corte));
    const coste = esfuerzo(lineas, corte);
    if (!mejor || coste < mejor.coste) mejor = { lineas, coste };
  }
  return mejor!.lineas;
}
