import type { leerGlb } from './leer-glb';

type Destino = { POSITION: number; NORMAL?: number };
type MallaQuePestanea = {
  weights?: number[];
  extras?: { targetNames?: string[] };
  primitives: { targets?: Destino[]; material: number; attributes: { POSITION: number } }[];
};

/**
 * Lo que comparten la cara genérica y la importada: los ojos se giran y los párpados se cierran.
 * `radio` es lo que no puede pasar cada globo, en metros.
 */
export function pruebasDeLosOjos(abrir: () => ReturnType<typeof leerGlb>, radio: number) {
  it('trae los ojos sueltos, sin giro y con el origen en el centro de cada globo', () => {
    const { nodo, caja } = abrir();
    for (const [nombre, signo] of [
      ['ojo_izq', 1],
      ['ojo_der', -1],
    ] as const) {
      const { translation, rotation, scale, matrix } = nodo(nombre)!;
      expect([nombre, rotation, scale, matrix]).toEqual([nombre, ...Array(3).fill(undefined)]);
      expect(translation![0] * signo).toBeGreaterThan(0.02);

      const { min, max } = caja(nombre);
      expect(max[2]).toBeGreaterThan(-min[2]); // el iris, hacia +Z
      for (const eje of [0, 1]) expect(min[eje] + max[eje]).toBeCloseTo(0, 3);
      for (const eje of [0, 1, 2]) expect(Math.max(-min[eje], max[eje])).toBeLessThan(radio);
    }
  });

  it('cierra los párpados con «parpadeo»: baja el de arriba y sube algo el de abajo', () => {
    const { gltf, nodo } = abrir();
    const { weights, extras, primitives } = gltf.meshes[
      nodo('cabeza')!.mesh!
    ] as unknown as MallaQuePestanea;
    expect(extras?.targetNames).toEqual(['parpadeo']);
    expect(weights).toEqual([0]);

    const cambia = (prefijo: string) => {
      const { targets, attributes } = primitives.find(({ material }) =>
        gltf.materials![material].name.startsWith(prefijo),
      )!;
      // El formato pide el mismo número de vértices en los dos.
      const { count, min, max } = gltf.accessors[targets![0].POSITION];
      expect(count).toBe(gltf.accessors[attributes.POSITION].count);
      return { baja: -min![1], sube: max![1] };
    };
    const piel = cambia('piel');
    expect(piel.baja).toBeGreaterThan(0.004);
    expect(piel.baja).toBeLessThan(0.012);
    expect(piel.sube).toBeGreaterThan(0.0005);
    expect(piel.sube).toBeLessThan(piel.baja / 2);
    expect(cambia('pestanas').baja).toBeGreaterThan(0.004);
    expect(primitives.every(({ targets }) => targets?.length === 1)).toBe(true);
  });
}
