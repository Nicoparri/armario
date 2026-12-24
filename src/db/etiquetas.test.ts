/** @jest-environment node */
import {
  anadirEtiqueta,
  claveDe,
  etiquetasPorUso,
  LARGO_ETIQUETA,
  limpiarEtiqueta,
  limpiarEtiquetas,
  MAXIMO_ETIQUETAS,
} from './etiquetas';
import { outfit } from './outfits-de-prueba';

describe('claveDe', () => {
  it('no distingue mayúsculas ni tildes', () => {
    expect(new Set(['Día', 'dia', 'DÍA', 'di\u0301a'].map(claveDe)).size).toBe(1);
    expect(claveDe('Pingüinos')).toBe(claveDe('PINGUINOS'));
  });

  it('la ñ es otra letra', () => {
    expect(claveDe('Moño')).not.toBe(claveDe('mono'));
    expect(claveDe('OTOÑO')).toBe(claveDe('oton\u0303o'));
  });
});

it('limpia una etiqueta', () => {
  expect(limpiarEtiqueta('  Fin   de\nsemana ')).toBe('Fin de semana');
  expect(limpiarEtiqueta('a'.repeat(30))).toHaveLength(LARGO_ETIQUETA);
  expect(limpiarEtiqueta('   ')).toBe('');
});

describe('anadirEtiqueta', () => {
  it('la pone al final, limpia', () => {
    expect(anadirEtiqueta(['boda'], ' Verano ')).toEqual(['boda', 'Verano']);
  });

  it('si ya la tenía, se queda como se escribió la primera vez', () => {
    const lista = ['Día de playa', 'boda'];
    expect(anadirEtiqueta(lista, 'dia de PLAYA')).toBe(lista);
  });

  it('si la usa otro outfit, se escribe igual que allí', () => {
    expect(anadirEtiqueta(['boda'], 'OTOÑO', ['verano', 'Otoño'])).toEqual(['boda', 'Otoño']);
  });

  it('no añade una vacía ni más de las que caben', () => {
    const llena = Array.from({ length: MAXIMO_ETIQUETAS }, (_, i) => `e${i}`);
    expect(anadirEtiqueta(llena, 'otra')).toBe(llena);
    expect(anadirEtiqueta([], ' \n ')).toEqual([]);
  });

  it('no cambia la lista que recibe', () => {
    const lista = ['boda'];
    anadirEtiqueta(lista, 'verano');
    expect(lista).toEqual(['boda']);
  });
});

it('limpia una lista entera sin cambiar el orden, y limpiarla otra vez no la cambia', () => {
  const sucia = [' boda', 'Verano', '', 'BODA', 'verano ', 'c', 'd', 'e', 'f', 'g', 'x'.repeat(21)];
  const limpia = limpiarEtiquetas(sucia);
  expect(limpia).toEqual(['boda', 'Verano', 'c', 'd', 'e', 'f']);
  expect(limpiarEtiquetas(limpia)).toEqual(limpia);
});

describe('etiquetasPorUso', () => {
  it('va de la más usada a la menos y, si empatan, por orden alfabético', () => {
    const outfits = [
      outfit('a', { etiquetas: ['zapatillas', 'verano'] }),
      outfit('b', { etiquetas: ['verano', 'ártico'] }),
      outfit('c', { etiquetas: ['boda'] }),
    ];
    expect(etiquetasPorUso(outfits)).toEqual(['verano', 'ártico', 'boda', 'zapatillas']);
    expect(etiquetasPorUso([])).toEqual([]);
  });

  it('junta las escritas de distinta forma y se queda con la del outfit más antiguo', () => {
    const outfits = [
      outfit('nuevo', { creado: '2026-03-01T10:00:00.000Z', etiquetas: ['OTOÑO'] }),
      outfit('antiguo', { creado: '2026-01-01T10:00:00.000Z', etiquetas: ['Otoño'] }),
      outfit('medio', { creado: '2026-02-01T10:00:00.000Z', etiquetas: ['otoño', 'boda'] }),
    ];
    expect(etiquetasPorUso(outfits)).toEqual(['Otoño', 'boda']);
  });
});
