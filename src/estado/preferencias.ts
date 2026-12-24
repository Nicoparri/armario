import { create } from 'zustand';

import { AMBIENTE_INICIAL } from '@/ambientes/ambientes';
import { CLAVES, guardarPreferencia, leerPreferencias, type Preferencias } from '@/db/preferencias';

/** Lo que hay hasta que se elige otra cosa. */
const DE_FABRICA: Preferencias = { ambiente: AMBIENTE_INICIAL, movimiento: 'auto' };

export const usePreferencias = create<Preferencias>(() => DE_FABRICA);

export const preferir = (elegidas: Partial<Preferencias>) => usePreferencias.setState(elegidas);

const cambiadas = (ahora: Preferencias, antes: Preferencias): Partial<Preferencias> =>
  Object.fromEntries(
    CLAVES.filter((clave) => ahora[clave] !== antes[clave]).map((clave) => [clave, ahora[clave]]),
  );

let dejarDeGuardar = () => {};

/**
 * Recupera lo elegido y, desde ese momento, guarda cada cambio. Funciona como `iniciarVestidor`: si
 * no se puede leer, falla y no guarda nada; si no se puede guardar, avisa solo la primera vez.
 */
export async function iniciarPreferencias(alFallar: () => void) {
  let avisado = false;
  const fallar = () => {
    if (!avisado) alFallar();
    avisado = true;
  };
  // Solo lo que cambia: dos pestañas que eligen cosas distintas no se pisan.
  const guardar = (cambios: Partial<Preferencias>) => {
    for (const clave of CLAVES) {
      const valor = cambios[clave];
      if (valor) guardarPreferencia(clave, valor).catch(fallar);
    }
  };
  const guardadas = await leerPreferencias();
  // Lo que se haya elegido mientras no se podía leer es lo más reciente.
  const elegidas = cambiadas(usePreferencias.getState(), DE_FABRICA);
  dejarDeGuardar();
  preferir({ ...guardadas, ...elegidas });
  dejarDeGuardar = usePreferencias.subscribe((ahora, antes) => guardar(cambiadas(ahora, antes)));
  guardar(elegidas);
}
