/** @jest-environment node */
import { existsSync, readFileSync } from 'node:fs';
import { crearCabeza, crearGlb, NODOS_CABEZA } from './glb-de-prueba';
import { TAMANO_MAXIMO, validarCabeza } from './validar-glb';

const abrir = (ruta: string) => new Uint8Array(readFileSync(ruta)).buffer;
const sin = (nombre: string) =>
  crearGlb({ nodes: NODOS_CABEZA.filter(({ name }) => name !== nombre) });

describe('validarCabeza', () => {
  it('acepta una cabeza que cumple el contrato', () => {
    expect(validarCabeza(crearCabeza())).toBeNull();
  });

  // El archivo es privado: solo se comprueba en local.
  const real = 'privado/salida/mi-cabeza.glb';
  (existsSync(real) ? it : it.skip)('acepta la cabeza real', () => {
    expect(validarCabeza(abrir(real))).toBeNull();
  });

  it.each([
    ['vacío', new ArrayBuffer(0)],
    ['que no es GLB', new Uint8Array(64).fill(65).buffer],
    ['de otra versión', crearGlb({}, { version: 1 })],
    ['cortado', crearCabeza().slice(0, 22)],
    ['con bytes de más', crearGlb({}, { sobra: 8 })],
    ['sin lista de nodos', crearGlb({ nodes: null })],
    ['con un nodo nulo', crearGlb({ nodes: [null] })],
    ['con una dirección que no es texto', crearGlb({ buffers: [{ uri: 5 }] })],
  ])('rechaza un archivo %s', (_caso, datos) => {
    expect(validarCabeza(datos)).toMatch(/GLB/);
  });

  it('rechaza lo que obligaría a descargar algo', () => {
    const externo = (json: object) => validarCabeza(crearGlb({ nodes: NODOS_CABEZA, ...json }));
    expect(externo({ images: [{ uri: 'https://ejemplo.org/a.png' }] })).toMatch(/fuera/);
    expect(externo({ buffers: [{ uri: 'datos.bin' }] })).toMatch(/fuera/);
    expect(externo({ extensionsRequired: ['KHR_draco_mesh_compression'] })).toMatch(/Draco/);
  });

  it('rechaza un segundo bloque JSON, que el cargador leería en lugar del primero', () => {
    const limpio = new Uint8Array(crearCabeza());
    const externo = new Uint8Array(crearGlb({ images: [{ uri: 'https://ejemplo.org/a.png' }] }));
    const unido = new Uint8Array([...limpio, ...externo.slice(12)]);
    new DataView(unido.buffer).setUint32(8, unido.length, true);
    expect(validarCabeza(unido.buffer)).toMatch(/GLB/);
  });

  it('rechaza un archivo demasiado grande', () => {
    expect(validarCabeza(new ArrayBuffer(TAMANO_MAXIMO + 1))).toMatch(/10 MB/);
  });

  it('dice qué pieza falta cuando es otro modelo', () => {
    expect(validarCabeza(abrir('public/models/maniqui.glb'))).toMatch(/Le falta: pelo_superior\./);
    for (const { name } of NODOS_CABEZA) expect(validarCabeza(sin(name))).toContain(name);
  });

  it.each([[undefined], ['marrón'], ['#fff'], [12]])('rechaza el tono de piel %s', (tono_piel) => {
    const [cabeza, ...resto] = NODOS_CABEZA;
    const nodes = [{ ...cabeza, extras: { tono_piel } }, ...resto];
    expect(validarCabeza(crearGlb({ nodes }))).toMatch(/tono de piel/);
  });
});
