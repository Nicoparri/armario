import { useRef, type ReactNode } from 'react';

import { PANTALLA_ANCHA, useMedia } from '@/hooks/use-media';
import { useTapa } from '@/hooks/use-tapa';
import type { Reparto } from './secciones';
import estilos from './panel.module.css';

type Props = {
  reparto: Reparto;
  children: ReactNode;
};

/** Lo que una sección pone encima del avatar. Le dice al visor cuánto tapa. */
export function Panel({ reparto, children }: Props) {
  const panel = useRef<HTMLDivElement>(null);
  const ancha = useMedia(PANTALLA_ANCHA);
  useTapa(panel, ancha ? 'derecha' : reparto === 'pagina' ? null : 'abajo');
  return (
    <div ref={panel} className={estilos.panel} data-reparto={reparto}>
      {children}
    </div>
  );
}
