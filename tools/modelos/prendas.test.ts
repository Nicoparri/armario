/** @jest-environment node */
import { existsSync, readFileSync, statSync } from 'node:fs';
import catalogo from '@/catalog/catalog.json';
import {
  CATEGORIAS,
  ZONAS_CALZADO,
  ZONAS_INFERIOR,
  ZONAS_SUPERIOR,
  type Articulo,
  type Hueco,
} from '@/catalog/tipos';
import { HUESOS, nodoDe } from '@/viewer/movimiento/huesos';
import { leerGlb } from './leer-glb';

const MB = 1024 * 1024;
const LIMITE: Record<Hueco, { bytes: number; triangulos: number }> = {
  superior: { bytes: 3 * MB, triangulos: 70_000 },
  inferior: { bytes: 3 * MB, triangulos: 70_000 },
  cuerpo: { bytes: 3 * MB, triangulos: 70_000 },
  exterior: { bytes: 3 * MB, triangulos: 70_000 },
  calzado: { bytes: 2 * MB, triangulos: 70_000 },
  cabeza: { bytes: MB, triangulos: 30_000 },
  cara: { bytes: MB, triangulos: 30_000 },
  muneca_izq: { bytes: MB, triangulos: 30_000 },
  muneca_der: { bytes: MB, triangulos: 30_000 },
};
/** Los de la ropa, que se mueve con el esqueleto. Un accesorio es rígido y cuelga de su ancla. */
const NODOS: Partial<Record<Hueco, readonly string[]>> = {
  superior: ZONAS_SUPERIOR,
  exterior: ZONAS_SUPERIOR,
  inferior: ZONAS_INFERIOR,
  calzado: ZONAS_CALZADO,
};

/** Contrato de `docs/arquitectura.md`, apartado 6. */
describe.each(catalogo as Articulo[])('$id', ({ category, model, thumb }) => {
  const { hueco } = CATEGORIAS[category];
  const ruta = `public/${model}`;
  const abrir = () => leerGlb(ruta);

  it('tiene los nodos de su hueco, sin transformaciones pendientes', () => {
    const nodos = abrir().gltf.nodes.filter(({ name }) => !name.startsWith('hueso_'));
    const zonas = NODOS[hueco];
    if (zonas) expect(nodos.map(({ name }) => name).sort()).toEqual([...zonas].sort());
    for (const { name, translation, rotation, scale, matrix } of nodos) {
      expect([name, translation, rotation, scale, matrix]).toEqual([
        name,
        ...Array(4).fill(undefined),
      ]);
    }
  });

  it('se mueve con los huesos del maniquí: los mismos, en su orden y en su sitio', () => {
    if (!NODOS[hueco]) return;
    const { gltf } = abrir();
    const { nodo } = leerGlb('public/models/maniqui.glb');
    const huesos = gltf.nodes.filter(({ name }) => name.startsWith('hueso_'));
    expect(huesos.map(({ name }) => name)).toEqual(HUESOS.map(nodoDe));
    for (const { name, translation, rotation, scale, matrix } of huesos) {
      const separados = translation!.map((x, eje) => Math.abs(x - nodo(name)!.translation![eje]));
      expect([name, Math.max(...separados)]).toEqual([name, 0]);
      expect([name, rotation, scale, matrix]).toEqual([name, ...Array(3).fill(undefined)]);
    }
    expect(gltf.nodes.filter((n) => 'mesh' in n).every((n) => 'skin' in n)).toBe(true);
  });

  it('respeta el peso y los triángulos', () => {
    const { bytes, triangulos } = abrir();
    expect(bytes).toBeLessThanOrEqual(LIMITE[hueco].bytes);
    expect(triangulos).toBeLessThan(LIMITE[hueco].triangulos);
  });

  it('no lleva metadatos ni depende de otros archivos', () => {
    const { json } = abrir();
    expect(json).not.toMatch(/"uri"|"extras"|draco|IMG_|[A-Z]:\\\\|\/Users\//i);
    for (const archivo of [ruta, `public/${thumb}`]) {
      expect(readFileSync(archivo).toString('latin1')).not.toMatch(/Exif|eXIf|EXIF/);
    }
  });

  it('encaja en el maniquí: la izquierda queda en +X', () => {
    const { caja } = abrir();
    const maniqui = leerGlb('public/models/maniqui.glb');
    const pares: Partial<Record<Hueco, [string, string]>> = {
      superior: ['prenda_manga', 'brazo'],
      exterior: ['prenda_manga', 'brazo'],
      inferior: ['prenda_pernera', 'muslo'],
      calzado: ['calzado', 'pie'],
    };
    const par = pares[hueco];
    if (!par) return;
    for (const lado of ['izq', 'der']) {
      const pieza = caja(`${par[0]}_${lado}`);
      const zona = maniqui.caja(`${par[1]}_${lado}`);
      const centro = (c: typeof zona, eje: number) => (c.min[eje] + c.max[eje]) / 2;
      expect(Math.sign(centro(pieza, 0))).toBe(lado === 'izq' ? 1 : -1);
      // Rodea la zona del cuerpo de delante a atrás.
      expect(pieza.min[2]).toBeLessThan(centro(zona, 2));
      expect(pieza.max[2]).toBeGreaterThan(centro(zona, 2));
    }
  });

  it('las mangas largas dejan libre la muñeca', () => {
    if (hueco !== 'superior' && hueco !== 'exterior') return;
    const { caja } = abrir();
    const ancla = leerGlb('public/models/maniqui.glb').nodo('anchor_muneca_izq')!.translation!;
    expect(caja('prenda_manga_izq').min[1]).toBeGreaterThan(ancla[1]);
  });

  it('tiene una miniatura ligera', () => {
    expect(existsSync(`public/${thumb}`)).toBe(true);
    expect(statSync(`public/${thumb}`).size).toBeLessThan(100 * 1024);
  });
});

const delHueco = (hueco: Hueco) =>
  (catalogo as Articulo[]).filter((a) => CATEGORIAS[a.category].hueco === hueco);

/** Los pantalones a los que les cuelga un cordón de la cintura. */
const CON_CORDON = [
  'pantalon-nike-just-do-it',
  'pantalon-chino-azul-marino',
  'pantalon-punto-beige',
];

it.each(delHueco('inferior'))('el cordón de $id no asoma bajo lo de arriba', ({ id, model }) => {
  const { gltf } = leerGlb(`public/${model}`);
  const cordones = gltf.meshes
    .flatMap(({ primitives }) => primitives)
    .filter(({ material }) => /^(cordon|herrete)$/.test(gltf.materials![material].name));
  expect(cordones.length > 0).toBe(CON_CORDON.includes(id));
  const punta = Math.min(...cordones.map((p) => gltf.accessors[p.attributes.POSITION].min![1]));
  for (const arriba of delHueco('superior')) {
    expect(punta).toBeGreaterThan(
      leerGlb(`public/${arriba.model}`).caja('prenda_torso').min[1] + 0.01,
    );
  }
});
