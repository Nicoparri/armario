import { useEffect, useRef } from 'react';

import { estaQuieto } from './use-quieto';

/** Para una tira que se desliza: al cambiar lo `elegido`, su botón queda a la vista. */
export function useALaVista(elegido: string | null) {
  const tira = useRef<HTMLDivElement>(null);
  useEffect(() => {
    tira.current?.querySelector('[aria-pressed="true"], [aria-current="true"]')?.scrollIntoView({
      block: 'nearest',
      inline: 'center',
      behavior: estaQuieto() ? 'auto' : 'smooth',
    });
  }, [elegido]);
  return tira;
}
