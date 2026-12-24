import { Euler, MathUtils, Matrix4, Quaternion, Vector3, type Object3D } from 'three';

import { COLUMNA, DEDOS, FALANGES, HUESOS, LADOS, nodoDe, type Hueso, type Lado } from './huesos';
import type { Mandos } from './mandos';

/** La punta del pie, hacia fuera, al estar de pie. */
const PIE_ABIERTO = 8;
/** Una pierna que carga peso no llega a estirarse del todo: si lo hace, la rodilla da un golpe. */
const PIERNA_ESTIRADA = 0.9992;
/** Metros en los que el peso pasa de una pierna a otra sin que se note cuál manda. */
const RELEVO = 0.003;

/** Cuánto gira cada vértebra de lo que gira el tronco. */
const REPARTO = [0.25, 0.35, 0.4];
/** Lo que hace el cuello; el resto, la cabeza. */
const PARTE_DEL_CUELLO = 0.45;
/** Los brazos cuelgan: siguen el giro del tronco, pero solo una parte de su inclinación. */
const ARRASTRE_DEL_BRAZO = 0.35;
/** Metros que tiene que haber del eje del muslo a la mano para que no roce el pantalón. */
const HOLGURA = { nudillos: 0.15, yemas: 0.138 };
/** Metros en los que el brazo empieza a apartarse, para que no se note el momento. */
const AVISO = 0.01;

/** Falanges, de la mano a la punta, y dedos, del pulgar al meñique. */
const CIERRE_DE_FALANGE = [0.7, 1, 0.65];
const CIERRE_DE_DEDO = [0.45, 0.85, 1, 1.05, 1.1];
const ONDA_DE_DEDO = [0.5, 1, 0.2, -0.6, -1];

const { degToRad: rad } = MathUtils;
const DELANTE = new Vector3(0, 0, 1);

const euler = new Euler();
const matriz = new Matrix4();
const [ejeX, ejeY, ejeZ] = [new Vector3(), new Vector3(), new Vector3()];

/** Grados. Primero se ladea, luego se inclina y por último gira. */
const giro = (q: Quaternion, inclina: number, gira: number, ladea: number) =>
  q.setFromEuler(euler.set(rad(inclina), rad(gira), rad(ladea), 'YXZ'));

const alrededor = (eje: Vector3, grados: number) =>
  new Quaternion().setFromAxisAngle(eje, rad(grados));

/** Orientación de algo que va hacia `largo` y cuya cara mira, en lo posible, hacia `frente`. */
function orientacion(q: Quaternion, largo: Vector3, frente: Vector3): Quaternion {
  ejeY.copy(largo).normalize();
  ejeZ.copy(frente).addScaledVector(ejeY, -frente.dot(ejeY)).normalize();
  ejeX.crossVectors(ejeY, ejeZ);
  return q.setFromRotationMatrix(matriz.makeBasis(ejeX, ejeY, ejeZ));
}

const entre = (a: Vector3, b: Vector3) => b.clone().sub(a).normalize();

/** Lo que la pose de reposo dice de un brazo: hacia dónde va cada tramo y por dónde se dobla. */
type Brazo = {
  signo: 1 | -1;
  largo: Vector3;
  antebrazo: Vector3;
  mano: Vector3;
  doblaCodo: Vector3;
  doblaMuneca: Vector3;
  doblaDedos: Vector3[];
  /** Lo primero que tocaría el muslo, desde el codo, y a qué distancia debe quedar. */
  topes: { desde: Vector3; holgura: number }[];
};

type Pierna = {
  signo: 1 | -1;
  muslo: number;
  espinilla: number;
  /** Deshacen la orientación en reposo. */
  delMuslo: Quaternion;
  delaEspinilla: Quaternion;
  /** Del tobillo a la articulación de los dedos. */
  empeine: Vector3;
};

