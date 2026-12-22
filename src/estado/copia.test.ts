/** @jest-environment node */
import 'fake-indexeddb/auto';

import { CopiaNoValida, escribirCopia } from '@/db/copia';
import { crearCabeza } from '@/viewer/glb-de-prueba';
import { importarCabeza, useCabeza } from './cabeza';
import { abrirCopia, exportarCopia, nombreDeCopia, restaurarCopia } from './copia';
import { useOutfits } from './outfits';

const mockCargar = jest.fn();
jest.mock('@/viewer/modelos', () => ({ cargarModelo: () => mockCargar(), olvidarModelo: () => {} }));

const archivo = (nombre: string, datos: ArrayBuffer | string) =>
  ({
    name: nombre,
    size: typeof datos === 'string' ? datos.length : datos.byteLength,
    arrayBuffer: jest.fn(async () => datos),
    text: async () => datos,
  }) as unknown as File;

beforeEach(() => {
  mockCargar.mockReset().mockResolvedValue({});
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
  const fecha = '2026-01-01T10:00:00.000Z';
  const outfit = { id: 'a', nombre: 'Uno', creado: fecha, actualizado: fecha, articulos: { calzado: 'z' } };
  await restaurarCopia({ outfits: [outfit], cabeza: null });
  expect(useOutfits.getState()).toEqual({ outfits: [outfit], leidos: true });
  expect(persist).toHaveBeenCalledTimes(1);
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
