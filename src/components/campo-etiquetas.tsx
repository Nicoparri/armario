import { useId, useState } from 'react';

import { anadirEtiqueta, claveDe, LARGO_ETIQUETA, MAXIMO_ETIQUETAS } from '@/db/etiquetas';
import { etiquetasEnUso, useOutfits } from '@/estado/outfits';
import estilos from './formulario.module.css';
import { Icono } from './icono';

/** Las que se ofrecen, de las que ya se usan. */
const SUGERIDAS = 6;

type Props = {
  etiquetas: string[];
  alCambiar: (etiquetas: string[]) => void;
  /** Lo escrito y todavía sin añadir: quien guarda lo añade también. */
  pendiente: string;
  alEscribir: (texto: string) => void;
};

export function CampoEtiquetas({ etiquetas, alCambiar, pendiente, alEscribir }: Props) {
  const id = useId();
  const outfits = useOutfits((estado) => estado.outfits);
  const [enUso] = useState(() => etiquetasEnUso(outfits));
  const caben = etiquetas.length < MAXIMO_ETIQUETAS;
  const claves = etiquetas.map(claveDe);
  const sugeridas = enUso.filter((etiqueta) => !claves.includes(claveDe(etiqueta))).slice(0, SUGERIDAS);

  const anadir = (etiqueta: string) => {
    alCambiar(anadirEtiqueta(etiquetas, etiqueta, enUso));
    alEscribir('');
  };

  return (
    <div className={estilos.campo}>
      <label htmlFor={id}>Etiquetas</label>
      <div className={estilos.etiquetas}>
        {etiquetas.map((etiqueta) => (
          <button
            key={etiqueta}
            type="button"
            className={estilos.puesta}
            aria-label={`Quitar etiqueta ${etiqueta}`}
            onClick={() => alCambiar(etiquetas.filter((otra) => otra !== etiqueta))}
          >
            {etiqueta}
            <Icono nombre="cerrar" />
          </button>
        ))}
        {caben && (
          <input
            id={id}
            value={pendiente}
            maxLength={LARGO_ETIQUETA}
            placeholder={etiquetas.length ? 'Otra' : 'Trabajo, viaje…'}
            autoComplete="off"
            enterKeyHint="enter"
            onChange={({ target }) => {
              // Una coma las separa, como al escribir una lista.
              if (target.value.endsWith(',')) anadir(target.value.slice(0, -1));
              else alEscribir(target.value);
            }}
            onKeyDown={(evento) => {
              // Vacío, la tecla guarda el outfit, como en los demás campos.
              if (evento.key !== 'Enter' || !pendiente.trim()) return;
              evento.preventDefault();
              anadir(pendiente);
            }}
          />
        )}
      </div>
      {caben && sugeridas.length > 0 && (
        <div className={estilos.sugeridas} role="group" aria-label="Etiquetas que ya usas">
          {sugeridas.map((etiqueta) => (
            <button key={etiqueta} type="button" onClick={() => anadir(etiqueta)}>
              <Icono nombre="mas" />
              {etiqueta}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
