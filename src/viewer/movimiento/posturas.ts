import { espejo, type Postura } from './mandos';

/**
 * El peso en la pierna izquierda: esa cadera sube, la otra rodilla se afloja y los hombros compensan
 * al revés. Es como descansa de pie cualquiera; la de la derecha es su espejo.
 */
export const EN_LA_IZQUIERDA: Postura = {
  cadera_x: 4.6,
  cadera_z: 0.8,
  cadera_gira: 6,
  cadera_ladea: 5,
  cadera_inclina: 1.5,
  tronco_gira: -8,
  tronco_ladea: -7.4,
  tronco_inclina: -2,
  cabeza_ladea: 2.2,
  separa_izq: 3.6,
  adelanta_izq: -3,
  separa_der: 0.6,
  adelanta_der: 5,
  codo_der: 11,
  muneca_der: 4,
};

/** Con el peso repartido, para cruzar de una pierna a la otra o quedarse un rato. */
export const EN_LAS_DOS: Postura = {
  cadera_y: -0.2,
  cadera_z: 0.3,
  tronco_inclina: -0.5,
  separa_izq: 0.8,
  separa_der: 0.8,
  codo_izq: 2,
  codo_der: 2,
};

/** Las que se pueden elegir para una foto. Se quedan puestas: no cambia el peso ni hace gestos. */
export const POSES = {
  natural: {
    ...EN_LA_IZQUIERDA,
    pie_x_der: 2.5,
    pie_z_der: 4,
    pie_gira_der: 12,
    codo_izq: 3,
  },
  firme: {
    cadera_y: -1,
    tronco_inclina: -2,
    pie_x_izq: 7,
    pie_x_der: 7,
    pie_gira_izq: 7,
    pie_gira_der: 7,
    separa_izq: 7,
    separa_der: 7,
    codo_izq: 9,
    codo_der: 9,
    puno_izq: 12,
    puno_der: 12,
  },
  paso: {
    cadera_y: -1.2,
    cadera_z: 3,
    cadera_gira: -7,
    tronco_gira: 11,
    tronco_inclina: 2,
    pie_z_izq: 21,
    pie_x_izq: -3,
    pie_gira_izq: -5,
    pie_z_der: -20,
    pie_x_der: -2,
    pie_gira_der: 2,
    talon_der: 26,
    adelanta_izq: -20,
    adelanta_der: 22,
    codo_izq: 10,
    codo_der: 20,
    separa_izq: 3,
    separa_der: 3,
  },
  distraido: {
    ...espejo(EN_LA_IZQUIERDA),
    pie_x_izq: 3,
    pie_z_izq: 6,
    pie_gira_izq: 16,
    talon_izq: 7,
    cabeza_gira: 34,
    cabeza_inclina: -4,
    cabeza_ladea: 1,
    ojos_gira: 8,
  },
  saludo: {
    ...EN_LA_IZQUIERDA,
    pie_x_der: 2,
    pie_z_der: 3,
    pie_gira_der: 10,
    separa_der: 24,
    adelanta_der: 18,
    gira_der: -52,
    codo_der: 114,
    palma_der: 74,
    puno_der: -13,
    onda_der: 5,
    hombro_der: 4,
    muneca_der: 0,
    cabeza_ladea: -2,
  },
} as const satisfies Record<string, Postura>;
export type Pose = keyof typeof POSES;
