import { Link, usePathname } from 'expo-router';
import type { AnchorHTMLAttributes } from 'react';

import estilos from './navegacion.module.css';
import { PRINCIPALES } from './secciones';

/** `Link` añade `onPress`, que no es una propiedad de HTML. */
function Ancla({ onPress, ...resto }: AnchorHTMLAttributes<HTMLAnchorElement> & { onPress?: unknown }) {
  return <a {...resto} />;
}

export function Navegacion() {
  const actual = usePathname();
  return (
    <nav className={estilos.nav} aria-label="Secciones">
      {PRINCIPALES.map(({ ruta, nombre }) => (
        <Link key={ruta} href={ruta} asChild>
          <Ancla className={estilos.enlace} aria-current={actual === ruta ? 'page' : undefined}>
            <span data-nombre={nombre}>{nombre}</span>
          </Ancla>
        </Link>
      ))}
    </nav>
  );
}
