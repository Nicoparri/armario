import {
  LinearMipmapLinearFilter,
  Matrix4,
  PerspectiveCamera,
  Vector2,
  type Object3D,
  type Texture,
} from 'three';

import type { Cuadro } from './contrato';
import { crearDisco } from './glsl';
import { ajustar, crearDestinoDePantalla, medirImagen, pintarEn } from './pases';

/** Parte del tamaño del lienzo: el reflejo se ve siempre algo borroso. */
const ESCALA = 0.5;

const EN_EL_SUELO = new Matrix4().makeScale(1, -1, 1);
const EN_LA_IMAGEN = new Matrix4().makeScale(-1, 1, 1);

/**
 * El reflejo de las figuras en el suelo: se pintan vistas desde debajo de él, con la cámara puesta
 * del revés. Se le da la vuelta dos veces, al mundo y a la imagen, para que los triángulos sigan
 * mirando hacia donde miraban; por eso en el sombreador se lee de derecha a izquierda.
 */
export class Reflejo {
  readonly uniformes = {
    reflejo: { value: null as Texture | null },
    lente: { value: new Vector2() },
    brillo: { value: 0 },
    rugosidad: { value: 0 },
  };

  private readonly camara = new PerspectiveCamera();
  private readonly destino = crearDestinoDePantalla(1, 1, {
    generateMipmaps: true,
    minFilter: LinearMipmapLinearFilter,
  });

  constructor(brillo: number, rugosidad: number) {
    this.uniformes.brillo.value = brillo;
    this.uniformes.rugosidad.value = rugosidad;
    this.uniformes.reflejo.value = this.destino.texture;
    this.camara.matrixWorldAutoUpdate = false;
  }

  /** Se pinta la escena de verdad, con sus luces, pero sin nada más que las figuras. */
  pintar({ renderer, escena, camara }: Cuadro, figuras: Object3D, luces: Object3D) {
    ajustar(this.destino, medirImagen(renderer), ESCALA);
    this.espejar(camara);
    let raiz = figuras;
    while (raiz.parent && raiz.parent !== escena) raiz = raiz.parent;
    const sobran = escena.children.filter((hijo) => hijo.visible && hijo !== raiz && hijo !== luces);
    for (const objeto of sobran) objeto.visible = false;
    pintarEn(renderer, this.destino, escena, this.camara);
    for (const objeto of sobran) objeto.visible = true;
  }

  private espejar({ matrixWorld, projectionMatrix }: PerspectiveCamera) {
    const { camara } = this;
    camara.matrixWorld.multiplyMatrices(EN_EL_SUELO, matrixWorld).multiply(EN_LA_IMAGEN);
    camara.matrixWorldInverse.copy(camara.matrixWorld).invert();
    camara.projectionMatrix.copy(projectionMatrix);
    // El descentrado horizontal también se da la vuelta.
    camara.projectionMatrix.elements[8] *= -1;
    camara.projectionMatrix.elements[12] *= -1;
    camara.projectionMatrixInverse.copy(camara.projectionMatrix).invert();
    const { elements } = projectionMatrix;
    this.uniformes.lente.value.set(elements[0] / 2, elements[5] / 2);
  }

  liberar() {
    this.destino.dispose();
  }
}

/** Necesita `giroDePixel`, `aLuz` y `pantalla`, el lugar del píxel en la imagen. */
export const REFLEJO = /* glsl */ `
  uniform sampler2D reflejo;
  uniform vec2 lente;
  uniform float brillo;
  uniform float rugosidad;

  const vec2 TOMAS_DE_REFLEJO[16] = ${crearDisco(16)};

  /** Fresnel: casi un espejo mirado de lado, casi nada desde arriba. */
  float reflejar(float coseno) {
    return brillo + (1.0 - brillo) * pow(1.0 - coseno, 5.0) * (1.0 - 1.5 * rugosidad);
  }

  /** Las figuras reflejadas en un punto del suelo visto en la dirección \`d\`, y cuánto lo cubren. */
  vec4 leerReflejo(vec3 punto, vec3 d, float distancia) {
    // Camino del suelo al avatar: cuanto más largo, más se abre lo que refleja un suelo rugoso.
    float lejos = max(0.0, -dot(punto.xz, d.xz)) / dot(d.xz, d.xz);
    float abre = rugosidad * lejos / (distancia + lejos);
    // De lado, las manchas se alargan hacia quien mira.
    vec2 radio = 0.0008 + abre * lente * vec2(max(0.2, -d.y), 1.0);
    vec2 lado = vec2(textureSize(reflejo, 0));
    float nivel = max(0.0, log2(min(radio.x * lado.x, radio.y * lado.y) * 0.9));
    mat2 giro = giroDePixel();
    vec4 suma = vec4(0.0);
    for (int i = 0; i < 16; i++) {
      vec2 lugar = vec2(1.0 - pantalla.x, pantalla.y) + giro * TOMAS_DE_REFLEJO[i] * radio;
      suma += textureLod(reflejo, lugar, nivel);
    }
    suma /= 16.0;
    if (suma.a < 0.004) return vec4(0.0);
    vec3 color = sRGBTransferEOTF(vec4(suma.rgb / suma.a, 1.0)).rgb;
    return vec4(aLuz(color), suma.a * exp(-0.5 * lejos));
  }`;
