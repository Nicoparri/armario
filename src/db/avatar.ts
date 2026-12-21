import { openDB, type DBSchema } from 'idb';

export type ArchivoImportado = { nombre: string; datos: ArrayBuffer };

interface Esquema extends DBSchema {
  avatar: { key: string; value: ArchivoImportado };
}

const CLAVE = 'cabeza';

let conexion: ReturnType<typeof abrir> | undefined;

function abrir() {
  return openDB<Esquema>('armario', 1, {
    upgrade(db) {
      db.createObjectStore('avatar');
    },
    // iOS puede cerrar la base en segundo plano: la próxima operación la vuelve a abrir.
    terminated() {
      conexion = undefined;
    },
  });
}

function base() {
  conexion ??= abrir().catch((error: unknown) => {
    conexion = undefined;
    throw error;
  });
  return conexion;
}

export async function leerArchivo(): Promise<ArchivoImportado | undefined> {
  return (await base()).get('avatar', CLAVE);
}

export async function guardarArchivo(archivo: ArchivoImportado): Promise<void> {
  await (await base()).put('avatar', archivo, CLAVE);
}

export async function borrarArchivo(): Promise<void> {
  await (await base()).delete('avatar', CLAVE);
}
