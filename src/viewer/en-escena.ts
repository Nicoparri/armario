import { create } from 'zustand';

import type { Plato } from './plato';

type EnEscena = {
  /** El plató que se está viendo. `null` mientras no hay ninguno. */
  plato: Plato | null;
  /** El ambiente que se ve, que no es el elegido hasta que termina de abrirse. */
  ambiente: string | null;
};

/** Lo que hay en el visor, para la interfaz que va encima. */
export const useEnEscena = create<EnEscena>(() => ({ plato: null, ambiente: null }));

export const platoActual = () => useEnEscena.getState().plato;
