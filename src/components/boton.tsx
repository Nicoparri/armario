import type { ButtonHTMLAttributes, ReactNode } from 'react';

import estilos from './boton.module.css';
import { Icono } from './icono';

type Base = Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'className' | 'type'>;

type Props = Base & {
  /** `principal`: la acción de la pantalla. `peligro`: borra algo. */
  tipo?: 'principal' | 'normal' | 'peligro';
  /** Dentro de un formulario, lo envía. */
  enviar?: boolean;
  /** No responde mientras termina lo que ha empezado. A diferencia de `disabled`, conserva el foco. */
  ocupado?: boolean;
  children: ReactNode;
};

export function Boton({ tipo = 'normal', enviar, ocupado, onClick, children, ...resto }: Props) {
  return (
    <button
      {...resto}
      type={enviar ? 'submit' : 'button'}
      className={`${estilos.boton} ${estilos[tipo]}`}
      aria-disabled={ocupado || undefined}
      onClick={ocupado ? (evento) => evento.preventDefault() : onClick}
    >
      {children}
    </button>
  );
}

type PropsIcono = Base & { icono: Parameters<typeof Icono>[0]['nombre']; etiqueta: string };

export function BotonIcono({ icono, etiqueta, ...resto }: PropsIcono) {
  return (
    <button {...resto} type="button" className={estilos.redondo} aria-label={etiqueta} title={etiqueta}>
      <Icono nombre={icono} />
    </button>
  );
}
