import type { Hueco } from '@/catalog/tipos';
import type { NombreDeAdeman } from './movimiento/ademanes';
import type { Hueso } from './movimiento/huesos';
import type { Zona } from './orbita';

type Punto = {
  hueso: Hueso;
  /** Metros desde el hueso, en sus ejes. */
  desvio: readonly [number, number, number];
  /** Parte del cuerpo en la que está, para acercar la cámara. */
  zona: Zona;
  /** Lo que hace el avatar cuando se le pone algo ahí. */
  reaccion: NombreDeAdeman;
};

/** El punto del cuerpo que representa a cada hueco: de él salen los rótulos y los cambios de ropa. */
export const PUNTOS: Record<Hueco, Punto> = {
  exterior: { hueso: 'pecho', desvio: [0, 0.02, 0.14], zona: 'torso', reaccion: 'mirarseLaRopa' },
  superior: { hueso: 'pecho', desvio: [0, 0.02, 0.14], zona: 'torso', reaccion: 'mirarseLaRopa' },
  cuerpo: { hueso: 'columna_1', desvio: [0, 0, 0.14], zona: 'torso', reaccion: 'mirarseLaRopa' },
  inferior: {
    hueso: 'muslo_izq',
    desvio: [0, -0.24, 0.09],
    zona: 'piernas',
    reaccion: 'mirarseLasPiernas',
  },
  calzado: { hueso: 'pie_izq', desvio: [0, 0, 0.12], zona: 'pies', reaccion: 'mirarseLosPies' },
  cabeza: { hueso: 'cabeza', desvio: [0, 0.2, 0.06], zona: 'cabeza', reaccion: 'lucirLaCabeza' },
  cara: { hueso: 'cabeza', desvio: [0, 0.055, 0.11], zona: 'cabeza', reaccion: 'lucirLaCabeza' },
  muneca_izq: { hueso: 'mano_izq', desvio: [0, 0, 0], zona: 'muneca', reaccion: 'mirarseLaMuneca' },
  muneca_der: { hueso: 'mano_der', desvio: [0, 0, 0], zona: 'muneca', reaccion: 'mirarseLaMuneca' },
};

type Costura = { huesos: readonly [izquierda: Hueso, derecha: Hueso]; desvio: Punto['desvio'] };

/** Dónde se cose el hilo de la etiqueta de cada prenda: el mismo punto a los dos lados del cuerpo. */
export const COSTURAS: Record<Hueco, Costura> = {
  exterior: { huesos: ['brazo_izq', 'brazo_der'], desvio: [0.02, -0.06, 0.06] },
  superior: { huesos: ['brazo_izq', 'brazo_der'], desvio: [0.05, -0.1, 0.03] },
  cuerpo: { huesos: ['muslo_izq', 'muslo_der'], desvio: [0.05, 0.02, 0.08] },
  inferior: { huesos: ['muslo_izq', 'muslo_der'], desvio: [0.09, -0.28, 0.03] },
  calzado: { huesos: ['pie_izq', 'pie_der'], desvio: [0.04, 0, 0.05] },
  cabeza: { huesos: ['cabeza', 'cabeza'], desvio: [0.08, 0.17, 0.02] },
  cara: { huesos: ['cabeza', 'cabeza'], desvio: [0.06, 0.05, 0.08] },
  // Cada una va en su muñeca, se mire por donde se mire.
  muneca_izq: { huesos: ['mano_izq', 'mano_izq'], desvio: [0, 0.02, 0] },
  muneca_der: { huesos: ['mano_der', 'mano_der'], desvio: [0, 0.02, 0] },
};

/** Tramos del cuerpo, de un hueso a otro, y el hueco del que es la ropa que los cubre. */
const TRAMOS: { de: Hueso; a: Hueso; hueco: Hueco; grueso: number }[] = [
  { de: 'cuello', a: 'cabeza', hueco: 'cara', grueso: 0.13 },
  { de: 'cadera', a: 'pecho', hueco: 'superior', grueso: 0.17 },
  { de: 'clavicula_izq', a: 'brazo_izq', hueco: 'superior', grueso: 0.1 },
  { de: 'clavicula_der', a: 'brazo_der', hueco: 'superior', grueso: 0.1 },
  { de: 'brazo_izq', a: 'antebrazo_izq', hueco: 'superior', grueso: 0.08 },
  { de: 'brazo_der', a: 'antebrazo_der', hueco: 'superior', grueso: 0.08 },
  { de: 'antebrazo_izq', a: 'mano_izq', hueco: 'superior', grueso: 0.07 },
  { de: 'antebrazo_der', a: 'mano_der', hueco: 'superior', grueso: 0.07 },
  { de: 'muslo_izq', a: 'pierna_izq', hueco: 'inferior', grueso: 0.12 },
  { de: 'muslo_der', a: 'pierna_der', hueco: 'inferior', grueso: 0.12 },
  { de: 'pierna_izq', a: 'pie_izq', hueco: 'inferior', grueso: 0.1 },
  { de: 'pierna_der', a: 'pie_der', hueco: 'inferior', grueso: 0.1 },
  { de: 'pie_izq', a: 'punta_izq', hueco: 'calzado', grueso: 0.1 },
  { de: 'pie_der', a: 'punta_der', hueco: 'calzado', grueso: 0.1 },
];

type EnPantalla = { x: number; y: number };

/**
 * El hueco señalado en la pantalla, o `null` si no se ha tocado el avatar. No hace falta acertar en
 * la malla: basta con lo cerca que queda de cada tramo. `metro`, lo que mide un metro en píxeles.
 */
export function huecoEn(
  punto: EnPantalla,
  situar: (hueso: Hueso) => EnPantalla,
  metro: number,
): Hueco | null {
  let mejor: { hueco: Hueco; falta: number } | null = null;
  for (const { de, a, hueco, grueso } of TRAMOS) {
    const [p, q] = [situar(de), situar(a)];
    const largo = Math.max(1e-6, (q.x - p.x) ** 2 + (q.y - p.y) ** 2);
    const parte = ((punto.x - p.x) * (q.x - p.x) + (punto.y - p.y) * (q.y - p.y)) / largo;
    const t = Math.min(1, Math.max(0, parte));
    const lejos = Math.hypot(p.x + (q.x - p.x) * t - punto.x, p.y + (q.y - p.y) * t - punto.y);
    // En grosores de ese tramo: un pie es más fino que el tronco.
    const falta = lejos / (grueso * metro);
    if (falta < 1 && (!mejor || falta < mejor.falta)) mejor = { hueco, falta };
  }
  return mejor?.hueco ?? null;
}
