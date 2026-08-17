# Malena

Malena es un asistente de escritorio local, entrenable y orientado a
automatizaciones seguras para Omarchy. El proyecto prioriza privacidad,
respuestas predecibles y aprendizaje supervisado por encima de la autonomia
irrestricta.

## Estado actual

Este directorio contiene una base ejecutable y revisada:

- CLI local y sin dependencias externas.
- Enrutador determinista para ordenes basicas.
- Memoria SQLite privada, versionada, reversible y con busqueda FTS5.
- Motor de politicas y registro de habilidades permitidas.
- Confirmacion exacta y de un solo uso para escrituras persistentes.
- Clasificador entrenable con ejemplos aprobados y abstencion por evidencia.
- Automatizaciones declarativas con parsing estricto y preflight completo.
- Contratos, ownership y coordinacion compartida para multiples agentes.

Todavia no modifica Voxtype, Hyprland ni instala modelos. Esas integraciones se
realizaran despues de validar el nucleo.

## Inicio rapido

```bash
./bin/malena doctor
./bin/malena ask "que hora es"
./bin/malena ask "estado del sistema"
./bin/malena ask "recuerda que mi navegador es Brave" --confirm
./bin/malena ask "que recuerdas de mi navegador"
./bin/malena ask "resumen de la manana" --dry-run
```

Con `--confirm`, Malena muestra la habilidad y sus argumentos canonicos. La
escritura ocurre solo si se introduce el codigo exacto mostrado en esa misma
ejecucion. Sin el flag, la orden informa que requiere confirmacion y no crea la
base de datos.

Para ejecutar las pruebas:

```bash
./bin/check
```

## Modelos previstos

| Responsabilidad | Modelo | Ejecucion |
|---|---|---|
| Seleccion de acciones entrenable | FunctionGemma 270M | Ollama local |
| Conversacion y resumen | LFM2.5-1.2B-Instruct Q4_K_M | Ollama local, bajo demanda |
| Ruta rapida conocida | Clasificador de Malena | Python local |

El modelo nunca ejecuta comandos directamente. Solo propone llamadas a
habilidades registradas; el motor de politicas valida cada llamada.

## Colaboracion

Todo agente debe empezar leyendo [`AGENTS.md`](AGENTS.md). Ningun agente debe
editar archivos sin reclamar antes una tarea y un conjunto de rutas con
`./bin/agent claim`.

El protocolo normal exige un repositorio Git con commit baseline y un worktree
separado por agente. El snapshot actual sigue en bootstrap hasta que el usuario
autorice ese primer commit.

La arquitectura completa se documenta en
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