/** Los huesos de un avatar. Recibe mandos y coloca cada hueso; en reposo ninguno tiene giro. */
export class Esqueleto {
  readonly huesos: Record<Hueso, Object3D>;
  /** Dónde está cada articulación en reposo, en los ejes del modelo. */
  readonly lugares: Record<Hueso, Vector3>;
  private readonly brazos: Record<Lado, Brazo>;
  private readonly piernas: Record<Lado, Pierna>;

  /** Giro y sitio de cada hueso respecto al modelo, no a su padre. */
  private readonly giros = new Map<Hueso, Quaternion>();
  private readonly sitios = new Map<Hueso, Vector3>();

  constructor(modelo: Object3D) {
    const lugares: Partial<Record<Hueso, Vector3>> = {};
    const huesos: Partial<Record<Hueso, Object3D>> = {};
    for (const hueso of HUESOS) {
      const nodo = modelo.getObjectByName(nodoDe(hueso));
      if (!nodo) throw new Error(`Al modelo le falta el hueso ${hueso}`);
      huesos[hueso] = nodo;
      const padre = HUESOS.find((otro) => huesos[otro] === nodo.parent);
      lugares[hueso] = nodo.position.clone().add(padre ? lugares[padre]! : new Vector3());
    }
    this.huesos = huesos as Record<Hueso, Object3D>;
    this.lugares = lugares as Record<Hueso, Vector3>;
    this.brazos = { izq: this.medirBrazo('izq'), der: this.medirBrazo('der') };
    this.piernas = { izq: this.medirPierna('izq'), der: this.medirPierna('der') };
  }

  private medirBrazo(lado: Lado): Brazo {
    const en = this.lugares;
    const signo = lado === 'izq' ? 1 : -1;
    const largo = entre(en[`brazo_${lado}`], en[`antebrazo_${lado}`]);
    const antebrazo = entre(en[`antebrazo_${lado}`], en[`mano_${lado}`]);
    const [media, ultima] = [en[`anular_2_${lado}`], en[`anular_3_${lado}`]];
    const yema = ultima.clone().multiplyScalar(2).sub(media);
    const desdeElCodo = (punto: Vector3) => punto.clone().sub(en[`antebrazo_${lado}`]);
    return {
      signo,
      largo,
      antebrazo,
      mano: entre(en[`mano_${lado}`], en[`corazon_1_${lado}`]),
      doblaCodo: new Vector3().crossVectors(largo, antebrazo).normalize(),
      doblaMuneca: entre(en[`menique_1_${lado}`], en[`indice_1_${lado}`]).multiplyScalar(-signo),
      // En reposo los dedos ya están algo doblados, y eso dice hacia dónde se cierran.
      doblaDedos: DEDOS.map((dedo) => {
        const [a, b, c] = FALANGES.map((n) => en[`${dedo}_${n}_${lado}`]);
        return new Vector3().crossVectors(entre(a, b), entre(b, c)).normalize();
      }),
      topes: [
        { desde: desdeElCodo(en[`corazon_1_${lado}`]), holgura: HOLGURA.nudillos },
        { desde: desdeElCodo(yema), holgura: HOLGURA.yemas },
      ],
    };
  }

  private medirPierna(lado: Lado): Pierna {
    const [cadera, rodilla, tobillo, punta] = (['muslo', 'pierna', 'pie', 'punta'] as const).map(
      (hueso) => this.lugares[`${hueso}_${lado}`],
    );
    const enReposo = (de: Vector3, a: Vector3) =>
      orientacion(new Quaternion(), a.clone().sub(de), DELANTE).invert();
    return {
      signo: lado === 'izq' ? 1 : -1,
      muslo: cadera.distanceTo(rodilla),
      espinilla: rodilla.distanceTo(tobillo),
      delMuslo: enReposo(cadera, rodilla),
      delaEspinilla: enReposo(rodilla, tobillo),
      empeine: punta.clone().sub(tobillo),
    };
  }

