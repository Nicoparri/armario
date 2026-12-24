import type { Envolvente, Sitio, Terna } from './proyeccion';

/** `direccion`: hacia la luz, unitaria. `color`: lo que llega a una superficie que la mira de frente. */
export type Luz = { direccion: Terna; color: Terna };

/** Lo que mide `tools/blender/ambientes.py` en cada panorama. */
export type DatosAmbiente = Sitio & {
  /** Metros que cubre `suelo.webp`; `null` si no hay. */
  suelo: { lado: number } | null;
  /**
   * La luz que da sombra: `color` es su irradiancia, `sombra` lo que queda del suelo sin ella y
   * `radio` lo grande que se ve, en radianes. `null` si no hay ninguna que destaque.
   */
  sol: (Luz & { sombra: Terna; radio: number }) | null;
  /** Hasta dos más, sin sombra. */
  luces: Luz[];
  /** Lo que refleja el suelo mirado desde arriba. 0 = mate. */
  brillo: number;
};

const CAMPOS = ['captura', 'envolvente', 'suelo', 'sol', 'luces', 'brillo'];

const esNumero = (valor: unknown, minimo = -Infinity, maximo = Infinity): valor is number =>
  typeof valor === 'number' && Number.isFinite(valor) && valor >= minimo && valor <= maximo;

const esTerna = (valor: unknown, minimo?: number, maximo?: number): valor is Terna =>
  Array.isArray(valor) && valor.length === 3 && valor.every((x) => esNumero(x, minimo, maximo));

const esUnitaria = (valor: unknown) => esTerna(valor) && Math.abs(Math.hypot(...valor) - 1) < 1e-3;

function rodea(envolvente: Partial<Envolvente> | undefined, captura: Terna): boolean {
  if (envolvente?.tipo === 'esfera') return esNumero(envolvente.radio, captura[1]);
  if (envolvente?.tipo !== 'caja') return false;
  const { min, max } = envolvente;
  return (
    esTerna(min) &&
    esTerna(max) &&
    min[1] === 0 &&
    captura.every((x, i) => x > min[i] && x < max[i])
  );
}

/** Devuelve los campos que no cumplen el contrato: una lista vacía si se puede usar. */
export function validarDatos(datos: unknown): string[] {
  if (typeof datos !== 'object' || datos === null) return ['datos'];
  const { captura, envolvente, suelo, sol, luces, brillo } = datos as Partial<DatosAmbiente>;
  const problemas: string[] = [];
  const exigir = (cumple: boolean, campo: string) => {
    if (!cumple) problemas.push(campo);
  };
  const campos = Object.keys(datos);
  exigir(campos.length === CAMPOS.length && CAMPOS.every((c) => campos.includes(c)), 'campos');
  exigir(esTerna(captura) && captura[1] > 0, 'captura');
  exigir(esTerna(captura) && rodea(envolvente, captura), 'envolvente');
  exigir(suelo === null || esNumero(suelo?.lado, 1), 'suelo');
  const esLuz = (luz: Luz | undefined) => esUnitaria(luz?.direccion) && esTerna(luz?.color, 0);
  // Por debajo del horizonte no daría sombra en el suelo.
  exigir(
    sol === null ||
      (esLuz(sol) &&
        sol!.direccion[1] > 0 &&
        esTerna(sol!.sombra, 0, 1) &&
        esNumero(sol!.radio, 0, 1)),
    'sol',
  );
  exigir(Array.isArray(luces) && luces.length <= 2 && luces.every(esLuz), 'luces');
  exigir(esNumero(brillo, 0, 1), 'brillo');
  return problemas;
}
