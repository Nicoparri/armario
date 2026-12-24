/** @jest-environment node */
import { AMBIENTES } from '@/ambientes/ambientes';
import { COLORES, type Color } from '@/catalog/tipos';
import { contraste } from './color';
import { crearTema } from './tema';

const TONOS = [null, ...(Object.keys(COLORES) as Color[])];
const casos = AMBIENTES.flatMap((ambiente) =>
  [false, true].flatMap((oscuro) =>
    (ambiente.id === 'estudio' ? TONOS : [null]).map(
      (tono) => [ambiente.id, oscuro, tono, crearTema(ambiente, oscuro, tono)] as const,
    ),
  ),
);

it('todo se lee en cualquier sitio', () => {
  for (const [id, oscuro, tono, tema] of casos) {
    const textos = [
      ['tinta', tema.tinta, tema.superficie, 7],
      ['tinta en relieve', tema.tinta, tema.relieve, 7],
      ['tinta suave', tema.tintaSuave, tema.superficie, 4.5],
      ['tinta suave en relieve', tema.tintaSuave, tema.relieve, 4.5],
      ['peligro', tema.peligro, tema.relieve, 4.5],
      ['etiqueta', tema.sobreAcento, tema.acento, 7],
      ['línea', tema.linea, tema.superficie, 1.2],
    ] as const;
    for (const [nombre, a, b, minimo] of textos) {
      const bastante = contraste(a, b) >= minimo;
      expect([id, oscuro, tono, nombre, bastante]).toEqual([id, oscuro, tono, nombre, true]);
    }
  }
});

it('el estudio sigue el modo del sistema; los demás, su propia luz', () => {
  const luces = (id: string) =>
    [false, true].map((oscuro) => crearTema(AMBIENTES.find((a) => a.id === id)!, oscuro, null).luz);
  expect(luces('estudio')).toEqual(['dia', 'noche']);
  expect(luces('noche')).toEqual(['noche', 'noche']);
  expect(luces('nieve')).toEqual(['dia', 'dia']);
});

it('en el estudio, las etiquetas toman el tono de la ropa', () => {
  const [estudio] = AMBIENTES;
  const con = (tono: Color | null) => crearTema(estudio, false, tono).acento;
  expect(con('rojo')).not.toBe(con('azul'));
  expect(con('negro')).toBe(con(null));
});
