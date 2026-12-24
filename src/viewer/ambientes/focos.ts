import {
  Box3,
  Color,
  DirectionalLight,
  Group,
  MathUtils,
  Vector2,
  Vector3,
  Vector4,
  type OrthographicCamera,
  type SphericalHarmonics3,
  type Texture,
} from 'three';

import type { DatosAmbiente, Luz } from './datos';
import { crearDisco } from './glsl';
import type { Terna } from './proyeccion';

const LADO_DEL_MAPA = 1024;
/** Lo que se apartan del reposo brazos y cabeza al moverse, para que el mapa no los corte. */
const HOLGURA = 0.08;
const ARRIBA = new Vector3(0, 1, 0);

export type Iluminacion = {
  /** La que da sombra. `radio`: lo grande que se ve, en radianes. */
  principal: Luz & { radio: number };
  /** Hasta dos, sin sombra. */
  apoyos: Luz[];
  /** La que llega de todas partes, y cuánta de ella se usa. */
  armonicos: SphericalHarmonics3;
  entorno: number;
  /** Lo que tiene que llegar, como poco, a lo que mira a la cámara: la ropa se tiene que ver. */
  minimo: number;
  /** Y como mucho: con el sol de cara, una prenda clara se quemaría. */
  maximo: number;
  /** Fuerza de la luz de detrás, que separa la silueta del fondo. */
  contraluz: number;
};

const luminancia = (x: number, y: number, z: number) => 0.2126 * x + 0.7152 * y + 0.0722 * z;
const claridadDe = ({ r, g, b }: Color) => luminancia(r, g, b);

/** Tono de una luz, con la misma claridad que el blanco y rebajado para que no tiña la ropa. */
function tonoDe(luz: Color, pureza: number): Color {
  const claridad = claridadDe(luz);
  if (claridad <= 0) return new Color(1, 1, 1);
  return luz.clone().multiplyScalar(1 / claridad).lerp(new Color(1, 1, 1), 1 - pureza);
}

/**
 * En un sitio sin sol nada da sombra y el avatar parece pegado encima. Una parte de la luz repartida
 * pasa a llegar de donde más viene, como la de un cielo cubierto, y con ella la sombra.
 */
export function apartarDelCielo(armonicos: SphericalHarmonics3, entorno: number, parte = 0.4) {
  const [, y, z, x] = armonicos.coefficients.map((c) => luminancia(c.x, c.y, c.z));
  const direccion = new Vector3(x, 0, z);
  // Al menos a 45°: de más abajo, la sombra se alargaría sin nada que la explicara.
  direccion.setY(Math.max(y, direccion.length(), 1e-3)).normalize();
  const color = armonicos.getIrradianceAt(direccion, new Vector3()).multiplyScalar(parte);
  const suelo = armonicos.getIrradianceAt(ARRIBA, new Vector3());
  const sombra = suelo.toArray().map((total, i) => {
    const tapada = (color.getComponent(i) * direccion.y) / Math.max(total, 1e-4);
    return MathUtils.clamp(1 - tapada, 0, 1);
  });
  const sol = {
    direccion: direccion.toArray(),
    color: color.toArray().map((x) => Math.max(0, x)) as Terna,
    sombra: sombra as Terna,
    radio: 0.3,
  } satisfies DatosAmbiente['sol'];
  return { sol, entorno: entorno - parte };
}

/** Lejos de la figura: con luz paralela da igual cuánto. */
const LEJOS = 6;

/**
 * Pone la cámara de una sombra mirando a la caja desde donde viene la luz, sin que sobre nada.
 * `porMetro` recibe lo que mide un metro en su mapa.
 */
export function encuadrarSombra(
  camara: OrthographicCamera,
  caja: Box3,
  hacia: Vector3,
  porMetro: Vector2,
) {
  const centro = caja.getCenter(new Vector3());
  camara.position.copy(centro).addScaledVector(hacia, LEJOS);
  camara.lookAt(centro);
  camara.updateMatrixWorld();
  const { min, max } = caja.clone().applyMatrix4(camara.matrixWorldInverse);
  Object.assign(camara, { left: min.x, right: max.x, bottom: min.y, top: max.y });
  Object.assign(camara, { near: -max.z, far: -min.z });
  camara.updateProjectionMatrix();
  porMetro.set(1 / (max.x - min.x), 1 / (max.y - min.y));
}

function crearFocoConSombra(): DirectionalLight {
  const foco = new DirectionalLight();
  foco.castShadow = true;
  foco.shadow.mapSize.setScalar(LADO_DEL_MAPA);
  // Una vez por fotograma como mucho, aunque se pinte varias veces (reflejo, foto).
  foco.shadow.autoUpdate = false;
  foco.shadow.bias = -0.0006;
  foco.shadow.normalBias = 0.005;
  return foco;
}

