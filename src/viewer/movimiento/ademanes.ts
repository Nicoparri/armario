import type { Clave } from './curvas';
import type { Mando } from './mandos';

/**
 * Un movimiento con principio y fin que se suma a la postura. Todas sus curvas empiezan y acaban en
 * cero, así que puede entrar en cualquier momento.
 */
export type Ademan = {
  /** Segundos. */
  dura: number;
  /** Cuánto deja de atender a la cámara mientras tanto. */
  distrae?: readonly Clave[];
  curvas: Readonly<Partial<Record<Mando, readonly Clave[]>>>;
};

/** Sube, aguanta y vuelve. */
const pulso = (valor: number, [a, b, c, d]: readonly number[]): Clave[] => [
  [a, 0],
  [b, valor],
  [c, valor],
  [d, 0],
];

/** Los que hace solo, de vez en cuando. */
export const DE_SIEMPRE = {
  /** Estira el cuello a un lado y a otro. */
  cuello: {
    dura: 4.2,
    distrae: pulso(0.7, [0.1, 0.9, 3, 4]),
    curvas: {
      cabeza_ladea: [[0, 0], [1, 15], [1.5, 15.5], [2.7, -12], [3.1, -12], [4.1, 0]],
      cabeza_gira: [[0, 0], [1, -7], [2.7, 6], [4.1, 0]],
      cabeza_inclina: [[0, 0], [1, 3], [1.9, 9], [2.8, 3], [4.1, 0]],
      tronco_ladea: [[0.2, 0], [1.2, -1.5], [2.9, 1.2], [4.2, 0]],
      hombro_izq: [[0.3, 0], [1.2, -2.5], [2.8, 1.5], [4, 0]],
      hombro_der: [[0.3, 0], [1.2, 1.5], [2.8, -2.5], [4, 0]],
    },
  },
  /** Sube los hombros, los lleva hacia atrás y los suelta. */
  hombros: {
    dura: 2.8,
    curvas: {
      hombro_izq: [[0, 0], [0.8, 8], [1.4, 5], [2, -1.2], [2.7, 0]],
      hombro_der: [[0.06, 0], [0.86, 8], [1.46, 5], [2.06, -1.2], [2.76, 0]],
      hombro_adelanta_izq: [[0, 0], [0.6, 5], [1.4, -8], [2.2, -2], [2.8, 0]],
      hombro_adelanta_der: [[0.06, 0], [0.66, 5], [1.46, -8], [2.26, -2], [2.8, 0]],
      tronco_inclina: [[0, 0], [0.7, 1.5], [1.5, -3], [2.7, 0]],
      cabeza_inclina: [[0, 0], [0.8, 3], [1.6, -2.5], [2.7, 0]],
      separa_izq: [[0, 0], [1.4, 3], [2.8, 0]],
      separa_der: [[0, 0], [1.4, 3], [2.8, 0]],
      aire: [[0, 0], [1.2, 0.7], [2.6, 0]],
    },
  },
  /** Mira a los lados, como quien espera. */
  alrededor: {
    dura: 6,
    distrae: pulso(1, [0, 0.5, 4.9, 5.8]),
    curvas: {
      ojos_gira: [[0, 0], [0.25, 14], [0.9, 4], [2, 2], [2.35, -20], [3.3, -5], [4.6, -3], [5, 8], [5.8, 0]],
      cabeza_gira: [[0.12, 0], [1.1, 30], [2.1, 31], [3.5, -26], [4.7, -27], [5.9, 0]],
      cabeza_inclina: [[0.1, 0], [1.1, -2], [2.5, 2.5], [3.6, -1.5], [5.8, 0]],
      cabeza_ladea: [[0.1, 0], [1.1, -2], [3.5, 2], [5.8, 0]],
      tronco_gira: [[0.25, 0], [1.4, 5], [2.3, 5], [3.8, -5], [4.8, -5], [6, 0]],
    },
  },
  /** Una respiración honda. */
  respirar: {
    dura: 5,
    curvas: {
      aire: [[0, 0], [1.9, 1.5], [2.4, 1.5], [4.2, -0.2], [5, 0]],
      tronco_inclina: [[0, 0], [1.9, -3], [2.4, -3], [4.1, 1.5], [5, 0]],
      cabeza_inclina: [[0.2, 0], [2, -4], [2.5, -4], [4.2, 2.5], [5, 0]],
      hombro_izq: [[0, 0], [1.9, 4.5], [2.4, 4.5], [3.8, -1.2], [5, 0]],
      hombro_der: [[0, 0], [1.9, 4.5], [2.4, 4.5], [3.8, -1.2], [5, 0]],
      separa_izq: [[0, 0], [2, 3.5], [2.5, 3.5], [4.2, 0], [5, 0]],
      separa_der: [[0, 0], [2, 3.5], [2.5, 3.5], [4.2, 0], [5, 0]],
      parpado: [[1.6, 0], [2, 0.9], [2.5, 0.9], [2.9, 0]],
    },
  },
  /** Se balancea sobre las puntas. */
  puntillas: {
    dura: 3.2,
    curvas: {
      cadera_z: [[0, 0], [0.7, 2.6], [1.3, 2.8], [2.1, -0.8], [3, 0]],
      talon_izq: [[0.25, 0], [0.95, 11], [1.35, 11], [1.9, 0]],
      talon_der: [[0.25, 0], [0.95, 11], [1.35, 11], [1.9, 0]],
      tronco_inclina: [[0, 0], [0.7, -2], [1.4, -1.5], [2.2, 2], [3.1, 0]],
      cabeza_inclina: [[0, 0], [0.9, -2], [2.2, 1.5], [3.1, 0]],
      adelanta_izq: [[0.1, 0], [0.8, -6], [1.5, -4], [2.3, 5], [3.2, 0]],
      adelanta_der: [[0.15, 0], [0.85, -6], [1.55, -4], [2.35, 5], [3.2, 0]],
    },
  },
} as const satisfies Record<string, Ademan>;

