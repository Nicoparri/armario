/** @jest-environment node */
import 'fake-indexeddb/auto';
import { borrarArchivo, guardarArchivo, leerArchivo } from './avatar';

const datos = (...bytes: number[]) => new Uint8Array(bytes).buffer;

describe('archivo importado', () => {
  it('no hay nada al empezar', async () => {
    expect(await leerArchivo()).toBeUndefined();
  });

  it('guarda, sustituye y borra', async () => {
    await guardarArchivo({ nombre: 'uno.glb', datos: datos(1, 2) });
    await guardarArchivo({ nombre: 'dos.glb', datos: datos(3, 4, 5) });

    const guardado = await leerArchivo();
    expect(guardado?.nombre).toBe('dos.glb');
    expect([...new Uint8Array(guardado!.datos)]).toEqual([3, 4, 5]);

    await borrarArchivo();
    expect(await leerArchivo()).toBeUndefined();
  });
});
