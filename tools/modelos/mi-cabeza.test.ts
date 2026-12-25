/** @jest-environment node */
import { existsSync, readFileSync } from 'node:fs';
import { validarCabeza } from '@/viewer/validar-glb';
import { leerGlb } from './leer-glb';
import { pruebasDeLosOjos } from './pruebas-de-los-ojos';

const RUTA = 'privado/salida/mi-cabeza.glb';

/** Contrato de `docs/arquitectura.md`, apartado 6. El archivo es privado: solo se comprueba en local. */
(existsSync(RUTA) ? describe : describe.skip)('mi-cabeza.glb', () => {
  const cargar = () => ({ cabeza: leerGlb(RUTA), maniqui: leerGlb('public/models/maniqui.glb') });

  it('tiene exactamente los nodos del contrato', () => {
    const { gltf } = cargar().cabeza;
    expect(gltf.nodes.map(({ name }) => name).sort()).toEqual([
      'anchor_gafas',
      'anchor_gorra',
      'cabeza',
      'ojo_der',
      'ojo_izq',
      'pelo_superior',
    ]);
  });

  it('la app la acepta', () => {
    expect(validarCabeza(new Uint8Array(readFileSync(RUTA)).buffer)).toBeNull();
  });

  pruebasDeLosOjos(() => cargar().cabeza, 0.0175);

  it('no deja transformaciones pendientes en las mallas', () => {
    const { nodo } = cargar().cabeza;
    for (const nombre of ['cabeza', 'pelo_superior']) {
      const { translation, rotation, scale, matrix } = nodo(nombre)!;
      expect([translation, rotation, scale, matrix]).toEqual(Array(4).fill(undefined));
    }
  });

  it('guarda el tono de piel en la cabeza', () => {
    const { nodo } = cargar().cabeza;
    expect(nodo('cabeza')!.extras?.tono_piel).toMatch(/^#[0-9a-f]{6}$/);
  });

  it('dice cuánta luz llega a cada punto de la piel', () => {
    const { gltf } = cargar().cabeza;
    const pieles = gltf.materials!.filter(({ name }) => name.startsWith('piel'));
    expect(pieles.length).toBeGreaterThan(0);
    for (const { occlusionTexture, pbrMetallicRoughness } of pieles) {
      expect(occlusionTexture).toEqual(pbrMetallicRoughness!.metallicRoughnessTexture);
      // El mapa pintado es JPEG. El que rehace Blender al exportar es PNG y no la lleva.
      const { source } = gltf.textures![occlusionTexture!.index];
      expect(gltf.images![source].mimeType).toBe('image/jpeg');
    }
  });

  it('encaja en el cuello del maniquí', () => {
    const { cabeza, maniqui } = cargar();
    const suya = maniqui.caja('cabeza');
    expect(cabeza.caja('cabeza').min[1]).toBeCloseTo(suya.min[1], 3);
    expect(Math.abs(cabeza.caja('pelo_superior').max[1] - suya.max[1])).toBeLessThan(0.06);
  });

  it('trae sus propias anclas, sin giro y con escala uniforme', () => {
    const { cabeza, maniqui } = cargar();
    for (const ancla of ['anchor_gorra', 'anchor_gafas']) {
      const { translation, rotation, scale = [1, 1, 1] } = cabeza.nodo(ancla)!;
      const suya = maniqui.nodo(ancla)!.translation!;
      expect(rotation).toBeUndefined();
      expect(Math.hypot(...translation!.map((x, i) => x - suya[i]))).toBeLessThan(0.03);
      expect(scale[0]).toBeGreaterThan(0.8);
      expect(scale[0]).toBeLessThan(1.25);
      expect(scale[1]).toBeCloseTo(scale[0], 4);
      expect(scale[2]).toBeCloseTo(scale[0], 4);
    }
  });

  it('cabe en el móvil y no lleva metadatos', () => {
    const { bytes, triangulos, json } = cargar().cabeza;
    expect(bytes).toBeLessThanOrEqual(10 * 1024 * 1024);
    expect(triangulos).toBeLessThan(150_000);
    expect(json).not.toMatch(/[A-Z]:\\\\|\/Users\/|IMG_/);
    expect(readFileSync(RUTA).toString('latin1')).not.toMatch(/Exif|eXIf/);
  });
});
