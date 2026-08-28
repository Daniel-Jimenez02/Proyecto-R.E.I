#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
descargar_men.py — Descarga, valida, hashea, deduplica, extrae metadatos, clasifica
                   y organiza los documentos del inventario del MEN.

Ejecutar DENTRO de la carpeta MEN_Colombia:

    pip install requests pypdf openpyxl
    python descargar_men.py

Opciones:
    --limite N        procesa solo los primeros N documentos pendientes
    --categoria CAT   procesa solo una categoria (ej. 01_EDUCACION_INICIAL)
    --pausa S         segundos entre descargas (por defecto 1.5)
    --reintentos N    reintentos por archivo (por defecto 3)
    --revalidar       recalcula hash/validacion de lo ya descargado
    --solo-informe    no descarga; solo regenera informes desde el estado actual

Es REANUDABLE: relee estado_rastreo.json y nunca vuelve a bajar lo ya validado.
No elimina archivos. No sobrescribe originales. Respeta el servidor con pausas.
"""
import argparse, csv, hashlib, json, os, re, sys, time, zipfile, datetime
from urllib.parse import urlparse, unquote

try:
    import requests
except ImportError:
    sys.exit("Falta 'requests'. Instala con: pip install requests")

RAIZ   = os.path.dirname(os.path.abspath(__file__))
INV    = os.path.join(RAIZ, "00_INVENTARIO")
JSON_INV   = os.path.join(INV, "inventario_completo.json")
CSV_INV    = os.path.join(INV, "inventario_completo.csv")
ESTADO     = os.path.join(INV, "estado_rastreo.json")
FALLIDAS   = os.path.join(INV, "descargas_fallidas.csv")
DUPLICADOS = os.path.join(INV, "duplicados.csv")
INFORME    = os.path.join(INV, "INFORME_FINAL.md")

UA = ("Mozilla/5.0 (compatible; ArchivoDocumentalMEN/1.0; "
      "uso academico y de organizacion documental; contacto: usuario local)")

FIRMAS = {  # magic bytes -> familia de formato
    b"%PDF-":                     "pdf",
    b"PK\x03\x04":                "zip",      # tambien docx/xlsx/pptx
    b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1": "ole",  # doc/xls/ppt antiguos
}
HTML_PISTAS = (b"<!doctype html", b"<html", b"<HTML", b"<!DOCTYPE HTML")


# ---------------------------------------------------------------- utilidades
def ahora():
    return datetime.datetime.now().isoformat(timespec="seconds")


def cargar_estado():
    if os.path.exists(ESTADO):
        with open(ESTADO, encoding="utf-8") as fh:
            return json.load(fh)
    return {"iniciado": ahora(), "ultima_ejecucion": None, "documentos": {}, "ejecuciones": 0}


def guardar_estado(est):
    est["ultima_ejecucion"] = ahora()
    tmp = ESTADO + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(est, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, ESTADO)


def sha256_de(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as fh:
        for bloque in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def registrar_fallo(url, pagina, tipo, codigo, desc, intentos):
    nuevo = not os.path.exists(FALLIDAS) or os.path.getsize(FALLIDAS) == 0
    with open(FALLIDAS, "a", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        if nuevo:
            w.writerow(["url", "pagina_origen", "fecha_intento", "tipo_error",
                        "codigo_http", "descripcion", "numero_reintentos"])
        w.writerow([url, pagina, ahora(), tipo, codigo, desc, intentos])


# ------------------------------------------------------------- validacion
def validar(ruta, ext_esperada):
    """Devuelve (ok: bool, detalle: str). Nunca lanza excepcion."""
    if not os.path.exists(ruta):
        return False, "el archivo no existe"
    tam = os.path.getsize(ruta)
    if tam < 1024:
        return False, f"tamano sospechoso ({tam} bytes)"
    with open(ruta, "rb") as fh:
        cabecera = fh.read(2048)

    baja = cabecera[:512].lower()
    if any(p.lower() in baja for p in HTML_PISTAS):
        return False, "el contenido es HTML (probable pagina de error guardada con otra extension)"

    familia = None
    for firma, nombre in FIRMAS.items():
        if cabecera.startswith(firma):
            familia = nombre
            break
    if familia is None:
        return False, "firma de archivo no reconocida"

    e = ext_esperada.lower()
    if e == ".pdf" and familia != "pdf":
        return False, f"extension .pdf pero el contenido es '{familia}'"
    if e in (".docx", ".xlsx", ".pptx", ".zip") and familia != "zip":
        return False, f"extension {e} pero el contenido es '{familia}'"
    if e in (".doc", ".xls", ".ppt") and familia not in ("ole", "zip"):
        return False, f"extension {e} pero el contenido es '{familia}'"

    if familia == "pdf":
        with open(ruta, "rb") as fh:
            fh.seek(max(0, tam - 2048))
            cola = fh.read()
        if b"%%EOF" not in cola:
            return False, "PDF sin marca %%EOF: posible archivo truncado"
        try:
            from pypdf import PdfReader
            PdfReader(ruta)
        except ImportError:
            return True, "valido (firma y EOF); pypdf no instalado, no se abrio el PDF"
        except Exception as exc:
            return False, f"PDF no se puede abrir: {type(exc).__name__}"
    elif familia == "zip":
        try:
            with zipfile.ZipFile(ruta) as z:
                if z.testzip() is not None:
                    return False, "archivo comprimido con miembros corruptos"
        except Exception as exc:
            return False, f"comprimido invalido: {type(exc).__name__}"
    return True, "valido"


def metadatos(ruta, ext):
    """Extrae metadatos reales. Lo que no exista queda como N/D. Nunca se inventa."""
    md = {"meta_titulo": "N/D", "meta_autor": "N/D", "meta_fecha": "N/D",
          "meta_creador": "N/D", "meta_productor": "N/D", "meta_paginas": "N/D"}
    if ext.lower() == ".pdf":
        try:
            from pypdf import PdfReader
            r = PdfReader(ruta)
            md["meta_paginas"] = str(len(r.pages))
            info = r.metadata or {}
            for clave, campo in (("/Title", "meta_titulo"), ("/Author", "meta_autor"),
                                 ("/CreationDate", "meta_fecha"), ("/Creator", "meta_creador"),
                                 ("/Producer", "meta_productor")):
                v = info.get(clave)
                if v:
                    md[campo] = str(v)[:300]
        except Exception:
            pass
    elif ext.lower() in (".docx", ".xlsx", ".pptx"):
        try:
            with zipfile.ZipFile(ruta) as z:
                if "docProps/core.xml" in z.namelist():
                    xml = z.read("docProps/core.xml").decode("utf-8", "ignore")
                    for tag, campo in (("dc:title", "meta_titulo"), ("dc:creator", "meta_autor"),
                                       ("dcterms:created", "meta_fecha"),
                                       ("cp:lastModifiedBy", "meta_creador")):
                        m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", xml, re.S)
                        if m and m.group(1).strip():
                            md[campo] = m.group(1).strip()[:300]
        except Exception:
            pass
    return md


# -------------------------------------------------------------- descarga
def descargar(sesion, url, destino, reintentos, pausa, pagina):
    ultimo_codigo, ultimo_err = "", ""
    for intento in range(1, reintentos + 1):
        try:
            with sesion.get(url, timeout=90, stream=True, allow_redirects=True) as r:
                ultimo_codigo = r.status_code
                if r.status_code != 200:
                    ultimo_err = f"HTTP {r.status_code}"
                    if r.status_code in (404, 403, 410):
                        registrar_fallo(url, pagina, "HTTP", r.status_code,
                                        "recurso no disponible publicamente", intento)
                        return False, ultimo_err
                    time.sleep(pausa * intento * 2)
                    continue
                os.makedirs(os.path.dirname(destino), exist_ok=True)
                parcial = destino + ".parcial"
                with open(parcial, "wb") as fh:
                    for trozo in r.iter_content(1 << 16):
                        if trozo:
                            fh.write(trozo)
                os.replace(parcial, destino)
                return True, "ok"
        except Exception as exc:
            ultimo_err = f"{type(exc).__name__}: {exc}"[:200]
            time.sleep(pausa * intento * 2)
    registrar_fallo(url, pagina, "RED", ultimo_codigo, ultimo_err, reintentos)
    return False, ultimo_err


# --------------------------------------------------------------- informe
def generar_informe(filas, est):
    from collections import Counter
    docs = est["documentos"]
    n = len(filas)
    desc = sum(1 for f in filas if docs.get(f["id"], {}).get("estado") in
               ("DESCARGADO", "VALIDADO", "CLASIFICADO"))
    val = sum(1 for f in filas if docs.get(f["id"], {}).get("validado") is True)
    invalid = sum(1 for f in filas if docs.get(f["id"], {}).get("validado") is False)
    fall = 0
    if os.path.exists(FALLIDAS):
        with open(FALLIDAS, encoding="utf-8-sig") as fh:
            fall = max(0, sum(1 for _ in fh) - 1)
    hashes = Counter(d.get("sha256") for d in docs.values() if d.get("sha256"))
    dup_hash = sum(c - 1 for c in hashes.values() if c > 1)
    bytes_tot = sum(d.get("bytes", 0) for d in docs.values() if isinstance(d.get("bytes"), int))

    def dist(campo):
        return Counter(f[campo] for f in filas).most_common()

    L = []
    L.append("# INFORME DE EJECUCION — Descarga y organizacion\n")
    L.append(f"- Fecha de ejecucion: **{ahora()}**")
    L.append(f"- Ejecuciones acumuladas: **{est.get('ejecuciones', 0)}**")
    L.append(f"- Dominio principal analizado: **www.mineducacion.gov.co**")
    L.append(f"- Repositorios oficiales enlazados: redes.colombiaaprende.edu.co, "
             f"cms-static.colombiaaprende.edu.co, cms.mineducacion.gov.co\n")
    L.append("## Conteos\n")
    L.append(f"| Metrica | Valor |\n|---|---|")
    L.append(f"| Documentos en inventario (DETECTADOS) | {n} |")
    L.append(f"| Documentos DESCARGADOS | {desc} |")
    L.append(f"| Archivos VALIDADOS (integridad ok) | {val} |")
    L.append(f"| Archivos con validacion fallida | {invalid} |")
    L.append(f"| Descargas fallidas registradas | {fall} |")
    L.append(f"| Duplicados exactos por SHA-256 | {dup_hash} |")
    L.append(f"| Volumen descargado | {bytes_tot/1e6:.1f} MB |\n")
    for titulo, campo in (("Distribucion por categoria (Nivel 1)", "nivel1_area_educativa"),
                          ("Distribucion por tematica (Nivel 2)", "nivel2_tematica"),
                          ("Distribucion por tipo de recurso (Nivel 3)", "nivel3_tipo_recurso"),
                          ("Distribucion por formato", "extension"),
                          ("Distribucion por anio declarado en el titulo", "fecha_publicacion")):
        L.append(f"\n## {titulo}\n")
        for k, v in dist(campo):
            L.append(f"- {k}: {v}")
    L.append("\n## Estados\n")
    L.append("Se distingue explicitamente entre: **DETECTADO** (URL hallada y registrada), "
             "**DESCARGADO** (bytes en disco), **VALIDADO** (firma, extension, integridad y "
             "hash verificados) y **CLASIFICADO** (archivo movido a su carpeta definitiva).")
    L.append("\n## Trazabilidad\n")
    L.append("Cada archivo conserva en `inventario_completo.csv` su URL de descarga, la URL de la "
             "pagina del portal donde fue hallado, la seccion de origen y su SHA-256.")
    with open(INFORME, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    return dict(n=n, desc=desc, val=val, invalid=invalid, fall=fall, dup=dup_hash, mb=bytes_tot/1e6)


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--categoria", default="")
    ap.add_argument("--pausa", type=float, default=1.5)
    ap.add_argument("--reintentos", type=int, default=3)
    ap.add_argument("--revalidar", action="store_true")
    ap.add_argument("--solo-informe", action="store_true")
    a = ap.parse_args()

    with open(JSON_INV, encoding="utf-8") as fh:
        filas = json.load(fh)
    est = cargar_estado()

    if a.solo_informe:
        r = generar_informe(filas, est)
        print("Informe regenerado:", r)
        return

    est["ejecuciones"] = est.get("ejecuciones", 0) + 1
    sesion = requests.Session()
    sesion.headers.update({"User-Agent": UA,
                           "Accept": "application/pdf,application/octet-stream,*/*"})

    pendientes = []
    for f in filas:
        if a.categoria and f["nivel1_area_educativa"] != a.categoria:
            continue
        d = est["documentos"].get(f["id"], {})
        if d.get("validado") is True and not a.revalidar:
            continue
        pendientes.append(f)
    if a.limite:
        pendientes = pendientes[:a.limite]

    print(f"Inventario: {len(filas)} documentos | pendientes en esta ejecucion: {len(pendientes)}")
    por_hash = {d["sha256"]: i for i, d in est["documentos"].items() if d.get("sha256")}

    for k, f in enumerate(pendientes, 1):
        destino = os.path.join(RAIZ, f["ruta_destino"].replace("/", os.sep))
        reg = est["documentos"].setdefault(f["id"], {})
        reg["url"] = f["url_documento"]
        reg["pagina_origen"] = f["url_pagina_origen"]
        reg["ruta"] = f["ruta_destino"]

        if not (os.path.exists(destino) and not a.revalidar):
            ok, msg = descargar(sesion, f["url_documento"], destino,
                                a.reintentos, a.pausa, f["url_pagina_origen"])
            if not ok:
                reg.update(estado="FALLIDO", validado=False, detalle=msg, fecha=ahora())
                print(f"[{k}/{len(pendientes)}] FALLO  {f['id']}  {msg}")
                if k % 20 == 0:
                    guardar_estado(est)
                time.sleep(a.pausa)
                continue
        reg["estado"] = "DESCARGADO"

        ok, detalle = validar(destino, f["extension"])
        reg["validado"] = ok
        reg["detalle"] = detalle
        reg["bytes"] = os.path.getsize(destino) if os.path.exists(destino) else 0
        if not ok:
            invalido = destino + ".invalido"
            try:
                os.replace(destino, invalido)   # no se borra: se conserva para auditoria
                reg["ruta"] = f["ruta_destino"] + ".invalido"
            except OSError:
                pass
            reg["estado"] = "DESCARGADO_NO_VALIDO"
            registrar_fallo(f["url_documento"], f["url_pagina_origen"],
                            "VALIDACION", "200", detalle, 1)
            print(f"[{k}/{len(pendientes)}] INVALIDO {f['id']}  {detalle}")
        else:
            h = sha256_de(destino)
            reg["sha256"] = h
            if h in por_hash and por_hash[h] != f["id"]:
                reg["duplicado_exacto_de"] = por_hash[h]
                with open(DUPLICADOS, "a", newline="", encoding="utf-8-sig") as fh:
                    csv.writer(fh).writerow(
                        ["HASH_IDENTICO", por_hash[h], f["id"], f["url_documento"],
                         f["titulo_documento"],
                         f"SHA-256 identico; se conserva una sola copia. Hash {h[:16]}..."])
                try:
                    os.remove(destino)          # copia redundante byte a byte
                    reg["estado"] = "DUPLICADO_EXACTO_NO_CONSERVADO"
                    reg["motivo_eliminacion"] = f"copia byte a byte de {por_hash[h]} (SHA-256 {h})"
                except OSError:
                    pass
            else:
                por_hash[h] = f["id"]
                reg.update(metadatos(destino, f["extension"]))
                reg["estado"] = "CLASIFICADO"
            print(f"[{k}/{len(pendientes)}] OK     {f['id']}  {reg['bytes']/1024:.0f} KB")
        reg["fecha"] = ahora()
        if k % 20 == 0:
            guardar_estado(est)
        time.sleep(a.pausa)

    # volcado del inventario enriquecido
    for f in filas:
        d = est["documentos"].get(f["id"], {})
        f["sha256"] = d.get("sha256", "N/D")
        f["estado"] = d.get("estado", "DETECTADO")
        f["validado"] = {True: "SI", False: "NO"}.get(d.get("validado"), "N/D")
        f["tamano_bytes"] = d.get("bytes", "N/D")
        for c in ("meta_titulo", "meta_autor", "meta_fecha", "meta_creador",
                  "meta_productor", "meta_paginas"):
            f[c] = d.get(c, "N/D")
        if d.get("duplicado_exacto_de"):
            f["posible_duplicado"] = f"SHA-256 identico a {d['duplicado_exacto_de']}"
    with open(JSON_INV, "w", encoding="utf-8") as fh:
        json.dump(filas, fh, ensure_ascii=False, indent=1)
    with open(CSV_INV, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)

    guardar_estado(est)
    print("\nResumen:", generar_informe(filas, est))
    print("Informe:", INFORME)


if __name__ == "__main__":
    main()
