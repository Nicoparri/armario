/** @jest-environment node */
import 'fake-indexeddb/auto';
import { openDB } from 'idb';

import { crearCabeza } from '@/viewer/glb-de-prueba';
import { borrarCabeza, guardarCabeza, leerCabeza } from './avatar';
import { base, enTransaccion } from './base';
import { borrarOutfit, cambiarOutfit, duplicarOutfit, guardarOutfit, leerOutfits } from './outfits';
import { outfit } from './outfits-de-prueba';
import { borrarPortada, guardarPortada, leerPortadas, type ArchivoPortada } from './portadas';
import { guardarPreferencia, leerPreferencias } from './preferencias';
import { guardarSesion, leerSesion } from './sesion';

const datos = crearCabeza();
const portada = (firma: string, propia = false): ArchivoPortada => ({
  datos: new TextEncoder().encode(firma).buffer,
  tipo: 'image/webp',
  firma,
  propia,
});
const firmas = async () => (await leerPortadas()).map(([id, { firma }]) => [id, firma]);

beforeEach(async () => {
  const db = await base();
  for (const almacen of db.objectStoreNames) await db.clear(almacen);
});

it('guarda, sustituye y borra la cabeza', async () => {
  await guardarCabeza({ nombre: 'uno.glb', datos });
  await guardarCabeza({ nombre: 'dos.glb', datos });
  expect((await leerCabeza())?.nombre).toBe('dos.glb');
  await borrarCabeza();
  expect(await leerCabeza()).toBeUndefined();
});

it('guarda, cambia, ordena y borra outfits', async () => {
  await guardarOutfit(outfit('a', { creado: '2026-01-01T10:00:00.000Z' }));
  await guardarOutfit(outfit('b', { creado: '2026-01-02T10:00:00.000Z' }));
  await guardarOutfit(outfit('a', { creado: '2026-01-01T10:00:00.000Z', nombre: 'otro' }));
  expect((await leerOutfits()).map(({ nombre }) => nombre)).toEqual(['b', 'otro']);
  await borrarOutfit('b');
  expect((await leerOutfits()).map(({ id }) => id)).toEqual(['a']);
});

it('no resucita un outfit que se ha borrado en otra pestaña', async () => {
  await guardarOutfit(outfit('c'));
  expect(await cambiarOutfit('c', { nombre: 'nuevo' })).toEqual(outfit('c', { nombre: 'nuevo' }));
  await borrarOutfit('c');
  expect(await cambiarOutfit('c', { nombre: 'de vuelta' })).toBeUndefined();
  expect(await duplicarOutfit('c')).toBeUndefined();
  expect(await leerOutfits()).toEqual([]);
});

it('cambiar un campo conserva lo que otra pestaña haya cambiado en los demás', async () => {
  await guardarOutfit(outfit('a'));
  await Promise.all([
    cambiarOutfit('a', { etiquetas: ['boda'] }),
    cambiarOutfit('a', { favorito: true }),
    cambiarOutfit('a', { nombre: 'Gala' }),
  ]);
  expect(await leerOutfits()).toEqual([
    outfit('a', { etiquetas: ['boda'], favorito: true, nombre: 'Gala' }),
  ]);
});

describe('portadas', () => {
  it('se guardan, se sustituyen y se borran', async () => {
    await guardarOutfit(outfit('a'));
    await guardarPortada('a', portada('f1'));
    await guardarPortada('a', portada('f2'));
    const [[id, leida]] = await leerPortadas();
    expect([id, leida.tipo, leida.firma, leida.propia]).toEqual(['a', 'image/webp', 'f2', false]);
    expect(new TextDecoder().decode(leida.datos)).toBe('f2');
    await borrarPortada('a');
    expect(await leerPortadas()).toEqual([]);
  });

  it('se borran con su outfit, y una foto que llega tarde no la hace volver', async () => {
    await guardarOutfit(outfit('a'));
    await guardarOutfit(outfit('b'));
    await guardarPortada('a', portada('fa'));
    await guardarPortada('b', portada('fb'));
    await borrarOutfit('a');
    expect(await firmas()).toEqual([['b', 'fb']]);
    expect(await guardarPortada('a', portada('tarde'))).toBeUndefined();
    expect(await firmas()).toEqual([['b', 'fb']]);
  });

  it('la que elige el usuario solo la cambia el usuario', async () => {
    await guardarOutfit(outfit('a'));
    await guardarPortada('a', portada('automática'));
    await guardarPortada('a', portada('mía', true));
    expect((await guardarPortada('a', portada('otra automática')))?.firma).toBe('mía');
    expect(await firmas()).toEqual([['a', 'mía']]);
    await guardarPortada('a', portada('otra mía', true));
    expect(await firmas()).toEqual([['a', 'otra mía']]);
  });
});

