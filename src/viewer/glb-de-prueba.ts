/** Escribe un GLB mínimo, solo con el bloque JSON, para los tests. */
export function crearGlb(json: object, { version = 2, sobra = 0 } = {}): ArrayBuffer {
  const texto = JSON.stringify(json);
  const bytes = new TextEncoder().encode(texto.padEnd(Math.ceil(texto.length / 4) * 4));
  const datos = new ArrayBuffer(20 + bytes.length + sobra);
  const vista = new DataView(datos);
  vista.setUint32(0, 0x46546c67, true);
  vista.setUint32(4, version, true);
  vista.setUint32(8, 20 + bytes.length, true);
  vista.setUint32(12, bytes.length, true);
  vista.setUint32(16, 0x4e4f534a, true);
  new Uint8Array(datos, 20).set(bytes);
  return datos;
}

export const NODOS_CABEZA = [
  { name: 'cabeza', mesh: 0, extras: { tono_piel: '#c0a080' } },
  { name: 'pelo_superior', mesh: 1 },
  { name: 'anchor_gorra', translation: [0, 1.6, 0] },
  { name: 'anchor_gafas', translation: [0, 1.6, 0.1] },
];

export const crearCabeza = () => crearGlb({ nodes: NODOS_CABEZA });
