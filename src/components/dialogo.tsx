import { useEffect, useId, useLayoutEffect, useRef, type ReactNode } from 'react';

import { enfocarTitulo } from '@/utils/foco';
import { BotonIcono } from './boton';
import estilos from './dialogo.module.css';

type Props = {
  titulo: string;
  alCerrar: () => void;
  /** Arriba del todo, para que el teclado del móvil no lo tape. */
  conTeclado?: boolean;
  /** Motivo por el que no se ha podido hacer lo que se pedía. */
  error?: string | null;
  children: ReactNode;
};

/** El segundo toque de un doble toque cae fuera de lo que acaba de abrir el primero. */
const DOBLE_TOQUE = 400;

/** Se abre al montarse. Esc, tocar fuera o el aspa lo cierran. */
export function Dialogo({ titulo, alCerrar, conTeclado = false, error, children }: Props) {
  const dialogo = useRef<HTMLDialogElement>(null);
  const pulsadoFuera = useRef(false);
  const abierto = useRef(0);
  const idTitulo = useId();

  // Se cierra antes de salir de la página para que el foco vuelva a donde estaba.
  useLayoutEffect(() => {
    const elemento = dialogo.current;
    elemento?.showModal();
    abierto.current = performance.now();
    return () => elemento?.close();
  }, []);

  // Y si donde estaba ya no existe, como al borrar un outfit, pasa al título.
  useEffect(
    () => () => {
      if (document.activeElement === document.body) enfocarTitulo();
    },
    [],
  );

  return (
    <dialog
      ref={dialogo}
      className={estilos.dialogo}
      data-con-teclado={conTeclado}
      aria-labelledby={idTitulo}
      onCancel={(evento) => {
        evento.preventDefault();
        alCerrar();
      }}
      // Solo si el toque empieza y acaba fuera: seleccionar texto arrastrando puede acabar fuera.
      onPointerDown={(evento) => {
        pulsadoFuera.current =
          evento.target === evento.currentTarget && performance.now() - abierto.current > DOBLE_TOQUE;
      }}
      onClick={(evento) => {
        if (pulsadoFuera.current && evento.target === evento.currentTarget) alCerrar();
      }}
    >
      <div className={estilos.hoja}>
        <header className={estilos.cabecera}>
          <h2 id={idTitulo}>{titulo}</h2>
          <BotonIcono icono="cerrar" etiqueta="Cerrar" onClick={alCerrar} />
        </header>
        {children}
        {error && <p role="alert">{error}</p>}
      </div>
    </dialog>
  );
}
