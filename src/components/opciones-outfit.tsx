import { useState } from 'react';

import { llevaPuesto } from '@/catalog/vestir';
import type { Outfit } from '@/db/outfits';
import { cambiarOutfit, eliminarOutfit } from '@/estado/outfits';
import { hayRopa, useVestidor, vincularOutfit } from '@/estado/vestidor';
import { useTarea } from '@/hooks/use-tarea';
import { Boton } from './boton';
import { CampoNombre } from './campo-nombre';
import { Dialogo } from './dialogo';

type Props = { outfit: Outfit; alCerrar: () => void };

/** Renombrar, actualizar y borrar. Borrar pide confirmación en el mismo diálogo. */
export function OpcionesOutfit({ outfit, alCerrar }: Props) {
  const [paso, setPaso] = useState<'menu' | 'renombrar' | 'borrar'>('menu');
  const puesto = useVestidor((estado) => estado.puesto);
  const { hacer, ocupado, error } = useTarea(alCerrar);
  const comun = { alCerrar, error };

  if (paso === 'renombrar') {
    const renombrar = (nombre: string) =>
      hacer(() => cambiarOutfit(outfit.id, { nombre }), `Ahora se llama «${nombre}»`);
    return (
      <Dialogo key={paso} titulo="Renombrar" {...comun} conTeclado>
        <CampoNombre inicial={outfit.nombre} alEnviar={renombrar}>
          <Boton tipo="principal" enviar ocupado={ocupado}>
            Renombrar
          </Boton>
        </CampoNombre>
      </Dialogo>
    );
  }

  if (paso === 'borrar') {
    const borrar = () => hacer(() => eliminarOutfit(outfit.id), `«${outfit.nombre}» borrado`);
    return (
      <Dialogo key={paso} titulo={`¿Borrar «${outfit.nombre}»?`} {...comun}>
        <p>La ropa sigue en el armario. El outfit no se puede recuperar.</p>
        <Boton tipo="peligro" ocupado={ocupado} onClick={borrar}>
          Borrar
        </Boton>
        <Boton onClick={alCerrar}>Cancelar</Boton>
      </Dialogo>
    );
  }

  const actualizar = async () => {
    await cambiarOutfit(outfit.id, { articulos: puesto });
    vincularOutfit(outfit.id);
  };
  return (
    <Dialogo key={paso} titulo={outfit.nombre} {...comun}>
      <Boton onClick={() => setPaso('renombrar')}>Renombrar</Boton>
      <Boton
        ocupado={ocupado}
        disabled={!hayRopa(puesto) || llevaPuesto(puesto, outfit.articulos)}
        onClick={() => hacer(actualizar, `«${outfit.nombre}» actualizado`)}
      >
        Cambiar por lo que llevas puesto
      </Boton>
      <Boton tipo="peligro" onClick={() => setPaso('borrar')}>
        Borrar
      </Boton>
    </Dialogo>
  );
}
