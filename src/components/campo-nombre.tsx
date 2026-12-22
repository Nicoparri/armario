import { useEffect, useId, useRef, useState, type ReactNode } from 'react';

import { limpiarNombre, LARGO_NOMBRE } from '@/db/outfits';
import estilos from './campo-nombre.module.css';

type Props = {
  inicial?: string;
  /** Recibe el nombre limpio; nunca vacío. */
  alEnviar: (nombre: string) => void;
  children: ReactNode;
};

/** Formulario de una línea con el nombre de un outfit. */
export function CampoNombre({ inicial = '', alEnviar, children }: Props) {
  const [nombre, setNombre] = useState(inicial);
  const [falta, setFalta] = useState(false);
  const id = useId();
  const campo = useRef<HTMLInputElement>(null);

  // `autoFocus` llega antes de que se abra el diálogo, que entonces enfoca su primer botón.
  useEffect(() => {
    campo.current?.focus();
  }, []);

  return (
    <form
      className={estilos.formulario}
      noValidate
      onSubmit={(evento) => {
        evento.preventDefault();
        const limpio = limpiarNombre(nombre);
        setFalta(!limpio);
        if (limpio) alEnviar(limpio);
      }}
    >
      <label htmlFor={id}>Nombre</label>
      <input
        ref={campo}
        id={id}
        value={nombre}
        maxLength={LARGO_NOMBRE}
        placeholder="Por ejemplo, Domingo de lluvia"
        autoComplete="off"
        enterKeyHint="done"
        aria-invalid={falta}
        aria-describedby={falta ? `${id}-error` : undefined}
        onFocus={(evento) => evento.currentTarget.select()}
        onChange={(evento) => {
          setNombre(evento.target.value);
          setFalta(false);
        }}
      />
      {falta && (
        <p id={`${id}-error`} role="alert">
          Escribe un nombre para reconocerlo después.
        </p>
      )}
      {children}
    </form>
  );
}
