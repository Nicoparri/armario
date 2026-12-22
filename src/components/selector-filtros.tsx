import { useId, useState } from 'react';

import { CATALOGO } from '@/catalog/catalogo';
import {
  alternarOpcion,
  FILTROS,
  NOMBRES_FILTRO,
  opcionesDe,
  type Filtro,
  type Filtros,
} from '@/catalog/filtros';
import { COLORES, type Color } from '@/catalog/tipos';
import { Icono } from './icono';
import estilos from './selector-filtros.module.css';

type Props = { filtros: Filtros; alCambiar: (filtros: Filtros) => void };

/** Cuatro filtros en una fila. Al tocar uno se despliegan debajo sus opciones. */
export function SelectorFiltros({ filtros, alCambiar }: Props) {
  const [desplegado, setDesplegado] = useState<Filtro | null>(null);
  const id = useId();

  return (
    <div className={estilos.filtros} role="group" aria-label="Filtros">
      <div className={estilos.fila}>
        {NOMBRES_FILTRO.map((filtro) => {
          const elegidas = filtros[filtro].length;
          return (
            <button
              key={filtro}
              type="button"
              className={estilos.filtro}
              data-activo={elegidas > 0}
              aria-expanded={desplegado === filtro}
              aria-controls={id}
              onClick={() => setDesplegado(desplegado === filtro ? null : filtro)}
            >
              {FILTROS[filtro].nombre}
              {/* El número ocupa el sitio de la flecha: así la fila apenas cambia de ancho. */}
              {elegidas > 0 ? (
                <span aria-label={elegidas === 1 ? '1 elegida' : `${elegidas} elegidas`}>
                  {elegidas}
                </span>
              ) : (
                <Icono nombre="desplegar" />
              )}
            </button>
          );
        })}
      </div>

      <div id={id} className={estilos.opciones} hidden={!desplegado}>
        {desplegado &&
          opcionesDe(CATALOGO, desplegado).map((opcion) => (
            <button
              key={opcion}
              type="button"
              className={estilos.opcion}
              aria-pressed={(filtros[desplegado] as string[]).includes(opcion)}
              onClick={() => alCambiar(alternarOpcion(filtros, desplegado, opcion))}
            >
              {desplegado === 'colors' && (
                <i style={{ background: COLORES[opcion as Color].muestra }} />
              )}
              {FILTROS[desplegado].opciones[opcion]}
            </button>
          ))}
      </div>
    </div>
  );
}
