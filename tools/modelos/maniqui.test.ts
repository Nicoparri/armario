/** @jest-environment node */
import { readFileSync } from 'node:fs';
import { HUESOS, nodoDe } from '@/viewer/movimiento/huesos';
import { leerGlb } from './leer-glb';
import { pruebasDeLosOjos } from './pruebas-de-los-ojos';

const RUTA = 'public/models/maniqui.glb';

const lados = (zona: string) => [`${zona}_izq`, `${zona}_der`];
const ZONAS = [
  'cabeza',
  'cuello',
  'torso',
  'cadera',
  ...['mano', 'brazo', 'antebrazo', 'muslo', 'pierna', 'pie'].flatMap(lados),
];
const OJOS = lados('ojo');
const ANCLAS = ['anchor_gorra', 'anchor_gafas', 'anchor_muneca_izq', 'anchor_muneca_der'];

/** Contrato de `docs/arquitectura.md`, apartado 6. No comprueba ni contiene medidas personales. */
describe('maniqui.glb', () => {
  const { gltf, json, bytes, nodo, puntos, caja, triangulos } = leerGlb(RUTA);
  const centro = (nombre: string, eje: number) =>
    (caja(nombre).min[eje] + caja(nombre).max[eje]) / 2;
  const esHueso = ({ name }: { name: string }) => name.startsWith('hueso_');

  it('tiene exactamente las zonas, los ojos y las anclas del contrato', () => {
    const nombres = gltf.nodes.filter((n) => !esHueso(n)).map(({ name }) => name);
    expect(nombres.sort()).toEqual([...ZONAS, ...OJOS, ...ANCLAS].sort());
  });

  it('lleva los huesos del contrato, en su orden y sin giros', () => {
    const huesos = gltf.nodes.filter(esHueso);
    expect(huesos.map(({ name }) => name)).toEqual(HUESOS.map(nodoDe));
    for (const { name, rotation, scale, matrix } of huesos) {
      expect([name, rotation, scale, matrix]).toEqual([name, ...Array(3).fill(undefined)]);
    }
  });

  it('mueve con los huesos todo menos la cara, que es rígida', () => {
    const conPiel = gltf.nodes.filter((n) => 'skin' in n).map(({ name }) => name);
    expect(conPiel.sort()).toEqual(ZONAS.filter((zona) => zona !== 'cabeza').sort());
  });

  it('tapa por dentro del cuello su junta con la cabeza, que se mueve aparte', () => {
    const clave = (p: number[]) => p.map((x) => x.toFixed(5)).join();
    const cabeza = new Set(puntos('cabeza').map(clave));
    const cuello = puntos('cuello');
    const junta = cuello.filter((p) => cabeza.has(clave(p)));
    expect(junta.length).toBeGreaterThan(20);
    for (const p of junta) {
      const lejos = (q: number[]) => Math.hypot(...q.map((x, eje) => x - p[eje]));
      // Una fila de la tira por encima y otra por debajo.
      expect(
        cuello.filter((q) => Math.abs(lejos(q) - 0.0025) < 0.0001).length,
      ).toBeGreaterThanOrEqual(2);
    }
  });

  pruebasDeLosOjos(() => leerGlb(RUTA), 0.0135);

  it('no deja transformaciones pendientes en las zonas', () => {
    for (const zona of ZONAS) {
      const { translation, rotation, scale, matrix } = nodo(zona)!;
      expect([zona, translation, rotation, scale, matrix]).toEqual([
        zona,
        ...Array(4).fill(undefined),
      ]);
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

  it('está de pie y relajado: los brazos cuelgan algo separados del cuerpo', () => {
    // Sin giros, lo que hay del hombro a la muñeca es la suma de los dos tramos.
    const [x, y] = [0, 1].map((eje) =>
      ['hueso_antebrazo_izq', 'hueso_mano_izq'].reduce(
        (suma, h) => suma + nodo(h)!.translation![eje],
        0,
      ),
    );
    const grados = (Math.atan2(x, -y) * 180) / Math.PI;
    expect(grados).toBeGreaterThan(5);
    expect(grados).toBeLessThan(20);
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

  it('tiene los materiales del contrato y la app puede cambiar el tono de la piel', () => {
    expect(gltf.materials?.map(({ name }) => name).sort()).toEqual([
      'boca',
      'cejas',
      'ojos',
      'pestanas',
      'piel',
      'ropa_interior',
      'ropa_interior_goma',
      'sombra_ojos',
    ]);
    const { extras, pbrMetallicRoughness } = gltf.materials!.find(({ name }) => name === 'piel')!;
    expect(extras?.color_medio).toBe(0.75);
    expect(pbrMetallicRoughness?.baseColorTexture).toBeDefined();
    expect(pbrMetallicRoughness?.baseColorFactor).toHaveLength(4);
  });

  it('pesa poco y no lleva metadatos', () => {
    expect(bytes).toBeLessThanOrEqual(5 * 1024 * 1024);
    expect(triangulos).toBeLessThan(120_000);
    expect(json.match(/"extras"/g)).toHaveLength(2); // el tono medio de la piel y el nombre del parpadeo
    expect(json).not.toMatch(/[A-Z]:\\\\|\/Users\//);
    expect(readFileSync(RUTA).toString('latin1')).not.toMatch(/Exif|eXIf/);
  });
});
