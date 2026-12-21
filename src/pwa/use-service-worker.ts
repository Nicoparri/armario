import { useEffect, useState } from 'react';
import { Workbox } from 'workbox-window';

import { rutaPublica } from '@/utils/ruta-publica';

export type EstadoOffline = 'no-disponible' | 'descargando' | 'lista' | 'error';

export function useServiceWorker() {
  const [estado, setEstado] = useState<EstadoOffline>('no-disponible');
  const [actualizar, setActualizar] = useState<(() => void) | null>(null);

  useEffect(() => {
    if (process.env.NODE_ENV !== 'production' || !('serviceWorker' in navigator)) return;

    const wb = new Workbox(rutaPublica('sw.js'), { scope: rutaPublica('') });
    let vigente = true;

    wb.addEventListener('waiting', () => {
      setActualizar(() => () => {
        wb.addEventListener('controlling', () => window.location.reload());
        wb.messageSkipWaiting();
      });
    });

    // Una app instalada puede pasar días abierta: busca versión nueva al volver a ella.
    const alVolver = () => {
      if (document.visibilityState === 'visible') wb.update().catch(() => {});
    };

    wb.register()
      .then((registro) => {
        if (!vigente || !registro) return;
        document.addEventListener('visibilitychange', alVolver);
        if (registro.active) {
          setEstado('lista');
          return;
        }
        setEstado('descargando');
        const instalando = registro.installing ?? registro.waiting;
        instalando?.addEventListener('statechange', () => {
          if (instalando.state === 'activated') setEstado('lista');
          if (instalando.state === 'redundant') setEstado('error');
        });
      })
      .catch(() => {
        if (vigente) setEstado('error');
      });

    return () => {
      vigente = false;
      document.removeEventListener('visibilitychange', alVolver);
    };
  }, []);

  return { estado, actualizar };
}
