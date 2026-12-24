/**
 * Resume unos datos en un texto corto, para saber después si son los mismos sin tener que
 * guardarlos. Es FNV-1a: si cambia un solo byte, cambia. No sirve para comprobar que son de fiar.
 */
export function huellaDe(datos: ArrayBuffer): string {
  const bytes = new Uint8Array(datos);
  let suma = 0x811c9dc5;
  for (let i = 0; i < bytes.length; i++) suma = Math.imul(suma ^ bytes[i], 0x01000193);
  return `${bytes.length.toString(36)}-${(suma >>> 0).toString(36)}`;
}