  posar(mandos: Mandos) {
    const pisadas = { izq: this.pisar('izq', mandos), der: this.pisar('der', mandos) };
    this.ponerTronco(mandos, pisadas);
    for (const lado of LADOS) {
      this.ponerPierna(lado, pisadas[lado]);
      this.ponerBrazo(lado, mandos);
    }
    this.ponerCabeza(mandos);
  }

  /** Orienta un hueso respecto al modelo. Su padre tiene que estar ya puesto. */
  private girarHueso(hueso: Hueso, padre: Hueso, giroTotal: Quaternion) {
    this.giros.set(hueso, giroTotal);
    this.sitios.set(hueso, this.sitioDe(hueso, padre, this.giros.get(padre)!, this.sitios.get(padre)!));
    this.huesos[hueso].quaternion.copy(this.giros.get(padre)!).invert().multiply(giroTotal);
  }

  /** Adónde lleva a un hueso el giro del suyo de arriba. */
  private sitioDe(hueso: Hueso, padre: Hueso, giroDelPadre: Quaternion, desde: Vector3): Vector3 {
    const { lugares } = this;
    return lugares[hueso].clone().sub(lugares[padre]).applyQuaternion(giroDelPadre).add(desde);
  }

  /** Dónde queda el pie: apoyado en el suelo, aunque levante el talón. */
  private pisar(lado: Lado, mandos: Mandos) {
    const { signo, empeine } = this.piernas[lado];
    const abierto = giro(new Quaternion(), 0, signo * PIE_ABIERTO, 0);
    const punta = empeine
      .clone()
      .applyQuaternion(abierto)
      .add(this.lugares[`pie_${lado}`]);
    punta.x += (signo * mandos[`pie_x_${lado}`]) / 100;
    punta.y += mandos[`pie_sube_${lado}`] / 100;
    punta.z += mandos[`pie_z_${lado}`] / 100;
    const talon = mandos[`talon_${lado}`];
    const gira = signo * (PIE_ABIERTO + mandos[`pie_gira_${lado}`]);
    const planta = giro(new Quaternion(), talon, gira, 0);
    return {
      planta,
      talon,
      // El pie gira sobre la punta: es lo que no se mueve del sitio.
      tobillo: punta.sub(empeine.clone().applyQuaternion(planta)),
      frente: DELANTE.clone().applyQuaternion(giro(new Quaternion(), 0, gira, 0)),
    };
  }

  private ponerTronco(mandos: Mandos, pisadas: Record<Lado, Pisada>) {
    const { huesos, lugares } = this;
    const cadera = giro(
      new Quaternion(),
      mandos.cadera_inclina,
      mandos.cadera_gira,
      mandos.cadera_ladea,
    );
    const sitio = lugares.cadera.clone();
    sitio.x += mandos.cadera_x / 100;
    sitio.z += mandos.cadera_z / 100;
    // La altura la ponen las piernas: la que más estirada está sostiene el cuerpo.
    const [a, b] = LADOS.map((lado) => this.alcance(lado, pisadas[lado].tobillo, cadera, sitio));
    sitio.y =
      Math.min(a, b) - RELEVO * Math.log1p(Math.exp(-Math.abs(a - b) / RELEVO)) + mandos.cadera_y / 100;

    this.giros.set('raiz', new Quaternion());
    this.sitios.set('raiz', new Vector3());
    this.girarHueso('cadera', 'raiz', cadera);
    this.sitios.set('cadera', sitio);
    huesos.cadera.position.copy(sitio);

    COLUMNA.forEach((vertebra, i) => {
      const padre = i ? COLUMNA[i - 1] : 'cadera';
      const suyo = giro(
        new Quaternion(),
        mandos.tronco_inclina * REPARTO[i],
        mandos.tronco_gira * REPARTO[i],
        mandos.tronco_ladea * REPARTO[i],
      );
      this.girarHueso(vertebra, padre, suyo.premultiply(this.giros.get(padre)!));
    });

    // El pecho se ensancha hacia delante y sube; el vientre solo sale.
    const { aire } = mandos;
    huesos.pecho.scale.set(1 + 0.014 * aire, 1 + 0.006 * aire, 1 + 0.032 * aire);
    huesos.pecho.position
      .copy(lugares.pecho)
      .sub(lugares.columna_3)
      .add(ejeX.set(0, 0.003 * aire, 0.0015 * aire));
    huesos.vientre.scale.set(1 + 0.006 * aire, 1, 1 + 0.022 * aire);
  }

