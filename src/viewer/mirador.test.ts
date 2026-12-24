/** @jest-environment node */
import { PerspectiveCamera, Vector3 } from 'three';

import { Mirador } from './mirador';
import { SIN_MARGENES } from './orbita';

function crear() {
  const mirador = new Mirador();
  mirador.medir({ ancho: 400, alto: 800 });
  return mirador;
}

function camaraDe(mirador: Mirador, quieto = true, segundos = 1 / 60) {
  mirador.avanzar(segundos, quieto);
  const camara = new PerspectiveCamera();
  mirador.colocar(camara);
  return camara;
}

it('volver enseña el frente entero, por donde se mirase', () => {
  const mirador = crear();
  const inicial = camaraDe(mirador).position.clone();
  mirador.girar(300, 40);
  mirador.acercar(3, 200);
  expect(camaraDe(mirador).position.distanceTo(inicial)).toBeGreaterThan(1);
  mirador.volver();
  expect(camaraDe(mirador).position.distanceTo(inicial)).toBeCloseTo(0);
});

it('dos toques acercan a lo señalado y otros dos lo vuelven a enseñar entero, sin girarlo', () => {
  const mirador = crear();
  mirador.girar(100, 0);
  const lejos = camaraDe(mirador).position.clone();
  mirador.alternarZoom(120);
  const cerca = camaraDe(mirador).position.clone();
  expect(cerca.y).toBeGreaterThan(lejos.y);
  expect(cerca.length()).toBeLessThan(lejos.length() * 0.7);
  mirador.alternarZoom(120);
  const { position } = camaraDe(mirador);
  expect(Math.atan2(position.x, position.z)).toBeCloseTo(Math.atan2(lejos.x, lejos.z));
  expect(position.length()).toBeGreaterThan(cerca.length() * 1.4);
});

it('al abrirse un panel, el avatar se aparta poco a poco y acaba quieto', () => {
  const mirador = crear();
  const centro = (camara: PerspectiveCamera) => new Vector3(0, 0.925, 0).project(camara).y;
  expect(centro(camaraDe(mirador))).toBeCloseTo(0, 1);
  mirador.tapar({ ...SIN_MARGENES, abajo: 400 });
  const antes = centro(camaraDe(mirador, false));
  let fotogramas = 0;
  while (mirador.avanzar(1 / 60, false) && fotogramas < 300) fotogramas += 1;
  const despues = centro(camaraDe(mirador, false));
  expect(antes).toBeLessThan(0.2);
  expect(despues).toBeCloseTo(0.5, 1);
  expect(fotogramas).toBeGreaterThan(10);
  expect(fotogramas).toBeLessThan(120);
});

it('si se suelta en marcha sigue girando un poco y se para; con menos movimiento, no', () => {
  const giroTras = (quieto: boolean) => {
    const mirador = crear();
    mirador.soltar(900);
    let fotogramas = 0;
    while (mirador.avanzar(1 / 60, quieto) && fotogramas < 600) fotogramas += 1;
    expect(fotogramas).toBeLessThan(300);
    const { x, z } = camaraDe(mirador).position;
    return Math.abs(Math.atan2(x, z));
  };
  expect(giroTras(false)).toBeGreaterThan(0.5);
  expect(giroTras(true)).toBeCloseTo(0);
});

it('con dos avatares la cámara se queda de frente y giran ellos', () => {
  const mirador = crear();
  mirador.enmarcar(2);
  mirador.girar(-160, 0);
  const { position } = camaraDe(mirador);
  expect(position.x).toBeCloseTo(0);
  expect(mirador.giroDeLosAvatares).toBeCloseTo(-1);
  mirador.enmarcar(1);
  expect(mirador.giroDeLosAvatares).toBeCloseTo(0);
});

it('la foto es lo que se ve por la ventana', () => {
  const mirador = crear();
  mirador.tapar({ arriba: 100, derecha: 0, abajo: 200, izquierda: 0 }, true);
  mirador.mirar('torso');
  const enPantalla = camaraDe(mirador);
  const foto = new PerspectiveCamera();
  mirador.colocarParaFoto(foto, { ancho: 1080, alto: 1350 });
  expect(foto.position.distanceTo(enPantalla.position)).toBeCloseTo(0);
  const { y, alto } = mirador.ventana;
  for (const altura of [1.1, 1.3, 1.6]) {
    const punto = new Vector3(0, altura, 0);
    const pixel = ((1 - punto.clone().project(enPantalla).y) / 2) * 800;
    expect(punto.project(foto).y).toBeCloseTo((2 * (y - pixel)) / alto, 5);
  }
});
