/** De un canal de sRGB, de 0 a 1, a lineal y al revés. */
const aLineal = (x: number) => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4);
const aSRGB = (x: number) => (x <= 0.0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - 0.055);

const lineales = (hex: string) =>
  [1, 3, 5].map((i) => aLineal(parseInt(hex.slice(i, i + 2), 16) / 255));

/** De OKLCH a `#rrggbb`, que entienden igual el CSS y el visor. */
export function oklch(claridad: number, intensidad: number, matiz: number): string {
  const angulo = (matiz * Math.PI) / 180;
  const a = intensidad * Math.cos(angulo);
  const b = intensidad * Math.sin(angulo);
  const l = (claridad + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (claridad - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (claridad - 0.0894841775 * a - 1.291485548 * b) ** 3;
  const canales = [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ].map((x) => {
    const byte = Math.round(Math.min(1, Math.max(0, aSRGB(x))) * 255);
    return byte.toString(16).padStart(2, '0');
  });
  return `#${canales.join('')}`;
}

/** Claridad, intensidad y matiz de un `#rrggbb`. */
export function aOklch(hex: string) {
  const [r, g, b] = lineales(hex);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  const a = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s;
  const v = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  return {
    claridad: 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    intensidad: Math.hypot(a, v),
    matiz: ((Math.atan2(v, a) * 180) / Math.PI + 360) % 360,
  };
}

export const luminancia = (hex: string) => {
  const [r, g, b] = lineales(hex);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};

/** Contraste de las WCAG: 4,5 es lo mínimo para un texto. */
export function contraste(a: string, b: string): number {
  const [oscuro, claro] = [luminancia(a), luminancia(b)].sort((x, y) => x - y);
  return (claro + 0.05) / (oscuro + 0.05);
}
