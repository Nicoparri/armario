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
import { avisar } from './avisos';
import { sePuedeAbrir } from './cabeza';
import { leerGuardado } from './inicio';

const TAMANO_MAXIMO = 40 * 1024 * 1024;

function descargar(archivo: File) {
  const url = URL.createObjectURL(archivo);
  const enlace = document.createElement('a');
  enlace.href = url;
  enlace.download = archivo.name;
  enlace.click();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

async function compartir(archivo: File) {
  try {
    await navigator.share({ files: [archivo] });
  } catch (error) {
    const motivo = error instanceof DOMException ? error.name : '';
    // Cancelado, o ya hay un menú abierto porque se ha tocado dos veces.
    if (motivo === 'AbortError' || motivo === 'InvalidStateError') return;
    // Safari exige un toque reciente, y preparar la copia puede tardar más que eso.
    if (motivo === 'NotAllowedError') {
      avisar('La copia está lista.', { texto: 'Guardar', alPulsar: () => compartir(archivo) });
      return;
    }
    descargar(archivo);
  }
}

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
  if (instaladaEnIOS() && navigator.canShare?.({ files: [archivo] })) compartir(archivo);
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
  await leerGuardado();
}
