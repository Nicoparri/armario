import { useLayoutEffect, type RefObject } from 'react';

import { tapar } from '@/estado/escena';
import type { Margenes } from '@/viewer/orbita';

/**
 * Avisa al visor de lo que un panel le quita por un lado, para que el avatar se centre en el resto.
 * Con `null` no tapa nada, como cuando la sección ocupa toda la pantalla.
 */
export function useTapa(panel: RefObject<HTMLElement | null>, lado: keyof Margenes | null) {
  useLayoutEffect(() => {
    const elemento = panel.current;
    if (!elemento || !lado) return;
    const medir = () => {
      const { left, right, top, bottom } = elemento.getBoundingClientRect();
      const { innerWidth: ancho, innerHeight: alto } = window;
      tapar({ [lado]: { arriba: bottom, derecha: ancho - left, abajo: alto - top, izquierda: right }[lado] });
    };
    medir();
    const vigia = new ResizeObserver(medir);
    vigia.observe(elemento);
    window.addEventListener('resize', medir);
    return () => {
      vigia.disconnect();
      window.removeEventListener('resize', medir);
      tapar({ [lado]: 0 });
    };
  }, [panel, lado]);
}
