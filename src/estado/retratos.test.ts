/** @jest-environment node */
import 'fake-indexeddb/auto';

import type { Outfit } from '@/db/outfits';
import { useEnEscena } from '@/viewer/en-escena';
import type { Plato } from '@/viewer/plato';
import { crearOutfit, useOutfits } from './outfits';
import { guardarPortada, usePortadas } from './portadas';
import { firmaActual, retratarPendientes } from './retratos';

const mockCargar = jest.fn();
jest.mock('@/viewer/modelos', () => ({
  cargarModelo: () => Promise.resolve(),
  cerrarSobrantes: jest.fn(),
}));
jest.mock('@/viewer/avatar', () => ({
  ...jest.requireActual('@/viewer/avatar'),
  cargarAvatar: (avatar: unknown) => mockCargar(avatar),
}));

const foto = () => new Blob(['foto'], { type: 'image/jpeg' });
const retratar = jest.fn();
const terminarRetratos = jest.fn();
const ROPA = { calzado: 'zapatillas-adidas-lightstrike' };
const guardados = () => useOutfits.getState().outfits;
const conPortada = () => Object.keys(usePortadas.getState().portadas);
const crear = async (nombre: string, detalles?: Partial<Outfit>) => {
  await crearOutfit(nombre, ROPA, detalles);
  return guardados().find((outfit) => outfit.nombre === nombre)!;
};

beforeEach(() => {
  mockCargar.mockReset().mockResolvedValue({ cargado: {}, fallos: [] });
  retratar.mockReset().mockImplementation(async () => foto());
  terminarRetratos.mockReset();
  useOutfits.setState({ outfits: [], leidos: true });
  usePortadas.setState({ portadas: {}, leidas: true });
  useEnEscena.setState({ plato: { retratar, terminarRetratos } as unknown as Plato });
});

afterEach(() => useEnEscena.setState({ plato: null }));

it('retrata los que no tienen portada, cada uno en su sitio, y no repite', async () => {
  const [a, b] = [await crear('a'), await crear('b', { ambiente: 'otono' })];
  await retratarPendientes();
  expect(conPortada().sort()).toEqual([a.id, b.id].sort());
  expect(retratar.mock.calls.map(([, { ambiente }]) => ambiente).sort()).toEqual(['estudio', 'otono']);
  expect(terminarRetratos).toHaveBeenCalledTimes(1);

  await retratarPendientes();
  expect(retratar).toHaveBeenCalledTimes(2);
});

it('pedirlo mientras está en marcha no los hace dos veces, y entran los que lleguen entretanto', async () => {
  await crear('a');
  const primera = retratarPendientes();
  await crear('b');
  await Promise.all([primera, retratarPendientes()]);
  expect(retratar).toHaveBeenCalledTimes(2);
  expect(conPortada()).toHaveLength(2);
});

it('la que ha elegido el usuario no se toca, aunque el outfit cambie', async () => {
  const outfit = await crear('a');
  await guardarPortada(outfit.id, foto(), firmaActual(outfit), true);
  useOutfits.setState({ outfits: [{ ...outfit, articulos: {} }] });
  await retratarPendientes();
  expect(retratar).not.toHaveBeenCalled();
});

it('si uno falla o le falta una prenda, sigue con los demás y no insiste', async () => {
  await crear('a');
  await crear('b');
  await crear('c');
  retratar.mockRejectedValueOnce(new Error('sin memoria'));
  mockCargar.mockResolvedValueOnce({ cargado: {}, fallos: [] });
  mockCargar.mockResolvedValueOnce({ cargado: {}, fallos: ['zapatillas-adidas-lightstrike'] });
  await retratarPendientes();
  expect(mockCargar).toHaveBeenCalledTimes(3);
  expect(conPortada()).toHaveLength(1);
});

it('lo que falla porque el visor se ha perdido se repite con el que lo sustituye', async () => {
  await crear('a');
  const { plato } = useEnEscena.getState();
  retratar.mockImplementationOnce(async () => {
    useEnEscena.setState({ plato: { ...plato } as Plato });
    throw new Error('Se ha perdido el contexto WebGL');
  });
  await retratarPendientes();
  expect(retratar).toHaveBeenCalledTimes(2);
  expect(conPortada()).toHaveLength(1);
});

it('sin visor no hace nada, y se puede pedir de nuevo cuando lo haya', async () => {
  await crear('a');
  const { plato } = useEnEscena.getState();
  useEnEscena.setState({ plato: null });
  await retratarPendientes();
  expect(conPortada()).toEqual([]);
  useEnEscena.setState({ plato });
  await retratarPendientes();
  expect(conPortada()).toHaveLength(1);
});
