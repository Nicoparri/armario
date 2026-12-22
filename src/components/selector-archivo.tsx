import { useRef, type ReactNode } from 'react';

import { Boton } from './boton';

type Props = {
  etiqueta: string;
  ocupado: boolean;
  alElegir: (archivo: File) => void;
  children: ReactNode;
};

/** Sin `accept`: iOS puede dejar en gris los archivos que no reconoce. Se validan al abrirlos. */
export function SelectorArchivo({ etiqueta, ocupado, alElegir, children }: Props) {
  const selector = useRef<HTMLInputElement>(null);
  return (
    <>
      <Boton ocupado={ocupado} onClick={() => selector.current?.click()}>
        {ocupado ? 'Comprobando…' : children}
      </Boton>
      <input
        ref={selector}
        type="file"
        hidden
        aria-label={etiqueta}
        onChange={(evento) => {
          const archivo = evento.target.files?.[0];
          evento.target.value = '';
          if (archivo) alElegir(archivo);
        }}
      />
    </>
  );
}
