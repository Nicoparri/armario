export const TAMANO_MAXIMO = 10 * 1024 * 1024;

const FIRMA_GLB = 0x46546c67;
const BLOQUE_JSON = 0x4e4f534a;
const NO_ES_GLB = 'El archivo no es un modelo GLB válido o está incompleto.';

type Recurso = { uri?: string };
type Gltf = { buffers?: Recurso[]; images?: Recurso[]; extensionsRequired?: string[] };

/** Devuelve el motivo del rechazo, o `null` si el archivo se puede abrir sin conexión. */
export function validarGlb(datos: ArrayBuffer): string | null {
  if (datos.byteLength > TAMANO_MAXIMO) return 'El archivo pesa más de 10 MB.';
  if (datos.byteLength < 20) return NO_ES_GLB;

  const vista = new DataView(datos);
  const largoJson = vista.getUint32(12, true);
  if (
    vista.getUint32(0, true) !== FIRMA_GLB ||
    vista.getUint32(4, true) !== 2 ||
    vista.getUint32(8, true) !== datos.byteLength ||
    vista.getUint32(16, true) !== BLOQUE_JSON ||
    20 + largoJson > datos.byteLength
  ) {
    return NO_ES_GLB;
  }

  const texto = new TextDecoder().decode(new Uint8Array(datos, 20, largoJson));
  let gltf: Gltf;
  try {
    gltf = JSON.parse(texto);
  } catch {
    return NO_ES_GLB;
  }

  if (gltf.extensionsRequired?.includes('KHR_draco_mesh_compression')) {
    return 'El modelo usa compresión Draco, que no funciona sin conexión.';
  }
  const recursos = [...(gltf.buffers ?? []), ...(gltf.images ?? [])];
  if (recursos.some(({ uri }) => uri !== undefined && !uri.startsWith('data:'))) {
    return 'El modelo depende de archivos que están fuera de él.';
  }
  return null;
}
