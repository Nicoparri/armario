/** @jest-environment node */
import { leerGlb } from './leer-glb';

const lados = (zona: string) => [`${zona}_izq`, `${zona}_der`];
const ZONAS = [
  'cabeza',
  'cuello',
  'torso',
  'cadera',
  ...['mano', 'brazo', 'antebrazo', 'muslo', 'pierna', 'pie'].flatMap(lados),
];
const ANCLAS = ['anchor_gorra', 'anchor_gafas', 'anchor_muneca_izq', 'anchor_muneca_der'];

/** Contrato de `docs/arquitectura.md`, apartado 4. No comprueba ni contiene medidas personales. */
describe('maniqui.glb', () => {
  const { gltf, json, bytes, nodo, caja, triangulos } = leerGlb('public/models/maniqui.glb');
  const centro = (nombre: string, eje: number) => (caja(nombre).min[eje] + caja(nombre).max[eje]) / 2;

  it('tiene exactamente las zonas y anclas del contrato', () => {
    expect(gltf.nodes.map(({ name }) => name).sort()).toEqual([...ZONAS, ...ANCLAS].sort());
  });

  it('no deja transformaciones pendientes en las zonas', () => {
    for (const zona of ZONAS) {
      const { translation, rotation, scale, matrix } = nodo(zona)!;
      expect([zona, translation, rotation, scale, matrix]).toEqual([zona, ...Array(4).fill(undefined)]);
    }
  });

  it('está en metros, con los pies en el suelo y centrado', () => {
    const suelo = Math.min(...lados('pie').map((pie) => caja(pie).min[1]));
    expect(suelo).toBeCloseTo(0, 3);
    expect(caja('cabeza').max[1]).toBeGreaterThan(1.2);
    expect(caja('cabeza').max[1]).toBeLessThan(2.3);
    expect(centro('torso', 0)).toBeCloseTo(0, 1);
  });

  it('mira a +Z, con la izquierda en +X', () => {
    for (const lado of ['izq', 'der']) {
      expect(caja(`pie_${lado}`).max[2]).toBeGreaterThan(caja(`pierna_${lado}`).max[2]);
    }
    expect(centro('mano_izq', 0)).toBeGreaterThan(0);
    expect(centro('mano_der', 0)).toBeLessThan(0);
  });

  it('está en pose A: brazos separados y hacia abajo', () => {
    expect(caja('mano_izq').min[0]).toBeGreaterThan(caja('cadera').max[0]);
    expect(caja('mano_izq').max[1]).toBeLessThan(centro('torso', 1));
  });

  it('coloca las anclas en su sitio', () => {
    const posicion = (ancla: string) => nodo(ancla)!.translation!;
    const cabeza = caja('cabeza');

    expect(posicion('anchor_gorra')[1]).toBeGreaterThan(posicion('anchor_gafas')[1]);
    expect(posicion('anchor_gorra')[1]).toBeLessThan(cabeza.max[1]);
    expect(posicion('anchor_gafas')[1]).toBeGreaterThan(cabeza.min[1]);
    expect(posicion('anchor_gafas')[2]).toBeGreaterThan(centro('cabeza', 2));
    for (const lado of ['izq', 'der']) {
      expect(posicion(`anchor_muneca_${lado}`)[1]).toBeGreaterThan(centro(`mano_${lado}`, 1));
      expect(posicion(`anchor_muneca_${lado}`)[1]).toBeLessThan(centro(`antebrazo_${lado}`, 1));
    }
  });

  it('pesa poco y no lleva texturas ni datos de más', () => {
    expect(bytes).toBeLessThanOrEqual(5 * 1024 * 1024);
    expect(triangulos).toBeLessThan(60_000);
    expect(gltf.images).toBeUndefined();
    expect(gltf.materials?.map(({ name }) => name).sort()).toEqual(['piel', 'ropa_interior']);
    expect(json).not.toMatch(/extras|[A-Z]:\\\\|\/Users\//);
  });
});
