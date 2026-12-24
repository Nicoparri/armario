import { create } from 'zustand';

import { avisarSiSeBloquea } from '@/db/base';
import { registrarServiceWorker } from '@/pwa/pwa';
import { MANIQUI } from '@/viewer/avatar';
import { cargarModelo } from '@/viewer/modelos';
import { avisar } from './avisos';
import { cargarCabeza } from './cabeza';
import { cargarOutfits } from './outfits';
import { cargarPortadas } from './portadas';
import { iniciarPreferencias } from './preferencias';
import { iniciarVestidor } from './vestidor';

type Inicio = {
  /** Hasta que no se sabe qué lleva puesto, el avatar no se muestra: aparecería sin ropa. */
  listo: boolean;
  /** Otra pestaña con una versión anterior no deja abrir la base. */
  bloqueada: boolean;
  /** No se ha podido leer lo guardado, que no es lo mismo que no tener nada. */
  fallo: boolean;
};

export const useInicio = create<Inicio>(() => ({
  listo: false,
  bloqueada: false,
  fallo: false,
}));

let iniciado = false;

export async function iniciar() {
  if (iniciado) return;
  iniciado = true;
  const datos = leerGuardado();
  registrarServiceWorker(datos.then(() => cargarModelo(MANIQUI)));
  await datos;
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState !== 'visible') return;
    if (useInicio.getState().fallo) leerGuardado();
    // Otra pestaña puede haber cambiado los outfits mientras esta no se veía.
    else cargarOutfits().then(cargarPortadas, () => {});
  });
}

/** Se puede repetir si falla. */
export async function leerGuardado() {
  useInicio.setState({ fallo: false });
  avisarSiSeBloquea(() => useInicio.setState({ bloqueada: true }));
  const resultados = await Promise.allSettled([
    cargarOutfits(),
    cargarCabeza(),
    iniciarVestidor(() => avisar('No se ha podido recordar lo que llevas puesto.')),
    iniciarPreferencias(() => avisar('No se han podido recordar tus preferencias.')),
  ]);
  const fallo = resultados.some(({ status }) => status === 'rejected');
  useInicio.setState({ listo: true, bloqueada: false, fallo });
  // Sin esperarlas: no hacen falta para empezar.
  cargarPortadas();
}
