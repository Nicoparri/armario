import { create } from 'zustand';

import { SIN_FILTROS, type Filtros } from '@/catalog/filtros';
import { SIN_FILTRO, type FiltroOutfits } from '@/db/outfits';

/** Duran mientras la app está abierta: se conservan al ir a otra sección y volver. */
export const useFiltros = create<Filtros>(() => SIN_FILTROS);
export const useFiltroOutfits = create<FiltroOutfits>(() => SIN_FILTRO);

export const filtrarPor = (filtros: Filtros) => useFiltros.setState(filtros);
export const filtrarOutfitsPor = (filtro: FiltroOutfits) => useFiltroOutfits.setState(filtro);
