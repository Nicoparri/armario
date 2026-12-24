import { usePreferencias } from '@/estado/preferencias';
import { useMedia } from './use-media';

const SIN_MOVIMIENTO = '(prefers-reduced-motion: reduce)';

/** Sin animaciones: porque lo pide el dispositivo o porque se ha elegido en Ajustes. */
export function useQuieto(): boolean {
  const delDispositivo = useMedia(SIN_MOVIMIENTO);
  const elegido = usePreferencias(({ movimiento }) => movimiento === 'quieto');
  return delDispositivo || elegido;
}

/** Lo mismo, fuera de un componente. */
export const estaQuieto = () =>
  usePreferencias.getState().movimiento === 'quieto' || window.matchMedia(SIN_MOVIMIENTO).matches;
