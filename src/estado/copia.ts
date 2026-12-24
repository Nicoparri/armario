import { pedirPersistencia } from '@/db/base';
import {
  CopiaNoValida,
  escribirCopia,
  leerContenido,
  leerCopia,
  reemplazarContenido,
  type Contenido,
} from '@/db/copia';
import { instaladaEnIOS } from '@/pwa/instalada';
import { compartir, descargar, sePuedeCompartir } from '@/utils/archivos';
import { avisar } from './avisos';
import { sePuedeAbrir } from './cabeza';
import { leerGuardado } from './inicio';
import { preferir } from './preferencias';

const TAMANO_MAXIMO = 40 * 1024 * 1024;

const compartirCopia = (archivo: File): Promise<void> =>
  compartir(archivo, () =>
    avisar('La copia está lista.', { texto: 'Guardar', alPulsar: () => compartirCopia(archivo) }),
  );

/** Con el día de aquí: en UTC, de madrugada sería el anterior. El formato sueco es AAAA-MM-DD. */
export const nombreDeCopia = (momento: Date) =>
  `armario-${momento.toLocaleDateString('sv-SE')}.json`;

/**
 * En la app instalada en iOS una descarga normal no llega a Archivos: se usa el menú Compartir.
 * Termina cuando la copia está preparada, sin esperar a que se cierre ese menú.
 */
export async function exportarCopia() {
  const texto = escribirCopia(await leerContenido());
  const archivo = new File([texto], nombreDeCopia(new Date()), { type: 'application/json' });
  if (instaladaEnIOS() && sePuedeCompartir(archivo)) compartirCopia(archivo);
  else descargar(archivo);
}

/** Lee y comprueba el archivo sin cambiar nada. Lanza `CopiaNoValida`. */
export async function abrirCopia(archivo: File): Promise<Contenido> {
  const contenido = leerCopia(archivo.size > TAMANO_MAXIMO ? '' : await archivo.text());
  if (contenido.cabeza && !(await sePuedeAbrir(contenido.cabeza.datos))) {
    throw new CopiaNoValida('La cabeza de la copia está dañada y no se puede abrir.');
  }
  return contenido;
}

export async function restaurarCopia(contenido: Contenido) {
  await reemplazarContenido(contenido);
  pedirPersistencia();
  // Lo elegido antes de restaurar cuenta como lo más reciente: hay que cambiarlo aquí también.
  if (contenido.preferencias) preferir(contenido.preferencias);
  await leerGuardado();
}
