/** @jest-environment node */
import { Vector3 } from 'three';

import { HUECOS } from '@/catalog/tipos';
import { crearModelo } from './maniqui-de-prueba';
import { Esqueleto } from './movimiento/esqueleto';
import { huecoEn, PUNTOS } from './puntos';

const { lugares } = new Esqueleto(crearModelo());
/** De frente, a 500 píxeles por metro y con el suelo en 1000. */
const METRO = 500;
const enPantalla = ({ x, y }: { x: number; y: number }) => ({ x: x * METRO, y: 1000 - y * METRO });
const tocar = (x: number, y: number) =>
  huecoEn(enPantalla({ x, y }), (hueso) => enPantalla(lugares[hueso]), METRO);

it('cada hueco tiene su sitio en el cuerpo, de la cabeza a los pies', () => {
  const alturas = Object.fromEntries(
    HUECOS.map((hueco) => {
      const { hueso, desvio } = PUNTOS[hueco];
      return [hueco, lugares[hueso].clone().add(new Vector3(...desvio)).y];
    }),
  );
  const { cabeza, cara, superior, inferior, calzado } = alturas;
  expect([cabeza, cara, superior, inferior, calzado]).toEqual(
    [cabeza, cara, superior, inferior, calzado].toSorted((a, b) => b - a),
  );
});

it('al tocar el avatar se sabe qué prenda es', () => {
  expect(tocar(0, lugares.cabeza.y)).toBe('cara');
  expect(tocar(0.05, lugares.columna_3.y)).toBe('superior');
  expect(tocar(lugares.antebrazo_izq.x, lugares.antebrazo_izq.y)).toBe('superior');
  expect(tocar(lugares.pierna_der.x, lugares.pierna_der.y)).toBe('inferior');
  expect(tocar(lugares.punta_izq.x, lugares.punta_izq.y)).toBe('calzado');
});

it('tocar al lado del avatar no es tocarlo', () => {
  expect(tocar(0.9, 1)).toBeNull();
  expect(tocar(0, 2.4)).toBeNull();
});
