/** @jest-environment node */
import 'fake-indexeddb/auto';

import { base } from '@/db/base';
import * as guardados from '@/db/outfits';
import { outfit } from '@/db/outfits-de-prueba';
import {
  alternarFavorito,
  cambiarOutfit,
  cargarOutfits,
  crearOutfit,
  duplicarOutfit,
  eliminarOutfit,
  etiquetasEnUso,
  OutfitBorrado,
  useOutfits,
} from './outfits';
import { guardarPortada, usePortadas } from './portadas';
import { useVestidor } from './vestidor';

const { leerOutfits } = guardados;
const calzado = { calzado: 'zapatillas-adidas-lightstrike' };
const enPantalla = () => useOutfits.getState().outfits;
const buscar = (id: string) => enPantalla().find((otro) => otro.id === id)!;

/** Deja en la base y en la app justo esos outfits. */
async function empezarCon(...outfits: guardados.Outfit[]) {
  const db = await base();
  for (const almacen of db.objectStoreNames) await db.clear(almacen);
  for (const nuevo of outfits) await guardados.guardarOutfit(nuevo);
  await cargarOutfits();
}

beforeEach(async () => {
  usePortadas.setState({ portadas: {}, leidas: true });
  useVestidor.setState({ puesto: calzado, outfitId: null });
  await empezarCon();
});

afterEach(() => jest.restoreAllMocks());

describe('crear', () => {
  it('sin más datos, queda sin clasificar y abierto', async () => {
    await crearOutfit('Paseo', calzado);
    const [nuevo] = enPantalla();
    expect(nuevo).toMatchObject({
      nombre: 'Paseo',
      articulos: calzado,
      favorito: false,
      etiquetas: [],
      ambiente: null,
    });
    expect(await leerOutfits()).toEqual([nuevo]);
    expect(useVestidor.getState().outfitId).toBe(nuevo.id);
  });

  it('guarda la marca, el ambiente y las etiquetas, escritas como en los demás', async () => {
    await empezarCon(outfit('a', { etiquetas: ['Otoño'] }));
    await crearOutfit('Paseo', calzado, {
      favorito: true,
      etiquetas: ['  OTOÑO ', 'Parque', 'otoño', ''],
      ambiente: 'otono',
    });
    expect(enPantalla()[0]).toMatchObject({
      favorito: true,
      etiquetas: ['Otoño', 'Parque'],
      ambiente: 'otono',
    });
    expect((await leerOutfits())[0]).toEqual(enPantalla()[0]);
  });
});

describe('cambiar', () => {
  it('escribe las etiquetas como en los demás, pero no como estaban en él mismo', async () => {
    await empezarCon(
      outfit('a', { etiquetas: ['otono', 'boda'] }),
      outfit('b', { etiquetas: ['Boda'] }),
    );
    await cambiarOutfit('a', { etiquetas: ['Otono', 'BODA'] });
    expect(buscar('a').etiquetas).toEqual(['Otono', 'Boda']);
  });

  it('la fecha cambia con el outfit, no con la forma de ordenarlo', async () => {
    const antes = '2026-01-01T10:00:00.000Z';
    await empezarCon(outfit('a', { actualizado: antes }));
    await alternarFavorito('a');
    await cambiarOutfit('a', { etiquetas: ['boda'] });
    expect(buscar('a')).toMatchObject({ favorito: true, etiquetas: ['boda'], actualizado: antes });

    const cambios = [{ nombre: 'Otro' }, { articulos: calzado }, { ambiente: 'loft' }];
    for (const cambio of cambios) {
      await empezarCon(outfit('a', { actualizado: antes }));
      await cambiarOutfit('a', { ...cambio, favorito: true });
      expect(buscar('a')).toMatchObject({ ...cambio, favorito: true });
      expect(buscar('a').actualizado > antes).toBe(true);
    }
  });

  it('lo que llega sin valor se queda como estaba', async () => {
    const original = outfit('a', { favorito: true, etiquetas: ['boda'], ambiente: 'plaza' });
    await empezarCon(original);
    const vacio = {
      nombre: undefined,
      articulos: undefined,
      etiquetas: undefined,
      ambiente: undefined,
    };
    await cambiarOutfit('a', { ...vacio, favorito: undefined });
    expect(await leerOutfits()).toEqual([original]);
    expect(Object.values(buscar('a'))).not.toContain(undefined);
    await cambiarOutfit('a', { ...vacio, ambiente: null });
    expect(buscar('a').ambiente).toBeNull();
  });

  it('si no se puede guardar, aquí tampoco cambia', async () => {
    await empezarCon(outfit('a'));
    jest.spyOn(IDBObjectStore.prototype, 'put').mockImplementation(() => {
      throw new DOMException('lleno', 'QuotaExceededError');
    });
    await expect(alternarFavorito('a')).rejects.toThrow('lleno');
    expect(buscar('a').favorito).toBe(false);
  });
});

