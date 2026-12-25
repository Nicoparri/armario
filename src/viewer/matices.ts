import { ShaderChunk, type Material } from 'three';

type Cambio = readonly [trozo: string | RegExp, nuevo: string];

/** Si una versión nueva de three mueve un trozo, falla al arrancar y en los tests, no en silencio. */
const cambiar = (texto: string, cambios: readonly Cambio[]) =>
  cambios.reduce((antes, [trozo, nuevo]) => {
    const despues = antes.replace(trozo, nuevo);
    if (despues === antes) throw new Error(`El sombreador de three ya no tiene «${trozo}»`);
    return despues;
  }, texto);

const LUCES = '#include <lights_fragment_begin>';
const MATERIAL = '#include <lights_physical_pars_fragment>';
const OCLUSION = '#include <aomap_fragment>';

/**
 * La luz no rebota en la piel como en la tela: entra, se tiñe de sangre y sale un poco más allá.
 *
 * - La poca que queda en el borde de una sombra o en el fondo de un pliegue es rojiza.
 * - En los huecos (nariz, oídos, comisuras) no entra, aunque la luz sea de las que no dan sombra.
 * - A contraluz atraviesa las orejas.
 * - Casi de canto no brilla como un espejo: en la mandíbula o en el lado de la nariz se vería un filo gris, porque lo
 *   que reflejaría ahí es el cuello o la mejilla, y no el sitio.
 *
 * El mapa de la cabeza dice cuánta entra en cada punto (rojo) y cuánta lo atraviesa (azul).
 */
const LUZ_EN_LA_PIEL = cambiar(ShaderChunk.lights_physical_pars_fragment, [
  [
    'void RE_Direct_Physical(',
    /* glsl */ `
float hueco = 1.0;
float fino = 0.0;
float sombra = 1.0;
float trasluz = 1.0;
float conMapa = 0.0;
vec3 enLaPiel( const in float luz ) { return pow( vec3( luz ), vec3( 0.84, 1.03, 1.12 ) ); }
void RE_Direct_Physical(`,
  ],
  [
    'float dotNL = saturate( dot( geometryNormal, directLight.direction ) );',
    // De refilón, la que da sombra se apaga antes: ahí su mapa no tiene detalle y saldrían rayas. Las demás, al
    // contrario, poco a poco: si no, una que llegara de lado partiría en dos la cara y el cuello.
    /* glsl */ `$&
	float deCara = dot( geometryNormal, directLight.direction );
	float atraviesa = trasluz * fino * saturate( - deCara );
	float tapada = sombra * saturate( dotNL + 2.0 * hueco * hueco - 1.0 );
	dotNL *= tapada * smoothstep( - 0.05, 0.22, dotNL );
	float entra = mix( tapada * 0.5 * ( deCara + sqrt( deCara * deCara + 0.03 ) ), dotNL, conMapa );
	sombra = trasluz = 1.0;
	conMapa = 0.0;`,
  ],
  [
    'reflectedLight.directDiffuse += irradiance * diffuseBRDF * ( 1.0 - F );',
    /* glsl */ `reflectedLight.directDiffuse += directLight.color * (
		enLaPiel( entra ) * diffuseBRDF * ( 1.0 - F ) + atraviesa * vec3( 0.075, 0.015, 0.006 ) );`,
  ],
]);

const SOMBRA_EN_LA_PIEL = cambiar(ShaderChunk.lights_fragment_begin, [
  [
    /directLight\.color \*= (.*directionalLightShadow\.shadowBias)(.*);/,
    // Lo que atraviesa la oreja se mide un par de centímetros más cerca de la luz, sin contar con ella.
    'conMapa = 1.0;\n\t\tsombra = $1$2;\n\t\ttrasluz = fino > 0.0 ? ( $1 - 0.012$2 ) : 0.0;',
  ],
]);

const OCLUSION_EN_LA_PIEL = cambiar(ShaderChunk.aomap_fragment, [
  ['indirectDiffuse *= ambientOcclusion;', 'indirectDiffuse *= enLaPiel( ambientOcclusion );'],
]);

const matizarPiel: Material['onBeforeCompile'] = (sombreador) => {
  sombreador.fragmentShader = cambiar(sombreador.fragmentShader, [
    [MATERIAL, LUZ_EN_LA_PIEL],
    [
      LUCES,
      /* glsl */ `
#ifdef USE_AOMAP
	hueco = texture2D( aoMap, vAoMapUv ).r;
#endif
#ifdef USE_ROUGHNESSMAP
	fino = smoothstep( 0.15, 1.0, texture2D( roughnessMap, vRoughnessMapUv ).b );
#endif
	material.specularF90 *= 0.35;
${SOMBRA_EN_LA_PIEL}`,
    ],
    [OCLUSION, OCLUSION_EN_LA_PIEL],
  ]);
};

