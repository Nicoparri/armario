import { Workbox } from 'workbox-window';
import { create } from 'zustand';

import { avisar } from '@/estado/avisos';
import { rutaPublica } from '@/utils/ruta-publica';

export type EstadoOffline = 'no-disponible' | 'descargando' | 'lista' | 'error';

type Pwa = {
  offline: EstadoOffline;
  /** Cambia a la versión nueva y recarga. `null` si ya se usa la última. */
  actualizar: (() => void) | null;
};

export const usePwa = create<Pwa>(() => ({ offline: 'no-disponible', actualizar: null }));

const informar = (offline: EstadoOffline) => usePwa.setState({ offline });

/**
 * Se llama una vez, al arrancar. En la primera visita espera a que se vea el avatar: descargar toda
 * la app a la vez le quitaría conexión.
 */
export async function registrarServiceWorker(avatarALaVista: Promise<unknown>) {
  if (process.env.NODE_ENV !== 'production' || !('serviceWorker' in navigator)) return;
  const registro = await navigator.serviceWorker.getRegistration().catch(() => undefined);
  if (!registro?.active) {
    informar('descargando');
    await avatarALaVista.catch(() => {});
  }
  await descargar();
}

/** Registra el service worker, que descarga la app entera. Si falla, se puede repetir. */
export async function descargar() {
  const wb = new Workbox(rutaPublica('sw.js'), { scope: rutaPublica('') });
  wb.addEventListener('waiting', () => {
    const actualizar = async () => {
      const registro = await navigator.serviceWorker.getRegistration();
      // Si ya se ha actualizado desde otra pestaña, a esta solo le falta recargar.
      if (!registro?.waiting) return window.location.reload();
      wb.addEventListener('controlling', () => window.location.reload());
      wb.messageSkipWaiting();
    };
    usePwa.setState({ actualizar });
  });

  try {
    const registro = await wb.register();
    if (!registro) return;
    // Una app instalada puede pasar días abierta: busca versión nueva al volver a ella.
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') wb.update().catch(() => {});
    });
    if (registro.active) {
      informar('lista');
      return;
    }
    informar('descargando');
    const instalando = registro.installing ?? registro.waiting;
    instalando?.addEventListener('statechange', () => {
      if (instalando.state === 'redundant') informar('error');
      if (instalando.state !== 'activated') return;
      informar('lista');
      avisar('Lista para usar sin conexión');
    });
  } catch {
    informar('error');
  }
}
