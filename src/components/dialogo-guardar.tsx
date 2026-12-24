import { AMBIENTE_INICIAL } from '@/ambientes/ambientes';
import type { Outfit } from '@/db/outfits';
import { cambiarOutfit, crearOutfit } from '@/estado/outfits';
import { retratarPendientes } from '@/estado/retratos';
import { useVestidor } from '@/estado/vestidor';
import { useAmbiente } from '@/hooks/use-ambiente';
import { useTarea } from '@/hooks/use-tarea';
import { Boton } from './boton';
import { Dialogo } from './dialogo';
import estilos from './dialogo-guardar.module.css';
import { FormularioOutfit, type DatosOutfit } from './formulario-outfit';

type Props = {
  /** Outfit que se estaba cambiando, si lo hay. */
  abierto?: Outfit;
  alCerrar: () => void;
};

export function DialogoGuardar({ abierto, alCerrar }: Props) {
  const puesto = useVestidor((estado) => estado.puesto);
  const { id } = useAmbiente();
  // El estudio es donde se está mientras no se elige otra cosa: no hace falta recordarlo.
  const ambiente = id === AMBIENTE_INICIAL ? null : id;
  const { hacer, ocupado, error } = useTarea(() => {
    alCerrar();
    retratarPendientes();
  });

  const crear = ({ nombre, ...detalles }: DatosOutfit) =>
    hacer(() => crearOutfit(nombre, puesto, detalles), `«${nombre}» guardado`);

  if (!abierto) {
    return (
      <Dialogo titulo="Guardar outfit" alCerrar={alCerrar} error={error} conTeclado>
        <FormularioOutfit inicial={{ ambiente }} alEnviar={crear}>
          <Boton tipo="principal" enviar ocupado={ocupado}>
            Guardar
          </Boton>
        </FormularioOutfit>
      </Dialogo>
    );
  }

  const actualizar = () =>
    hacer(() => cambiarOutfit(abierto.id, { articulos: puesto }), `«${abierto.nombre}» actualizado`);
  return (
    <Dialogo titulo="Guardar cambios" alCerrar={alCerrar} error={error} conTeclado>
      <Boton tipo="principal" ocupado={ocupado} onClick={actualizar}>
        Actualizar «{abierto.nombre}»
      </Boton>
      <details
        className={estilos.otro}
        onToggle={({ currentTarget }) => {
          if (currentTarget.open) currentTarget.querySelector('input')?.focus();
        }}
      >
        <summary>Guardar como outfit nuevo</summary>
        <FormularioOutfit inicial={{ etiquetas: abierto.etiquetas, ambiente }} alEnviar={crear}>
          <Boton enviar ocupado={ocupado}>
            Guardar nuevo
          </Boton>
        </FormularioOutfit>
      </details>
    </Dialogo>
  );
}