/**
 * La nariz y las sienes tapan al ojo la luz que llega de lado o de detrás. A la que da sombra ya se lo hace su mapa;
 * a la demás, no: la córnea, que de refilón es un espejo, la devolvería entera, como una raya blanca.
 *
 * El destello que da vida a la mirada es el de la luz que sí la da, con forma de ventana. No se le aplica la sombra:
 * casi siempre lo taparían el flequillo o las cejas.
 */
const LUZ_EN_LOS_OJOS = cambiar(ShaderChunk.lights_physical_pars_fragment, [
  [
    'void RE_Direct_Physical(',
    'varying vec3 mira;\nfloat conSombra = 0.0;\nvec3 entera = vec3( 0.0 );\n$&',
  ],
  [
    'float dotNL = saturate( dot( geometryNormal, directLight.direction ) );',
    /* glsl */ `float deFrente = dot( normalize( mira ), directLight.direction );
	float llega = max( conSombra, smoothstep( 0.35, 0.65, deFrente ) );
	conSombra = 0.0;
	float dotNL = llega * saturate( dot( geometryNormal, directLight.direction ) );`,
  ],
  ['float dotNLcc = saturate(', 'float dotNLcc = llega * saturate('],
  [
    'vec3 specularBRDF = BRDF_GGX( directLight.direction, geometryViewDir, geometryNormal, material );',
    /* glsl */ `#ifdef USE_CLEARCOATMAP
	vec3 rebota = reflect( - geometryViewDir, geometryClearcoatNormal );
	vec3 alLado = normalize( cross( vec3( 0.0, 1.0, 0.0 ), directLight.direction ) + vec3( 1e-4, 0.0, 0.0 ) );
	vec2 ventana = abs( vec2( dot( rebota, alLado ), dot( rebota, cross( directLight.direction, alLado ) ) ) );
	ventana = 1.0 - smoothstep( vec2( 0.17, 0.23 ), vec2( 0.23, 0.29 ), ventana );
	float destello = ventana.x * ventana.y * step( 0.0, dot( rebota, directLight.direction ) );
	reflectedLight.directSpecular += entera * destello * 0.4 * smoothstep( 0.2, 0.6, deFrente );
	entera = vec3( 0.0 );
	#endif
	$&`,
  ],
]);

const SOMBRA_EN_LOS_OJOS = cambiar(ShaderChunk.lights_fragment_begin, [
  [
    /directLight\.color \*= .*directionalLightShadow/,
    'conSombra = 1.0;\n\t\tentera = directLight.color;\n\t\t$&',
  ],
]);

const matizarOjos: Material['onBeforeCompile'] = (sombreador) => {
  sombreador.vertexShader = cambiar(sombreador.vertexShader, [
    ['void main() {', 'varying vec3 mira;\n$&\n\tmira = normalMatrix * vec3( 0.0, 0.0, 1.0 );'],
  ]);
  sombreador.fragmentShader = cambiar(sombreador.fragmentShader, [
    [MATERIAL, LUZ_EN_LOS_OJOS],
    [LUCES, SOMBRA_EN_LOS_OJOS],
  ]);
};

/** Los mechones que quedan de canto devolverían toda la luz, y se verían como puntos blancos. */
const LUZ_EN_EL_PELO = cambiar(ShaderChunk.lights_physical_pars_fragment, [
  [
    'vec3 specularBRDF = BRDF_GGX( directLight.direction, geometryViewDir, geometryNormal, material );',
    /* glsl */ `$&
	specularBRDF *= min( 1.0, 0.16 / max( max3( specularBRDF ), 0.0001 ) );`,
  ],
]);

const matizarPelo: Material['onBeforeCompile'] = (sombreador) => {
  sombreador.fragmentShader = cambiar(sombreador.fragmentShader, [[MATERIAL, LUZ_EN_EL_PELO]]);
};

/** En el cuerpo y en la cabeza, la piel, los ojos y el pelo reciben la luz a su manera; lo demás, como en three. */
export function matizar(material: Material) {
  if (material.name.startsWith('piel')) material.onBeforeCompile = matizarPiel;
  if (/^(sombra_)?ojos$/.test(material.name)) material.onBeforeCompile = matizarOjos;
  if (material.name === 'pelo') material.onBeforeCompile = matizarPelo;
}
