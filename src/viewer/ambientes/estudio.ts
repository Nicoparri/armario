import { Color, Vector3, type WebGLRenderer } from 'three';

import type { Papel } from '@/theme/papel';
import { CONTACTO, Contacto } from './contacto';
import { calcularPanorama, Entorno, type Panorama } from './entorno';
import { Focos, SOMBRA, type Iluminacion } from './focos';
import type { Terna } from './proyeccion';
import { REFLEJO, Reflejo } from './reflejo';
import { Sitio } from './sitio';
import { Telon } from './telon';

/** El papel baja por la pared del fondo, hace una curva y sigue por el suelo. En metros. */
const DISTANCIA_A_LA_PARED = 3.4;
const RADIO_DE_LA_CURVA = 1.7;

/** Hacia dónde está cada lámpara, visto desde la cámara: X a la derecha, Z hacia ella. */
const CAJA_PRINCIPAL = new Vector3(-0.72, 0.86, 0.78).normalize();

const PINTAR = /* glsl */ `
  ${CONTACTO}
  ${SOMBRA}
  ${REFLEJO}
  uniform vec3 centro;
  uniform vec3 borde;
  uniform vec3 sombra;

  const float PARED = ${DISTANCIA_A_LA_PARED.toFixed(2)};
  const float CURVA = ${RADIO_DE_LA_CURVA.toFixed(2)};

  /** Punto del papel que se ve en una dirección, y hacia dónde mira el papel ahí. */
  vec3 tocarPapel(vec3 desde, vec3 d, out vec3 normal) {
    float inicio = CURVA - PARED;
    normal = vec3(0.0, 1.0, 0.0);
    vec3 enSuelo = desde + d * (-desde.y / min(d.y, -1e-4));
    if (d.y < 0.0 && enSuelo.z > inicio) return enSuelo;
    normal = vec3(0.0, 0.0, 1.0);
    vec3 enPared = desde + d * ((-PARED - desde.z) / min(d.z, -1e-4));
    if (enPared.y > CURVA) return enPared;
    vec2 q = desde.yz - vec2(CURVA, inicio);
    float a = dot(d.yz, d.yz), b = dot(q, d.yz);
    float t = (-b + sqrt(max(0.0, b * b - a * (dot(q, q) - CURVA * CURVA)))) / a;
    normal.yz = -(q + d.yz * t) / CURVA;
    return desde + d * t;
  }

  /** Luz de una lámpara que da más en el centro que por los lados. */
  float alumbrar(vec3 punto, vec3 normal, vec3 lampara, vec3 apunta, float abre) {
    vec3 hacia = lampara - punto;
    float lejos = length(hacia);
    hacia /= lejos;
    float cono = smoothstep(abre, 1.0, dot(-hacia, apunta));
    return max(0.0, dot(normal, hacia)) * cono / (lejos * lejos);
  }

  vec3 pintar(vec3 d) {
    vec3 normal;
    vec3 punto = tocarPapel(origen, d, normal);
    // Una caja grande arriba a la izquierda, otra sobre el avatar y, detrás de él, una lámpara baja
    // contra la pared. En la curva se mezclan las tres y no se ve dónde acaba el suelo.
    float luz = 8.0 * alumbrar(punto, normal, vec3(-2.6, 3.6, 2.4), normalize(vec3(2.4, -3.2, -3.0)), 0.3);
    luz += 11.0 * alumbrar(punto, normal, vec3(0.0, 4.4, 0.2), vec3(0.0, -1.0, -0.05), 0.55);
    luz += 2.6 * alumbrar(punto, normal, vec3(0.0, 1.25, -1.2), vec3(0.0, 0.05, -1.0), 0.0);
    luz = 1.0 - exp(-luz * 1.5);
    vec3 papel = sRGBTransferEOTF(vec4(mix(borde, centro, luz), 1.0)).rgb;
    vec3 color = aLuz(papel);

    vec3 enMundo = sitioAMundo * punto;
    float enSuelo = smoothstep(0.7, 1.0, normal.y);
    // La sombra sube por la curva: se busca en la misma dirección, esté donde esté el papel.
    color *= sombra + (1.0 - sombra) * iluminar(enMundo);
    color *= 1.0 - ocluir(enMundo.xz) * enSuelo;

    if (enSuelo > 0.0) {
      vec4 figura = leerReflejo(enMundo, sitioAMundo * d, length(punto - origen));
      color = mix(color, figura.rgb, figura.a * reflejar(-d.y) * enSuelo);
    }
    return color;
  }`;

