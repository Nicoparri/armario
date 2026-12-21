/** @jest-environment node */
import { readFileSync } from 'node:fs';
import { TAMANO_MAXIMO, validarGlb } from './validar-glb';

function crearGlb(json: object, { version = 2, sobra = 0 } = {}): ArrayBuffer {
  let texto = JSON.stringify(json);
  while (texto.length % 4) texto += ' ';
  const datos = new ArrayBuffer(20 + texto.length + sobra);
  const vista = new DataView(datos);
  vista.setUint32(0, 0x46546c67, true);
  vista.setUint32(4, version, true);
  vista.setUint32(8, 20 + texto.length, true);
  vista.setUint32(12, texto.length, true);
  vista.setUint32(16, 0x4e4f534a, true);
  for (let i = 0; i < texto.length; i++) vista.setUint8(20 + i, texto.charCodeAt(i));
  return datos;
}

describe('validarGlb', () => {
  it('acepta el modelo de ejemplo', () => {
    const archivo = readFileSync('public/models/ejemplo.glb');
    const datos = new Uint8Array(archivo).buffer;
    expect(validarGlb(datos)).toBeNull();
  });

  it.each([
    ['vacío', new ArrayBuffer(0)],
    ['que no es GLB', new Uint8Array(64).fill(65).buffer],
    ['de otra versión', crearGlb({}, { version: 1 })],
    ['cortado', crearGlb({ scenes: [] }).slice(0, 22)],
    ['con bytes de más', crearGlb({}, { sobra: 8 })],
  ])('rechaza un archivo %s', (_caso, datos) => {
    expect(validarGlb(datos)).toMatch(/GLB/);
  });

  it('rechaza lo que obligaría a descargar algo', () => {
    expect(validarGlb(crearGlb({ images: [{ uri: 'https://ejemplo.org/a.png' }] }))).toMatch(/fuera/);
    expect(validarGlb(crearGlb({ buffers: [{ uri: 'datos.bin' }] }))).toMatch(/fuera/);
    expect(
      validarGlb(crearGlb({ extensionsRequired: ['KHR_draco_mesh_compression'] })),
    ).toMatch(/Draco/);
  });

  it('rechaza un segundo bloque JSON, que el cargador leería en lugar del primero', () => {
    const limpio = new Uint8Array(crearGlb({ scenes: [] }));
    const externo = new Uint8Array(crearGlb({ images: [{ uri: 'https://ejemplo.org/a.png' }] }));
    const unido = new Uint8Array([...limpio, ...externo.slice(12)]);
    new DataView(unido.buffer).setUint32(8, unido.length, true);
    expect(validarGlb(unido.buffer)).toMatch(/GLB/);
  });

  it('rechaza un archivo demasiado grande', () => {
    expect(validarGlb(new ArrayBuffer(TAMANO_MAXIMO + 1))).toMatch(/10 MB/);
  });
});
