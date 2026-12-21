# Arranque con Claude Code

## Antes de pegar el prompt (PowerShell)

1. Instala Node 24 LTS, Git, Blender y Claude Code, y actualiza Claude Code (`claude update`).
2. Entra en la carpeta: `cd $HOME\git\armario`.
3. Crea la configuración de Claude Code (modelo Opus 5.6, plugin de Expo y servidor Playwright para ver la web):

```powershell
New-Item -ItemType Directory -Force .claude | Out-Null
'{ "model": "opus", "enabledPlugins": { "expo@claude-plugins-official": true } }' | Set-Content .claude\settings.json
'{ "mcpServers": { "playwright": { "command": "cmd", "args": ["/c", "npx", "-y", "@playwright/mcp@latest"] } } }' | Set-Content .mcp.json
```

4. Instala el plugin de Expo: `claude plugin install expo@claude-plugins-official`.
5. Abre Claude Code: `claude`. Acepta la confianza en la carpeta y el servidor `playwright` del proyecto.
6. Comprueba con `/model` que está en Opus, y con `/mcp` que `playwright` está conectado.

## Prompt

```text
Lee CLAUDE.md, docs/especificacion.md, docs/arquitectura.md y docs/plan.md.

Antes de escribir código:
1. Revisa la especificación y la arquitectura como si fueras a romperlas. Comprueba en la documentación actual las versiones y APIs que se citan (Expo SDK 58, React Three Fiber, Workbox, despliegue en GitHub Pages) y dime qué está mal o ha cambiado.
2. Hazme las preguntas que necesites, de una en una tanda corta.
3. Con mis respuestas, actualiza los documentos y espera a que los apruebe.

Después ejecuta solo la tarea T1. Al crear el proyecto Expo, hazlo en una carpeta temporal con
`npx create-expo-app@latest armario-tmp --template default@sdk-58 --no-install`,
pásalo a la raíz y fusiona (no sobrescribas) CLAUDE.md, .gitignore y .claude/settings.json.
Pon "armario" como nombre y slug. Antes del primer commit, enséñame `git status`.
No hagas push ni despliegues sin mi confirmación. Para al terminar T1.
```

## Para las siguientes tareas

`Ejecuta la tarea T<n> de docs/plan.md. Plan corto primero.`
