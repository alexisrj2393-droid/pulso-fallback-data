# pulso-fallback-data

Fuentes de **respaldo (failover)** para Pulso TV. Se genera solo cada 3 horas con GitHub Actions.

## Qué es

`fallback_sports.json` = lista de **fuentes alternativas por canal** (Pack Fútbol argentino) que Pulso TV
usa cuando la fuente principal de su catálogo (prueba9) se cae en medio de un partido. La app prueba
una tras otra hasta encontrar la que anda.

## Cómo funciona

```
GitHub Actions (cada 3h)
  → baja listas M3U comunitarias auto-auditadas (jorgebcn, martinez, okmaxx)
  → extrae el Pack Fútbol (ESPN Premium, TNT Sports, TyC, Fox, DSports...)
  → mapea cada canal al stableId real de Pulso (tabla de alias en build_fallback.py)
  → CATA cada URL (descarta las muertas)
  → consolida en fallback_sports.json (solo las que andan)
  → lo commitea
         ↓
Pulso TV baja de:
  https://raw.githubusercontent.com/alexisrj2393-droid/pulso-fallback-data/main/fallback_sports.json
```

## Degradación segura

El fallback es **opcional**. Si este repo cae, las listas-fuente mueren, o no hay internet,
Pulso TV sigue funcionando con su catálogo principal (prueba9), como antes. El fallback **solo agrega**
respaldos; nunca es crítico.

## Mantenimiento

- **Automático**: Actions corre cada 3h, no requiere PC prendida.
- **Agregar una fuente**: editar la lista `LISTS` en `build_fallback.py`.
- **Agregar/corregir un canal**: editar la tabla `ALIASES` en `build_fallback.py`.
- **Correr a mano**: pestaña Actions → "Build fallback_sports.json" → Run workflow.

## Formato

Ver `SCHEMA.md`.

## Limitación conocida (matching de país)

El matching usa igualdad exacta de nombre, así que un error casi siempre degrada a "pierdo el canal"
(falso negativo), **no** a "canal equivocado". Los canales exclusivos de Argentina (ESPN Premium, TNT
Sports Premium) no tienen homónimo en otros países → sin riesgo. Para genéricos (ESPN, Fox Sports) el
riesgo residual es un feed extranjero **sin ningún marcador de país** en el nombre; las listas-fuente
usadas son de orientación argentina, lo que lo hace improbable. Si a futuro se suman fuentes mixtas,
conviene exigir un marcador AR positivo (group-title del pack) antes de aceptar el match.

## Aviso

Uso personal y educativo. Las URLs provienen de listas públicas de terceros. Este repositorio
no hospeda ni redistribuye contenido: solo referencia enlaces disponibles públicamente y verifica
cuáles responden. Todos los derechos de las señales pertenecen a sus titulares.