/**
 * Las luces de un sitio. Siempre las mismas cinco, aunque alguna esté apagada: si cambiara su número,
 * three compilaría de nuevo todos los materiales del avatar al pasar de un ambiente a otro.
 */
export class Focos extends Group {
  private readonly principal = crearFocoConSombra();
  private readonly apoyos = [new DirectionalLight(), new DirectionalLight()];
  /** Un reflector junto a la cámara. Con sombra: si no, a contraluz la cara quedaría plana. */
  private readonly relleno = crearFocoConSombra();
  private readonly contraluz = new DirectionalLight();
  private readonly caja = new Box3(new Vector3(-0.4, 0, -0.3), new Vector3(0.4, 1.9, 0.3));

  /** Para el sombreador del suelo, que lee el mismo mapa de sombras que el avatar. */
  readonly uniformes = {
    mapaDeSombra: { value: null as Texture | null },
    aSombra: { value: this.principal.shadow.matrix },
    porMetro: { value: new Vector2() },
    caida: { value: new Vector4() },
    penumbra: { value: 0 },
  };

  constructor(private iluminacion: Iluminacion) {
    super();
    for (const luz of this.luces) this.add(luz, luz.target);
    this.relleno.shadow.radius = 5;
    this.iluminar(iluminacion);
  }

  private get luces() {
    return [this.principal, ...this.apoyos, this.relleno, this.contraluz];
  }

  iluminar(iluminacion: Iluminacion) {
    this.iluminacion = iluminacion;
    const { principal, apoyos } = iluminacion;
    this.principal.color.fromArray(principal.color);
    this.apoyos.forEach((foco, i) => foco.color.fromArray(apoyos[i]?.color ?? [0, 0, 0]));
    this.uniformes.penumbra.value = Math.tan(principal.radio);
    // Una luz grande da sombras blandas también sobre la ropa.
    this.principal.shadow.radius = MathUtils.clamp(2 + principal.radio * 16, 2, 7);
  }

  /** El mapa de sombras se ajusta a lo que ocupan las figuras. */
  encuadrar(caja: Box3) {
    if (!caja.isEmpty()) this.caja.copy(caja).expandByScalar(HOLGURA);
  }

  /**
   * Coloca las luces: las del sitio, giradas con él; el relleno y el contraluz, según desde dónde se
   * mira. `movida`: la figura ha cambiado y hay que rehacer su sombra.
   */
  orientar(azimut: number, giro: number, movida: boolean) {
    const { principal, apoyos } = this.iluminacion;
    const hacia = ({ direccion }: Luz) => new Vector3(...direccion).applyAxisAngle(ARRIBA, giro);
    const sol = hacia(principal);
    apoyos.forEach((luz, i) => this.apuntar(this.apoyos[i], hacia(luz)));
    const relleno = this.equilibrar(azimut, giro, sol);
    if (this.sombrear(this.principal, sol, movida, this.uniformes.porMetro.value)) this.caer(sol);
    this.sombrear(this.relleno, relleno, movida, new Vector2());
    this.updateMatrixWorld(true);
  }

  private apuntar(luz: DirectionalLight, direccion: Vector3) {
    this.caja.getCenter(luz.target.position);
    luz.position.copy(luz.target.position).addScaledVector(direccion, LEJOS);
  }

  /** Coloca un foco y rehace su sombra solo si ha cambiado algo. Devuelve si la rehace. */
  private sombrear(foco: DirectionalLight, hacia: Vector3, movida: boolean, porMetro: Vector2) {
    const antes = foco.position.clone();
    this.apuntar(foco, hacia);
    if (!movida && antes.distanceToSquared(foco.position) < 1e-9) return false;
    encuadrarSombra(foco.shadow.camera, this.caja, hacia, porMetro);
    foco.shadow.needsUpdate = claridadDe(foco.color) > 0.01;
    return true;
  }

  /** Lo que recibe, sin nada que lo tape, lo que mira hacia `normal`. */
  private recibir(normal: Vector3, giro: number): Color {
    const { armonicos, entorno, principal, apoyos } = this.iluminacion;
    const enSitio = normal.clone().applyAxisAngle(ARRIBA, -giro);
    const total = armonicos.getIrradianceAt(enSitio, new Vector3()).multiplyScalar(entorno);
    for (const { direccion, color } of [principal, ...apoyos]) {
      const deFrente = Math.max(0, enSitio.dot(new Vector3(...direccion)));
      total.addScaledVector(new Vector3(...color), deFrente);
    }
    return new Color().fromArray(total.max(new Vector3()).toArray());
  }