describe('favoritos', () => {
  it('se marcan, pasan delante y se desmarcan', async () => {
    await empezarCon(
      outfit('nuevo', { creado: '2026-01-02T10:00:00.000Z' }),
      outfit('antiguo', { creado: '2026-01-01T10:00:00.000Z' }),
    );
    await alternarFavorito('antiguo');
    expect(enPantalla().map(({ id }) => id)).toEqual(['antiguo', 'nuevo']);
    await alternarFavorito('antiguo');
    expect(enPantalla().map(({ id }) => id)).toEqual(['nuevo', 'antiguo']);
    expect(await leerOutfits()).toEqual(enPantalla());
  });

  it('marcar uno que ya se ha marcado en otra pestaña no lo desmarca, y conserva lo demás', async () => {
    await empezarCon(outfit('a'));
    await guardados.cambiarOutfit('a', { favorito: true, nombre: 'Cambiado allí' });
    await alternarFavorito('a');
    expect(buscar('a')).toMatchObject({ favorito: true, nombre: 'Cambiado allí' });
  });
});

it('nada devuelve a la lista un outfit borrado en otra pestaña', async () => {
  await empezarCon(outfit('a'));
  await guardados.borrarOutfit('a');
  await expect(alternarFavorito('a')).rejects.toThrow(OutfitBorrado);
  await expect(cambiarOutfit('a', { etiquetas: ['boda'] })).rejects.toThrow(/otra pestaña/);
  await expect(duplicarOutfit('a')).rejects.toThrow(OutfitBorrado);
  expect(await leerOutfits()).toEqual([]);
});

describe('duplicar', () => {
  it('devuelve el nuevo, que aparece en la lista sin cambiar lo que se lleva puesto', async () => {
    await empezarCon(
      outfit('a', { nombre: 'Paseo', favorito: true, etiquetas: ['parque'], ambiente: 'otono' }),
    );
    useVestidor.setState({ outfitId: 'a' });
    const nuevo = await duplicarOutfit('a');
    expect(nuevo).toMatchObject({
      nombre: 'Paseo (copia)',
      favorito: false,
      etiquetas: ['parque'],
      ambiente: 'otono',
    });
    expect(enPantalla()).toEqual([buscar('a'), nuevo]);
    expect(await leerOutfits()).toEqual(enPantalla());
    expect(useVestidor.getState().outfitId).toBe('a');
  });

  it('enseña enseguida la portada del original, con su propia dirección', async () => {
    await empezarCon(outfit('a'));
    await guardarPortada('a', new Blob(['foto'], { type: 'image/webp' }), 'f', false);
    const { id } = await duplicarOutfit('a');
    const { portadas } = usePortadas.getState();
    expect(portadas[id]?.firma).toBe('f');
    expect(portadas[id]?.url).not.toBe(portadas.a?.url);
  });
});

it('al borrar uno desaparece también su portada', async () => {
  await empezarCon(outfit('a'), outfit('b'));
  useVestidor.setState({ outfitId: 'a' });
  await guardarPortada('a', new Blob(['foto']), 'f', true);
  const { url } = usePortadas.getState().portadas.a!;
  const soltar = jest.spyOn(URL, 'revokeObjectURL');
  await eliminarOutfit('a');
  expect(enPantalla().map(({ id }) => id)).toEqual(['b']);
  expect(usePortadas.getState().portadas).toEqual({});
  expect(soltar).toHaveBeenCalledWith(url);
  expect(await (await base()).count('portadas')).toBe(0);
  expect(useVestidor.getState().outfitId).toBeNull();
});

it('da las etiquetas en uso, de la más usada a la menos', async () => {
  await empezarCon(
    outfit('a', { etiquetas: ['boda', 'verano'] }),
    outfit('b', { etiquetas: ['Verano'] }),
  );
  expect(etiquetasEnUso()).toEqual(['verano', 'boda']);
  expect(etiquetasEnUso([buscar('b')])).toEqual(['Verano']);
});
