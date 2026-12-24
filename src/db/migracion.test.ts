/** @jest-environment node */
import 'fake-indexeddb/auto';
import { IDBFactory } from 'fake-indexeddb';
import { openDB, type IDBPDatabase } from 'idb';

import { crearCabeza } from '@/viewer/glb-de-prueba';

const cabeza = { nombre: 'mi-cabeza.glb', datos: crearCabeza() };
const fecha = '2026-01-01T10:00:00.000Z';
/** Como los guardaba la versión 2. */
const antiguo = (id: string, articulos: object) => ({
  id,
  nombre: `Outfit ${id}`,
  creado: fecha,
  actualizado: fecha,
  articulos,
});
const guardados = [
  antiguo('a', { superior: 'camiseta', calzado: 'articulo-ya-retirado' }),
  antiguo('b', { cuerpo: 'vestido' }),
];
const sesion = { puesto: { superior: 'camiseta' }, outfitId: 'a' };

/** La base tal como la creaba esa versión de la app. */
const abrirAntigua = (version: 1 | 2) =>
  openDB('armario', version, {
    upgrade(db, anterior) {
      if (anterior < 1) db.createObjectStore('avatar');
      if (anterior < 2 && version === 2) {
        db.createObjectStore('outfits', { keyPath: 'id' });
        db.createObjectStore('sesion');
      }
    },
  });

async function llenar(db: IDBPDatabase) {
  for (const outfit of guardados) await db.put('outfits', outfit);
  await db.put('sesion', sesion, 'actual');
  await db.put('avatar', cabeza, 'cabeza');
}

/** La app de ahora, recién abierta: sin ninguna conexión de antes. */
function abrirApp() {
  jest.resetModules();
  return {
    ...jest.requireActual<typeof import('./avatar')>('./avatar'),
    ...jest.requireActual<typeof import('./base')>('./base'),
    ...jest.requireActual<typeof import('./outfits')>('./outfits'),
    ...jest.requireActual<typeof import('./portadas')>('./portadas'),
    ...jest.requireActual<typeof import('./preferencias')>('./preferencias'),
    ...jest.requireActual<typeof import('./sesion')>('./sesion'),
  };
}

beforeEach(() => {
  globalThis.indexedDB = new IDBFactory();
});

afterEach(() => jest.restoreAllMocks());

it('una instalación nueva empieza vacía y con todos los almacenes', async () => {
  const app = abrirApp();
  const db = await app.base();
  expect(db.version).toBe(3);
  expect([...db.objectStoreNames]).toEqual([
    'avatar',
    'outfits',
    'portadas',
    'preferencias',
    'sesion',
  ]);
  expect(await app.leerOutfits()).toEqual([]);
});

it('de la versión 1 a la 3 conserva la cabeza', async () => {
  const antigua = await abrirAntigua(1);
  await antigua.put('avatar', cabeza, 'cabeza');
  antigua.close();

  const app = abrirApp();
  const leida = await app.leerCabeza();
  expect(leida?.nombre).toBe('mi-cabeza.glb');
  expect(new Uint8Array(leida!.datos)).toEqual(new Uint8Array(cabeza.datos));
  expect((await app.base()).version).toBe(3);
  expect(await app.leerOutfits()).toEqual([]);
  expect(await app.leerSesion()).toBeUndefined();
});

it('de la versión 2 a la 3 no pierde nada y completa los outfits', async () => {
  const antigua = await abrirAntigua(2);
  await llenar(antigua);
  antigua.close();

  const app = abrirApp();
  const nuevos = { favorito: false, etiquetas: [], ambiente: null };
  expect(await app.leerOutfits()).toEqual(guardados.map((outfit) => ({ ...outfit, ...nuevos })));
  expect(await app.leerSesion()).toEqual(sesion);
  expect((await app.leerCabeza())?.nombre).toBe('mi-cabeza.glb');
  expect(await app.leerPortadas()).toEqual([]);
  expect(await app.leerPreferencias()).toEqual({});
});

it('lo que se marca después de actualizar sigue ahí al volver a abrir', async () => {
  const antigua = await abrirAntigua(2);
  await llenar(antigua);
  antigua.close();

  const app = abrirApp();
  await app.cambiarOutfit('a', { favorito: true, etiquetas: ['boda'], ambiente: 'playa' });
  const otraVez = abrirApp();
  expect((await otraVez.leerOutfits())[0]).toMatchObject({
    id: 'a',
    favorito: true,
    etiquetas: ['boda'],
    ambiente: 'playa',
  });
});

it.each([
  [
    'no se puede escribir',
    () => {
      throw new DOMException('lleno', 'QuotaExceededError');
    },
  ],
  ['el navegador anula la actualización', (tx: IDBTransaction) => tx.abort()],
])('si %s, la base sigue en la versión 2 y se puede repetir', async (_caso, fallar) => {
  const antigua = await abrirAntigua(2);
  await llenar(antigua);
  antigua.close();

  const app = abrirApp();
  // El primer outfit ya está completo cuando falla el segundo: no puede quedarse así.
  const escribir = IDBObjectStore.prototype.put;
  let escrituras = 0;
  const poner = jest.spyOn(IDBObjectStore.prototype, 'put').mockImplementation(function (
    this: IDBObjectStore,
    ...args
  ) {
    escrituras += 1;
    const peticion = escribir.apply(this, args);
    if (escrituras === 2) fallar(this.transaction);
    return peticion;
  });
  await expect(app.leerOutfits()).rejects.toThrow();
  expect(escrituras).toBe(2);
  poner.mockRestore();

  const comprobar = await openDB('armario');
  expect(comprobar.version).toBe(2);
  expect([...comprobar.objectStoreNames]).toEqual(['avatar', 'outfits', 'sesion']);
  expect(await comprobar.getAll('outfits')).toEqual(guardados);
  comprobar.close();

  expect((await app.leerOutfits()).map(({ favorito }) => favorito)).toEqual([false, false]);
});

it('si otra pestaña no suelta la versión anterior, avisa y sigue en cuanto se cierra', async () => {
  const antigua = await abrirAntigua(2);
  await llenar(antigua);

  const app = abrirApp();
  const bloqueada = new Promise<void>((seguir) => app.avisarSiSeBloquea(seguir));
  const leidos = app.leerOutfits();
  await bloqueada;
  antigua.close();
  expect(await leidos).toHaveLength(2);
});
