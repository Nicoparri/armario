export const TAMANO_MAXIMO = 10 * 1024 * 1024;

const FIRMA_GLB = 0x46546c67;
const BLOQUE_JSON = 0x4e4f534a;
const BLOQUE_BINARIO = 0x004e4942;
const NO_ES_GLB = 'El archivo no es un modelo GLB válido o está incompleto.';

type Recurso = { uri?: string };
type Gltf = { buffers?: Recurso[]; images?: Recurso[]; extensionsRequired?: string[] };

/** Solo admite un bloque JSON y, como mucho, uno binario detrás, sin que sobre ni falte nada. */
function bloquesCorrectos(vista: DataView): boolean {
  const esperados = [BLOQUE_JSON, BLOQUE_BINARIO];
  let posicion = 12;
  let leidos = 0;
  while (posicion + 8 <= vista.byteLength && leidos < esperados.length) {
    if (vista.getUint32(posicion + 4, true) !== esperados[leidos]) return false;
    posicion += 8 + vista.getUint32(posicion, true);
    leidos += 1;
  }
  return leidos > 0 && posicion === vista.byteLength;
}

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
    !bloquesCorrectos(vista)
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
