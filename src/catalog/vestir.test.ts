/** @jest-environment node */
import { articulo } from './articulos-de-prueba';
import { alternar, articulosDe, mismaRopa, nodosOcultos, sinRetirados, type Puesto } from './vestir';

const camiseta = articulo('camiseta', 'camiseta', { hides: ['torso'] });
const sudadera = articulo('sudadera', 'sudadera', { hides: ['torso', 'prenda_cadera'] });
const pantalon = articulo('pantalon', 'pantalon', { hides: ['muslo_izq'] });
const vestido = articulo('vestido', 'vestido');
const chaqueta = articulo('chaqueta', 'chaqueta', { hides: ['prenda_torso', 'brazo_izq'] });
const gorra = articulo('gorra', 'gorra');
const reloj = articulo('reloj', 'reloj');

const vestir = (...articulos: (typeof camiseta)[]) =>
  articulos.reduce<Puesto>((puesto, nuevo) => alternar(puesto, nuevo), {});

describe('alternar', () => {
  it('pone un artículo y, al tocarlo otra vez, lo quita', () => {
    const puesto = vestir(camiseta);
    expect(puesto).toEqual({ superior: 'camiseta' });
    expect(alternar(puesto, camiseta)).toEqual({});
  });

  it('sustituye al que ocupa su hueco y respeta los demás', () => {
    expect(vestir(camiseta, pantalon, reloj, sudadera)).toEqual({
      superior: 'sudadera',
      inferior: 'pantalon',
      muneca_izq: 'reloj',
    });
  });

  it('uno de cuerpo entero quita el superior y el inferior, pero no lo demás', () => {
    expect(vestir(camiseta, pantalon, chaqueta, vestido)).toEqual({
      exterior: 'chaqueta',
      cuerpo: 'vestido',
    });
  });

  it.each([
    ['superior', camiseta, { superior: 'camiseta' }],
    ['inferior', pantalon, { inferior: 'pantalon' }],
  ])('poner un %s quita el de cuerpo entero', (_hueco, prenda, esperado) => {
    expect(vestir(vestido, prenda)).toEqual(esperado);
  });

  it('no modifica el conjunto que recibe', () => {
    const puesto = vestir(camiseta);
    alternar(puesto, vestido);
    expect(puesto).toEqual({ superior: 'camiseta' });
  });
});

describe('artículos retirados', () => {
  const buscar = (id: string) => [camiseta, pantalon].find((a) => a.id === id);
  const guardado: Puesto = { superior: 'camiseta', calzado: 'botas-viejas' };

  it('se cuentan aparte', () => {
    expect(articulosDe(guardado, buscar)).toEqual({ articulos: [camiseta], faltan: 1 });
  });

  it('no ocupan hueco al abrir', () => {
    expect(sinRetirados(guardado, buscar)).toEqual({ superior: 'camiseta' });
  });
});

it('compara conjuntos sin importar el orden', () => {
  expect(mismaRopa(vestir(camiseta, pantalon), vestir(pantalon, camiseta))).toBe(true);
  expect(mismaRopa(vestir(camiseta), vestir(camiseta, pantalon))).toBe(false);
});

describe('nodosOcultos', () => {
  it('suma lo que tapan todos los artículos en el cuerpo', () => {
    expect(nodosOcultos([camiseta, pantalon]).sort()).toEqual(['muslo_izq', 'torso']);
    expect(nodosOcultos([])).toEqual([]);
  });

  it('una prenda exterior oculta la de debajo, no a sí misma', () => {
    const puestos = [chaqueta, camiseta];
    expect(nodosOcultos(puestos, camiseta)).toContain('prenda_torso');
    expect(nodosOcultos(puestos, chaqueta)).not.toContain('prenda_torso');
  });

  it('una gorra oculta el pelo de arriba', () => {
    expect(nodosOcultos([gorra])).toEqual(['pelo_superior']);
  });
});