  /** Lo más alta que puede estar la cadera sin que esa pierna deje de llegar a su pie. */
  private alcance(lado: Lado, tobillo: Vector3, cadera: Quaternion, sitio: Vector3): number {
    const { muslo, espinilla } = this.piernas[lado];
    const hombroDeLaPierna = this.lugares[`muslo_${lado}`]
      .clone()
      .sub(this.lugares.cadera)
      .applyQuaternion(cadera);
    const lejos = Math.hypot(
      sitio.x + hombroDeLaPierna.x - tobillo.x,
      sitio.z + hombroDeLaPierna.z - tobillo.z,
    );
    const largo = (muslo + espinilla) * PIERNA_ESTIRADA;
    return tobillo.y + Math.sqrt(Math.max(0, largo ** 2 - lejos ** 2)) - hombroDeLaPierna.y;
  }

  /** Dobla la rodilla lo justo para que el pie se quede donde está. */
  private ponerPierna(lado: Lado, { tobillo, planta, frente, talon }: Pisada) {
    const { muslo, espinilla, delMuslo, delaEspinilla } = this.piernas[lado];
    const arriba = this.sitioDe(
      `muslo_${lado}`,
      'cadera',
      this.giros.get('cadera')!,
      this.sitios.get('cadera')!,
    );
    const haciaElPie = tobillo.clone().sub(arriba);
    const lejos = Math.min(haciaElPie.length(), (muslo + espinilla) * 0.9999);
    haciaElPie.normalize();
    const hastaElPliegue = (muslo ** 2 - espinilla ** 2 + lejos ** 2) / (2 * lejos);
    const sale = Math.sqrt(Math.max(0, muslo ** 2 - hastaElPliegue ** 2));
    const fuera = frente.clone().addScaledVector(haciaElPie, -frente.dot(haciaElPie)).normalize();
    const rodilla = arriba
      .clone()
      .addScaledVector(haciaElPie, hastaElPliegue)
      .addScaledVector(fuera, sale);

    const poner = (hueso: Hueso, padre: Hueso, largo: Vector3, reposo: Quaternion) =>
      this.girarHueso(hueso, padre, orientacion(new Quaternion(), largo, frente).multiply(reposo));
    poner(`muslo_${lado}`, 'cadera', rodilla.clone().sub(arriba), delMuslo);
    poner(`pierna_${lado}`, `muslo_${lado}`, tobillo.clone().sub(rodilla), delaEspinilla);
    this.girarHueso(`pie_${lado}`, `pierna_${lado}`, planta);
    // Los dedos se quedan planos en el suelo.
    giro(this.huesos[`punta_${lado}`].quaternion, -talon, 0, 0);
  }

