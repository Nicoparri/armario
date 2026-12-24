export const LADOS = ['izq', 'der'] as const;
export type Lado = (typeof LADOS)[number];

export const DEDOS = ['pulgar', 'indice', 'corazon', 'anular', 'menique'] as const;
export type Dedo = (typeof DEDOS)[number];

export const FALANGES = [1, 2, 3] as const;

type DelBrazo = 'clavicula' | 'brazo' | 'antebrazo' | 'mano';
type DeLaPierna = 'muslo' | 'pierna' | 'pie' | 'punta';

export type Hueso =
  | 'raiz'
  | 'cadera'
  | 'columna_1'
  | 'columna_2'
  | 'columna_3'
  | 'pecho'
  | 'vientre'
  | 'cuello'
  | 'cabeza'
  | `${DelBrazo | DeLaPierna}_${Lado}`
  | `${Dedo}_${(typeof FALANGES)[number]}_${Lado}`;

export const COLUMNA = ['columna_1', 'columna_2', 'columna_3'] as const;

/**
 * Los del contrato de modelos: todo lo que se mueve con el avatar lleva los mismos, en este orden.
 * En reposo no tienen giro, así que el de cada uno va en los ejes del modelo.
 */
export const HUESOS: readonly Hueso[] = [
  'raiz',
  'cadera',
  ...COLUMNA,
  'pecho',
  'vientre',
  'cuello',
  'cabeza',
  ...LADOS.flatMap((lado) => [
    ...(['clavicula', 'brazo', 'antebrazo', 'mano'] as const).map((h) => `${h}_${lado}` as const),
    ...DEDOS.flatMap((dedo) => FALANGES.map((n) => `${dedo}_${n}_${lado}` as const)),
  ]),
  ...LADOS.flatMap((lado) =>
    (['muslo', 'pierna', 'pie', 'punta'] as const).map((h) => `${h}_${lado}` as const),
  ),
];

const PREFIJO = 'hueso_';

/** Nombre de su nodo en los modelos. */
export const nodoDe = (hueso: Hueso) => `${PREFIJO}${hueso}`;
