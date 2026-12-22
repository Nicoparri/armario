import { Link, usePathname, type Href } from 'expo-router';
import type { AnchorHTMLAttributes } from 'react';

import estilos from './navegacion.module.css';

/** El armario no puede estar en `/armario`: es el prefijo de publicación y Expo Router lo quitaría. */
const SECCIONES: { ruta: Href & string; nombre: string }[] = [
  { ruta: '/', nombre: 'Vestidor' },
  { ruta: '/ropa', nombre: 'Armario' },
  { ruta: '/outfits', nombre: 'Outfits' },
  { ruta: '/ajustes', nombre: 'Ajustes' },
];

/** `Link` añade `onPress`, que no es una propiedad de HTML. */
function Ancla({ onPress, ...resto }: AnchorHTMLAttributes<HTMLAnchorElement> & { onPress?: unknown }) {
  return <a {...resto} />;
}

export function Navegacion() {
  const actual = usePathname();
  return (
    <nav className={estilos.nav} aria-label="Secciones">
      {SECCIONES.map(({ ruta, nombre }) => (
        <Link key={ruta} href={ruta} asChild>
          <Ancla className={estilos.enlace} aria-current={actual === ruta ? 'page' : undefined}>
            {/* El texto invisible reserva el ancho de la negrita: al cambiar no se mueve nada. */}
            <span data-texto={nombre}>{nombre}</span>
          </Ancla>
        </Link>
      ))}
    </nav>
  );
}
