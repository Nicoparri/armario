import '@/pruebas/entorno';

import { buscarArticulo } from '@/catalog/catalogo';
import { guardarSesion, leerSesion } from '@/db/sesion';
import { iniciarVestidor, quitar, tocar, useVestidor } from './vestidor';

const sudadera = buscarArticulo('sudadera-nike-just-do-it')!;
const zapatillas = buscarArticulo('zapatillas-adidas-lightstrike')!;

it('quita solo los artículos indicados', () => {
  useVestidor.setState({ puesto: {}, outfitId: 'a' });
  tocar(sudadera);
  tocar(zapatillas);
  quitar([sudadera.id]);
  expect(useVestidor.getState()).toEqual({ puesto: { calzado: zapatillas.id }, outfitId: 'a' });
  quitar([zapatillas.id]);
  expect(useVestidor.getState()).toEqual({ puesto: {}, outfitId: null });
});

const reposar = () => new Promise((seguir) => setTimeout(seguir, 50));

it('si no se puede leer lo que llevaba puesto, no lo sobrescribe', async () => {
  const anterior = { puesto: { superior: sudadera.id }, outfitId: null };
  await guardarSesion(anterior);
  const leer = jest.spyOn(IDBObjectStore.prototype, 'get').mockImplementation(() => {
    throw new DOMException('pasajero', 'UnknownError');
  });
  await expect(iniciarVestidor(() => {})).rejects.toThrow();
  leer.mockRestore();
  tocar(zapatillas);
  await reposar();
  expect(await leerSesion()).toEqual(anterior);

  // Al conseguirlo, lo que se ha puesto mientras tanto es lo más reciente.
  await iniciarVestidor(() => {});
  await reposar();
  expect(useVestidor.getState().puesto).toEqual({ calzado: zapatillas.id });
  expect((await leerSesion())?.puesto).toEqual({ calzado: zapatillas.id });
});

it('si no se puede guardar lo puesto, avisa una sola vez', async () => {
  const avisar = jest.fn();
  await iniciarVestidor(avisar);
  jest.spyOn(IDBObjectStore.prototype, 'put').mockImplementation(() => {
    throw new DOMException('lleno', 'QuotaExceededError');
  });
  for (let i = 0; i < 3; i++) tocar(sudadera);
  await reposar();
  expect(avisar).toHaveBeenCalledTimes(1);
});