describe('duplicar', () => {
  it('copia el outfit con otro nombre y sin la marca de favorito', async () => {
    const original = outfit('a', {
      nombre: 'Paseo',
      favorito: true,
      etiquetas: ['verano', 'playa'],
      ambiente: 'playa',
    });
    await guardarOutfit(original);
    const uno = (await duplicarOutfit('a'))!.outfit;
    const dos = (await duplicarOutfit('a'))!.outfit;
    expect(uno).toEqual({
      ...original,
      id: uno.id,
      nombre: 'Paseo (copia)',
      favorito: false,
      creado: uno.creado,
      actualizado: uno.creado,
    });
    expect(uno.creado > original.creado).toBe(true);
    expect(dos.nombre).toBe('Paseo (copia 2)');
    expect(new Set(['a', uno.id, dos.id]).size).toBe(3);
    expect(await leerOutfits()).toHaveLength(3);
    expect((await leerOutfits())[0]).toEqual(original);
  });

  it('aprovecha la portada automática, pero no la que eligió el usuario', async () => {
    await guardarOutfit(outfit('a'));
    await guardarPortada('a', portada('f'));
    const uno = (await duplicarOutfit('a'))!;
    expect(uno.portada?.firma).toBe('f');
    await guardarPortada('a', portada('mía', true));
    const dos = (await duplicarOutfit('a'))!;
    expect(dos.portada).toBeUndefined();
    expect(Object.fromEntries(await firmas())).toEqual({ a: 'mía', [uno.outfit.id]: 'f' });
  });
});

it('recuerda lo que lleva puesto', async () => {
  await guardarSesion({ puesto: { calzado: 'botas' }, outfitId: 'a' });
  expect(await leerSesion()).toEqual({ puesto: { calzado: 'botas' }, outfitId: 'a' });
});

it('recuerda las preferencias y no hace caso de lo que no conoce', async () => {
  expect(await leerPreferencias()).toEqual({});
  await guardarPreferencia('ambiente', 'loft');
  await guardarPreferencia('movimiento', 'quieto');
  expect(await leerPreferencias()).toEqual({ ambiente: 'loft', movimiento: 'quieto' });
  await guardarPreferencia('movimiento', 'de una versión futura');
  expect(await leerPreferencias()).toEqual({ ambiente: 'loft' });
});

it('si algo falla a medias, la base se queda como estaba', async () => {
  await guardarOutfit(outfit('a'));
  const fallo = new Error('a medias');
  await expect(
    enTransaccion(['outfits'], async (tx) => {
      await tx.objectStore('outfits').delete('a');
      throw fallo;
    }),
  ).rejects.toBe(fallo);
  expect(await leerOutfits()).toEqual([outfit('a')]);
});

it('lo que el navegador anula al terminar no se da por guardado', async () => {
  // Es lo que hace cuando no queda espacio: cada escritura va bien y falla el conjunto.
  await expect(
    enTransaccion(['outfits'], async (tx) => {
      await tx.objectStore('outfits').put(outfit('a'));
      tx.abort();
    }),
  ).rejects.toThrow();
  expect(await leerOutfits()).toEqual([]);
});

it('deja que otra pestaña actualice la base y la reabre después', async () => {
  const primera = await base();
  const nueva = await openDB('armario', 4);
  nueva.close();
  expect(() => primera.transaction('avatar')).toThrow();
  await expect(leerCabeza()).rejects.toThrow(/version/i);
});
