import {
  openDB,
  type DBSchema,
  type IDBPDatabase,
  type IDBPTransaction,
  type StoreKey,
  type StoreNames,
  type StoreValue,
} from 'idb';

import type { ArchivoCabeza } from './avatar';
import type { Outfit } from './outfits';
import type { ArchivoPortada } from './portadas';
import type { Preferencias } from './preferencias';
import type { Sesion } from './sesion';

export interface Esquema extends DBSchema {
  avatar: { key: string; value: ArchivoCabeza };
  outfits: { key: string; value: Outfit };
  /** Con el identificador de su outfit. */
  portadas: { key: string; value: ArchivoPortada };
  preferencias: { key: keyof Preferencias; value: string };
  sesion: { key: string; value: Sesion };
}
type Almacen = StoreNames<Esquema>;

let conexion: Promise<IDBPDatabase<Esquema>> | undefined;
let alBloquearse = () => {};

/** Aviso para cuando otra pestaña con una versión anterior impide actualizar la base. */
export const avisarSiSeBloquea = (aviso: () => void) => {
  alBloquearse = aviso;
};

const olvidar = () => {
  conexion = undefined;
};

function anular(tx: { abort: () => void }) {
  try {
    tx.abort();
  } catch {
    // Ya la había anulado el navegador.
  }
}

/** Si falla, se anula la actualización entera y la base sigue en la versión anterior. */
async function completarOutfits(tx: IDBPTransaction<Esquema, Almacen[], 'versionchange'>) {
  tx.done.catch(() => {});
  try {
    const outfits = tx.objectStore('outfits');
    for (const outfit of await outfits.getAll()) {
      await outfits.put({ ...outfit, favorito: false, etiquetas: [], ambiente: null });
    }
  } catch {
    anular(tx);
  }
}

function abrir() {
  return openDB<Esquema>('armario', 3, {
    // Cada paso parte de la versión anterior y conserva lo guardado. Los publicados no se cambian.
    upgrade(db, anterior, _nueva, tx) {
      if (anterior < 1) db.createObjectStore('avatar');
      if (anterior < 2) {
        db.createObjectStore('outfits', { keyPath: 'id' });
        db.createObjectStore('sesion');
      }
      if (anterior < 3) {
        db.createObjectStore('portadas');
        db.createObjectStore('preferencias');
        completarOutfits(tx);
      }
    },
    blocked: () => alBloquearse(),
    // Otra pestaña necesita actualizar la base: esta suelta la suya y la reabre al usarla.
    blocking(_actual, _nueva, evento) {
      (evento.target as IDBDatabase).close();
      olvidar();
    },
    // iOS puede cerrar la base en segundo plano: la próxima operación la vuelve a abrir.
    terminated: olvidar,
  });
}

export function base() {
  conexion ??= abrir().catch((error: unknown) => {
    olvidar();
    throw error;
  });
  return conexion;
}

/** Todo lo de un almacén, leído de una vez: cada clave con su valor. */
export async function leerTodo<A extends Almacen>(
  almacen: A,
): Promise<[StoreKey<Esquema, A>, StoreValue<Esquema, A>][]> {
  const { store, done } = (await base()).transaction(almacen);
  const [claves, valores] = await Promise.all([store.getAllKeys(), store.getAll(), done]);
  return claves.map((clave, i) => [clave, valores[i]]);
}

/** Lee y escribe de una vez: nadie cambia nada en medio y, si algo falla, nada queda a medias. */
export async function enTransaccion<A extends Almacen, T>(
  almacenes: A[],
  tarea: (tx: IDBPTransaction<Esquema, A[], 'readwrite'>) => Promise<T>,
): Promise<T> {
  const tx = (await base()).transaction(almacenes, 'readwrite');
  // Si falla antes de esperarla, su rechazo quedaría sin atender.
  tx.done.catch(() => {});
  try {
    const resultado = await tarea(tx);
    await tx.done;
    return resultado;
  } catch (error) {
    anular(tx);
    throw error;
  }
}

/** Pide al navegador que no borre los datos si falta espacio. Puede negarse: no es un error. */
export async function pedirPersistencia(): Promise<void> {
  await navigator.storage?.persist?.().catch(() => false);
}
