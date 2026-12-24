/** @jest-environment node */
import 'fake-indexeddb/auto';

import { base } from '@/db/base';
import { CopiaNoValida, escribirCopia, leerContenido } from '@/db/copia';
import { outfit } from '@/db/outfits-de-prueba';
import { leerPreferencias } from '@/db/preferencias';
import { crearCabeza } from '@/viewer/glb-de-prueba';
import { importarCabeza, useCabeza } from './cabeza';
import { abrirCopia, exportarCopia, nombreDeCopia, restaurarCopia } from './copia';
import { crearOutfit, useOutfits } from './outfits';
import { cargarPortadas, guardarPortada, usePortadas } from './portadas';
import { preferir, usePreferencias } from './preferencias';

const mockCargar = jest.fn();
jest.mock('@/viewer/modelos', () => ({
  cargarModelo: () => mockCargar(),
  olvidarModelo: () => {},
}));

const archivo = (nombre: string, datos: ArrayBuffer | string) =>
  ({
    name: nombre,
    size: typeof datos === 'string' ? datos.length : datos.byteLength,
    arrayBuffer: jest.fn(async () => datos),
    text: async () => datos,
  }) as unknown as File;
const reposar = () => new Promise((seguir) => setTimeout(seguir, 20));

beforeEach(async () => {
  mockCargar.mockReset().mockResolvedValue({});
  const db = await base();
  for (const almacen of db.objectStoreNames) await db.clear(almacen);
});

it('la copia lleva la fecha de aquí, también de madrugada', () => {
  expect(nombreDeCopia(new Date(2026, 6, 15, 0, 30))).toBe('armario-2026-07-15.json');
  expect(nombreDeCopia(new Date(2026, 0, 5, 23, 59))).toBe('armario-2026-01-05.json');
});

it('rechaza una copia con la cabeza dañada por dentro, antes de tocar nada', async () => {
  const texto = escribirCopia({
    outfits: [],
    cabeza: { nombre: 'mi-cabeza.glb', datos: crearCabeza() },
  });
  expect((await abrirCopia(archivo('copia.json', texto))).cabeza?.nombre).toBe('mi-cabeza.glb');
  mockCargar.mockRejectedValue(new Error('malla rota'));
  await expect(abrirCopia(archivo('copia.json', texto))).rejects.toThrow(CopiaNoValida);
});

it('al restaurar pide que el navegador no borre los datos', async () => {
  const persist = jest.fn(async () => true);
  Object.defineProperty(navigator, 'storage', { value: { persist }, configurable: true });
  await restaurarCopia({ outfits: [outfit('a')], cabeza: null });
  expect(useOutfits.getState()).toEqual({ outfits: [outfit('a')], leidos: true });
  expect(persist).toHaveBeenCalledTimes(1);
});

it('restaura una copia de la 1.0: los outfits entran sin clasificar y lo demás no cambia', async () => {
  const { favorito, etiquetas, ambiente, ...antiguo } = outfit('de-la-1.0', { nombre: 'Antiguo' });
  const texto = JSON.stringify({
    formato: 'armario-copia',
    version: 1,
    outfits: [antiguo],
    cabeza: null,
  });
  await crearOutfit('Se va', { superior: 'sudadera-nike-just-do-it' });
  preferir({ ambiente: 'metro', movimiento: 'quieto' });
  await restaurarCopia(await abrirCopia(archivo('copia.json', texto)));
  expect(useOutfits.getState().outfits).toEqual([{ ...antiguo, favorito, etiquetas, ambiente }]);
  expect(usePreferencias.getState()).toEqual({ ambiente: 'metro', movimiento: 'quieto' });
});

it('lo restaurado se ve enseguida: outfits, preferencias y las portadas que siguen valiendo', async () => {
  const sigue = outfit('sigue', { favorito: true, etiquetas: ['boda'], ambiente: 'plaza' });
  await restaurarCopia({ outfits: [sigue, outfit('se-va')], cabeza: null });
  await reposar();
  await guardarPortada('sigue', new Blob(['mía']), 'f', true);
  await guardarPortada('se-va', new Blob(['otra']), 'f', false);
  preferir({ ambiente: 'loft', movimiento: 'quieto' });
  await reposar();
  const texto = escribirCopia(await leerContenido());
  const { sigue: portada } = usePortadas.getState().portadas;

  await restaurarCopia({ outfits: [], cabeza: null, preferencias: { ambiente: 'nieve' } });
  await reposar();
  expect(useOutfits.getState().outfits).toEqual([]);
  expect(usePortadas.getState().portadas).toEqual({});
  expect(usePreferencias.getState()).toEqual({ ambiente: 'nieve', movimiento: 'quieto' });

  await restaurarCopia(await abrirCopia(archivo('copia.json', texto)));
  await reposar();
  expect(useOutfits.getState().outfits).toEqual([sigue, outfit('se-va')]);
  expect(usePreferencias.getState()).toEqual({ ambiente: 'loft', movimiento: 'quieto' });
  expect(await leerPreferencias()).toEqual({ ambiente: 'loft', movimiento: 'quieto' });

  // Al restaurar encima, la portada de un outfit que sigue no se vuelve a cargar.
  await guardarPortada('sigue', new Blob(['mía']), 'f', true);
  const antes = usePortadas.getState().portadas.sigue;
  expect(antes?.url).not.toBe(portada?.url);
  await restaurarCopia({ outfits: [sigue], cabeza: null });
  await cargarPortadas();
  expect(usePortadas.getState().portadas).toEqual({ sigue: antes });
});

it('tocar dos veces abre un solo menú Compartir y no descarga nada', async () => {
  const share = jest
    .fn()
    .mockReturnValueOnce(new Promise(() => {}))
    .mockRejectedValue(new DOMException('ya hay uno', 'InvalidStateError'));
  Object.assign(navigator, { standalone: true, canShare: () => true, share });
  const descargar = jest.spyOn(URL, 'createObjectURL').mockClear();
  await exportarCopia();
  await exportarCopia();
  await new Promise((seguir) => setTimeout(seguir, 0));
  expect(share).toHaveBeenCalledTimes(2);
  expect(descargar).not.toHaveBeenCalled();
});

it('no lee un archivo demasiado grande para ser una cabeza', async () => {
  const video = { ...archivo('video.mov', ''), size: 11 * 1024 * 1024 } as File;
  expect(await importarCabeza(video)).toMatch(/10 MB/);
  expect(video.arrayBuffer).not.toHaveBeenCalled();
});

it('guarda la cabeza con un nombre que después admite la copia', async () => {
  expect(await importarCabeza(archivo(`${'c'.repeat(300)}.glb`, crearCabeza()))).toBeNull();
  expect(useCabeza.getState().cabeza?.nombre).toHaveLength(200);
});
