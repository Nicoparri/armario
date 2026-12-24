import '@/pruebas/entorno';

import { act } from 'react';

import { outfit } from '@/db/outfits-de-prueba';
import { useAvisos } from '@/estado/avisos';
import { useEscena } from '@/estado/escena';
import { crearOutfit, useOutfits } from '@/estado/outfits';
import { usePortadas } from '@/estado/portadas';
import { useVestidor } from '@/estado/vestidor';
import { boton, pintar, pulsar, texto } from '@/pruebas/pantalla';
import { useEnEscena } from '@/viewer/en-escena';
import { SIN_MARGENES } from '@/viewer/orbita';
import type { Plato } from '@/viewer/plato';
import { Foto, nombreDeFoto } from './foto';

jest.mock('@/viewer/modelos', () => ({ cargarModelo: () => Promise.resolve(), cerrarSobrantes: () => {} }));
jest.mock('expo-router', () => ({ router: { navigate: jest.fn() }, usePathname: () => '/foto' }));

const ZAPATILLAS = { calzado: 'zapatillas-adidas-lightstrike' };
const mockFotografiar = jest.fn();
let cerrar: () => Promise<void>;
let direcciones: string[];

beforeEach(async () => {
  mockFotografiar.mockReset().mockResolvedValue(new Blob(['foto'], { type: 'image/jpeg' }));
  useEnEscena.setState({ plato: { fotografiar: mockFotografiar } as unknown as Plato });
  useAvisos.setState({ aviso: null });
  useVestidor.setState({ puesto: ZAPATILLAS, outfitId: null });
  useOutfits.setState({ outfits: [], leidos: true });
  direcciones = [];
  URL.createObjectURL = () => {
    direcciones.push(`blob:${direcciones.length}`);
    return direcciones.at(-1)!;
  };
  URL.revokeObjectURL = (url) => {
    direcciones = direcciones.filter((otra) => otra !== url);
  };
});

afterEach(async () => {
  await cerrar?.();
  useEnEscena.setState({ plato: null });
});

it('el nombre lleva el día y la hora de aquí', () => {
  expect(nombreDeFoto(new Date(2026, 0, 31, 8, 4, 2))).toBe('armario-2026-01-31-080402.jpg');
});

it('la hace con la forma elegida y la enseña; al cerrarla suelta su memoria', async () => {
  cerrar = await pintar(<Foto />);
  await pulsar('9:16');
  await pulsar('Hacer la foto');
  expect(mockFotografiar).toHaveBeenCalledWith(expect.objectContaining({ ancho: 1080, alto: 1920 }));
  expect(document.querySelector('dialog img')?.getAttribute('src')).toBe(direcciones[0]);
  // Lo que se lleva no es de ningún outfit: no puede ser su portada.
  expect(texto()).not.toContain('Usar de portada');
  await pulsar('Cerrar');
  expect(document.querySelector('dialog')).toBeNull();
  expect(direcciones).toEqual([]);
});

it('la pose se elige antes de la foto, y al salir vuelve a moverse a su aire', async () => {
  cerrar = await pintar(<Foto />);
  await pulsar('Saludo');
  expect(useEscena.getState().pose).toBe('saludo');
  expect(boton('Saludo').getAttribute('aria-pressed')).toBe('true');
  await cerrar();
  expect(useEscena.getState()).toMatchObject({ pose: null, margenes: SIN_MARGENES });
});

it('puede ser la portada del outfit que se lleva puesto', async () => {
  await crearOutfit('Con foto', ZAPATILLAS);
  const [{ id }] = useOutfits.getState().outfits;
  cerrar = await pintar(<Foto />);
  await pulsar('Hacer la foto');
  await pulsar('Usar de portada');
  expect(usePortadas.getState().portadas[id]).toMatchObject({ propia: true });
  expect(useAvisos.getState().aviso?.texto).toBe('Es la portada de «Con foto»');
  expect(document.querySelector('dialog')).toBeNull();
});

it('si no se puede guardar la portada, o hay que tocar Compartir otra vez, lo dice en el mismo diálogo', async () => {
  await crearOutfit('Sin espacio', ZAPATILLAS);
  const compartir = jest.fn().mockRejectedValue(new DOMException('', 'NotAllowedError'));
  Object.assign(navigator, { canShare: () => true, share: compartir });
  cerrar = await pintar(<Foto />);
  await pulsar('Hacer la foto');
  const guardar = jest.spyOn(IDBObjectStore.prototype, 'put').mockImplementation(() => {
    throw new DOMException('lleno', 'QuotaExceededError');
  });
  await pulsar('Usar de portada');
  guardar.mockRestore();
  // Un aviso saldría detrás del diálogo.
  const alerta = () => document.querySelector('dialog [role="alert"]')?.textContent;
  expect(alerta()).toContain('No se ha podido guardar');
  await pulsar('Usar de portada');
  expect(document.querySelector('dialog')).toBeNull();

  await pulsar('Hacer la foto');
  await pulsar('Compartir');
  expect(alerta()).toBe('Vuelve a tocar Compartir.');
  Object.assign(navigator, { canShare: undefined, share: undefined });
});

it('con cambios sin guardar ya no es la foto de ese outfit', async () => {
  useOutfits.setState({ outfits: [outfit('o', { articulos: { superior: 'sudadera-nike-just-do-it' } })] });
  useVestidor.setState({ outfitId: 'o' });
  cerrar = await pintar(<Foto />);
  await pulsar('Hacer la foto');
  expect(texto()).not.toContain('Usar de portada');
});

it('si no sale, lo dice y se puede volver a intentar; mientras se hace, no empieza otra', async () => {
  cerrar = await pintar(<Foto />);
  mockFotografiar.mockRejectedValueOnce(new Error('sin memoria'));
  await pulsar('Hacer la foto');
  expect(useAvisos.getState().aviso?.texto).toBe('No se ha podido hacer la foto.');

  let revelar = (_foto: Blob) => {};
  mockFotografiar.mockReturnValueOnce(new Promise<Blob>((seguir) => (revelar = seguir)));
  await pulsar('Hacer la foto');
  await pulsar('Hacer la foto');
  expect(mockFotografiar).toHaveBeenCalledTimes(2);
  await act(async () => revelar(new Blob(['foto'])));
  expect(document.querySelector('dialog')).not.toBeNull();
});
