/** @jest-environment node */
import { Vector3 } from 'three';

import {
  direccionAPanorama,
  mirarPanorama,
  nivelDeDetalle,
  panoramaADireccion,
  recorrer,
  type Sitio,
} from './proyeccion';

const esfera: Sitio = { captura: [0.4, 1.6, -0.3], envolvente: { tipo: 'esfera', radio: 12 } };
const sala: Sitio = {
  captura: [0.4, 1.6, -0.3],
  envolvente: { tipo: 'caja', min: [-4, 0, -6], max: [5, 3.5, 7] },
};
const sitios = [
  ['esfera', esfera],
  ['caja', sala],
] as const;

const camara = new Vector3(1.2, 1.1, 4.4);
const hacia = (punto: Vector3) => punto.clone().sub(camara).normalize();
const desdeCaptura = (punto: Vector3) => punto.clone().sub(new Vector3(...esfera.captura)).normalize();

describe('orientación del panorama', () => {
  it.each([
    ['−Z, lo que se ve de inicio', [0, 0, -1], 0.5, 0.5],
    ['+X, la izquierda del avatar', [1, 0, 0], 0.75, 0.5],
    ['−X', [-1, 0, 0], 0.25, 0.5],
    ['arriba', [0, 1, 0], 0.5, 1],
    ['abajo', [0, -1, 0], 0.5, 0],
  ])('%s', (_caso, direccion, u, v) => {
    const punto = direccionAPanorama(new Vector3(...direccion));
    if (Math.abs(direccion[1]) < 1) expect(punto.u).toBeCloseTo(u);
    expect(punto.v).toBeCloseTo(v);
  });

  it('la costura queda detrás de la cámara inicial y los dos lados se tocan', () => {
    const izquierda = direccionAPanorama(new Vector3(-1e-6, 0, 1).normalize()).u;
    const derecha = direccionAPanorama(new Vector3(1e-6, 0, 1).normalize()).u;
    expect(izquierda).toBeCloseTo(0, 5);
    expect(derecha).toBeCloseTo(1, 5);
  });

  it('ida y vuelta', () => {
    for (const [u, v] of [[0.1, 0.3], [0.5, 0.5], [0.72, 0.9], [0.99, 0.05]]) {
      const punto = direccionAPanorama(panoramaADireccion(u, v));
      expect(punto.u).toBeCloseTo(u);
      expect(punto.v).toBeCloseTo(v);
    }
  });
});

describe.each(sitios)('proyección con envolvente de %s', (_tipo, sitio) => {
  it('cada punto del suelo se lee en la dirección en la que lo vio el panorama', () => {
    for (const [x, z] of [[0, 0], [1, 1], [-2, -3], [3, -1], [0, 3.9]]) {
      const punto = new Vector3(x, 0, z);
      expect(recorrer(camara, hacia(punto), sitio)).toEqual({
        distancia: expect.closeTo(camara.distanceTo(punto), 6),
        pisa: true,
      });
      const mirada = mirarPanorama(camara, hacia(punto), sitio);
      expect(mirada.distanceTo(desdeCaptura(punto))).toBeCloseTo(0, 6);
    }
  });

  it('sin moverse del punto de captura, el panorama se ve tal cual', () => {
    const captura = new Vector3(...sitio.captura);
    for (const [u, v] of [[0.5, 0.5], [0.1, 0.35], [0.8, 0.7]]) {
      const direccion = panoramaADireccion(u, v);
      expect(mirarPanorama(captura, direccion, sitio).distanceTo(direccion)).toBeCloseTo(0, 6);
    }
  });

  it('el suelo y la envolvente se juntan sin salto', () => {
    let anterior: Vector3 | null = null;
    for (let i = 0; i <= 400; i++) {
      const direccion = new Vector3(0.3, -0.6 + i * 0.002, -1).normalize();
      const mirada = mirarPanorama(camara, direccion, sitio);
      if (anterior) expect(mirada.distanceTo(anterior)).toBeLessThan(0.02);
      anterior = mirada;
    }
  });
});

it('en una sala, las paredes están donde dice la caja', () => {
  const pared = new Vector3(5, 2, 1);
  expect(recorrer(camara, hacia(pared), sala)).toEqual({
    distancia: expect.closeTo(camara.distanceTo(pared), 6),
    pisa: false,
  });
});

describe('nivel de detalle', () => {
  it('lo ampliado se lee entero y lo reducido, un nivel menos por cada mitad', () => {
    expect(nivelDeDetalle(0.25 / 4096, 0, 4096)).toBe(0);
    expect(nivelDeDetalle(1 / 4096, 0, 4096)).toBe(0);
    expect(nivelDeDetalle(4 / 4096, 0, 4096)).toBeCloseTo(2);
  });

  it('el desenfoque manda cuando abarca más que el píxel', () => {
    expect(nivelDeDetalle(0.25 / 4096, 8 / 4096, 4096)).toBeCloseTo(3, 1);
    expect(nivelDeDetalle(8 / 4096, 0.5 / 4096, 4096)).toBeCloseTo(3, 1);
  });
});
