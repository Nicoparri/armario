import { useState } from 'react';

import { avisar } from '@/estado/avisos';
import { OutfitBorrado } from '@/estado/outfits';

const NO_GUARDADO =
  'No se ha podido guardar en este dispositivo. Comprueba que queda espacio libre.';

/**
 * Para los diálogos que guardan algo. `ocupado` es para sus botones: así tocar dos veces no lo
 * guarda dos veces. Si falla, el diálogo sigue abierto con `error` y no se pierde lo escrito.
 */
export function useTarea(alTerminar: () => void) {
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function hacer(tarea: () => Promise<void>, hecho: string) {
    setOcupado(true);
    setError(null);
    try {
      await tarea();
    } catch (motivo) {
      setError(motivo instanceof OutfitBorrado ? motivo.message : NO_GUARDADO);
      setOcupado(false);
      return;
    }
    avisar(hecho);
    alTerminar();
  }

  return { hacer, ocupado, error };
}
