// Reúne en licencias.txt los avisos de las librerías que van dentro de la web. Cuáles son lo dicen
// los mapas de código de la exportación, que no se publican.
// Uso: node tools/web/licencias.mjs [carpeta]
import { readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const dist = process.argv[2] ?? 'dist';

const mapas = readdirSync(dist, { recursive: true }).filter((ruta) => ruta.endsWith('.map'));
if (!mapas.length) throw new Error('No hay mapas de código: hay que exportar con --source-maps');

// Workbox no está en ellos: se añade después, dentro del service worker.
const paquetes = new Set(['node_modules/workbox-core']);
for (const mapa of mapas) {
  const { sections } = JSON.parse(readFileSync(join(dist, mapa), 'utf8'));
  const fuentes = sections.flatMap(({ map }) => map.sources);
  for (const fuente of fuentes) {
    // Un paquete puede llevar otros dentro: cuenta el último.
    const [paquete] = /node_modules\/(.*node_modules\/)?(@[^/]+\/)?[^/]+/.exec(fuente) ?? [];
    if (paquete) paquetes.add(paquete);
  }
  rmSync(join(dist, mapa));
  const codigo = join(dist, mapa.slice(0, -4));
  writeFileSync(codigo, readFileSync(codigo, 'utf8').replace(/^\/\/# sourceMappingURL=.*\n?/m, ''));
}

function aviso(paquete) {
  const archivo = readdirSync(paquete).find((nombre) => /^licen[cs]e/i.test(nombre));
  if (archivo) return readFileSync(join(paquete, archivo), 'utf8').trim();
  const { license } = JSON.parse(readFileSync(join(paquete, 'package.json'), 'utf8'));
  if (!license) throw new Error(`${paquete} no dice qué licencia tiene`);
  return `Licencia ${license}`;
}

const avisos = Map.groupBy([...paquetes].sort(), aviso);
const texto = [...avisos].map(([licencia, suyos]) => {
  const nombres = suyos.map((paquete) => paquete.replace(/.*node_modules\//, ''));
  return `${[...new Set(nombres)].join(', ')}\n\n${licencia}\n`;
});
writeFileSync(join(dist, 'licencias.txt'), texto.join(`\n${'-'.repeat(80)}\n\n`));
console.log(`Licencias: ${paquetes.size} paquetes`);
