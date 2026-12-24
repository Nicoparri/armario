/** @jest-environment node */
import { aOklch, contraste, oklch } from './color';

it('convierte de OKLCH a sRGB', () => {
  expect(oklch(1, 0, 0)).toBe('#ffffff');
  expect(oklch(0, 0, 0)).toBe('#000000');
  expect(oklch(0.628, 0.2577, 29.23)).toBe('#ff0000');
});

it('y de vuelta', () => {
  for (const hex of ['#ff6fd0', '#0b0f16', '#c9b8ff', '#ffd27a', '#8fd3ff']) {
    const { claridad, intensidad, matiz } = aOklch(hex);
    expect(oklch(claridad, intensidad, matiz)).toBe(hex);
  }
});

it('mide el contraste como las WCAG', () => {
  expect(contraste('#000000', '#ffffff')).toBeCloseTo(21);
  expect(contraste('#777777', '#ffffff')).toBeCloseTo(4.48, 1);
  expect(contraste('#ffffff', '#777777')).toBeCloseTo(4.48, 1);
});