  /** Ajusta las luces a lo que se está mirando. Devuelve hacia dónde queda el relleno. */
  private equilibrar(azimut: number, giro: number, sol: Vector3): Vector3 {
    const { minimo, maximo, contraluz, principal } = this.iluminacion;
    const frente = new Vector3(Math.sin(azimut), 0, Math.cos(azimut));
    const derecha = new Vector3(Math.cos(azimut), 0, -Math.sin(azimut));
    const directa = new Color(...principal.color);
    const deFrente = this.recibir(frente, giro);

    // Lo mismo que cerrar un poco el diafragma cuando el sol da de lleno en lo que se mira.
    const total = claridadDe(deFrente);
    const suya = claridadDe(directa) * Math.max(0, sol.dot(frente));
    this.principal.intensity =
      total > maximo ? MathUtils.clamp((maximo - total + suya) / suya, 0.2, 1) : 1;

    // Por el lado contrario al de la luz principal, y siempre algo de lado: así hay volumen.
    const lado = -sol.dot(derecha);
    const relleno = frente.clone().addScaledVector(ARRIBA, 0.62);
    relleno.addScaledVector(derecha, lado * 0.7 + 0.45 * (1 - Math.abs(lado))).normalize();
    const falta = Math.max(0, minimo - total) / relleno.dot(frente);
    // Un reflector devuelve la luz del sol, además de la que llega de su lado.
    const devuelta = deFrente.clone().add(directa.multiplyScalar(0.3));
    this.relleno.color.copy(tonoDe(devuelta, 0.5)).multiplyScalar(falta);

    const detras = frente.clone().multiplyScalar(-1).addScaledVector(ARRIBA, 0.75);
    detras.addScaledVector(derecha, lado * 0.8).normalize();
    // Si el sol ya viene de detrás, el contraluz es él.
    const yaHay = Math.max(0, -sol.dot(frente)) * Math.min(1, luminancia(...principal.color) / 2);
    this.contraluz.color
      .copy(tonoDe(this.recibir(detras, giro), 0.6))
      .multiplyScalar(contraluz * (1 - yaHay));
    this.apuntar(this.contraluz, detras);
    return relleno;
  }

  /** Cómo cae la sombra en el suelo: hacia dónde y desde dónde empieza a emborronarse. */
  private caer(sol: Vector3) {
    const plano = Math.max(Math.hypot(sol.x, sol.z), 0.15);
    const [x, z] = [-sol.x / plano, -sol.z / plano];
    const { min: a, max: b } = this.caja;
    const salida = Math.max(a.x * x, b.x * x) + Math.max(a.z * z, b.z * z) - HOLGURA * 2;
    this.uniformes.caida.value.set(x, z, salida, 1 / plano);
  }

  /** El mapa no existe hasta que three pinta la primera sombra. */
  enlazarMapa() {
    this.uniformes.mapaDeSombra.value = this.principal.shadow.map?.depthTexture ?? null;
  }

  liberar() {
    for (const luz of this.luces) luz.dispose();
  }
}

/** Cuánto llega de la luz principal a un punto del suelo. Necesita `giroDePixel`. */
export const SOMBRA = /* glsl */ `
  uniform sampler2DShadow mapaDeSombra;
  uniform mat4 aSombra;
  uniform vec2 porMetro;
  uniform vec4 caida;
  uniform float penumbra;

  const vec2 TOMAS_DE_SOMBRA[16] = ${crearDisco(16)};

  float filtrarSombra(sampler2DShadow mapa, vec3 lugar, vec2 radio) {
    if (any(greaterThan(abs(lugar.xy - 0.5), 0.5 + radio))) return 1.0;
    mat2 giro = giroDePixel();
    // Más allá de la figura no hay nada que tape: el mapa acaba en ella.
    float fondo = min(lugar.z, 1.0) - 0.004;
    float suma = 0.0;
    for (int i = 0; i < 16; i++) {
      suma += textureLod(mapa, vec3(lugar.xy + giro * TOMAS_DE_SOMBRA[i] * radio, fondo), 0.0);
    }
    return suma / 16.0;
  }

  float iluminar(vec3 punto) {
    // Cuanto más lejos de quien la da, más borrosa; y al final se pierde.
    float lejos = max(0.0, dot(punto.xz, caida.xy) - caida.z);
    vec2 radio = (0.004 + lejos * caida.w * penumbra) * porMetro;
    float luz = filtrarSombra(mapaDeSombra, (aSombra * vec4(punto, 1.0)).xyz, radio);
    return mix(luz, 1.0, smoothstep(4.0, 9.0, lejos));
  }`;