/** Las lámparas del plató, como las vería una bola espejada puesta en el sitio del avatar. */
function pintarLamparas(papel: Color): Panorama {
  /** Rectángulo luminoso de bordes suaves. Ángulos en grados: 0 es hacia la cámara. */
  const caja = (giro: number, altura: number, ancho: number, alto: number, fuerza: number) => ({
    giro: (giro * Math.PI) / 180,
    altura: (altura * Math.PI) / 180,
    ancho: (ancho * Math.PI) / 360,
    alto: (alto * Math.PI) / 360,
    fuerza,
  });
  const cajas = [
    caja(-43, 38, 44, 36, 5),
    // Panel blanco al otro lado, que aclara las sombras.
    caja(64, 10, 50, 80, 0.6),
    // Dos tiras altas por detrás: dibujan el contorno.
    caja(-142, 18, 16, 86, 7),
    caja(140, 18, 16, 86, 6),
  ];
  const suave = (x: number, limite: number) => {
    const t = Math.min(1, Math.max(0, (limite + 0.06 - Math.abs(x)) / 0.12));
    return t * t * (3 - 2 * t);
  };
  return calcularPanorama(({ x, y, z }, color) => {
    const giro = Math.atan2(x, z);
    const altura = Math.asin(y);
    // El papel rodea al avatar por abajo y por detrás; arriba, el plató está casi a oscuras.
    const rebote = y < 0 ? 0.5 : 0.2 + 0.25 * Math.max(0, -z) * (1 - y);
    color.copy(papel).multiplyScalar(rebote);
    color.addScalar(0.1 + 5 * Math.max(0, y - 0.8));
    for (const c of cajas) {
      const lado = Math.atan2(Math.sin(giro - c.giro), Math.cos(giro - c.giro));
      const luz = suave(lado * Math.cos(altura), c.ancho) * suave(altura - c.altura, c.alto);
      color.addScalar(luz * c.fuerza);
    }
  });
}

const ILUMINACION: Omit<Iluminacion, 'armonicos'> = {
  principal: { direccion: CAJA_PRINCIPAL.toArray() as Terna, color: [2.05, 2.0, 1.92], radio: 0.15 },
  apoyos: [],
  entorno: 1,
  minimo: 0,
  maximo: Infinity,
  contraluz: 0.9,
};

const CAPAS = ['centro', 'borde'] as const;
type Capa = (typeof CAPAS)[number];

const enPantalla = (hex: string) => new Color(hex).convertLinearToSRGB();

/** Plató de papel continuo. Las lámparas acompañan a la cámara, como si girara el avatar. */
export class Estudio extends Sitio {
  private destino: Record<Capa, Color>;
  /** La del papel con el que se ha calculado la luz; negativa hasta que hay uno. */
  private claridad = -1;

  constructor(renderer: WebGLRenderer) {
    const entorno = new Entorno(renderer, pintarLamparas(new Color(0.8, 0.8, 0.8)));
    const focos = new Focos({ ...ILUMINACION, armonicos: entorno.armonicos });
    const contacto = new Contacto();
    const reflejo = new Reflejo(0.03, 0.14);
    const telon = new Telon({
      pintar: PINTAR,
      uniformes: {
        ...contacto.uniformes,
        ...focos.uniformes,
        ...reflejo.uniformes,
        centro: { value: new Color() },
        borde: { value: new Color() },
        sombra: { value: new Color(0.62, 0.62, 0.66) },
      },
    });
    super('estudio', renderer, {
      telon,
      focos,
      contacto,
      reflejo,
      aire: [],
      entorno,
      intensidadDelEntorno: 1,
      texturas: [],
    });
    const { centro, borde } = telon.material.uniforms;
    this.destino = { centro: centro.value.clone(), borde: borde.value.clone() };
  }

  tenir({ centro, borde }: Papel) {
    this.destino = { centro: enPantalla(centro), borde: enPantalla(borde) };
    // El primero se pone sin transición: no viene de ningún otro.
    if (this.claridad < 0) this.igualar();
    const papel = new Color(centro);
    const claridad = papel.r + papel.g + papel.b;
    if (Math.abs(claridad - this.claridad) < 0.1) return;
    // Un papel blanco devuelve mucha luz al avatar; uno oscuro, casi nada.
    this.claridad = claridad;
    this.piezas.entorno.pintar(pintarLamparas(papel));
  }

  avanzar(segundos: number, quieto: boolean): boolean {
    const { uniforms } = this.piezas.telon.material;
    const avance = quieto ? 1 : 1 - Math.exp(-segundos * 7);
    let falta = 0;
    for (const capa of CAPAS) {
      const color: Color = uniforms[capa].value;
      const destino = this.destino[capa];
      color.lerp(destino, avance);
      falta = Math.max(falta, ...color.toArray().map((x, i) => Math.abs(x - destino.toArray()[i])));
    }
    if (falta > 0.002) return true;
    this.igualar();
    return false;
  }

  private igualar() {
    const { uniforms } = this.piezas.telon.material;
    for (const capa of CAPAS) uniforms[capa].value.copy(this.destino[capa]);
  }

  protected orientar(azimut: number) {
    const { luces } = super.orientar(azimut);
    return { luces: azimut + luces, fondo: azimut };
  }
}
