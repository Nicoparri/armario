/**
 * La curva con la que three lleva la luz a la pantalla (`NeutralToneMapping`, Khronos PBR Neutral) y
 * su inversa. Las fotos del sitio ya vienen con la curva puesta y el avatar no: para oscurecerlas o
 * sumarles un reflejo como lo haría la luz de verdad hay que quitársela antes. Al acabar la pone
 * three, a la vez que al avatar.
 */
const COMPRESION = 0.8 - 0.04;
const DESATURACION = 0.15;
/** Más allá, la inversa se dispara: es blanco. */
const BLANCO = 0.9985;

type Color = readonly [number, number, number];

export function aPantalla(luz: Color): Color {
  const minimo = Math.min(...luz);
  const base = minimo < 0.08 ? minimo - 6.25 * minimo * minimo : 0.04;
  const color = luz.map((x) => x - base);
  const pico = Math.max(...color);
  if (pico < COMPRESION) return color as unknown as Color;
  const margen = 1 - COMPRESION;
  const nuevo = 1 - (margen * margen) / (pico + margen - COMPRESION);
  const mezcla = 1 - 1 / (DESATURACION * (pico - nuevo) + 1);
  return color.map((x) => ((x * nuevo) / pico) * (1 - mezcla) + nuevo * mezcla) as unknown as Color;
}

export function aLuz(pantalla: Color): Color {
  let color = pantalla.map((x) => Math.min(x, BLANCO));
  const pico = Math.max(...color);
  if (pico > COMPRESION) {
    const margen = 1 - COMPRESION;
    const original = (margen * margen) / (1 - pico) - margen + COMPRESION;
    const mezcla = DESATURACION * (original - pico) + 1;
    // Un color que la curva no puede dar, por la compresión de la foto, saldría negativo.
    color = color.map((x) => (Math.max(0, x * mezcla - pico * (mezcla - 1)) * original) / pico);
  }
  const minimo = Math.min(...color);
  const base = minimo < 0.04 ? Math.sqrt(minimo / 6.25) - minimo : 0.04;
  return color.map((x) => x + base) as unknown as Color;
}

/** `aLuz` para la tarjeta gráfica. Recibe y devuelve colores lineales. */
export const A_LUZ = /* glsl */ `
  vec3 aLuz(vec3 pantalla) {
    vec3 color = min(pantalla, vec3(${BLANCO}));
    float pico = max(color.r, max(color.g, color.b));
    if (pico > ${COMPRESION.toFixed(4)}) {
      float margen = ${(1 - COMPRESION).toFixed(4)};
      float original = margen * margen / (1.0 - pico) - margen + ${COMPRESION.toFixed(4)};
      float mezcla = ${DESATURACION} * (original - pico) + 1.0;
      color = max(vec3(0.0), color * mezcla - pico * (mezcla - 1.0)) * original / pico;
    }
    float minimo = min(color.r, min(color.g, color.b));
    return color + (minimo < 0.04 ? sqrt(minimo / 6.25) - minimo : 0.04);
  }`;
