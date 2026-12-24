import { MathUtils, Vector3 } from 'three';

export type Terna = [number, number, number];

/** Lo que rodea al punto de captura: donde acaban los rayos que no tocan el suelo. */
export type Envolvente =
  | { tipo: 'esfera'; radio: number }
  | { tipo: 'caja'; min: Terna; max: Terna };

/** Lugar desde el que se hizo el panorama y lo que tenía alrededor, en metros. */
export type Sitio = { captura: Terna; envolvente: Envolvente };

/**
 * Punto del panorama que se ve en una dirección, de 0 a 1. El centro de la imagen mira a −Z, lo que
 * ve la cámara en la vista inicial; `v` crece hacia arriba. La dirección tiene que ser unitaria.
 */
export const direccionAPanorama = ({ x, y, z }: Vector3) => ({
  u: Math.atan2(x, -z) / (2 * Math.PI) + 0.5,
  v: Math.asin(MathUtils.clamp(y, -1, 1)) / Math.PI + 0.5,
});

export function panoramaADireccion(u: number, v: number): Vector3 {
  const giro = (u - 0.5) * 2 * Math.PI;
  const altura = (v - 0.5) * Math.PI;
  return new Vector3(
    Math.sin(giro) * Math.cos(altura),
    Math.sin(altura),
    -Math.cos(giro) * Math.cos(altura),
  );
}

function salirDeEsfera(origen: Vector3, direccion: Vector3, radio: number): number {
  const avance = origen.dot(direccion);
  return -avance + Math.sqrt(Math.max(0, avance * avance - origen.lengthSq() + radio * radio));
}

/** Lo primero que toca: una de las dos paredes hacia las que va o el techo. El suelo va aparte. */
function salirDeCaja(origen: Vector3, direccion: Vector3, min: Terna, max: Terna): number {
  const distancias = (['x', 'y', 'z'] as const).map((eje, i) => {
    if (direccion[eje] === 0 || (eje === 'y' && direccion.y < 0)) return Infinity;
    return ((direccion[eje] > 0 ? max[i] : min[i]) - origen[eje]) / direccion[eje];
  });
  return Math.max(0, Math.min(...distancias));
}

/** Lo que recorre un rayo que sale de dentro hasta dar con el suelo o con la envolvente. */
export function recorrer(origen: Vector3, direccion: Vector3, { captura, envolvente }: Sitio) {
  const salida =
    envolvente.tipo === 'esfera'
      ? salirDeEsfera(origen.clone().sub(new Vector3(...captura)), direccion, envolvente.radio)
      : salirDeCaja(origen, direccion, envolvente.min, envolvente.max);
  const suelo = direccion.y < 0 ? -origen.y / direccion.y : Infinity;
  return { distancia: Math.min(suelo, salida), pisa: suelo < salida };
}

/** Dirección en la que hay que leer el panorama para ver lo que un rayo tiene delante. */
export function mirarPanorama(origen: Vector3, direccion: Vector3, sitio: Sitio): Vector3 {
  const { distancia } = recorrer(origen, direccion, sitio);
  const punto = origen.clone().addScaledVector(direccion, distancia);
  return punto.sub(new Vector3(...sitio.captura)).normalize();
}

/**
 * Nivel de reducción de una imagen con el que cada píxel lee lo que le toca, ni más ni menos.
 * `huella`: lo que abarca un píxel, en partes del ancho; `desenfoque`: lo que abarca su borrosidad.
 */
export const nivelDeDetalle = (huella: number, desenfoque: number, ancho: number): number =>
  Math.max(0, Math.log2(Math.max(Math.hypot(huella, desenfoque) * ancho, 1)));

/**
 * Lo mismo, para la tarjeta gráfica. `recorrer` devuelve la distancia y si lo primero que hay es el
 * suelo. Con `ENVOLVENTE_CAJA`, las paredes son las de `cajaMin` y `cajaMax`; si no, una esfera.
 */
export const PROYECCION = /* glsl */ `
  #define DOS_PI 6.283185307179586

  uniform vec3 captura;
  uniform vec3 cajaMin;
  uniform vec3 cajaMax;
  uniform float radio;

  vec2 enPanorama(vec3 d) {
    return vec2(atan(d.x, -d.z) / DOS_PI, asin(clamp(d.y, -1.0, 1.0)) / PI) + 0.5;
  }

  float salir(vec3 origen, vec3 d) {
    #ifdef ENVOLVENTE_CAJA
      vec2 paredes = (mix(cajaMin.xz, cajaMax.xz, step(0.0, d.xz)) - origen.xz) / d.xz;
      float techo = d.y > 0.0 ? (cajaMax.y - origen.y) / d.y : 1e6;
      return max(0.0, min(techo, min(paredes.x, paredes.y)));
    #else
      vec3 o = origen - captura;
      float avance = dot(o, d);
      return -avance + sqrt(max(0.0, avance * avance - dot(o, o) + radio * radio));
    #endif
  }

  float recorrer(vec3 origen, vec3 d, out bool pisa) {
    float salida = salir(origen, d);
    float suelo = d.y < 0.0 ? -origen.y / d.y : 1e6;
    pisa = suelo < salida;
    return min(suelo, salida);
  }`;
