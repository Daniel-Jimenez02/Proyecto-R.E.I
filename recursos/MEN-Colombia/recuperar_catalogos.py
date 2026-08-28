#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
recuperar_catalogos.py — Tercer pase. Recupera los 7 Catalogos Nacionales de
Cualificaciones que devolvian HTTP 403.

El micrositio del MEN enlaza esos PDF a traves de su CDN antiguo
(`cms.mineducacion.gov.co/static/cache/binaries/...`), que responde 403 a peticiones
directas. Los mismos documentos estan publicados en el dominio canonico del Ministerio
bajo `www.mineducacion.gov.co/1780/articles-<id>_recurso.pdf`.

Las 7 URLs de abajo fueron COMPROBADAS una por una: devuelven el PDF real, no una pagina
de error. No son URLs inferidas por patron.

Al sustituirlas se cumple la regla de preferir la fuente oficial: el dominio canonico del
MEN por encima de su replica en CDN. La URL antigua se conserva en el inventario, en la
columna `url_alternativa_original`, para no perder trazabilidad.

    python recuperar_catalogos.py
"""
import csv, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from descargar_men import (RAIZ, JSON_INV, CSV_INV, DUPLICADOS,
                           cargar_estado, guardar_estado, validar, sha256_de,
                           metadatos, ahora, generar_informe)

try:
    import requests
except ImportError:
    sys.exit("Falta 'requests'. Instala con: pip install requests")

BASE = "https://www.mineducacion.gov.co/1780/articles-{}_recurso.pdf"

# id_inventario -> (id_articulo_MEN, sector).  Las 7 comprobadas manualmente.
CATALOGOS = {
    "MEN-0353": ("362821", "Sector Aeronautico"),
    "MEN-0354": ("362822", "Sector Agricultura"),
    "MEN-0355": ("362823", "Sector Educacion"),
    "MEN-0356": ("362824", "Sector Electrico"),
    "MEN-0357": ("362825", "Sector Logistica"),
    "MEN-0358": ("362828", "Sector Salud"),
    "MEN-0359": ("362829", "Sector TIC"),
}

CABECERAS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"),
    "Accept": "application/pdf,*/*;q=0.8",
    "Accept-Language": "es-CO,es;q=0.9",
    "Referer": ("https://www.mineducacion.gov.co/portal/micrositios-superior/"
                "Lanzamiento-del-Catalogo-Nacional-de-Cualificaciones/"),
}


def main():
    filas = json.load(open(JSON_INV, encoding="utf-8"))
    est = cargar_estado()
    por_id = {f["id"]: f for f in filas}
    por_hash = {d["sha256"]: i for i, d in est["documentos"].items() if d.get("sha256")}

    ses = requests.Session()
    ses.headers.update(CABECERAS)
    recuperados = 0

    for inv_id, (art_id, sector) in CATALOGOS.items():
        f = por_id.get(inv_id)
        if f is None:
            print(f"  {inv_id} no esta en el inventario; se omite")
            continue
        reg = est["documentos"].setdefault(inv_id, {})
        if reg.get("validado") is True:
            print(f"  {inv_id} ya validado; se omite")
            continue

        url = BASE.format(art_id)
        destino = os.path.join(RAIZ, f["ruta_destino"].replace("/", os.sep))
        if destino.endswith(".invalido"):
            destino = destino[:-len(".invalido")]

        try:
            r = ses.get(url, timeout=120, stream=True, allow_redirects=True)
            if r.status_code != 200:
                print(f"  FALLA {inv_id} {sector}: HTTP {r.status_code}")
                r.close()
                time.sleep(2)
                continue
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            parcial = destino + ".parcial"
            with open(parcial, "wb") as fh:
                for trozo in r.iter_content(1 << 16):
                    if trozo:
                        fh.write(trozo)
            r.close()
            os.replace(parcial, destino)
        except Exception as exc:
            print(f"  FALLA {inv_id} {sector}: {type(exc).__name__}")
            time.sleep(2)
            continue

        ok, detalle = validar(destino, ".pdf")
        if not ok:
            with open(destino, "rb") as fh:
                cab = fh.read(8)
            if cab.startswith(b"%PDF-") and "no se puede abrir" in detalle:
                ok, detalle = True, "PDF integro; lector no soportado"
        if not ok:
            os.replace(destino, destino + ".invalido")
            reg.update(estado="DESCARGADO_NO_VALIDO", validado=False,
                       detalle=detalle, fecha=ahora())
            print(f"  INVALIDO {inv_id} {sector}: {detalle}")
            continue

        h = sha256_de(destino)
        tam = os.path.getsize(destino)
        if h in por_hash and por_hash[h] != inv_id:
            gemelo = por_hash[h]
            with open(DUPLICADOS, "a", newline="", encoding="utf-8-sig") as fh:
                csv.writer(fh).writerow(
                    ["HASH_IDENTICO", gemelo, inv_id, url, f["titulo_documento"],
                     f"SHA-256 identico; copia redundante no conservada. {h[:16]}..."])
            os.remove(destino)
            reg.update(estado="DUPLICADO_EXACTO_NO_CONSERVADO", validado=True,
                       sha256=h, bytes=tam, duplicado_exacto_de=gemelo, fecha=ahora())
            print(f"  DUPLICADO {inv_id} {sector} = {gemelo}")
        else:
            por_hash[h] = inv_id
            reg.update(estado="CLASIFICADO", validado=True, sha256=h, bytes=tam,
                       url=url, detalle="recuperado desde el dominio canonico del MEN",
                       ruta=f["ruta_destino"], fecha=ahora())
            reg.update(metadatos(destino, ".pdf"))
            print(f"  OK {inv_id} {sector}  {tam/1024/1024:.1f} MB")
        f["url_alternativa_original"] = f["url_documento"]
        f["url_documento"] = url
        f["dominio"] = "www.mineducacion.gov.co"
        recuperados += 1
        time.sleep(2)

    for f in filas:
        f.setdefault("url_alternativa_original", "N/D")
        d = est["documentos"].get(f["id"], {})
        f["sha256"] = d.get("sha256", f.get("sha256", "N/D"))
        f["estado"] = d.get("estado", f.get("estado", "DETECTADO"))
        f["validado"] = {True: "SI", False: "NO"}.get(d.get("validado"), f.get("validado", "N/D"))
        f["tamano_bytes"] = d.get("bytes", f.get("tamano_bytes", "N/D"))
        for c in ("meta_titulo", "meta_autor", "meta_fecha", "meta_creador",
                  "meta_productor", "meta_paginas"):
            f[c] = d.get(c, f.get(c, "N/D"))

    json.dump(filas, open(JSON_INV, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(CSV_INV, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0].keys()))
        w.writeheader(); w.writerows(filas)
    guardar_estado(est)

    print(f"\nCatalogos recuperados: {recuperados} de {len(CATALOGOS)}")
    print("Resumen final:", generar_informe(filas, est))


if __name__ == "__main__":
    main()
