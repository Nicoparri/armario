import { router } from 'expo-router';
import { useState } from 'react';

import { llevaPuesto } from '@/catalog/vestir';
import type { Outfit } from '@/db/outfits';
import { cambiarOutfit, duplicarOutfit, eliminarOutfit, useOutfits } from '@/estado/outfits';
import { quitarPortada, usePortadas } from '@/estado/portadas';
import { hayRopa, useVestidor, vincularOutfit } from '@/estado/vestidor';
import { useTarea } from '@/hooks/use-tarea';
import { Boton } from './boton';
import { Dialogo } from './dialogo';
import { FormularioOutfit, type DatosOutfit } from './formulario-outfit';
import { Icono, type NombreIcono } from './icono';
import estilos from './opciones-outfit.module.css';

type Props = { outfit: Outfit; alCerrar: () => void };

/** Todo lo que se puede hacer con un outfit guardado. Borrar pide confirmación en el mismo diálogo. */
export function OpcionesOutfit({ outfit, alCerrar }: Props) {
  const [paso, setPaso] = useState<'menu' | 'editar' | 'borrar'>('menu');
  const puesto = useVestidor((estado) => estado.puesto);
  const hayOtros = useOutfits(({ outfits }) => outfits.length > 1);
  const esPropia = usePortadas(({ portadas }) => portadas[outfit.id]?.propia ?? false);
  const { hacer, ocupado, error } = useTarea(alCerrar);
  const comun = { alCerrar, error };

  if (paso === 'editar') {
    const editar = (datos: DatosOutfit) =>
      hacer(() => cambiarOutfit(outfit.id, datos), `«${datos.nombre}» cambiado`);
    return (
      <Dialogo key={paso} titulo="Editar outfit" {...comun} conTeclado>
        <FormularioOutfit inicial={outfit} alEnviar={editar}>
          <Boton tipo="principal" enviar ocupado={ocupado}>
            Guardar cambios
          </Boton>
        </FormularioOutfit>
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

  const cambiarRopa = async () => {
    await cambiarOutfit(outfit.id, { articulos: puesto });
    vincularOutfit(outfit.id);
  };
  const duplicar = async () => {
    await duplicarOutfit(outfit.id);
  };
  return (
    <Dialogo key={paso} titulo={outfit.nombre} {...comun}>
      <div className={estilos.opciones}>
        <Opcion icono="lapiz" onClick={() => setPaso('editar')}>
          Editar nombre y etiquetas
        </Opcion>
        <Opcion
          icono="cambiar"
          disabled={ocupado || !hayRopa(puesto) || llevaPuesto(puesto, outfit.articulos)}
          onClick={() => hacer(cambiarRopa, `«${outfit.nombre}» actualizado`)}
        >
          Cambiar por lo que llevas puesto
        </Opcion>
        <Opcion
          icono="duplicar"
          disabled={ocupado}
          onClick={() => hacer(duplicar, `Hay una copia de «${outfit.nombre}»`)}
        >
          Duplicar
        </Opcion>
        {hayOtros && (
          <Opcion
            icono="comparar"
            onClick={() => router.navigate({ pathname: '/comparar', params: { a: outfit.id } })}
          >
            Comparar con otro
          </Opcion>
        )}
        {esPropia && (
          <Opcion
            icono="camara"
            disabled={ocupado}
            onClick={() => hacer(() => quitarPortada(outfit.id), 'Portada automática de nuevo')}
          >
            Volver a la portada automática
          </Opcion>
        )}
        <Opcion icono="papelera" peligro onClick={() => setPaso('borrar')}>
          Borrar
        </Opcion>
      </div>
    </Dialogo>
  );
}

type PropsOpcion = {
  icono: NombreIcono;
  peligro?: boolean;
  disabled?: boolean;
  onClick: () => void;
  children: string;
};

function Opcion({ icono, peligro = false, children, ...resto }: PropsOpcion) {
  return (
    <button {...resto} type="button" data-peligro={peligro}>
      <Icono nombre={icono} />
      {children}
    </button>
  );
}
