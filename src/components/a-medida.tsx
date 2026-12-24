import { useMemo } from 'react';

import { componerAMedida, LETRA, type Corte } from '@/theme/letra';
import estilos from './a-medida.module.css';

type Props = Partial<Corte> & Pick<Corte, 'ancho'> & { texto: string };

/** Un nombre con la letra cortada para llenar justo el ancho, en las líneas que hagan falta. */
export function AMedida({ texto, ancho, cuerpo = 24, minimo = 9, maximo = 38, lineas = 3 }: Props) {
  const cortadas = useMemo(
    () => componerAMedida(texto, { ancho, cuerpo, minimo, maximo, lineas }),
    [texto, ancho, cuerpo, minimo, maximo, lineas],
  );
  return (
    <span className={estilos.aMedida} style={{ width: ancho, fontWeight: LETRA.peso }}>
      {cortadas.map((linea, i) => (
        <span
          key={i}
          style={{ fontSize: `${linea.cuerpo.toFixed(2)}px`, fontStretch: `${linea.anchura.toFixed(2)}%` }}
        >
          {linea.texto}
          {/* Para quien lo oye o lo copia, es un solo texto. */}
          {i < cortadas.length - 1 && ' '}
        </span>
      ))}
    </span>
  );
}
