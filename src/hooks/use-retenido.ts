import { useState } from 'react';

/** El último valor de antes de `retener`, hasta que deja de hacerlo. */
export function useRetenido<T>(valor: T, retener: boolean): T {
  const [visto, setVisto] = useState(valor);
  if (retener) return visto;
  if (visto !== valor) setVisto(valor);
  return valor;
}
