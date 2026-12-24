import { base, leerTodo } from './base';

const MOVIMIENTOS = ['auto', 'quieto'] as const;

export type Preferencias = {
  /** Identificador del ambiente. Quien lo usa comprueba que existe. */
  ambiente: string;
  /** `auto`: se mueve, salvo que el dispositivo pida menos movimiento. `quieto`: nunca. */
  movimiento: (typeof MOVIMIENTOS)[number];
};

export const CLAVES = ['ambiente', 'movimiento'] as const satisfies (keyof Preferencias)[];

/** Se queda con lo que entiende esta versión; lo demás es como si no se hubiera elegido. */
export function reconocer({
  ambiente,
  movimiento,
}: Record<string, unknown>): Partial<Preferencias> {
  const elegidas: Partial<Preferencias> = {};
  if (typeof ambiente === 'string' && ambiente) elegidas.ambiente = ambiente;
  const conocido = MOVIMIENTOS.find((opcion) => opcion === movimiento);
  if (conocido) elegidas.movimiento = conocido;
  return elegidas;
}

/** Solo las que se han elegido alguna vez. */
export async function leerPreferencias(): Promise<Partial<Preferencias>> {
  return reconocer(Object.fromEntries(await leerTodo('preferencias')));
}

export async function guardarPreferencia(clave: keyof Preferencias, valor: string): Promise<void> {
  await (await base()).put('preferencias', valor, clave);
}
