import { useEffect, useState } from 'react';

import { cargarModelo } from '@/viewer/modelos';

/** Por debajo de esto, indicar la carga solo sería un parpadeo. */
const PACIENCIA = 300;

/** Si el modelo de lo que se acaba de poner tarda en llegar. Es la misma descarga que la del visor. */
export function useCargando(url: string, puesto: boolean): boolean {
  const [cargando, setCargando] = useState(false);

  useEffect(() => {
    if (!puesto) return;
    const espera = setTimeout(() => setCargando(true), PACIENCIA);
    const terminar = () => {
      clearTimeout(espera);
      setCargando(false);
    };
    cargarModelo(url).then(terminar, terminar);
    return terminar;
  }, [url, puesto]);

  return cargando;
}
