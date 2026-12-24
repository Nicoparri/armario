import { Color, Vector3, type Texture, type WebGLRenderer } from 'three';

import type { Acabado } from './acabados';
import { Aire } from './aire';
import { CONTACTO, Contacto } from './contacto';
import type { DatosAmbiente } from './datos';
import type { Entorno } from './entorno';
import { apartarDelCielo, Focos, SOMBRA } from './focos';
import { LEER_SUAVE } from './glsl';
import { ENFOQUE_HORNEADO } from './optica';
import { PROYECCION } from './proyeccion';
import { REFLEJO, Reflejo } from './reflejo';
import { Sitio } from './sitio';
import { Telon } from './telon';

export type Texturas = { fondo: Texture; suelo: Texture | null };

/** Con menos, el reflejo del avatar no se distinguiría y costaría pintarlo entero otra vez. */
const BRILLO_MINIMO = 0.004;

/** Parte de la luz del sitio que no se quita el propio cuerpo: three no lo tiene en cuenta. */
const SIN_TAPAR = 0.82;

/** Con más, una camiseta blanca se quedaría sin arrugas. */
const LUZ_MAXIMA = 3.6;

const PINTAR = /* glsl */ `
  ${PROYECCION}
  ${LEER_SUAVE}
  ${CONTACTO}
  ${SOMBRA}
  uniform sampler2D fondo;
  uniform float enfoqueHorneado;
  uniform vec3 sombra;

  #ifdef CON_SUELO
    uniform sampler2D suelo;
    uniform float lado;
  #endif

  #ifdef CON_REFLEJO
    ${REFLEJO}
  #endif

  /** Lee el panorama. \`borroso\`: ángulo que abarca cada lectura. La primera fila es la de arriba. */
  vec3 leerFondo(vec3 mirada, float borroso) {
    vec2 lugar = enPanorama(mirada);
    float ancho = float(textureSize(fondo, 0).x);
    float nivel = max(0.0, log2(max(borroso / DOS_PI * ancho, 1.0)));
    return leerSuave(fondo, vec2(lugar.x, 1.0 - lugar.y), nivel).rgb;
  }

  #ifdef CON_REFLEJO
    /** Lo que se vería en el suelo si fuera un espejo algo empañado, sin el avatar. */
    vec3 leerSitio(vec3 punto, vec3 hacia) {
      float recorrido = salir(punto, hacia);
      vec3 toca = punto + hacia * recorrido - captura;
      vec3 pared = normalize(toca);
      // Al pie de la pared el reflejo es nítido: se abre con lo que recorre, visto desde la captura.
      float abre = rugosidad * recorrido / length(toca);
      #ifdef REFLEJA_SITIO
        // De lado, las luces se alargan en vertical, como en el asfalto mojado. Nunca por debajo del
        // pie de la pared: ahí ya no hay luces, sino suelo.
        float pie = normalize(vec3(toca.x, -captura.y, toca.z)).y;
        vec3 suma = vec3(0.0);
        float azar = ruidoDePixel();
        for (int i = 0; i < 10; i++) {
          float altura = ((float(i) + azar) / 10.0 - 0.5) * 3.0;
          float peso = exp(-altura * altura * 1.6);
          vec3 mirada = normalize(vec3(pared.x, max(pie, pared.y + altura * abre), pared.z));
          suma += vec3(peso) * aLuz(leerFondo(mirada, abre * 0.5));
        }
        return suma / 4.6;
      #else
        return aLuz(leerFondo(pared, abre));
      #endif
    }
  #endif

  /** La luz del suelo con el avatar encima: lo que le tapa y lo que refleja de él. */
  vec3 pisar(vec3 luz, vec3 punto, vec3 d, float distancia, float pulido) {
    vec3 enMundo = sitioAMundo * punto;
    float directa = iluminar(enMundo);
    luz *= sombra * (1.0 - ocluir(enMundo.xz)) + (1.0 - sombra) * directa;
    #ifdef CON_REFLEJO
      vec4 figura = leerReflejo(enMundo, sitioAMundo * d, distancia);
      float espejo = reflejar(-d.y) * pulido;
      vec3 sitio = leerSitio(punto, vec3(d.x, -d.y, d.z));
      #ifdef REFLEJA_SITIO
        // Lo que se refleja no llega al suelo: así, a lo lejos, acaba en lo mismo que tiene detrás.
        luz = mix(luz, mix(sitio, figura.rgb, figura.a), espejo);
      #else
        // El reflejo del sitio ya está en la foto: se quita el que tapa la figura y se pone el suyo.
        // Por claridad y no por colores: en un suelo menos pulido de lo previsto saldría teñido.
        float tapado = min(0.8, espejo * luminance(sitio) / max(luminance(luz), 1e-3));
        luz = luz * (1.0 - tapado * figura.a) + espejo * figura.a * figura.rgb;
      #endif
    #endif
    return luz;
  }

  vec3 pintar(vec3 d) {
    bool pisa;
    float distancia = recorrer(origen, d, pisa);
    vec3 punto = origen + d * distancia;
    vec3 mirada = normalize(punto - captura);
    float pixel = max(length(dFdx(d)), length(dFdy(d)));
    float huella = max(length(dFdx(mirada)), length(dFdy(mirada)));
    // El panorama ya está desenfocado; al acercarse al avatar, un objetivo lo desenfoca más.
    float cerca = max(0.0, 1.0 / (foco * foco) - 1.0 / (enfoqueHorneado * enfoqueHorneado));
    vec3 foto = leerFondo(mirada, max(huella, apertura * sqrt(cerca)));
    float pulido = 1.0;

    #ifdef CON_SUELO
      // Igual, pero sin el salto del horizonte, para que las derivadas valgan en todos los píxeles.
      vec3 pisada = origen + d * (-origen.y / min(d.y, -1e-3));
      vec2 lugar = pisada.xz / lado + 0.5;
      // Más allá y más acá del avatar, cada píxel lee tanto suelo como abarca su desenfoque.
      float escala = max(1.0, desenfocar(dot(pisada - origen, frente)) / pixel);
      vec2 dx = clamp(dFdx(lugar) * escala, -0.2, 0.2);
      vec2 dy = clamp(dFdy(lugar) * escala, -0.2, 0.2);
      vec4 pisado = textureGrad(suelo, lugar, dx, dy);
      float nitido = pisa ? 1.0 - smoothstep(0.34, 0.49, length(lugar - 0.5)) : 0.0;
      foto = mix(foto, pisado.rgb, nitido);
      pulido = mix(1.0, pisado.a, nitido);
    #endif

    vec3 luz = aLuz(foto);
    return pisa ? pisar(luz, punto, d, distancia, pulido) : luz;
  }`;