/** Los que hace al vestirse o al tocarle. */
export const DE_RESPUESTA = {
  /** Se mira lo que se acaba de poner arriba. */
  mirarseLaRopa: {
    dura: 3.4,
    distrae: pulso(1, [0, 0.4, 2, 2.8]),
    curvas: {
      ojos_inclina: [[0, 0], [0.25, 16], [1.9, 14], [2.3, 0]],
      cabeza_inclina: [[0.08, 0], [0.75, 27], [1.1, 28], [1.9, 24], [2.7, -4], [3.4, 0]],
      cabeza_gira: [[0.1, 0], [0.8, 9], [1.7, -9], [2.7, 0]],
      tronco_inclina: [[0.1, 0], [0.9, 4], [1.8, 3], [2.7, -2.5], [3.4, 0]],
      tronco_gira: [[0.2, 0], [1, 6], [1.9, -5], [2.9, 0]],
      separa_izq: [[0.1, 0], [0.8, 15], [1.8, 13], [2.8, 0]],
      separa_der: [[0.18, 0], [0.88, 15], [1.88, 13], [2.88, 0]],
      adelanta_izq: [[0.1, 0], [0.8, 10], [1.8, 6], [2.8, 0]],
      adelanta_der: [[0.18, 0], [0.88, 10], [1.88, 6], [2.88, 0]],
      codo_izq: [[0.1, 0], [0.9, 24], [1.8, 18], [2.9, 0]],
      codo_der: [[0.18, 0], [0.98, 24], [1.88, 18], [2.98, 0]],
      palma_izq: [[0.1, 0], [0.9, -24], [1.8, -20], [2.9, 0]],
      palma_der: [[0.18, 0], [0.98, -24], [1.88, -20], [2.98, 0]],
      aire: [[1.7, 0], [2.7, 0.7], [3.4, 0]],
    },
  },
  /** Se mira las piernas, girando la cadera. */
  mirarseLasPiernas: {
    dura: 3.8,
    distrae: pulso(1, [0, 0.4, 2.5, 3.2]),
    curvas: {
      ojos_inclina: [[0, 0], [0.25, 18], [2.3, 16], [2.7, 0]],
      cabeza_inclina: [[0.08, 0], [0.8, 30], [2.2, 29], [3.1, -2], [3.8, 0]],
      cabeza_gira: [[0.1, 0], [0.9, -16], [1.4, -16], [2.3, 12], [3.2, 0]],
      cadera_gira: [[0.1, 0], [0.9, -8], [1.4, -8], [2.3, 7], [3.4, 0]],
      tronco_inclina: [[0.1, 0], [0.9, 6], [2.2, 5], [3.3, 0]],
      tronco_gira: [[0.1, 0], [0.9, 3], [2.3, -3], [3.4, 0]],
      separa_izq: [[0.1, 0], [0.9, 9], [2.3, 11], [3.4, 0]],
      separa_der: [[0.1, 0], [0.9, 11], [2.3, 9], [3.4, 0]],
      codo_izq: [[0.1, 0], [0.9, 14], [2.3, 10], [3.4, 0]],
      codo_der: [[0.1, 0], [0.9, 10], [2.3, 14], [3.4, 0]],
    },
  },
  /** Se mira los pies y gira uno para verlo de lado. */
  mirarseLosPies: {
    dura: 4,
    distrae: pulso(1, [0, 0.4, 2.7, 3.4]),
    curvas: {
      ojos_inclina: [[0, 0], [0.25, 18], [2.6, 18], [3, 0]],
      cabeza_inclina: [[0.08, 0], [0.8, 31], [2.6, 31], [3.4, 0]],
      cabeza_gira: [[0.1, 0], [0.9, -14], [2.5, -12], [3.4, 0]],
      cadera_x: [[0, 0], [0.8, 2], [2.8, 2], [3.8, 0]],
      tronco_inclina: [[0.1, 0], [0.9, 7], [2.6, 7], [3.6, 0]],
      talon_der: [[0.7, 0], [1.2, 17], [1.7, 19], [2.3, 17], [2.8, 0]],
      pie_gira_der: [[0.8, 0], [1.4, -20], [1.7, -20], [2.3, 9], [2.8, 0]],
      separa_izq: [[0.1, 0], [0.9, 7], [2.7, 7], [3.8, 0]],
      separa_der: [[0.1, 0], [0.9, 9], [2.7, 9], [3.8, 0]],
    },
  },
  /** Levanta la muñeca izquierda y se la mira. */
  mirarseLaMuneca: {
    dura: 3.8,
    distrae: pulso(1, [0, 0.4, 2.6, 3.3]),
    curvas: {
      adelanta_izq: [[0, 0], [0.9, 27], [2.6, 26], [3.6, 0]],
      separa_izq: [[0, 0], [0.9, 6], [2.6, 6], [3.6, 0]],
      gira_izq: [[0, 0], [0.9, 38], [2.6, 37], [3.6, 0]],
      codo_izq: [[0, 0], [0.95, 78], [2.6, 77], [3.7, 0]],
      palma_izq: [[0.2, 0], [1, 22], [2.6, 22], [3.4, 0]],
      ojos_inclina: [[0, 0], [0.3, 14], [2.4, 12], [2.8, 0]],
      cabeza_inclina: [[0.1, 0], [0.9, 24], [2.5, 24], [3.4, 0]],
      cabeza_gira: [[0.1, 0], [0.9, 10], [2.5, 10], [3.4, 0]],
      tronco_gira: [[0.1, 0], [1, -3], [2.6, -3], [3.6, 0]],
    },
  },
  /** Enseña la cabeza: gorra o gafas. */
  lucirLaCabeza: {
    dura: 3.4,
    distrae: pulso(0.85, [0, 0.4, 2.4, 3.2]),
    curvas: {
      ojos_gira: [[0, 0], [0.7, -14], [1, -16], [1.9, 16], [2.6, 0]],
      cabeza_gira: [[0, 0], [0.9, 27], [1.2, 27], [2.2, -25], [2.4, -25], [3.3, 0]],
      cabeza_inclina: [[0, 0], [0.9, -4], [1.6, 3], [2.3, -4], [3.3, 0]],
      tronco_gira: [[0.1, 0], [1, 4], [2.3, -4], [3.4, 0]],
    },
  },
  /** Saluda con la mano derecha, con la palma hacia delante. */
  saludar: {
    dura: 3.4,
    curvas: {
      separa_der: [[0, 0], [0.75, 24], [2.4, 24], [3.3, 0]],
      adelanta_der: [[0, 0], [0.75, 18], [2.4, 18], [3.3, 0]],
      gira_der: [[0, 0], [0.75, -52], [1.05, -40], [1.35, -62], [1.65, -40], [1.95, -62], [2.3, -48], [3.3, 0]],
      codo_der: [[0, 0], [0.8, 114], [2.4, 112], [3.3, 0]],
      palma_der: [[0, 0], [0.85, 74], [2.3, 74], [3.2, 0]],
      onda_der: [[0.3, 0], [0.9, 5], [2.2, 5], [3, 0]],
      puno_der: [[0.3, 0], [0.8, -13], [2.3, -13], [3.1, 0]],
      hombro_der: [[0, 0], [0.8, 4], [2.4, 4], [3.3, 0]],
      cabeza_ladea: [[0.2, 0], [0.9, -4], [2.4, -4], [3.3, 0]],
      cabeza_inclina: [[0.2, 0], [0.7, 4], [1.2, -2], [3.2, 0]],
      tronco_ladea: [[0.1, 0], [0.9, 2], [2.4, 2], [3.4, 0]],
    },
  },
} as const satisfies Record<string, Ademan>;

export const ADEMANES = { ...DE_SIEMPRE, ...DE_RESPUESTA } satisfies Record<string, Ademan>;
export type NombreDeAdeman = keyof typeof ADEMANES;
