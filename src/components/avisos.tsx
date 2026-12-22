import { useEffect, useState } from 'react';

import { cerrarAviso, useAvisos, type Aviso } from '@/estado/avisos';
import { leerGuardado, useInicio } from '@/estado/inicio';
import { usePwa } from '@/pwa/pwa';
import { enfocarTitulo } from '@/utils/foco';
import estilos from './avisos.module.css';
import { Icono } from './icono';

/** Con acción hace falta más tiempo para leerlo y decidir. */
const DURACION = { simple: 4500, conAccion: 9000 };

/** Uno a la vez. Los breves tienen prioridad; los demás se quedan mientras dure su motivo. */
export function Avisos() {
  const aviso = useAvisos((estado) => estado.aviso);
  return (
    <div className={estilos.avisos} role="status">
      {aviso ? <AvisoBreve key={aviso.id} aviso={aviso} /> : <AvisoFijo />}
    </div>
  );
}

function AvisoFijo() {
  const { bloqueada, fallo } = useInicio();
  const actualizar = usePwa((estado) => estado.actualizar);
  const [masTarde, setMasTarde] = useState(false);

  if (bloqueada) {
    return (
      <div className={estilos.aviso}>
        <p>Cierra las demás pestañas de Armario para terminar de actualizarla.</p>
      </div>
    );
  }
  if (fallo) {
    return (
      <div className={estilos.aviso}>
        <p>No se ha podido leer lo guardado en este dispositivo.</p>
        <button
          type="button"
          onClick={() => {
            enfocarTitulo();
            leerGuardado();
          }}
        >
          Reintentar
        </button>
      </div>
    );
  }
  if (!actualizar || masTarde) return null;
  return (
    <div className={estilos.aviso}>
      <p>Versión nueva</p>
      <button type="button" onClick={actualizar}>
        Actualizar
      </button>
      {/* No se pierde: en Ajustes sigue el botón para actualizar. */}
      <button
        type="button"
        aria-label="Más tarde"
        title="Más tarde"
        onClick={() => {
          enfocarTitulo();
          setMasTarde(true);
        }}
      >
        <Icono nombre="cerrar" />
      </button>
    </div>
  );
}

/** Se cierra solo, salvo que tenga encima el foco o el puntero. */
function AvisoBreve({ aviso: { id, texto, accion } }: { aviso: Aviso }) {
  const [atendido, setAtendido] = useState(false);
  const duracion = accion ? DURACION.conAccion : DURACION.simple;

  useEffect(() => {
    if (atendido) return;
    const espera = setTimeout(() => cerrarAviso(id), duracion);
    return () => clearTimeout(espera);
  }, [atendido, duracion, id]);

  return (
    <div
      className={estilos.aviso}
      onPointerEnter={() => setAtendido(true)}
      onPointerLeave={() => setAtendido(false)}
      onFocus={() => setAtendido(true)}
      onBlur={() => setAtendido(false)}
    >
      <p>{texto}</p>
      {accion && (
        <button
          type="button"
          onClick={() => {
            enfocarTitulo();
            cerrarAviso(id);
            accion.alPulsar();
          }}
        >
          {accion.texto}
        </button>
      )}
    </div>
  );
}
