import { base, enTransaccion, leerTodo } from './base';

/**
 * Foto del avatar con un outfit puesto. Se guarda como `ArrayBuffer` porque en Safari los `Blob` de
 * IndexedDB dan problemas. No va en la copia de seguridad: se puede volver a hacer.
 */
export type ArchivoPortada = {
  datos: ArrayBuffer;
  /** Formato de la imagen, como `image/webp`. */
  tipo: string;
  /** Resume lo que sale en ella. Si no coincide con lo que debería salir, ha caducado. */
  firma: string;
  /** La ha elegido el usuario: no caduca. */
  propia: boolean;
};

/** Cada una con el identificador de su outfit. */
export const leerPortadas = (): Promise<[string, ArchivoPortada][]> => leerTodo('portadas');

export const leerPortada = async (id: string): Promise<ArchivoPortada | undefined> =>
  (await base()).get('portadas', id);

/**
 * Devuelve la que queda, o `undefined` si el outfit ya no existe. Mientras se hacía la foto, aquí o
 * en otra pestaña, el usuario puede haber elegido la suya: una automática no la sustituye.
 */
export const guardarPortada = (
  id: string,
  portada: ArchivoPortada,
): Promise<ArchivoPortada | undefined> =>
  enTransaccion(['outfits', 'portadas'], async (tx) => {
    if ((await tx.objectStore('outfits').getKey(id)) === undefined) return undefined;
    const portadas = tx.objectStore('portadas');
    const anterior = await portadas.get(id);
    if (anterior?.propia && !portada.propia) return anterior;
    await portadas.put(portada, id);
    return portada;
  });

export async function borrarPortada(id: string): Promise<void> {
  await (await base()).delete('portadas', id);
}
