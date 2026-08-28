# Archivo documental del Ministerio de Educación Nacional de Colombia

Inventario verificado y pipeline reproducible de **359 documentos públicos** del portal del
MEN (`mineducacion.gov.co`), clasificados por asignatura y por eje transversal.

**Este repositorio no contiene los PDF.** Contiene el inventario y los scripts que los
descargan, validan y organizan. Clonas, ejecutas y obtienes el archivo completo en tu disco:
unos **6,2 GB** repartidos en 324 archivos.

La razón es práctica: 18 de esos documentos superan los 100 MB, el límite duro por archivo de
GitHub, y el conjunto excede con holgura el tamaño recomendado de un repositorio. Versionar
un inventario de 1,6 MB que reconstruye 6,2 GB es más útil, más barato y más honesto que
volver a publicar material que ya está publicado en su fuente oficial.

## Reproducir el archivo

```bash
pip install requests pypdf openpyxl

python descargar_men.py            # descarga, valida, hashea, deduplica y clasifica
python reintentar_fallidas.py      # segundo pase sobre los fallos, con Referer
python recuperar_catalogos.py      # rescata 7 catálogos desde el dominio canónico
python organizar_por_asignatura.py # reorganiza tomando la asignatura como eje
```

Entre 25 y 45 minutos con la pausa por defecto de 1,5 s entre descargas. Todo el proceso es
**reanudable**: si lo interrumpes, relanza y continúa desde `estado_rastreo.json` sin volver a
bajar lo ya validado.

## Qué hay en el repositorio

| Ruta | Contenido |
|---|---|
| `00_INVENTARIO/inventario_completo.csv` · `.xlsx` · `.json` | Los 359 documentos con URL de descarga, página de origen, sección, clasificación, SHA‑256, tamaño y metadatos del PDF |
| `00_INVENTARIO/INFORME_FINAL.md` | Informe de la última ejecución |
| `00_INVENTARIO/URLs_encontradas.txt` · `URLs_visitadas.txt` | Las 359 URLs de documento; las 81 páginas analizadas y las 80 pendientes |
| `00_INVENTARIO/duplicados.csv` · `descargas_fallidas.csv` | Duplicados detectados y log de errores |
| `00_INVENTARIO/estado_rastreo.json` | Estado para reanudar |
| `descargar_men.py` y los otros tres scripts | El pipeline |
| `LEEME.md` | Manual de uso detallado |

## Organización resultante

Eje principal: la asignatura, siguiendo las áreas obligatorias y fundamentales del
**artículo 23 de la Ley 115 de 1994**, más cuatro carpetas que el corpus del MEN exige.

```
ASIGNATURAS/          Matemáticas · Lengua castellana · Idiomas extranjeros
                      Ciencias naturales y educación ambiental
                      Ciencias sociales, historia y democracia
                      Ética y competencias ciudadanas · Artística · Educación física
                      Tecnología e informática · Emprendimiento
                      Proyectos pedagógicos productivos
                      Alimentación, salud y nutrición · Multiárea e integrado

00_TRANSVERSALES/     Política y normativa · Gestión educativa · Primera infancia
                      Formación docente · Inclusión y poblaciones
                      Referentes curriculares generales
```

## Cobertura: lo que se puede demostrar y lo que no

Las 359 URLs salen de **81 páginas concretas** del portal que fueron recuperadas y leídas.
Cada documento conserva la página donde fue hallado. Ninguna URL se infirió por patrón.

No se afirma exhaustividad. No existe forma pública de saber cuántos documentos publica el
MEN en total, y sin ese denominador cualquier porcentaje global sería falso. Por bloque:

| Bloque | Cobertura estimada |
|---|---|
| Modelos Educativos Flexibles | alta (~90 %) |
| Referentes de calidad | alta (~85‑95 %) |
| Educación inicial / primera infancia | media‑alta (~70‑85 %) |
| Publicaciones (Guías, Documentos, Memorias) | media (~55‑65 %) |
| Inclusión, convivencia, formación docente | media (~50‑70 %) |
| Evaluación | baja (~15 %) |
| Educación superior | baja (~15‑25 %) |
| Normatividad | nula |

Quedan **80 páginas sin minar**, listadas al final de `URLs_visitadas.txt`. Añadirían
probablemente entre 150 y 300 documentos.

## Límites conocidos

- **8 documentos son irrecuperables** (2,2 %) por enlaces rotos del propio MEN: el host
  `cms-static.colombiaaprende.edu.co` devuelve HTTP 500 y tiene el certificado TLS caducado,
  y una cartilla de Escuela Nueva fue retirada del servidor.
- **El 88,6 % de los documentos no tiene año asignado.** Deliberado: el año sólo se pone
  cuando aparece explícito en el título. Las fechas del portal son de actualización de la
  página, no de publicación del documento, y usarlas habría sido inventar metadatos.
- `/1759/` y `/old_portal/` **están prohibidos por el `robots.txt` del MEN** y no se
  rastrearon. Ahí vive buena parte de la sección Evaluación y el Plan Nacional de Lectura y
  Escritura.

## Nota sobre derechos

Los documentos son publicaciones oficiales del MEN, de acceso público y gratuito en su
portal. Este repositorio **enlaza** a ellos; no los redistribuye. Si en el futuro decides
alojar los PDF, ten en cuenta que la Ley 23 de 1982 exceptúa de protección los textos
oficiales de leyes y decretos, pero **no** las cartillas y guías pedagógicas, que sí son obra
protegida del Ministerio.

## Créditos

Inventario y pipeline construidos con Claude. Los documentos son propiedad del Ministerio de
Educación Nacional de Colombia.
