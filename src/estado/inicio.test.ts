import '@/pruebas/entorno';

import { cambiarOutfit, guardarOutfit } from '@/db/outfits';
import { outfit } from '@/db/outfits-de-prueba';
import * as portadas from '@/db/portadas';
import { guardarPreferencia } from '@/db/preferencias';
import { iniciar, leerGuardado, useInicio } from './inicio';
import { useOutfits } from './outfits';
import { usePortadas } from './portadas';
import { usePreferencias } from './preferencias';

jest.mock('@/viewer/modelos', () => ({ cargarModelo: async () => ({}), olvidarModelo: () => {} }));
jest.mock('@/pwa/pwa', () => ({ registrarServiceWorker: () => {} }));

const portada = (firma: string) => ({
  datos: new ArrayBuffer(4),
  tipo: 'image/webp',
  firma,
  propia: false,
});
const reposar = () => new Promise((seguir) => setTimeout(seguir, 20));

beforeAll(async () => {
  Object.assign(URL, { createObjectURL: () => 'blob:portada', revokeObjectURL: () => {} });
  await guardarOutfit(outfit('a'));
  await portadas.guardarPortada('a', portada('f1'));
  await guardarPreferencia('ambiente', 'loft');
});

afterEach(() => jest.restoreAllMocks());

it('las preferencias están antes que el avatar; las portadas llegan después, sin retrasarlo', async () => {
  let llegar = () => {};
  const leer = portadas.leerPortadas;
  jest
    .spyOn(portadas, 'leerPortadas')
    .mockImplementation(() => new Promise((seguir) => (llegar = () => seguir(leer()))));
  const alEstarListo = jest.fn();
  const dejar = useInicio.subscribe(({ listo }) => {
    if (listo) alEstarListo(usePreferencias.getState().ambiente);
  });
  await iniciar();
  dejar();
  expect(alEstarListo).toHaveBeenCalledWith('loft');
  expect(useInicio.getState()).toEqual({ listo: true, bloqueada: false, fallo: false });
  expect(usePortadas.getState()).toEqual({ portadas: {}, leidas: false });

  llegar();
  await reposar();
  expect(usePortadas.getState()).toMatchObject({ portadas: { a: { firma: 'f1' } }, leidas: true });
});

it('al volver a la app se ve lo que ha cambiado en otra pestaña', async () => {
  await cambiarOutfit('a', { favorito: true });
  await guardarOutfit(outfit('b'));
  await portadas.guardarPortada('b', portada('f2'));
  document.dispatchEvent(new Event('visibilitychange'));
  await reposar();
  expect(useOutfits.getState().outfits.map(({ id, favorito }) => [id, favorito])).toEqual([
    ['a', true],
    ['b', false],
  ]);
  expect(Object.keys(usePortadas.getState().portadas)).toEqual(['a', 'b']);
});

it('que no se puedan leer las portadas no es un fallo; las preferencias, sí', async () => {
  jest.spyOn(portadas, 'leerPortadas').mockRejectedValue(new Error('pasajero'));
  await leerGuardado();
  await reposar();
  expect(useInicio.getState()).toEqual({ listo: true, bloqueada: false, fallo: false });

  const leer = IDBObjectStore.prototype.getAll;
  jest.spyOn(IDBObjectStore.prototype, 'getAll').mockImplementation(function (
    this: IDBObjectStore,
  ) {
    if (this.name === 'preferencias') throw new DOMException('pasajero', 'UnknownError');
    return leer.call(this);
  });
  await leerGuardado();
  expect(useInicio.getState()).toEqual({ listo: true, bloqueada: false, fallo: true });
});
