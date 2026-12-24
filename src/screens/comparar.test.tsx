import '@/pruebas/entorno';

import { act } from 'react';

import { outfit } from '@/db/outfits-de-prueba';
import { useAvisos } from '@/estado/avisos';
import { useEscena } from '@/estado/escena';
import { useOutfits } from '@/estado/outfits';
import { usePreferencias } from '@/estado/preferencias';
import { useVestidor } from '@/estado/vestidor';
import { pintar, pulsar, texto } from '@/pruebas/pantalla';
import { Comparar } from './comparar';

const mockIr = jest.fn();
const mockPedir = jest.fn();
let mockPedidos = {};
jest.mock('@/viewer/modelos', () => ({ cargarModelo: () => Promise.resolve(), cerrarSobrantes: () => {} }));
jest.mock('expo-router', () => ({
  router: { navigate: (ruta: string) => mockIr(ruta), setParams: (pedidos: object) => mockPedir(pedidos) },
  useLocalSearchParams: () => mockPedidos,
}));

const SUDADERA = { superior: 'sudadera-nike-just-do-it' };
const CON_ZAPATILLAS = { ...SUDADERA, calzado: 'zapatillas-adidas-lightstrike' };
let cerrar: () => Promise<void>;

beforeEach(() => {
  mockIr.mockClear();
  mockPedir.mockClear();
  mockPedidos = {};
  useVestidor.setState({ puesto: {}, outfitId: null });
  useOutfits.setState({
    outfits: [outfit('a', { articulos: SUDADERA }), outfit('b', { articulos: CON_ZAPATILLAS }), outfit('c')],
    leidos: true,
  });
});

afterEach(() => cerrar());

const elegidos = () => [...document.querySelectorAll('select')].map(({ value }) => value);

it('enseña dos avatares, y al salir vuelve a haber uno', async () => {
  cerrar = await pintar(<Comparar />);
  expect(elegidos()).toEqual(['a', 'b']);
  expect(useEscena.getState().comparados).toEqual([SUDADERA, CON_ZAPATILLAS]);
  await cerrar();
  expect(useEscena.getState().comparados).toBeNull();
});

it('dice qué cambia entre los dos', async () => {
  cerrar = await pintar(<Comparar />);
  const filas = [...document.querySelectorAll('li')];
  expect(filas.map((fila) => fila.dataset.igual)).toEqual(['true', 'false']);
  expect(filas[0].textContent).toContain('Igual');
  expect(filas[1].textContent).toContain('Nada');
  expect(filas[1].textContent).toContain('Zapatillas Adidas Lightstrike');
});

it('empieza por lo que se lleva puesto, si no está guardado, y se puede seguir con ello', async () => {
  useVestidor.setState({ puesto: { inferior: 'pantalon-nike-just-do-it' }, outfitId: null });
  cerrar = await pintar(<Comparar />);
  expect(elegidos()).toEqual(['puesto', 'a']);
  expect(texto()).toContain('Lo que llevas puesto');
  await pulsar('Seguir con este');
  expect(mockIr).toHaveBeenCalledWith('/');
  expect(useVestidor.getState().puesto).toEqual({ inferior: 'pantalon-nike-just-do-it' });
});

it('elegir el que está al otro lado los cambia de sitio', async () => {
  mockPedidos = { a: 'b', b: 'c' };
  cerrar = await pintar(<Comparar />);
  expect(elegidos()).toEqual(['b', 'c']);
  const [izquierda] = document.querySelectorAll('select');
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value')!.set!.call(izquierda, 'c');
    izquierda.dispatchEvent(new Event('change', { bubbles: true }));
  });
  expect(mockPedir).toHaveBeenCalledWith({ a: 'c', b: 'b' });
});

it('ponerse uno de los dos lo abre en el vestidor', async () => {
  cerrar = await pintar(<Comparar />);
  await pulsar('Ponérmelo');
  expect(useVestidor.getState()).toEqual({ puesto: CON_ZAPATILLAS, outfitId: 'b' });
  expect(mockIr).toHaveBeenCalledWith('/');
});

it('ponerse uno no pierde lo que se llevaba sin guardar, y va al sitio del outfit', async () => {
  const suelto = { puesto: { inferior: 'pantalon-nike-just-do-it' }, outfitId: null };
  useVestidor.setState(suelto);
  useOutfits.setState({ outfits: [outfit('a', { articulos: SUDADERA, ambiente: 'plaza' })] });
  cerrar = await pintar(<Comparar />);
  await pulsar('Ponérmelo');
  expect(useVestidor.getState()).toEqual({ puesto: SUDADERA, outfitId: 'a' });
  expect(usePreferencias.getState().ambiente).toBe('plaza');
  const { aviso } = useAvisos.getState();
  expect(aviso).toMatchObject({ texto: '«a» puesto', accion: { texto: 'Deshacer' } });
  await act(async () => aviso?.accion?.alPulsar());
  expect(useVestidor.getState()).toEqual(suelto);
});

it('al entrar por su dirección espera a que se lean los outfits, y entonces mide su cabecera', async () => {
  const { outfits } = useOutfits.getState();
  useOutfits.setState({ outfits: [], leidos: false });
  cerrar = await pintar(<Comparar />);
  expect(texto()).toBe('');
  const medir = jest
    .spyOn(HTMLElement.prototype, 'getBoundingClientRect')
    .mockReturnValue({ left: 0, right: 390, top: 0, bottom: 60 } as DOMRect);
  await act(async () => useOutfits.setState({ outfits, leidos: true }));
  medir.mockRestore();
  expect(elegidos()).toEqual(['a', 'b']);
  expect(useEscena.getState().margenes.arriba).toBe(60);
});

it('con un solo outfit explica qué falta', async () => {
  useOutfits.setState({ outfits: [outfit('a')] });
  cerrar = await pintar(<Comparar />);
  expect(texto()).toContain('Hacen falta dos outfits');
  expect(useEscena.getState().comparados).toBeNull();
});