function uniformesDelSitio({ captura, envolvente, suelo }: DatosAmbiente) {
  const caja = envolvente.tipo === 'caja' ? envolvente : { min: [0, 0, 0], max: [0, 0, 0] };
  return {
    captura: { value: new Vector3(...captura) },
    cajaMin: { value: new Vector3().fromArray(caja.min) },
    cajaMax: { value: new Vector3().fromArray(caja.max) },
    radio: { value: envolvente.tipo === 'esfera' ? envolvente.radio : 0 },
    lado: { value: suelo?.lado ?? 1 },
    enfoqueHorneado: { value: ENFOQUE_HORNEADO },
  };
}

type Opciones = {
  id: string;
  datos: DatosAmbiente;
  acabado: Acabado;
  texturas: Texturas;
  entorno: Entorno;
};

/** Un sitio de verdad, o calculado, visto desde cualquier punto a partir de su panorama. */
export function montarPanorama(
  renderer: WebGLRenderer,
  { id, datos, acabado, texturas: { fondo, suelo }, entorno }: Opciones,
): Sitio {
  const luz = datos.sol
    ? { sol: datos.sol, entorno: SIN_TAPAR }
    : apartarDelCielo(entorno.armonicos, SIN_TAPAR);
  const focos = new Focos({
    principal: luz.sol,
    apoyos: datos.luces,
    armonicos: entorno.armonicos,
    entorno: luz.entorno,
    minimo: acabado.relleno,
    maximo: LUZ_MAXIMA,
    contraluz: acabado.contraluz,
  });
  const contacto = new Contacto();
  const reflejo =
    datos.brillo >= BRILLO_MINIMO ? new Reflejo(datos.brillo, acabado.rugosidad) : null;
  const telon = new Telon({
    pintar: PINTAR,
    uniformes: {
      ...uniformesDelSitio(datos),
      ...contacto.uniformes,
      ...focos.uniformes,
      ...reflejo?.uniformes,
      fondo: { value: fondo },
      suelo: { value: suelo },
      sombra: { value: new Color(...luz.sol.sombra) },
    },
    definiciones: {
      ENVOLVENTE_CAJA: datos.envolvente.tipo === 'caja',
      CON_SUELO: suelo !== null,
      CON_REFLEJO: reflejo !== null,
      REFLEJA_SITIO: reflejo !== null && acabado.reflejaSitio,
    },
  });
  const aire = acabado.aire.map((capa) => new Aire(capa));
  // Las hojas las alumbra el mismo sol, medido respecto a la luz que llega de todas partes.
  const [r, g, b] = luz.sol.color;
  const cielo = entorno.armonicos.getIrradianceAt(new Vector3(0, 1, 0), new Vector3());
  const comparado = new Color(r, g, b).multiplyScalar(1 / Math.max(0.3, cielo.y));
  for (const capa of aire) capa.alumbrar(new Vector3(...luz.sol.direccion), comparado);
  return new Sitio(id, renderer, {
    telon,
    focos,
    contacto,
    reflejo,
    aire,
    entorno,
    intensidadDelEntorno: luz.entorno,
    texturas: suelo ? [fondo, suelo] : [fondo],
  });
}
