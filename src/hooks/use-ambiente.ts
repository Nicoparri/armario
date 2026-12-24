import { AMBIENTE_INICIAL, buscarAmbiente } from '@/ambientes/ambientes';
import type { Ambiente } from '@/ambientes/tipos';
import { usePreferencias } from '@/estado/preferencias';
import { useEnEscena } from '@/viewer/en-escena';

/** El sitio que se está viendo. Mientras se abre el que se acaba de elegir, sigue siendo el de antes. */
export function useAmbiente(): Ambiente {
  const enEscena = useEnEscena((estado) => estado.ambiente);
  const elegido = usePreferencias((estado) => estado.ambiente);
  return (buscarAmbiente(enEscena ?? elegido) ?? buscarAmbiente(AMBIENTE_INICIAL))!;
}