  private ponerBrazo(lado: Lado, mandos: Mandos) {
    const { signo, largo, antebrazo, mano, doblaCodo, doblaMuneca, doblaDedos } = this.brazos[lado];
    const { huesos } = this;
    const tronco = this.giros.get('columna_3')!;
    const clavicula = giro(
      new Quaternion(),
      0,
      -signo * mandos[`hombro_adelanta_${lado}`],
      signo * mandos[`hombro_${lado}`],
    ).premultiply(tronco);
    this.girarHueso(`clavicula_${lado}`, 'columna_3', clavicula);

    const codo = alrededor(doblaCodo, mandos[`codo_${lado}`]);
    const mira = DELANTE.clone().applyQuaternion(tronco);
    const colgando = giro(new Quaternion(), 0, MathUtils.radToDeg(Math.atan2(mira.x, mira.z)), 0)
      .slerp(tronco, ARRASTRE_DEL_BRAZO)
      .multiply(giro(new Quaternion(), 0, 0, signo * mandos[`separa_${lado}`]))
      .multiply(giro(new Quaternion(), -mandos[`adelanta_${lado}`], 0, 0))
      .multiply(alrededor(largo, signo * mandos[`gira_${lado}`]));
    const aparta = this.apartarDelMuslo(lado, colgando, codo);
    colgando.premultiply(giro(new Quaternion(), 0, 0, signo * aparta));
    this.girarHueso(`brazo_${lado}`, `clavicula_${lado}`, colgando);

    // La mano no gira sola: el antebrazo se retuerce con ella.
    const palma = (signo * mandos[`palma_${lado}`]) / 2;
    huesos[`antebrazo_${lado}`].quaternion.copy(codo).multiply(alrededor(antebrazo, palma));
    huesos[`mano_${lado}`].quaternion
      .copy(alrededor(doblaMuneca, mandos[`muneca_${lado}`]))
      .multiply(alrededor(mano, palma));

    DEDOS.forEach((dedo, d) => {
      const cierre =
        mandos[`puno_${lado}`] * CIERRE_DE_DEDO[d] + mandos[`onda_${lado}`] * ONDA_DE_DEDO[d];
      FALANGES.forEach((n, f) => {
        huesos[`${dedo}_${n}_${lado}`].quaternion.setFromAxisAngle(
          doblaDedos[d],
          rad(cierre * CIERRE_DE_FALANGE[f]),
        );
      });
    });
  }

  /** Grados que hay que separar el brazo para que la cadera no le dé a la mano. */
  private apartarDelMuslo(lado: Lado, brazo: Quaternion, codo: Quaternion): number {
    const { lugares, sitios } = this;
    const hombro = this.sitioDe(
      `brazo_${lado}`,
      `clavicula_${lado}`,
      this.giros.get(`clavicula_${lado}`)!,
      sitios.get(`clavicula_${lado}`)!,
    );
    const hastaElCodo = lugares[`antebrazo_${lado}`].clone().sub(lugares[`brazo_${lado}`]);
    const [cadera, rodilla] = [sitios.get(`muslo_${lado}`)!, sitios.get(`pierna_${lado}`)!];
    const faltas = this.brazos[lado].topes.map(({ desde, holgura }) => {
      const punto = desde.clone().applyQuaternion(codo).add(hastaElCodo).applyQuaternion(brazo);
      const alcance = punto.length();
      punto.add(hombro);
      // Punto del eje del muslo que queda a esa altura.
      const baja = MathUtils.clamp((punto.y - cadera.y) / (rodilla.y - cadera.y), 0, 1);
      const eje = cadera.clone().lerp(rodilla, baja);
      return (holgura - Math.hypot(punto.x - eje.x, punto.z - eje.z)) / alcance;
    });
    const falta = Math.max(...faltas);
    const aviso = AVISO / 0.6;
    return MathUtils.radToDeg(falta > 8 * aviso ? falta : aviso * Math.log1p(Math.exp(falta / aviso)));
  }

  private ponerCabeza({ cabeza_inclina, cabeza_gira, cabeza_ladea }: Mandos) {
    const tronco = this.giros.get('columna_3')!;
    const cabeza = giro(new Quaternion(), cabeza_inclina, cabeza_gira, cabeza_ladea);
    this.girarHueso('cuello', 'columna_3', tronco.clone().slerp(cabeza, PARTE_DEL_CUELLO));
    this.girarHueso('cabeza', 'cuello', cabeza);
  }
}

type Pisada = ReturnType<Esqueleto['pisar']>;
