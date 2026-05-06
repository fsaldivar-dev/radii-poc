# Tareas del POC Radii

Cada archivo `REQ-NNNN-<area>-<slug>.md` describe una unidad de trabajo autocontenida que un sub-agente puede ejecutar sin necesidad de leer el plan completo.

## Convención

- `NNNN`: número incremental, agrupado por slice (00xx slice 0, 01xx slice 1, etc.)
- `<area>`: `infra | back | front | test | perf | docs`
- `<slug>`: descripción corta en kebab-case

## Estructura de un archivo de tarea

- **Depende de**: tareas que deben terminar antes de iniciar esta.
- **Bloquea a**: tareas que esperan a esta.
- **Criterios de aceptación (TDD)**: el test rojo se escribe primero.
- **Verificación**: comando exacto para validar.

## Olas de paralelización (5 sub-agentes M4)

| Ola | Tareas | Agentes |
|-----|--------|---------|
| 1   | 0001, 0070, 0071 | 3 |
| 2   | 0002+0004+0005+0006, 0003, 0030+0052, 0032, 0040 | 5 |
| 3   | 0010+0011, 0012+0013+0014, 0020+0021+0022, 0050, 0041 | 5 |
| 4   | 0031+0033+0034, 0035, 0042+0043, 0044 | 4 |
| 5   | 0051+0053, 0060, 0061, 0072 | 4 |

## Reglas para sub-agentes

1. Leer SOLO el archivo de tarea asignado (y los archivos referenciados).
2. TDD estricto: test rojo → implementación → test verde.
3. No modificar archivos fuera del scope.
4. Reportar al terminar: archivos tocados, tests añadidos, comando de verificación.
5. No anticipar features fuera de los criterios de aceptación.
