import type { ButtonHTMLAttributes, ReactNode } from 'react';

import estilos from './boton.module.css';
import { Icono, type NombreIcono } from './icono';

type Base = Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'className' | 'type'>;

type Props = Base & {
  /** `principal`: la acción de la pantalla. `peligro`: borra algo. */
  tipo?: 'principal' | 'normal' | 'peligro';
  icono?: NombreIcono;
  /** Dentro de un formulario, lo envía. */
  enviar?: boolean;
  /** No responde mientras termina lo que ha empezado. A diferencia de `disabled`, conserva el foco. */
  ocupado?: boolean;
  children: ReactNode;
};

/** Una etiqueta de tela que se puede pulsar. */
export function Boton({ tipo = 'normal', icono, enviar, ocupado, onClick, children, ...resto }: Props) {
  return (
    <button
      {...resto}
      type={enviar ? 'submit' : 'button'}
      className={`${estilos.boton} ${estilos[tipo]}`}
      aria-disabled={ocupado || undefined}
      onClick={ocupado ? (evento) => evento.preventDefault() : onClick}
    >
      {icono && <Icono nombre={icono} />}
      {children}
    </button>
  );
}

type PropsIcono = Base & {
  icono: NombreIcono;
  etiqueta: string;
  relleno?: boolean;
  /** Va suelto encima del avatar, y no dentro de un panel. */
  flota?: boolean;
};

export function BotonIcono({ icono, etiqueta, relleno, flota = false, ...resto }: PropsIcono) {
  return (
    <button
      {...resto}
      type="button"
      className={`${estilos.redondo} ${flota ? estilos.flota : ''}`}
      aria-label={etiqueta}
      title={etiqueta}
    >
      <Icono nombre={icono} relleno={relleno} />
    </button>
  );
}
