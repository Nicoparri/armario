import '@/pruebas/entorno';

import { act } from 'react';

import { leerGuardado, useInicio } from '@/estado/inicio';
import { useOutfits } from '@/estado/outfits';
import { tocar, useVestidor } from '@/estado/vestidor';
import { boton, pintar, pulsar, texto } from '@/pruebas/pantalla';
import { buscarArticulo } from '@/catalog/catalogo';
import { Avisos } from './avisos';
import { Escenario } from './escenario';

let mockFallar: (ids: string[]) => void;
jest.mock('@/viewer/visor', () => ({
  Visor: ({ alFallar }: { alFallar: (ids: string[]) => void }) => {
    mockFallar = alFallar;
    return null;
  },
}));

const sudadera = buscarArticulo('sudadera-nike-just-do-it')!;
const zapatillas = buscarArticulo('zapatillas-adidas-lightstrike')!;
const hayBoton = (nombre: string) =>
  [...document.querySelectorAll('button')].some((b) => b.textContent === nombre);
const poner = (articulo: typeof sudadera) => act(async () => tocar(articulo));
let cerrar: () => Promise<void>;

beforeEach(async () => {
  useVestidor.setState({ puesto: {}, outfitId: null });
  useInicio.setState({ listo: true, bloqueada: false, fallo: false });
  cerrar = await pintar(
    <>
      <Escenario />
      <Avisos />
    </>,
  );
});

afterEach(() => cerrar());

it('cuenta lo que lleva puesto a quien no ve el avatar', async () => {
  expect(texto()).toContain('Lleva puesto: nada, solo la ropa interior.');
  await poner(sudadera);
  expect(texto()).toContain('Lleva puesto: Sudadera Nike Just Do It.');
});

it('después de quitar la ropa se puede deshacer, pero no si ya se ha puesto otra cosa', async () => {
  await poner(sudadera);
  boton('Quitar toda la ropa').focus();
  await pulsar('Quitar toda la ropa');
  expect(document.activeElement).toBe(boton('Vista inicial'));
  await pulsar('Deshacer');
  expect(useVestidor.getState().puesto).toEqual({ superior: sudadera.id });

  await pulsar('Quitar toda la ropa');
  expect(hayBoton('Deshacer')).toBe(true);
  await poner(zapatillas);
  expect(hayBoton('Deshacer')).toBe(false);
});

it('lo que no se puede cargar deja de estar puesto, y se puede reintentar', async () => {
  await poner(sudadera);
  await poner(zapatillas);
  await act(async () => mockFallar([sudadera.id]));
  expect(texto()).toContain('No se ha podido cargar: Sudadera Nike Just Do It.');
  expect(useVestidor.getState().puesto).toEqual({ calzado: zapatillas.id });
  await pulsar('Reintentar');
  expect(useVestidor.getState().puesto).toEqual({ superior: sudadera.id, calzado: zapatillas.id });
});

it('si otra pestaña bloquea los datos, lo explica mientras dure', async () => {
  await act(async () => useInicio.setState({ listo: false, bloqueada: true }));
  expect(texto()).toContain('Cierra las demás pestañas');
  await act(async () => useInicio.setState({ listo: true, bloqueada: false }));
  expect(texto()).not.toContain('Cierra las demás pestañas');
});

it('si no se puede leer lo guardado, lo dice hasta que se consigue', async () => {
  const leer = jest.spyOn(IDBObjectStore.prototype, 'getAll').mockImplementation(() => {
    throw new DOMException('pasajero', 'UnknownError');
  });
  await act(async () => leerGuardado());
  expect(texto()).toContain('No se ha podido leer lo guardado');
  leer.mockRestore();
  await pulsar('Reintentar');
  expect(texto()).not.toContain('No se ha podido leer');
  expect(useOutfits.getState().leidos).toBe(true);
});
