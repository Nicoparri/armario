/** Trozos de sombreador que usan varios materiales de los ambientes. */

/** Puntos repartidos por igual en un disco de radio 1 (espiral de Vogel). */
export function crearDisco(puntos: number): string {
  const lista = Array.from({ length: puntos }, (_, i) => {
    const radio = Math.sqrt((i + 0.5) / puntos);
    const angulo = i * 2.399963229728653;
    return `vec2(${(radio * Math.cos(angulo)).toFixed(5)}, ${(radio * Math.sin(angulo)).toFixed(5)})`;
  });
  return `vec2[${puntos}](${lista.join(', ')})`;
}

/**
 * Ruido por píxel que reparte bien los valores entre vecinos (Jiménez, 2014). Gira los puntos de
 * muestreo, para que un borde suave no salga a escalones, y rompe las bandas de los degradados.
 */
export const RUIDO = /* glsl */ `
  float ruidoDePixel() {
    return fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
  }
  mat2 giroDePixel() {
    float angulo = 6.283185307179586 * ruidoDePixel();
    float c = cos(angulo), s = sin(angulo);
    return mat2(c, s, -s, c);
  }`;

/**
 * Lectura suavizada de una textura ampliada: cuatro lecturas en lugar de una y desaparecen los
 * rombos de la interpolación normal. Entre dos niveles mezcla los dos.
 */
export const LEER_SUAVE = /* glsl */ `
  vec4 leerNivel(sampler2D imagen, vec2 uv, float nivel) {
    vec2 lado = vec2(textureSize(imagen, int(nivel)));
    vec2 p = uv * lado - 0.5;
    vec2 f = fract(p);
    p -= f;
    vec2 g = f * f;
    vec2 w0 = (1.0 - f) * (1.0 - f) * (1.0 - f) / 6.0;
    vec2 w1 = (4.0 + g * (3.0 * f - 6.0)) / 6.0;
    vec2 w3 = g * f / 6.0;
    vec2 w2 = 1.0 - w0 - w1 - w3;
    vec2 antes = w0 + w1;
    vec2 a = (p - 0.5 + w1 / antes) / lado;
    vec2 b = (p + 1.5 + w3 / (w2 + w3)) / lado;
    return mix(
      mix(textureLod(imagen, b, nivel), textureLod(imagen, vec2(a.x, b.y), nivel), antes.x),
      mix(textureLod(imagen, vec2(b.x, a.y), nivel), textureLod(imagen, a, nivel), antes.x),
      antes.y);
  }
  vec4 leerSuave(sampler2D imagen, vec2 uv, float nivel) {
    float entero = floor(nivel);
    vec4 fino = leerNivel(imagen, uv, entero);
    float resto = nivel - entero;
    return resto < 0.01 ? fino : mix(fino, leerNivel(imagen, uv, entero + 1.0), resto);
  }`;
