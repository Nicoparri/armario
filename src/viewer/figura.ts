import {
  Group,
  Matrix4,
  Mesh,
  MeshStandardMaterial,
  Skeleton,
  SkinnedMesh,
  type Bone,
  type Object3D,
} from 'three';

import type { AvatarCargado } from './avatar';
import { adelantar, materialesDe } from './modelos';
import { Esqueleto } from './movimiento/esqueleto';
import { HUESOS, nodoDe, type Hueso } from './movimiento/huesos';
import type { Mandos } from './movimiento/mandos';

const DE_LA_CABEZA = ['cabeza', 'ojo_izq', 'ojo_der'];
const OJOS = ['ojo_izq', 'ojo_der'];
const PARPADEO = 'parpadeo';

/** Hueso del que cuelga cada ancla. */
const HUESO_DEL_ANCLA = {
  anchor_gorra: 'cabeza',
  anchor_gafas: 'cabeza',
  anchor_muneca_izq: 'antebrazo_izq',
  anchor_muneca_der: 'antebrazo_der',
} as const satisfies Record<string, Hueso>;

/** Metros que se adelanta cada capa de ropa a la de debajo. */
const ENTRE_CAPAS = 0.007;

const SIN_MOVER = new Matrix4();
const { PI } = Math;

function mostrar(escena: Object3D, ocultos: readonly string[]) {
  escena.traverse((nodo) => {
    if (ocultos.includes(nodo.name)) nodo.visible = false;
  });
}

/** Tono de la cabeza importada, o el del maniquí si no hay. Ver el contrato de modelos. */
function pintarPiel(maniqui: Object3D, tono: string | undefined) {
  for (const material of materialesDe(maniqui)) {
    if (material.name !== 'piel' || !(material instanceof MeshStandardMaterial)) continue;
    const { userData, color } = material;
    userData.colorOriginal ??= color.clone();
    if (tono) color.set(tono).multiplyScalar(1 / (userData.color_medio ?? 1));
    else color.copy(userData.colorOriginal);
  }
}

/** Punto más bajo de lo que se ve, tal como viene en los modelos. */
function medirSuelo(modelos: readonly Object3D[]): number {
  let suelo = Infinity;
  for (const modelo of modelos) {
    modelo.traverseVisible((nodo) => {
      if (!(nodo instanceof SkinnedMesh)) return;
      if (!nodo.geometry.boundingBox) nodo.geometry.computeBoundingBox();
      suelo = Math.min(suelo, nodo.geometry.boundingBox!.min.y);
    });
  }
  return Number.isFinite(suelo) ? suelo : 0;
}

/**
 * Un avatar vestido que se puede mover. Los modelos cargados son compartidos, así que trabaja con
 * copias de sus nodos (no de sus mallas ni de sus texturas): puede haber varios a la vez.
 */
export class Figura {
  /** Con las suelas en y = 0 y el origen entre los pies. */
  readonly grupo = new Group();
  readonly esqueleto: Esqueleto;
  private readonly armazon: Skeleton;
  private readonly soportes = new Map<Hueso, Group>();
  private readonly ojos: Object3D[] = [];
  private readonly parpados: { influencias: number[]; cual: number }[] = [];

  constructor({ avatar, maniqui, cabeza, piezas }: AvatarCargado) {
    const cuerpo = maniqui.clone();
    this.grupo.add(cuerpo);
    pintarPiel(cuerpo, cabeza?.getObjectByName('cabeza')?.userData.tono_piel);
    this.esqueleto = new Esqueleto(cuerpo);
    cuerpo.updateMatrixWorld(true);
    // Un solo juego de huesos para el cuerpo y toda la ropa: se mueve todo a la vez.
    this.armazon = new Skeleton(HUESOS.map((hueso) => this.esqueleto.huesos[hueso] as Bone));

    const suya = cabeza?.clone();
    const anclas = new Map<string, Object3D>();
    // La cabeza importada trae sus anclas; las muñecas son siempre del maniquí.
    for (const modelo of [cuerpo, suya]) {
      modelo?.traverse((nodo) => {
        if (nodo.name in HUESO_DEL_ANCLA) anclas.set(nodo.name, nodo);
      });
    }
    for (const nombre of DE_LA_CABEZA) {
      const nodo = cuerpo.getObjectByName(nombre);
      if (!nodo) continue;
      if (suya) nodo.removeFromParent();
      else this.colgarDe('cabeza', nodo);
    }
    if (suya) this.colgarDe('cabeza', suya);

    const ropa = piezas.map(({ escena, ancla, capa, ocultos }) => {
      const prenda = escena.clone();
      mostrar(prenda, ocultos);
      if (capa) adelantar(prenda, capa * ENTRE_CAPAS);
      const sitio = ancla && anclas.get(ancla);
      if (ancla && sitio) {
        const percha = new Group();
        percha.position.copy(sitio.position);
        percha.quaternion.copy(sitio.quaternion);
        percha.scale.copy(sitio.scale);
        this.colgarDe(HUESO_DEL_ANCLA[ancla], percha.add(prenda));
      } else {
        prenda.getObjectByName(nodoDe('raiz'))?.removeFromParent();
        this.grupo.add(prenda);
      }
      return prenda;
    });

    mostrar(this.grupo, avatar.ocultos);
    this.prepararMallas();
    this.grupo.position.y = -medirSuelo([cuerpo, ...ropa]);
  }

  /** Lo que se cuelga conserva el sitio que tiene en reposo y desde ahí sigue a su hueso. */
  private colgarDe(hueso: Hueso, objeto: Object3D) {
    let soporte = this.soportes.get(hueso);
    if (!soporte) {
      soporte = new Group();
      soporte.position.copy(this.esqueleto.lugares[hueso]).negate();
      this.esqueleto.huesos[hueso].add(soporte);
      this.soportes.set(hueso, soporte);
    }
    soporte.add(objeto);
  }

  private prepararMallas() {
    this.grupo.traverse((nodo) => {
      if (OJOS.includes(nodo.name)) this.ojos.push(nodo);
      if (!(nodo instanceof Mesh)) return;
      const cual = nodo.morphTargetDictionary?.[PARPADEO];
      if (cual !== undefined && nodo.morphTargetInfluences) {
        this.parpados.push({ influencias: nodo.morphTargetInfluences, cual });
      }
      if (nodo instanceof SkinnedMesh) {
        nodo.bind(this.armazon, SIN_MOVER);
        // Para saber si sale de cuadro habría que calcular en la CPU dónde cae cada vértice.
        nodo.frustumCulled = false;
      }
    });
  }

  posar(mandos: Mandos) {
    this.esqueleto.posar(mandos);
    for (const ojo of this.ojos) {
      ojo.rotation.set((mandos.ojos_inclina * PI) / 180, (mandos.ojos_gira * PI) / 180, 0, 'YXZ');
    }
    for (const { influencias, cual } of this.parpados) influencias[cual] = mandos.parpado;
  }

  /** Las mallas y las texturas son de los modelos compartidos: aquí solo se libera lo propio. */
  liberar() {
    this.grupo.removeFromParent();
    this.armazon.dispose();
  }
}
