import { openDB, type DBSchema, type IDBPDatabase } from 'idb';

import type { ArchivoCabeza } from './avatar';
import type { Outfit } from './outfits';
import type { Sesion } from './sesion';

export interface Esquema extends DBSchema {
  avatar: { key: string; value: ArchivoCabeza };
  outfits: { key: string; value: Outfit };
  sesion: { key: string; value: Sesion };
}

let conexion: Promise<IDBPDatabase<Esquema>> | undefined;
let alBloquearse = () => {};

/** Aviso para cuando otra pestaña con una versión anterior impide actualizar la base. */
export const avisarSiSeBloquea = (aviso: () => void) => {
  alBloquearse = aviso;
};

const olvidar = () => {
  conexion = undefined;
};

function abrir() {
  return openDB<Esquema>('armario', 2, {
    // Cada paso parte de la versión anterior: lo ya guardado no se toca.
    upgrade(db, anterior) {
      if (anterior < 1) db.createObjectStore('avatar');
      if (anterior < 2) {
        db.createObjectStore('outfits', { keyPath: 'id' });
        db.createObjectStore('sesion');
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

/** Pide al navegador que no borre los datos si falta espacio. Puede negarse: no es un error. */
export async function pedirPersistencia(): Promise<void> {
  await navigator.storage?.persist?.().catch(() => false);
}
