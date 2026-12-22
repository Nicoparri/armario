/** @jest-environment node */
import 'fake-indexeddb/auto';
import { openDB } from 'idb';

import { crearCabeza } from '@/viewer/glb-de-prueba';
import { borrarCabeza, guardarCabeza, leerCabeza } from './avatar';
import { base } from './base';
import { borrarOutfit, cambiarOutfit, guardarOutfit, leerOutfits, limpiarNombre, type Outfit } from './outfits';
import { guardarSesion, leerSesion } from './sesion';

const datos = crearCabeza();
const outfit = (id: string, dia: number): Outfit => ({
  id,
  nombre: id,
  creado: `2026-01-0${dia}T10:00:00.000Z`,
  actualizado: `2026-01-0${dia}T10:00:00.000Z`,
  articulos: { superior: 'camiseta' },
});

it('al pasar de la versión 1 a la 2 conserva la cabeza guardada', async () => {
  const antigua = await openDB('armario', 1, {
    upgrade(db) {
      db.createObjectStore('avatar');
    },
  });
  await antigua.put('avatar', { nombre: 'mi-cabeza.glb', datos }, 'cabeza');
  antigua.close();

  const cabeza = await leerCabeza();
  expect(cabeza?.nombre).toBe('mi-cabeza.glb');
  expect(new Uint8Array(cabeza!.datos)).toEqual(new Uint8Array(datos));
  expect((await base()).version).toBe(2);
  expect(await leerOutfits()).toEqual([]);
  expect(await leerSesion()).toBeUndefined();
});

it('guarda, sustituye y borra la cabeza', async () => {
  await guardarCabeza({ nombre: 'uno.glb', datos });
  await guardarCabeza({ nombre: 'dos.glb', datos });
  expect((await leerCabeza())?.nombre).toBe('dos.glb');
  await borrarCabeza();
  expect(await leerCabeza()).toBeUndefined();
});

it('guarda, cambia, ordena y borra outfits', async () => {
  await guardarOutfit(outfit('a', 1));
  await guardarOutfit(outfit('b', 2));
  await guardarOutfit({ ...outfit('a', 1), nombre: 'otro' });
  expect((await leerOutfits()).map(({ nombre }) => nombre)).toEqual(['b', 'otro']);
  await borrarOutfit('b');
  expect((await leerOutfits()).map(({ id }) => id)).toEqual(['a']);
});

it('no resucita un outfit que se ha borrado en otra pestaña', async () => {
  await guardarOutfit(outfit('c', 3));
  expect(await cambiarOutfit('c', { nombre: 'nuevo' })).toMatchObject({ id: 'c', nombre: 'nuevo' });
  await borrarOutfit('c');
  expect(await cambiarOutfit('c', { nombre: 'de vuelta' })).toBeUndefined();
  expect((await leerOutfits()).some(({ id }) => id === 'c')).toBe(false);
});

it('recuerda lo que lleva puesto', async () => {
  await guardarSesion({ puesto: { calzado: 'botas' }, outfitId: 'a' });
  expect(await leerSesion()).toEqual({ puesto: { calzado: 'botas' }, outfitId: 'a' });
});

it('deja que otra pestaña actualice la base y la reabre después', async () => {
  const primera = await base();
  const nueva = await openDB('armario', 3);
  nueva.close();
  expect(() => primera.transaction('avatar')).toThrow();
  await expect(leerCabeza()).rejects.toThrow(/version/i);
});

it('limpia el nombre de un outfit', () => {
  expect(limpiarNombre('  Viernes   tarde ')).toBe('Viernes tarde');
  expect(limpiarNombre('   ')).toBe('');
  expect(limpiarNombre('a'.repeat(60))).toHaveLength(40);
});
