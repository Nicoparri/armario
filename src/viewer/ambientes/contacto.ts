import {
  Box3,
  DoubleSide,
  LinearFilter,
  LinearMipmapLinearFilter,
  NoBlending,
  OrthographicCamera,
  RedFormat,
  ShaderMaterial,
  Vector4,
  WebGLRenderTarget,
  type Object3D,
  type WebGLRenderer,
} from 'three';

import { crearDisco } from './glsl';
import { EscenaPrestada, Pase, VERTICE_DE_FIGURA, pintarEn } from './pases';
import { articulacionesDe, Vigia } from './silueta';

const LADO = 512;
/** Hasta dónde llega la sombra alrededor de las figuras, en metros. */
const MARGEN = 0.5;
/** Lo que está más arriba ya no oscurece el suelo de forma apreciable. */
const ALTO = 1.3;
/** Los huesos que cambian la huella: respirar o mover los brazos no obliga a rehacerla. */
const DE_LAS_PIERNAS = /^hueso_(pie|punta|pierna)_/;

/**
 * La sombra que deja en el suelo lo que está muy cerca de él. Se mira a las figuras desde abajo, se
 * reparte lo que se ve en cuatro capas según lo separado que esté del suelo y cada capa se difumina
 * tanto como lo separada que está: nítida junto a la suela y ancha y tenue bajo el cuerpo.
 */
export class Contacto {
  readonly uniformes = {
    contacto: { value: null as WebGLRenderTarget['texture'] | null },
    zonaDeContacto: { value: new Vector4(0, 0, 1, 1) },
  };

  private readonly capas = new WebGLRenderTarget(LADO, LADO, {
    generateMipmaps: true,
    minFilter: LinearMipmapLinearFilter,
  });
  private readonly destino = new WebGLRenderTarget(LADO, LADO, {
    format: RedFormat,
    minFilter: LinearFilter,
    depthBuffer: false,
  });
  private readonly camara = new OrthographicCamera(-1, 1, 1, -1, 0, ALTO + 0.1);
  private readonly material = new ShaderMaterial({
    side: DoubleSide,
    blending: NoBlending,
    vertexShader: VERTICE_DE_FIGURA,
    fragmentShader: /* glsl */ `
      varying vec3 punto;
      void main() {
        const vec4 PEGADO = vec4(0.004, 0.015, 0.05, 0.3);
        const vec4 SUELTO = vec4(0.018, 0.07, 0.4, 1.3);
        gl_FragColor = 1.0 - smoothstep(PEGADO, SUELTO, vec4(punto.y));
      }`,
  });
  private readonly escena = new EscenaPrestada(this.material);
  private readonly difuminado = new Pase({
    uniforms: {
      capas: { value: this.capas.texture },
      zona: this.uniformes.zonaDeContacto,
    },
    fragmentShader: /* glsl */ `
      varying vec2 lugar;
      uniform sampler2D capas;
      uniform vec4 zona;
      const vec2 TOMAS[24] = ${crearDisco(24)};

      float extender(vec4 capa, float radio) {
        // Cada toma lee una mancha del tamaño de lo que la separa de las demás.
        float nivel = max(0.0, log2(radio * ${LADO}.0 / max(zona.z, zona.w) * 0.5));
        float suma = 0.0, pesos = 0.0;
        for (int i = 0; i < 24; i++) {
          float peso = 1.0 - dot(TOMAS[i], TOMAS[i]);
          suma += peso * dot(textureLod(capas, lugar + TOMAS[i] * radio / zona.zw, nivel), capa);
          pesos += peso;
        }
        return suma / pesos;
      }

      void main() {
        // Fuerzas ajustadas a lo que taparían de verdad un zapato de 6 cm y una pierna: a 1 cm de la
        // suela, la mitad de la luz; a 6 cm, una cuarta parte; a 20 cm, una sexta.
        float luz = 1.0 - 0.5 * extender(vec4(1, 0, 0, 0), 0.02);
        luz *= 1.0 - 0.6 * extender(vec4(0, 1, 0, 0), 0.07);
        luz *= 1.0 - 0.5 * extender(vec4(0, 0, 1, 0), 0.2);
        luz *= max(0.0, 1.0 - extender(vec4(0, 0, 0, 1), 0.5));
        gl_FragColor = vec4(1.0 - luz);
      }`,
  });
  private readonly vigia = new Vigia(0.002);
  private pendiente = true;

  constructor() {
    this.uniformes.contacto.value = this.destino.texture;
    // Desde debajo del suelo y hacia arriba: en la imagen, +X queda a la derecha y +Z arriba.
    this.camara.up.set(0, 0, 1);
  }

  poner(figuras: Object3D | null, caja: Box3) {
    this.escena.prestar(figuras);
    const huesos = figuras ? articulacionesDe(figuras) : [];
    this.vigia.vigilar(
      huesos.filter((nodo) => !nodo.name.startsWith('hueso_') || DE_LAS_PIERNAS.test(nodo.name)),
    );
    this.pendiente = true;
    if (caja.isEmpty()) return;
    const { min, max } = caja;
    const [x, z] = [(min.x + max.x) / 2, (min.z + max.z) / 2];
    const [ancho, fondo] = [max.x - min.x + MARGEN * 2, max.z - min.z + MARGEN * 2];
    this.uniformes.zonaDeContacto.value.set(x, z, ancho, fondo);
    Object.assign(this.camara, { left: -ancho / 2, right: ancho / 2 });
    Object.assign(this.camara, { bottom: -fondo / 2, top: fondo / 2 });
    this.camara.position.set(x, -0.05, z);
    this.camara.lookAt(x, 1, z);
    this.camara.updateProjectionMatrix();
  }

  /** Solo se rehace si ha cambiado la ropa o se han movido los pies. */
  actualizar(renderer: WebGLRenderer) {
    if (!this.vigia.seHaMovido() && !this.pendiente) return;
    this.pendiente = false;
    pintarEn(renderer, this.capas, this.escena, this.camara);
    this.difuminado.pintar(renderer, this.destino);
  }

  liberar() {
    this.capas.dispose();
    this.destino.dispose();
    this.material.dispose();
    this.difuminado.liberar();
  }
}

/** Parte de la luz repartida que las figuras le quitan a un punto del suelo. */
export const CONTACTO = /* glsl */ `
  uniform sampler2D contacto;
  uniform vec4 zonaDeContacto;
  float ocluir(vec2 punto) {
    vec2 lugar = (punto - zonaDeContacto.xy) / zonaDeContacto.zw;
    vec2 borde = smoothstep(vec2(0.5), vec2(0.42), abs(lugar));
    return textureLod(contacto, lugar + 0.5, 0.0).r * borde.x * borde.y;
  }`;
