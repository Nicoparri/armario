import { useCallback, useSyncExternalStore } from 'react';

/** Indica si se cumple una condición de CSS, como `(prefers-color-scheme: dark)`. */
export function useMedia(condicion: string): boolean {
  const escuchar = useCallback(
    (avisar: () => void) => {
      const lista = window.matchMedia(condicion);
      lista.addEventListener('change', avisar);
      return () => lista.removeEventListener('change', avisar);
    },
    [condicion],
  );
  return useSyncExternalStore(escuchar, () => window.matchMedia(condicion).matches);
}

export const useOscuro = () => useMedia('(prefers-color-scheme: dark)');

/**
 * Visor y panel a la vez: también en un móvil pequeño en horizontal, donde uno encima de otro no
 * caben. Es la condición de todas las hojas de estilo, y lo comprueba `use-media.test.ts`.
 */
export const PANTALLA_ANCHA = '(min-width: 45rem), (min-width: 35rem) and (max-height: 30rem)';
