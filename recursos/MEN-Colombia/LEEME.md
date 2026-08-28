# MEN_Colombia — archivo documental del Ministerio de Educación Nacional

Generado el **27 de agosto de 2026**.

## Qué hay aquí

```
MEN_Colombia/
├── LEEME.md                  ← este archivo
├── descargar_men.py          ← script que descarga, valida, hashea y organiza
├── 00_INVENTARIO/
│   ├── INFORME_FINAL.md          ← LÉELO PRIMERO: qué se hizo, qué falta y por qué
│   ├── inventario_completo.csv   ← 359 documentos con URL, origen y clasificación
│   ├── inventario_completo.xlsx  ← lo mismo, con filtros y hoja de resumen
│   ├── inventario_completo.json  ← el que consume el script
│   ├── URLs_encontradas.txt      ← las 359 URLs de documento
│   ├── URLs_visitadas.txt        ← 81 páginas analizadas + 80 pendientes
│   ├── duplicados.csv            ← duplicados detectados, ninguno eliminado
│   ├── descargas_fallidas.csv    ← vacío por ahora; lo llena el script
│   └── estado_rastreo.json       ← estado para reanudar
└── 01_… 99_OTROS/            ← 18 categorías, con subcarpetas donde hacía falta
```

## Estado: 359 documentos DETECTADOS, 0 descargados

El inventario está completo y verificado, pero **las carpetas de categoría están vacías**. El agente
que hizo el rastreo corría en un entorno sin salida de red hacia `mineducacion.gov.co`, así que pudo
leer las páginas del portal pero no guardar los PDF. El detalle está en la §1 del `INFORME_FINAL.md`.

Nada fue inventado: lo que no se pudo medir dice `N/D`.

## Cómo completar la descarga

Desde una máquina con internet normal:

```bash
cd MEN_Colombia
pip install requests pypdf openpyxl
python descargar_men.py
```

El script hace, en este orden: descarga → valida que el archivo sea real y no una página de error
disfrazada → calcula SHA‑256 → detecta duplicados exactos → extrae metadatos del PDF → coloca cada
archivo en su carpeta con el nombre normalizado → actualiza el inventario → regenera el informe.

Con la pausa por defecto de 1,5 s, los 359 documentos tardan **entre 25 y 45 minutos** (varias
cartillas de Escuela Nueva y Secundaria Activa pesan decenas de MB). Calcula **2–5 GB** de disco.

### Opciones útiles

```bash
python descargar_men.py --limite 20                     # prueba con 20 archivos
python descargar_men.py --categoria 11_CURRICULO_Y_REFERENTES
python descargar_men.py --pausa 3                       # más suave con el servidor
python descargar_men.py --revalidar                     # recomprobar lo ya bajado
python descargar_men.py --solo-informe                  # regenerar informes sin descargar
```

**Es reanudable.** Si lo interrumpes, vuelve a lanzarlo: lee `estado_rastreo.json` y sigue donde iba,
sin volver a bajar lo ya validado.

## Reorganización por asignatura

`organizar_por_asignatura.py` cambia el eje principal del archivo: de *área educativa* a
*asignatura*. La taxonomía sigue las áreas obligatorias y fundamentales del artículo 23 de la
Ley 115 de 1994, más cuatro carpetas que el corpus del MEN exige.

```bash
python organizar_por_asignatura.py --simular    # ver el plan sin tocar nada
python organizar_por_asignatura.py              # ejecutar
python organizar_por_asignatura.py --deshacer   # volver atrás
```

Estructura resultante:

```
ASIGNATURAS/          01_MATEMATICAS · 02_HUMANIDADES_LENGUA_CASTELLANA
                      03_HUMANIDADES_IDIOMAS_EXTRANJEROS
                      04_CIENCIAS_NATURALES_Y_EDUCACION_AMBIENTAL
                      05_CIENCIAS_SOCIALES_HISTORIA_Y_DEMOCRACIA
                      06_EDUCACION_ETICA_Y_COMPETENCIAS_CIUDADANAS
                      07_EDUCACION_ARTISTICA_Y_CULTURAL
                      08_EDUCACION_FISICA_RECREACION_Y_DEPORTE
                      09_TECNOLOGIA_E_INFORMATICA
                      10_EMPRENDIMIENTO_Y_EDUCACION_ECONOMICA
                      11_PROYECTOS_PEDAGOGICOS_PRODUCTIVOS
                      12_ALIMENTACION_SALUD_Y_NUTRICION
                      13_MULTIAREA_E_INTEGRADO
00_TRANSVERSALES/     01_POLITICA_Y_NORMATIVA · 02_GESTION_EDUCATIVA
                      03_PRIMERA_INFANCIA · 04_FORMACION_DOCENTE
                      05_INCLUSION_Y_POBLACIONES
                      06_REFERENTES_CURRICULARES_GENERALES
```

Las 18 carpetas por área educativa se eliminan al quedar vacías. Es reversible: cada fila del
inventario guarda su ubicación previa en la columna `ruta_anterior`. Los archivos se renombran
para que el nombre refleje la nueva carpeta, y el inventario gana dos columnas:
`asignatura` y `eje_transversal`. Queda constancia de todo en
`00_INVENTARIO/reorganizacion_asignaturas.md`.

## Cosas que conviene saber

- **Nada se borra.** Un archivo que falla la validación se conserva con extensión `.invalido` para que
  puedas revisarlo. La única excepción son las copias byte a byte confirmadas por SHA‑256 idéntico, y
  en ese caso el motivo queda escrito en `estado_rastreo.json`.
- **Los duplicados sospechosos no se eliminan solos.** Un mismo documento puede aparecer en dos rutas
  del portal o en dos versiones distintas. Quedan ambos, anotados en `duplicados.csv`.
- **El 88,6 % de los documentos dice `SIN_FECHA`.** A propósito: el año sólo se puso cuando aparece en
  el título. Las fechas de las páginas son de *actualización de la página*, no de publicación del
  documento. Tras descargar, el año real sale de los metadatos del PDF.
- **Faltan 80 páginas por minar**, listadas al final de `URLs_visitadas.txt`. Probablemente añadan
  entre 150 y 300 documentos.
- **`/1759/` y `/old_portal/` están prohibidos por el `robots.txt` del MEN** y no se rastrearon. Ahí
  vive buena parte de la sección Evaluación y el Plan Nacional de Lectura y Escritura. No hagas bypass.
