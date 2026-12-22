/** @jest-environment node */
import { existsSync } from 'node:fs';
import { CATALOGO } from './catalogo';
import { validarCatalogo } from './validar-catalogo';

const camiseta = {
  id: 'camiseta-a',
  name: 'Camiseta',
  category: 'camiseta',
  colors: ['negro'],
  seasons: ['verano'],
  occasions: ['casual'],
  model: 'models/prendas/camiseta-a.glb',
  thumb: 'thumbs/camiseta-a.webp',
  hides: ['torso'],
  addedIn: '1.0.0',
};

describe('catálogo publicado', () => {
  it('no tiene problemas', () => {
    expect(validarCatalogo(CATALOGO)).toEqual([]);
  });

  it('cada artículo tiene su modelo y su miniatura', () => {
    for (const { model, thumb } of CATALOGO) {
      expect([model, existsSync(`public/${model}`)]).toEqual([model, true]);
      expect([thumb, existsSync(`public/${thumb}`)]).toEqual([thumb, true]);
    }
  });
});

describe('validarCatalogo', () => {
  it('acepta un artículo correcto', () => {
    expect(validarCatalogo([camiseta])).toEqual([]);
  });

  it.each([
    ['id', { id: 'Camiseta A' }],
    ['name', { name: '' }],
    ['category', { category: 'bolso' }],
    ['colors', { colors: ['negro', 'rojo', 'azul', 'verde'] }],
    ['colors', { colors: [] }],
    ['seasons', { seasons: ['otoño'] }],
    ['occasions', { occasions: ['casual', 'casual'] }],
    ['model', { model: 'https://ejemplo.org/a.glb' }],
    ['thumb', { thumb: 'thumbs/otra.webp' }],
    ['hides', { hides: ['cabeza'] }],
    ['hides', { hides: ['prenda_torso'] }],
    ['addedIn', { addedIn: '1.0' }],
    ['campos', { precio: 20 }],
  ])('señala el campo %s cuando no cumple', (campo, cambio) => {
    expect(validarCatalogo([{ ...camiseta, ...cambio }]).join()).toContain(campo);
  });

  it('rechaza identificadores repetidos', () => {
    expect(validarCatalogo([camiseta, camiseta])).toEqual(['camiseta-a: repetido']);
  });

  it('deja que una prenda exterior oculte la de debajo', () => {
    const chaqueta = { ...camiseta, category: 'chaqueta', hides: ['prenda_torso', 'brazo_izq'] };
    expect(validarCatalogo([chaqueta])).toEqual([]);
  });
});
