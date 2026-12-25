/** @jest-environment node */
import { MeshPhysicalMaterial, ShaderLib } from 'three';

import { matizar } from './matices';

/** Los sombreadores de three, después de que el material los retoque. */
function retocar(name: string) {
  const material = new MeshPhysicalMaterial({ name });
  matizar(material);
  const sombreador = { ...ShaderLib.physical } as Parameters<typeof material.onBeforeCompile>[0];
  material.onBeforeCompile(sombreador, undefined as never);
  return sombreador;
}

const sombrear = (nombre: string) => retocar(nombre).fragmentShader;

const suelto = ShaderLib.physical.fragmentShader;

it.each(['piel', 'piel_cabeza', 'piel_nuca'])('da a «%s» la luz de la piel', (nombre) => {
  const sombreador = sombrear(nombre);
  expect(sombreador).toContain('enLaPiel( entra )');
  expect(sombreador).toContain('enLaPiel( ambientOcclusion )');
  // Cada luz con sombra la guarda aparte, y ya no la multiplica dos veces.
  expect(sombreador).toMatch(/sombra = .*directionalLightShadow\.shadowBias, /);
  expect(sombreador).toMatch(/trasluz = .*directionalLightShadow\.shadowBias - 0\.012, /);
  expect(sombreador).not.toMatch(/directLight\.color \*= .*directionalLightShadow/);
});

it('acaba poco a poco en la piel las luces que no dan sombra, y solo su color', () => {
  const sombreador = sombrear('piel');
  // Cada luz con sombra se anota justo antes de sumarla, y la marca no pasa a la siguiente.
  expect(sombreador).toMatch(/conMapa = 1\.0;\s+sombra = .*directionalLightShadow/);
  expect(sombreador).toMatch(/float entra = mix\( .*, dotNL, conMapa \);[^}]*conMapa = 0\.0;/);
  // El brillo sigue con la de siempre: con la otra habría destellos en lo que no mira a la luz.
  expect(sombreador).toContain('vec3 irradiance = dotNL * directLight.color;');
});

it('no convierte en espejo la piel vista de canto', () => {
  const [antes, despues] = sombrear('piel').split('material.specularF90 *= 0.35;');
  // Después de que three lo calcule y antes de que lo use la primera luz.
  expect(antes).toMatch(/#include <lights_physical_fragment>[^]*$/);
  expect(despues).toMatch(/^[^]*IncidentLight directLight;/);
});

it('limita el brillo del pelo', () => {
  const sombreador = sombrear('pelo');
  expect(sombreador).toContain('max3( specularBRDF )');
  expect(sombreador).not.toContain('enLaPiel');
});

it.each(['ojos', 'sombra_ojos'])('tapa a «%s» las luces de lado que no dan sombra', (nombre) => {
  const { vertexShader, fragmentShader } = retocar(nombre);
  expect(vertexShader).toContain('mira = normalMatrix * vec3( 0.0, 0.0, 1.0 );');
  // Lo mismo para el color que para el brillo de la córnea. Fuera de esa función no compilaría.
  const [antes, recibir] = fragmentShader.split('void RE_Direct_Physical(');
  expect(antes).not.toContain('llega');
  expect(recibir).toContain('float dotNL = llega * saturate(');
  expect(recibir).toContain('float dotNLcc = llega * saturate(');
  // Las que sí la dan pasan enteras: su mapa ya sabe qué tapa la nariz.
  expect(fragmentShader).toMatch(
    /conSombra = 1\.0;\s+entera = .*;\s+directLight\.color \*= .*directionalLightShadow/,
  );
});

it('refleja en la córnea la luz principal, aunque la tapen el pelo o las cejas', () => {
  const sombreador = sombrear('ojos');
  // Se guarda antes de que la sombra la quite, y solo vale para la luz que se está sumando.
  expect(sombreador).toMatch(
    /entera = directLight\.color;\s+directLight\.color \*= .*directionalLightShadow/,
  );
  expect(sombreador).toMatch(/directSpecular \+= entera \* .*;\s+entera = vec3\( 0\.0 \);/);
  // La película de lágrima que va encima no lleva mapa de barniz: el destello saldría dos veces.
  const [, destello] = sombreador.split('#ifdef USE_CLEARCOATMAP\n\tvec3 rebota');
  expect(destello.split('#endif')[0]).toContain('directSpecular += entera');
});

it.each(['tela', 'pestanas', ''])('deja «%s» como lo trae three', (nombre) => {
  expect(sombrear(nombre)).toBe(suelto);
});
