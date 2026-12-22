import { create } from 'zustand';

type Accion = { texto: string; alPulsar: () => void };
export type Aviso = { id: number; texto: string; accion?: Accion };

/** Un solo aviso a la vez: el nuevo sustituye al anterior. */
export const useAvisos = create<{ aviso: Aviso | null }>(() => ({ aviso: null }));

let siguiente = 0;

/** Devuelve su identificador, para poder cerrarlo. */
export function avisar(texto: string, accion?: Accion): number {
  siguiente += 1;
  useAvisos.setState({ aviso: { id: siguiente, texto, accion } });
  return siguiente;
}

/** Si ya se ve otro aviso, no hace nada. */
export function cerrarAviso(id: number) {
  if (useAvisos.getState().aviso?.id === id) useAvisos.setState({ aviso: null });
}
