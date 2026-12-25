import { base } from '@/db/base';

/** Los archivos que se están leyendo: los apunta `entorno.ts`. */
export const lecturas = new Set<Promise<unknown>>();

const unaVuelta = () => new Promise((seguir) => setTimeout(seguir));

/**
 * Espera a que termine de leerse o de guardarse lo que haya pendiente en los archivos y en la base:
 * escribir en toda ella va detrás de lo anterior. Con una espera fija, un test fallaría a veces con el
 * ordenador cargado.
 */
export async function reposar() {
  // Dos veces: al acabar de guardar se suele leer o guardar algo más.
  for (let i = 0; i < 2; i++) {
    await unaVuelta();
    await Promise.allSettled(lecturas);
    const db = await base();
    await db.transaction(db.objectStoreNames, 'readwrite').done;
  }
  await unaVuelta();
}
