import { LADOS, type Lado } from './huesos';

/**
 * Lo que hay que decidir para poner el cuerpo en una postura, en grados y centímetros. Con esto se
 * describe una persona de pie mucho mejor que hueso a hueso, y las posturas se pueden sumar y mezclar.
 */
const CENTRALES = [
  // Desplazamiento de la cadera: hacia su izquierda, hacia arriba y hacia delante.
  'cadera_x',
  'cadera_y',
  'cadera_z',
  // Giros: hacia su izquierda, subiendo su lado izquierdo y hacia delante.
  'cadera_gira',
  'cadera_ladea',
  'cadera_inclina',
  // El tronco, respecto a la cadera.
  'tronco_gira',
  'tronco_ladea',
  'tronco_inclina',
  // La cabeza, respecto al suelo: no la arrastra lo que haga el tronco.
  'cabeza_gira',
  'cabeza_ladea',
  'cabeza_inclina',
  // Los ojos, respecto a la cabeza, y los párpados (1 = cerrados).
  'ojos_gira',
  'ojos_inclina',
  'parpado',
  // Pulmones: 0 vacíos, 1 una respiración tranquila.
  'aire',
] as const;

const DE_CADA_LADO = [
  'hombro', // sube
  'hombro_adelanta',
  'separa', // el brazo, del cuerpo
  'adelanta',
  'gira', // el brazo sobre sí mismo, hacia dentro
  'codo',
  'palma', // hacia atrás
  'muneca', // hacia la palma
  'puno',
  'onda', // unos dedos más que otros
  'pie_x', // hacia fuera
  'pie_z', // hacia delante
  'pie_sube',
  'pie_gira', // la punta, hacia fuera
  'talon', // sube sobre la punta
] as const;

type Central = (typeof CENTRALES)[number];
type DeLado = (typeof DE_CADA_LADO)[number];
export type Mando = Central | `${DeLado}_${Lado}`;

export const MANDOS: readonly Mando[] = [
  ...CENTRALES,
  ...LADOS.flatMap((lado) => DE_CADA_LADO.map((mando) => `${mando}_${lado}` as const)),
];

/** Solo lo que cambia: lo demás es cero. */
export type Postura = Readonly<Partial<Record<Mando, number>>>;
export type Mandos = Record<Mando, number>;

export const enCero = () => Object.fromEntries(MANDOS.map((mando) => [mando, 0])) as Mandos;

const CAMBIAN_DE_SIGNO: ReadonlySet<string> = new Set([
  'cadera_x',
  'cadera_gira',
  'cadera_ladea',
  'tronco_gira',
  'tronco_ladea',
  'cabeza_gira',
  'cabeza_ladea',
  'ojos_gira',
]);

/** El mismo mando visto en un espejo: el del otro lado, o el mismo con el signo cambiado. */
export function reflejar(mando: Mando): { mando: Mando; signo: 1 | -1 } {
  const otro = mando.replace(/_(izq|der)$/, (_, lado) => (lado === 'izq' ? '_der' : '_izq'));
  return { mando: otro as Mando, signo: CAMBIAN_DE_SIGNO.has(mando) ? -1 : 1 };
}

export function espejo(postura: Postura): Postura {
  return Object.fromEntries(
    Object.entries(postura).map(([mando, valor]) => {
      const { mando: otro, signo } = reflejar(mando as Mando);
      return [otro, valor * signo];
    }),
  );
}
