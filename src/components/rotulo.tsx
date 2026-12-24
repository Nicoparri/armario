import type { ReactNode, Ref } from 'react';

import { useMedia } from '@/hooks/use-media';
import { AMedida } from './a-medida';
import estilos from './rotulo.module.css';

type Props = {
  titulo: string;
  detalle: string;
  /** Cosido: está guardado. Suelto: hay cambios que se pueden perder. */
  costura?: 'cosido' | 'suelto';
  ref?: Ref<HTMLElement>;
  children?: ReactNode;
};

/** Cuánto ocupa el nombre según el sitio que deja el avatar, en píxeles. */
const GRANDE = { ancho: 188, cuerpo: 32, maximo: 50 };
const NORMAL = { ancho: 122, cuerpo: 22, maximo: 34 };
const PEQUENO = { ancho: 98, cuerpo: 19, maximo: 27 };

/** El título de lo que se ve, como la etiqueta de una prenda, encima del avatar. */
export function Rotulo({ titulo, detalle, costura, ref, children }: Props) {
  const cabeGrande = useMedia('(min-width: 60rem) and (min-height: 32rem)');
  const cabeNormal = useMedia('(min-width: 22rem)');
  const medidas = cabeGrande ? GRANDE : cabeNormal ? NORMAL : PEQUENO;
  return (
    <header ref={ref} className={estilos.rotulo} style={{ '--ancho': `${medidas.ancho}px` }}>
      <div className={estilos.tela} data-costura={costura}>
        <h1 tabIndex={-1}>
          <AMedida texto={titulo} {...medidas} minimo={11} />
        </h1>
        <p>{detalle}</p>
      </div>
      {children && <div className={estilos.acciones}>{children}</div>}
    </header>
  );
}
