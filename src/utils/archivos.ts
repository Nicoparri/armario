export function descargar(archivo: File) {
  const url = URL.createObjectURL(archivo);
  const enlace = document.createElement('a');
  enlace.href = url;
  enlace.download = archivo.name;
  enlace.click();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

export const sePuedeCompartir = (archivo: File): boolean =>
  navigator.canShare?.({ files: [archivo] }) ?? false;

/**
 * Abre el menú Compartir del dispositivo; si no puede, descarga el archivo. `alCaducar`: Safari exige
 * un toque reciente y preparar el archivo ha tardado más que eso, así que hace falta otro.
 */
export async function compartir(archivo: File, alCaducar: () => void) {
  try {
    await navigator.share({ files: [archivo] });
  } catch (error) {
    const motivo = error instanceof DOMException ? error.name : '';
    // Cancelado, o ya hay un menú abierto porque se ha tocado dos veces.
    if (motivo === 'AbortError' || motivo === 'InvalidStateError') return;
    if (motivo === 'NotAllowedError') alCaducar();
    else descargar(archivo);
  }
}
