import { create } from 'zustand';

import { SIN_FILTROS, type Filtros } from '@/catalog/filtros';

/** Los del armario. Duran mientras la app está abierta: se conservan al ir a otra sección y volver. */
export const useFiltros = create<Filtros>(() => SIN_FILTROS);

export const filtrarPor = (filtros: Filtros) => useFiltros.setState(filtros);
