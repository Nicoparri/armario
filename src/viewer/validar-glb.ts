export const TAMANO_MAXIMO = 10 * 1024 * 1024;

const FIRMA_GLB = 0x46546c67;
const BLOQUE_JSON = 0x4e4f534a;
const BLOQUE_BINARIO = 0x004e4942;
export const DEMASIADO_GRANDE = 'El archivo pesa más de 10 MB.';
const NO_ES_GLB = 'El archivo no es un modelo GLB válido o está incompleto.';

type Recurso = { uri?: string };
type Nodo = {
  name?: string;
  mesh?: number;
  translation?: number[];
  extras?: Record<string, unknown>;
};
type Gltf = {
  nodes?: Nodo[];
  buffers?: Recurso[];
  images?: Recurso[];
  extensionsRequired?: string[];
};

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

function leerJson(datos: ArrayBuffer): Gltf | null {
  if (datos.byteLength < 20) return null;
  const vista = new DataView(datos);
  if (
    vista.getUint32(0, true) !== FIRMA_GLB ||
    vista.getUint32(4, true) !== 2 ||
    vista.getUint32(8, true) !== datos.byteLength ||
    !bloquesCorrectos(vista)
  ) {
    return null;
  }
  try {
    const bytes = new Uint8Array(datos, 20, vista.getUint32(12, true));
    return JSON.parse(new TextDecoder().decode(bytes));
  } catch {
    return null;
  }
}

/** El archivo no puede obligar a la app a descargar nada. */
function motivoDeDependencia({ extensionsRequired, buffers = [], images = [] }: Gltf) {
  if (extensionsRequired?.includes('KHR_draco_mesh_compression')) {
    return 'El modelo usa compresión Draco, que no funciona sin conexión.';
  }
  if ([...buffers, ...images].some(({ uri }) => uri !== undefined && !uri.startsWith('data:'))) {
    return 'El modelo depende de archivos que están fuera de él.';
  }
  return null;
}

/** Contrato de `docs/arquitectura.md`, apartado 6. */
function motivoDeContrato({ nodes = [] }: Gltf) {
  const nodo = (nombre: string) => nodes.find(({ name }) => name === nombre);
  const mallas = ['cabeza', 'pelo_superior'].filter((n) => nodo(n)?.mesh === undefined);
  const anclas = ['anchor_gorra', 'anchor_gafas'].filter((n) => nodo(n)?.translation?.length !== 3);
  const faltan = [...mallas, ...anclas];
  if (faltan.length) {
    return `Es un modelo 3D, pero no una cabeza preparada para Armario. Le falta: ${faltan.join(', ')}.`;
  }
  const tono = nodo('cabeza')?.extras?.tono_piel;
  if (typeof tono !== 'string' || !/^#[0-9a-f]{6}$/i.test(tono)) {
    return 'La cabeza no indica un tono de piel válido.';
  }
  return null;
}

/** Devuelve el motivo del rechazo, listo para mostrarse, o `null` si la cabeza se puede usar. */
export function validarCabeza(datos: ArrayBuffer): string | null {
  if (datos.byteLength > TAMANO_MAXIMO) return DEMASIADO_GRANDE;
  const gltf = leerJson(datos);
  if (!gltf) return NO_ES_GLB;
  try {
    return motivoDeDependencia(gltf) ?? motivoDeContrato(gltf);
  } catch {
    // Es JSON, pero no tiene la forma de un modelo: por ejemplo, `nodes` con valores nulos.
    return NO_ES_GLB;
  }
}
