/** @jest-environment node */
import { componerAMedida, largoDe, LETRA, type Corte } from './letra';

const ETIQUETA: Corte = { ancho: 130, cuerpo: 26, minimo: 11, maximo: 40, lineas: 3 };
const textos = (texto: string, corte = ETIQUETA) => componerAMedida(texto, corte).map((l) => l.texto);

it('cada línea llena justo el ancho', () => {
  for (const nombre of ['Clase', 'Domingo de lluvia', 'Chándal gris', '¿Qué te pones?', 'Vuelo a Roma']) {
    for (const linea of componerAMedida(nombre, ETIQUETA)) {
      expect(largoDe(linea)).toBeCloseTo(ETIQUETA.ancho, 6);
      expect(linea.anchura).toBeGreaterThanOrEqual(LETRA.estrecha);
      expect(linea.anchura).toBeLessThanOrEqual(LETRA.ancha);
      expect(linea.cuerpo).toBeGreaterThanOrEqual(ETIQUETA.minimo);
      expect(linea.cuerpo).toBeLessThanOrEqual(ETIQUETA.maximo);
    }
  }
});

it('parte los nombres largos por donde menos se fuerza la letra', () => {
  expect(textos('Clase')).toEqual(['Clase']);
  expect(textos('Domingo de lluvia')).toEqual(['Domingo', 'de lluvia']);
  expect(textos('Camiseta de entrenamiento FC Barcelona')).toHaveLength(3);
});

it('no pierde ni cambia palabras', () => {
  const nombre = 'La cena de Navidad con toda la familia';
  expect(textos(nombre).join(' ')).toBe(nombre);
});

it('una sola letra o una palabra larguísima no se salen de la etiqueta', () => {
  expect(largoDe(componerAMedida('A', ETIQUETA)[0])).toBeLessThanOrEqual(ETIQUETA.ancho);
  const larga = componerAMedida('Otorrinolaringólogo', ETIQUETA);
  expect(largoDe(larga[0])).toBeLessThanOrEqual(ETIQUETA.ancho + 1e-6);
});

it('lo que no está en la tabla ocupa lo que una letra normal', () => {
  expect(largoDe(componerAMedida('🎄🎄🎄', ETIQUETA)[0])).toBeLessThanOrEqual(ETIQUETA.ancho + 1e-6);
});
