#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
organizar_por_asignatura.py — Reorganiza el archivo tomando la ASIGNATURA como eje principal.

La taxonomia sigue las areas obligatorias y fundamentales del articulo 23 de la Ley 115 de
1994, mas cuatro carpetas que el propio corpus del MEN exige (proyectos pedagogicos
productivos, emprendimiento, alimentacion y material multiarea).

Los documentos que no pertenecen a ninguna asignatura -Conpes, circulares, decretos, guias
de gestion, materiales de formacion docente- van a 00_TRANSVERSALES, subdividida por tipo.

    python organizar_por_asignatura.py --simular    # ver que haria, sin tocar nada
    python organizar_por_asignatura.py              # ejecutar
    python organizar_por_asignatura.py --deshacer   # volver a la estructura anterior

Es reversible: cada archivo guarda su ruta previa en el inventario (`ruta_anterior`).
No se descarga nada ni se accede a internet. No se borra ningun documento.
"""
import argparse, csv, json, os, re, shutil, sys, unicodedata, collections, datetime

RAIZ = os.path.dirname(os.path.abspath(__file__))
INV  = os.path.join(RAIZ, "00_INVENTARIO")
JSON_INV = os.path.join(INV, "inventario_completo.json")
CSV_INV  = os.path.join(INV, "inventario_completo.csv")
ESTADO   = os.path.join(INV, "estado_rastreo.json")
BITACORA = os.path.join(INV, "reorganizacion_asignaturas.md")

ASIG_DIR  = "ASIGNATURAS"
TRANS_DIR = "00_TRANSVERSALES"

ASIGNATURAS = [
    "01_MATEMATICAS",
    "02_HUMANIDADES_LENGUA_CASTELLANA",
    "03_HUMANIDADES_IDIOMAS_EXTRANJEROS",
    "04_CIENCIAS_NATURALES_Y_EDUCACION_AMBIENTAL",
    "05_CIENCIAS_SOCIALES_HISTORIA_Y_DEMOCRACIA",
    "06_EDUCACION_ETICA_Y_COMPETENCIAS_CIUDADANAS",
    "07_EDUCACION_ARTISTICA_Y_CULTURAL",
    "08_EDUCACION_FISICA_RECREACION_Y_DEPORTE",
    "09_TECNOLOGIA_E_INFORMATICA",
    "10_EMPRENDIMIENTO_Y_EDUCACION_ECONOMICA",
    "11_PROYECTOS_PEDAGOGICOS_PRODUCTIVOS",
    "12_ALIMENTACION_SALUD_Y_NUTRICION",
    "13_MULTIAREA_E_INTEGRADO",
]
TRANSVERSALES = [
    "01_POLITICA_Y_NORMATIVA",
    "02_GESTION_EDUCATIVA",
    "03_PRIMERA_INFANCIA",
    "04_FORMACION_DOCENTE",
    "05_INCLUSION_Y_POBLACIONES",
    "06_REFERENTES_CURRICULARES_GENERALES",
    "99_OTROS",
]

# Marcadores de asignatura para detectar documentos multiarea: si el titulo nombra dos o
# mas asignaturas distintas, el documento no pertenece a ninguna en exclusiva.
MARCADORES_AREA = {
    "matematicas": ["matematica"],
    "lenguaje":    ["lenguaje", "lengua castellana"],
    "naturales":   ["ciencias naturales"],
    "sociales":    ["ciencias sociales"],
    "idiomas":     ["ingles", "lenguas extranjeras", "idiomas extranjeros"],
    "artistica":   ["educacion artistica", "artistica"],
    "fisica":      ["educacion fisica"],
    "tecnologia":  ["tecnologia e informatica"],
    "ciudadanas":  ["ciudadan", "etica y valores"],
}


def norm(s):
    s = unicodedata.normalize("NFD", s or "")
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


def slug(s, maxlen=60):
    s = re.sub(r"[^a-z0-9]+", "_", norm(s)).strip("_")
    return s[:maxlen].strip("_") or "sin_titulo"


# ---- Reglas de asignatura. El prefijo del nombre de archivo original de los Modelos
# ---- Educativos Flexibles (MT_, LG_, CN_, CS_, ART_, EFR_, Etica_, PPP_) es la senal
# ---- mas fiable del corpus; se evalua junto al titulo.
REGLAS_ASIGNATURA = [
 ("11_PROYECTOS_PEDAGOGICOS_PRODUCTIVOS",
  ["ppp_", "proyectos pedagogicos productivos", "aprendamos haciendo", "hagamonos ex",
   "int ppp", "introduccionppp", "introduccion a los ppp"]),
 ("12_ALIMENTACION_SALUD_Y_NUTRICION",
  ["alimentos_", "alimentacion", "nutricion"]),
 ("03_HUMANIDADES_IDIOMAS_EXTRANJEROS",
  ["ingles", "lenguas extranjeras", "idiomas extranjeros", "bilingu"]),
 ("01_MATEMATICAS",
  ["mt_", "matematica", "matem_"]),
 ("02_HUMANIDADES_LENGUA_CASTELLANA",
  ["lg_", "lenguaje", "lengua castellana", "literatura", "lectoescritura",
   "lectura y escritura", "plan nacional de lectura"]),
 ("04_CIENCIAS_NATURALES_Y_EDUCACION_AMBIENTAL",
  ["cn_", "ciencias naturales", "formar en ciencias", "educacion ambiental",
   "ambiental", "medio ambiente"]),
 ("05_CIENCIAS_SOCIALES_HISTORIA_Y_DEMOCRACIA",
  ["cs_", "ciencias sociales", "insertos_sociales", "insertos sociales",
   "constitucion politica y democracia", "catedra de estudios afrocolombianos",
   "estudios afrocolombianos"]),
 ("07_EDUCACION_ARTISTICA_Y_CULTURAL",
  ["art_", "art__", "educacion artistica", "artistica", "danza", "musica", "teatro",
   "visuales", "el fogon", "medicos naturales", "las marias", "como canta",
   "heroes de mi pueblo", "danzas guapirenas", "el tesoro de quilcace"]),
 ("08_EDUCACION_FISICA_RECREACION_Y_DEPORTE",
  ["efr_", "efr__", "educacion fisica", "recreacion y deporte", "deporte"]),
 ("09_TECNOLOGIA_E_INFORMATICA",
  ["tecnologia e informatica", "ser competente en tecnologia", "informatica",
   "inteligencia artificial", "uso de las tic", "entornos seguros de aprendizaje",
   "nuevas tecnologias"]),
 ("06_EDUCACION_ETICA_Y_COMPETENCIAS_CIUDADANAS",
  ["etica_", "etica y valores", "educacion etica", "valores humanos", "ciudadan",
   "convivencia", "socioemocional", "formacion ciudadana", "eduderechos"]),
 ("10_EMPRENDIMIENTO_Y_EDUCACION_ECONOMICA",
  ["emprendimiento", "economica y financiera", "competencias laborales"]),
 ("13_MULTIAREA_E_INTEGRADO",
  ["bitacora", "_fichas", "fichas", "guia docente grado", "guia_docente_grado",
   "anexo guia docente", "modulo nivelatorio", "modulo 1", "modulo 2", "modulo 3",
   "modulo 4", "modulo 5", "recordando mi primaria", "secuencias didacticas",
   "tiempo en el aula", "edutiempo", "uso del tiempo libre", "cuadernillo de actividades"]),
]

REGLAS_TRANSVERSAL = [
 ("01_POLITICA_Y_NORMATIVA",
  ["conpes", "ley 1098", "ley 115", "decreto", "circular", "directiva", "resolucion",
   "acuerdo ", "plan sectorial", "plan nacional de desarrollo", "politica nacional",
   "politica publica", "politica educativa", "codigo de infancia", "convencion",
   "ratificacion", "objetivos de desarrollo del milenio", "revolucion educativa",
   "colombia, la mejor educada", "colombia la mejor educada", "lineamientos de politica",
   "marco nacional de cualificaciones", "catalogo nacional de cualificaciones",
   "cualificaciones", "abc de la circular", "estado mundial de la infancia",
   "trabajo y el desarrollo humano", "tecnica y tecnologica"]),
 ("05_INCLUSION_Y_POBLACIONES",
  ["discapacidad", "talentos excepcionales", "educacion inclusiva", "inclusiva",
   "grupos etnicos", "etnoeducativ", "interculturalidad", "poblacion vulnerable",
   "responsabilidad penal", "srpa", "jovenes y adultas", "personas jovenes y adultas",
   "condicion de enfermedad", "practicas de cuidado", "guia introductoria",
   "manual del tutor"]),
 ("03_PRIMERA_INFANCIA",
  ["primera infancia", "educacion inicial", "desarrollo infantil", "preescolar",
   "atencion integral", "modalidad institucional", "modalidad familiar",
   "jardines sociales", "hogares multiples", "plan de atencion integral",
   "el juego en la", "el arte en la educacion inicial", "la literatura en la educacion",
   "exploracion del medio", "sentido de la educacion inicial", "talento humano",
   "seguimiento al desarrollo integral", "bases curriculares"]),
 ("04_FORMACION_DOCENTE",
  ["docente", "educadores", "maestro", "escuelas normales", "manual de implementacion",
   "manual operativo", "manual de implementación", "orientaciones pedagogicas tomo",
   "orientaciones pedagogicas de 2 a 5", "periodo de prueba", "desempeno",
   "evaluacion diagnostica formativa", "guia docente", "subsistema de formacion"]),
 ("06_REFERENTES_CURRICULARES_GENERALES",
  ["lineamientos curriculares", "estandares basicos", "orientaciones curriculares",
   "indicadores de logros", "abc de los lineamientos", "referentes",
   "modelos educativos flexibles"]),
 ("02_GESTION_EDUCATIVA",
  ["gestion", "administracion", "administrativas", "plantas", "recursos financieros",
   "recursos del sector", "matricula", "infraestructura", "contratacion", "regalias",
   "bienes muebles", "certificacion de municipios", "fondo de servicios", "jornada unica",
   "jornada escolar complementaria", "aula alterna", "mejoramiento institucional",
   "gestion del riesgo", "emergencia", "fenomeno de la nina", "vuelven al aula",
   "establecimientos educativos", "percentil", "homologacion", "depuracion",
   "educacion rural", "planes de infraestructura", "orientacion escolar",
   "padres de familia", "procesos educativos de la escuela", "como mejoramos",
   "aprendizajes para mejorar", "pruebas saber", "evaluacion", "autoevaluacion",
   "formulario", "instructivo", "alfabetizacion", "informe", "boletin", "balance"]),
]


def clasificar_asignatura(titulo, basename, seccion):
    """Devuelve (asignatura, transversal); exactamente uno de los dos es None.

    Prioridad: (1) el titulo nombra dos o mas asignaturas -> multiarea;
    (2) el titulo identifica una asignatura; (3) el titulo identifica un eje transversal;
    (4) solo entonces, la seccion del portal donde se hallo el documento.
    El titulo siempre manda sobre la seccion.
    """
    t = norm(titulo) + " || " + norm(basename)
    solo_titulo = norm(titulo)

    areas = {k for k, kws in MARCADORES_AREA.items() if any(w in solo_titulo for w in kws)}
    if len(areas) >= 2:
        return "13_MULTIAREA_E_INTEGRADO", None

    for cat, kws in REGLAS_ASIGNATURA:
        if any(k in t for k in kws):
            return cat, None
    for cat, kws in REGLAS_TRANSVERSAL:
        if any(k in t for k in kws):
            return None, cat
    s = norm(seccion)
    for cat, kws in REGLAS_TRANSVERSAL:
        if any(k in s for k in kws):
            return None, cat
    return None, "99_OTROS"


def etiqueta(cat):
    return " ".join(cat.split("_")[1:]).title() if cat else "N/D"


def ruta_actual(f, est):
    """Primera ruta relativa que exista de verdad en disco."""
    cands = []
    reg = est.get("documentos", {}).get(f["id"], {})
    if reg.get("ruta"):
        cands.append(reg["ruta"])
    if f.get("ruta_destino"):
        cands.append(f["ruta_destino"])
    if f.get("ruta_anterior") and f["ruta_anterior"] != "N/D":
        cands.append(f["ruta_anterior"])
    for c in cands:
        p = os.path.join(RAIZ, c.replace("/", os.sep))
        for cand in (p, p + ".invalido"):
            if os.path.isfile(cand):
                return cand
    return None


def limpiar_vacias(protegidas, simular):
    borradas, marcadores = [], []
    for actual, dirs, files in os.walk(RAIZ, topdown=False):
        rel = os.path.relpath(actual, RAIZ)
        if rel == "." or rel.split(os.sep)[0] in protegidas:
            continue
        restantes = [x for x in os.listdir(actual)] if os.path.isdir(actual) else []
        solo_marcador = restantes == ["_LEEME_CATEGORIA.txt"]
        if solo_marcador:
            marcadores.append(os.path.join(rel, "_LEEME_CATEGORIA.txt"))
            if not simular:
                os.remove(os.path.join(actual, "_LEEME_CATEGORIA.txt"))
            restantes = []
        if not restantes:
            borradas.append(rel)
            if not simular:
                try:
                    os.rmdir(actual)
                except OSError:
                    pass
    return borradas, marcadores


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--simular", action="store_true", help="no mueve nada; solo informa")
    ap.add_argument("--deshacer", action="store_true", help="revierte a la estructura anterior")
    a = ap.parse_args()

    filas = json.load(open(JSON_INV, encoding="utf-8"))
    est = json.load(open(ESTADO, encoding="utf-8")) if os.path.exists(ESTADO) else {"documentos": {}}

    # ---------------- deshacer ----------------
    if a.deshacer:
        vueltos = 0
        for f in filas:
            previa = f.get("ruta_anterior", "N/D")
            if previa in ("N/D", "", None):
                continue
            origen = ruta_actual(f, est)
            if origen is None:
                continue
            destino = os.path.join(RAIZ, previa.replace("/", os.sep))
            if origen.endswith(".invalido"):
                destino += ".invalido"
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            shutil.move(origen, destino)
            f["ruta_destino"] = previa
            f["ruta_anterior"] = "N/D"
            est.setdefault("documentos", {}).setdefault(f["id"], {})["ruta"] = previa
            vueltos += 1
        json.dump(filas, open(JSON_INV, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        json.dump(est, open(ESTADO, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        limpiar_vacias({"00_INVENTARIO"}, False)
        print(f"Revertidos {vueltos} archivos a su ubicacion anterior.")
        return

    # ---------------- planificar ----------------
    plan, sin_archivo = [], 0
    usados = set()
    for f in filas:
        basename = f.get("nombre_archivo_original", "")
        asig, trans = clasificar_asignatura(f["titulo_documento"], basename,
                                            f.get("seccion_origen", ""))
        carpeta = f"{ASIG_DIR}/{asig}" if asig else f"{TRANS_DIR}/{trans}"
        anio = f.get("fecha_publicacion", "N/D")
        anio = anio if anio and anio != "N/D" else "SIN_FECHA"
        ext = f.get("extension", ".pdf")
        eje = asig or trans
        nombre = f"{anio}_{slug(etiqueta(eje), 28)}_{slug(f.get('nivel3_tipo_recurso','Otro'), 18)}_{slug(f['titulo_documento'], 55)}{ext}"
        destino_rel = f"{carpeta}/{nombre}"
        n = 2
        while destino_rel.lower() in usados:
            destino_rel = f"{carpeta}/{nombre[:-len(ext)]}_{n}{ext}"
            n += 1
        usados.add(destino_rel.lower())
        origen = ruta_actual(f, est)
        if origen is None:
            sin_archivo += 1
        plan.append((f, origen, destino_rel, asig, trans))

    cnt = collections.Counter(f"{ASIG_DIR}/{p[3]}" if p[3] else f"{TRANS_DIR}/{p[4]}"
                              for p in plan if p[1])
    print("Plan de reorganizacion (solo archivos existentes en disco):\n")
    for k, v in sorted(cnt.items()):
        print(f"  {v:4}  {k}")
    print(f"\n  {sin_archivo:4}  sin archivo en disco (duplicados exactos o fallidos): "
          f"solo se actualiza el inventario")

    if a.simular:
        print("\n--simular activo: no se movio nada.")
        return

    # ---------------- mover ----------------
    movidos, fallos = 0, []
    for f, origen, destino_rel, asig, trans in plan:
        f["asignatura"] = etiqueta(asig) if asig else "N/D (transversal)"
        f["eje_transversal"] = etiqueta(trans) if trans else "N/D"
        if origen is None:
            f["ruta_anterior"] = f.get("ruta_anterior", "N/D")
            f["ruta_destino"] = destino_rel
            continue
        destino = os.path.join(RAIZ, destino_rel.replace("/", os.sep))
        if origen.endswith(".invalido"):
            destino += ".invalido"
        try:
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            shutil.move(origen, destino)
        except OSError as exc:
            fallos.append((f["id"], f"{type(exc).__name__}: {exc}"))
            continue
        f["ruta_anterior"] = os.path.relpath(origen, RAIZ).replace(os.sep, "/")
        f["ruta_destino"] = destino_rel
        f["nombre_archivo_normalizado"] = os.path.basename(destino_rel)
        est.setdefault("documentos", {}).setdefault(f["id"], {})["ruta"] = destino_rel
        movidos += 1

    borradas, marcadores = limpiar_vacias({"00_INVENTARIO", ASIG_DIR, TRANS_DIR}, False)

    # ---------------- persistir ----------------
    for f in filas:
        f.setdefault("asignatura", "N/D")
        f.setdefault("eje_transversal", "N/D")
        f.setdefault("ruta_anterior", "N/D")
    json.dump(filas, open(JSON_INV, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(CSV_INV, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0].keys()))
        w.writeheader(); w.writerows(filas)
    est["reorganizado_por_asignatura"] = datetime.datetime.now().isoformat(timespec="seconds")
    json.dump(est, open(ESTADO, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
        wb = Workbook(); ws = wb.active; ws.title = "Inventario"
        campos = list(filas[0].keys()); ws.append(campos)
        for c in range(1, len(campos) + 1):
            cel = ws.cell(row=1, column=c)
            cel.font = Font(bold=True, color="FFFFFF")
            cel.fill = PatternFill("solid", fgColor="1F4E79")
            cel.alignment = Alignment(vertical="center", wrap_text=True)
        for f in filas:
            ws.append([f.get(c, "") for c in campos])
        ws.freeze_panes = "B2"
        ws.auto_filter.ref = f"A1:{get_column_letter(len(campos))}{len(filas)+1}"
        anchos = {"titulo_documento": 55, "url_documento": 70, "url_pagina_origen": 70,
                  "ruta_destino": 65, "ruta_anterior": 55, "asignatura": 34,
                  "eje_transversal": 26, "nombre_archivo_normalizado": 55}
        for i, c in enumerate(campos, 1):
            ws.column_dimensions[get_column_letter(i)].width = anchos.get(c, 18)
        ws2 = wb.create_sheet("Por asignatura")
        ws2.append(["Carpeta", "Documentos"]); ws2["A1"].font = ws2["B1"].font = Font(bold=True)
        for k, v in sorted(collections.Counter(
                f["ruta_destino"].rsplit("/", 1)[0] for f in filas).items()):
            ws2.append([k, v])
        ws2.column_dimensions["A"].width = 55; ws2.column_dimensions["B"].width = 14
        wb.save(os.path.join(INV, "inventario_completo.xlsx"))
    except ImportError:
        pass

    with open(BITACORA, "w", encoding="utf-8") as fh:
        fh.write("# Reorganizacion por asignatura\n\n")
        fh.write(f"Fecha: {datetime.datetime.now().isoformat(timespec='seconds')}\n\n")
        fh.write(f"- Archivos movidos: **{movidos}**\n")
        fh.write(f"- Entradas sin archivo en disco (duplicados exactos o fallidos), "
                 f"solo inventario: **{sin_archivo}**\n")
        fh.write(f"- Fallos al mover: **{len(fallos)}**\n\n")
        fh.write("Taxonomia: areas obligatorias y fundamentales del art. 23 de la Ley 115 de "
                 "1994, mas cuatro carpetas que exige el corpus (proyectos pedagogicos "
                 "productivos, emprendimiento, alimentacion y material multiarea).\n\n")
        fh.write("## Distribucion\n\n| Carpeta | Documentos |\n|---|---|\n")
        for k, v in sorted(collections.Counter(
                f["ruta_destino"].rsplit("/", 1)[0] for f in filas).items()):
            fh.write(f"| {k} | {v} |\n")
        fh.write("\n## Carpetas eliminadas por quedar vacias\n\n")
        for d in sorted(borradas):
            fh.write(f"- {d}\n")
        if marcadores:
            fh.write("\n## Archivos marcadores eliminados\n\n")
            fh.write("Eran notas generadas por el propio proceso de organizacion "
                     "(`_LEEME_CATEGORIA.txt`), no documentos del MEN:\n\n")
            for m in sorted(marcadores):
                fh.write(f"- {m}\n")
        if fallos:
            fh.write("\n## Fallos\n\n")
            for i, msg in fallos:
                fh.write(f"- {i}: {msg}\n")
        fh.write("\n## Reversion\n\nCada fila del inventario guarda su ubicacion previa en "
                 "`ruta_anterior`. Para volver atras:\n\n```\npython organizar_por_asignatura.py "
                 "--deshacer\n```\n")

    print(f"\nMovidos: {movidos} | fallos: {len(fallos)} | carpetas vacias eliminadas: {len(borradas)}")
    print(f"Bitacora: {BITACORA}")


if __name__ == "__main__":
    main()
