# fallback_sports.json — Schema v1

Lista de fuentes alternativas por canal para failover automático en Pulso TV. Solo se aplica a canales específicos (Pack Fútbol Argentina y otros críticos). Para los canales no listados aquí, Pulso TV se comporta exactamente igual que sin este archivo.

## Formato

```json
{
  "schema_version": 1,
  "generated_at": "2026-12-18T20:00:00Z",
  "generator_version": "0.0.1-manual",
  "ttl_seconds": 1800,
  "sources_checked": 0,
  "sources_valid": 0,
  "channels": {
    "argentina/espn premium": {
      "alt_sources": [
        {
          "url": "https://host/stream.m3u8",
          "headers": { "Referer": "https://host/", "User-Agent": "..." },
          "drm": { "kid_hex": "32-hex", "key_hex": "32-hex" },
          "mime": "application/vnd.apple.mpegurl",
          "priority": 10
        },
        { "url": "https://otro.m3u8", "priority": 20 }
      ]
    }
  }
}
```

## Campos top-level

- `schema_version` (int, obligatorio): versión del schema. Si cambia, bumpear y versionar.
- `generated_at` (ISO 8601 UTC): cuándo se generó. Pulso TV loggea warning si es >12h viejo.
- `generator_version` (string): versión del scraper. `0.0.1-manual` cuando se edita a mano.
- `ttl_seconds` (int): **reservado, aún no implementado en app v1**. Planeado v1.1: controla cuánto tiempo cachear este archivo en el TV Box antes de pedirlo de nuevo. En v1 el fallback se baja junto con el catálogo principal (~6h). Default razonable para v1.1: 1800 (30 min).
- `sources_checked` / `sources_valid` (int): estadísticas de la corrida del scraper. 0 cuando se edita a mano.
- `channels` (object): mapa `stableId → { alt_sources: [...] }`.

## stableId

Formato: `"<categoria normalizada>/<nombre normalizado>"`. Ejemplos reales (fíjense los **espacios**, no guiones):
- `argentina/espn premium`
- `argentina/tnt sports premium`
- `argentina/fox sports premium`
- `argentina/tyc sports`
- `argentina/dsports`
- `argentina/deportv`

La normalización (`norm()` en el código) hace: lowercase, quita acentos/emojis, convierte cualquier caracter que no sea `[a-z0-9+& ]` en espacio, colapsa espacios, trim. Los guiones, puntos y símbolos se vuelven espacios. Coincide con `CatalogRepository.stableId(sourceCategory, name)` en Pulso TV.

## alt_sources

Array ordenado por `priority` ascendente (10 antes que 20). Pulso TV los ordena igual al parsear.

### Campos por alt_source

- `url` (string, **obligatorio**): URL del stream (`.m3u8`, `.mpd`, progresivo).
- `priority` (int): menor = mejor. Default 100.
- `headers` (object, **opcional**):
  - **Ausente** (no está la key) → hereda los headers del canal padre.
  - **Presente vacío** (`{}`) → pisa con vacío (no manda ningún header custom, solo los default del DataSource).
  - **Con valores** → usa esos headers (pisa los del canal).
- `drm` (object, opcional): igual semántica de herencia que headers.
  - `kid_hex`: 32 caracteres hex (sin guiones).
  - `key_hex`: 32 caracteres hex.
- `mime` (string, opcional): si viene, pisa el MIME detectado por heurística. Útil para URLs sin extensión.

## Reglas de merge

1. Si un `stableId` del fallback **no existe** en el catálogo de archive.org, se **descarta con warning**. Nunca se crean canales nuevos desde el fallback.
2. Si un canal del catálogo **no tiene entrada** en el fallback, no pasa nada. Funciona como siempre.
3. La `url` principal del canal (la del catálogo) **nunca se reemplaza**. El fallback solo añade alternativas.
4. Las alts se usan solo cuando la URL principal falla en el player.

## Ejemplo mínimo (1 canal, 2 alts)

```json
{
  "schema_version": 1,
  "generated_at": "2026-12-18T20:00:00Z",
  "generator_version": "0.0.1-manual",
  "ttl_seconds": 1800,
  "sources_checked": 0,
  "sources_valid": 0,
  "channels": {
    "argentina/espn premium": {
      "alt_sources": [
        { "url": "https://ejemplo-cdn-1.com/espn.m3u8", "priority": 10 },
        { "url": "https://ejemplo-cdn-2.com/espn.m3u8", "priority": 20 }
      ]
    }
  }
}
```
