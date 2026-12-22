/** Para cuando desaparece el botón que tenía el foco: sin esto, el teclado volvería a empezar. */
export function enfocarTitulo() {
  document.querySelector<HTMLElement>('h1')?.focus({ preventScroll: true });
}
