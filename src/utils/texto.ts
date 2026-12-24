/**
 * Corta por letras enteras: un emoji ocupa varias posiciones y, partido, se vería como un símbolo
 * roto. El largo se cuenta como el `maxLength` de un campo de texto.
 */
export function recortar(texto: string, largo: number): string {
  if (texto.length <= largo) return texto;
  let fin = 0;
  for (const { index, segment } of new Intl.Segmenter('es').segment(texto)) {
    if (index + segment.length > largo) break;
    fin = index + segment.length;
  }
  return texto.slice(0, fin).trimEnd();
}

/** Lo que alguien ha escrito, sin espacios de más ni saltos de línea y con un largo máximo. */
export const enUnaLinea = (texto: string, largo: number) =>
  recortar(texto.replace(/\s+/g, ' ').trim(), largo);
