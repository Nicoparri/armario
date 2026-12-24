import {
  Matrix3,
  Matrix4,
  Mesh,
  ShaderMaterial,
  Vector3,
  Vector4,
  type BufferGeometry,
  type IUniform,
  type PerspectiveCamera,
} from 'three';

import { RUIDO } from './glsl';
import { APERTURA, DESENFOQUE, distanciaDeEnfoque } from './optica';
import { crearPantalla } from './pases';
import { A_LUZ } from './tono';

/** Después de todo lo opaco: así no se calcula lo que tapa el avatar. */
const EL_ULTIMO = 1000;

const VERTICE = /* glsl */ `
  uniform mat3 ojoASitio;
  uniform vec4 objetivo;
  varying vec2 pantalla;
  varying vec3 rayo;
  void main() {
    pantalla = position.xy * 0.5 + 0.5;
    rayo = ojoASitio * vec3(position.xy * objetivo.xy + objetivo.zw, -1.0);
    // En el fondo del todo: solo se ve donde no hay nada delante.
    gl_Position = vec4(position.xy, 1.0, 1.0);
  }`;

/**
 * Lo que todos los fondos hacen igual. Cada uno pone \`pintar\`, que devuelve la luz que llega desde
 * \`origen\` (la cámara) en la dirección \`d\`, en los ejes del sitio.
 */
const ENVOLTORIO = {
  antes: /* glsl */ `
    #include <common>
    varying vec2 pantalla;
    varying vec3 rayo;
    uniform vec3 origen;
    uniform vec3 frente;
    uniform mat3 sitioAMundo;
    ${RUIDO}
    ${A_LUZ}
    ${DESENFOQUE}`,
  despues: /* glsl */ `
    void main() {
      vec2 esquina = pantalla - 0.5;
      float vineta = 1.0 - 0.32 * dot(esquina, esquina);
      gl_FragColor = vec4(pintar(normalize(rayo)) * vineta, 1.0);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
      // Menos de un nivel de ruido, para que los degradados no salgan a bandas.
      #ifdef TONE_MAPPING
        gl_FragColor.rgb += (ruidoDePixel() - 0.5) / 255.0;
      #endif
    }`,
};

type Opciones = {
  pintar: string;
  uniformes: Record<string, IUniform>;
  definiciones?: Record<string, boolean>;
};

/** Pinta el sitio entero, por píxeles, detrás de lo que haya en la escena. */
export class Telon extends Mesh<BufferGeometry, ShaderMaterial> {
  private readonly propios = {
    origen: { value: new Vector3() },
    frente: { value: new Vector3() },
    ojoASitio: { value: new Matrix3() },
    sitioAMundo: { value: new Matrix3() },
    objetivo: { value: new Vector4() },
    foco: { value: 1 },
    apertura: { value: APERTURA },
  };

  constructor({ pintar, uniformes, definiciones = {} }: Opciones) {
    super(crearPantalla(), new ShaderMaterial());
    const { material, propios } = this;
    material.uniforms = { ...uniformes, ...propios };
    material.vertexShader = VERTICE;
    material.fragmentShader = [ENVOLTORIO.antes, pintar, ENVOLTORIO.despues].join('\n');
    // three escribe un `#define` por cada una, aunque valga `false`.
    material.defines = Object.fromEntries(Object.entries(definiciones).filter(([, hay]) => hay));
    material.depthWrite = false;
    this.renderOrder = EL_ULTIMO;
    this.frustumCulled = false;
  }

  /** `giro`: lo que se ha girado el sitio respecto al avatar. */
  apuntar(camara: PerspectiveCamera, giro: number) {
    const { origen, frente, ojoASitio, sitioAMundo, objetivo, foco } = this.propios;
    const aSitio = new Matrix4().makeRotationY(-giro);
    sitioAMundo.value.setFromMatrix4(aSitio).transpose();
    aSitio.multiply(camara.matrixWorld);
    ojoASitio.value.setFromMatrix4(aSitio);
    origen.value.setFromMatrixPosition(aSitio);
    frente.value.setFromMatrixColumn(aSitio, 2).negate();
    // Las columnas 8 y 9 no son cero cuando la imagen está descentrada.
    const { elements: p } = camara.projectionMatrix;
    objetivo.value.set(1 / p[0], 1 / p[5], p[8] / p[0], p[9] / p[5]);
    foco.value = distanciaDeEnfoque(camara);
  }

  liberar() {
    this.geometry.dispose();
    this.material.dispose();
  }
}
