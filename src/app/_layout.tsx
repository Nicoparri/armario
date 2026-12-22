import '@/theme/global.css';

import { Slot } from 'expo-router';
import { useEffect } from 'react';

import { Marco } from '@/components/marco';
import { iniciar } from '@/estado/inicio';

export default function Layout() {
  useEffect(() => {
    iniciar();
  }, []);

  return (
    <Marco>
      <Slot />
    </Marco>
  );
}
