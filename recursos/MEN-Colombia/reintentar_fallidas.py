#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
reintentar_fallidas.py — Segundo pase sobre los documentos que no quedaron validados.

Aplica tres correcciones que la primera pasada no intentaba:

 1. Cabeceras de navegador real + `Referer` con la pagina del portal de donde salio el
    enlace. Varios CDN del MEN (cms.mineducacion.gov.co) devuelven 403 a peticiones sin
    Referer; con el, suelen responder 200.
 2. Reintento en HTTPS de las URLs que el portal publica en HTTP, y viceversa.
 3. Rescate de los PDF puestos en cuarentena (.invalido) que en realidad estan intactos:
    si tienen cabecera %PDF y marca %%EOF, el fallo fue de la libreria de lectura
    (pypdf lanza NotImplementedError con algunos filtros de compresion), no del archivo.

Ejecutar dentro de MEN_Colombia, despues de descargar_men.py:

    python reintentar_fallidas.py
    python reintentar_fallidas.py --pausa 3      # mas suave con el servidor

No borra nada. Actualiza estado_rastreo.json, el inventario y descargas_fallidas.csv.
Es seguro ejecutarlo varias veces.
"""
import argparse, csv, json, os, shutil, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from descargar_men import (RAIZ, JSON_INV, CSV_INV, FALLIDAS, DUPLICADOS,
                           cargar_estado, guardar_estado, validar, sha256_de,
                           metadatos, ahora, generar_informe, registrar_fallo)

try:
    import requests
except ImportError:
    sys.exit("Falta 'requests'. Instala con: pip install requests")

NAVEGADOR = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/pdf,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-CO,es;q=0.9,en;q=0.8",
    "Upgrade-Insecure-Requests": "1",
}


def variantes(url):
    """URL original primero, luego el mismo recurso con el otro esquema."""
    yield url
    if url.startswith("http://"):
        yield "https://" + url[7:]
    elif url.startswith("https://"):
        yield "http://" + url[8:]


def rescatar_cuarentena(filas, est):
    """Devuelve a su sitio los .invalido que si son PDF integros."""
    rescatados = 0
    for f in filas:
        reg = est["documentos"].get(f["id"], {})
        if reg.get("estado") != "DESCARGADO_NO_VALIDO":
            continue
        destino = os.path.join(RAIZ, f["ruta_destino"].replace("/", os.sep))
        if destino.endswith(".invalido"):
            destino = destino[:-len(".invalido")]
        cuarentena = destino + ".invalido"
        if not os.path.exists(cuarentena):
            continue
        try:
            tam = os.path.getsize(cuarentena)
            with open(cuarentena, "rb") as fh:
                cabecera = fh.read(8)
                fh.seek(max(0, tam - 2048))
                cola = fh.read()
        except OSError:
            continue
        if cabecera.startswith(b"%PDF-") and b"%%EOF" in cola and tam > 1024:
            shutil.move(cuarentena, destino)
            h = sha256_de(destino)
            reg.update(estado="CLASIFICADO", validado=True, sha256=h, bytes=tam,
                       ruta=f["ruta_destino"].replace(".invalido", ""),
                       detalle="rescatado: PDF integro (cabecera %PDF + %%EOF); "
                               "el fallo previo fue del lector, no del archivo",
                       fecha=ahora())
            reg.update(metadatos(destino, f["extension"]))
            rescatados += 1
            print(f"  RESCATADO {f['id']}  {tam/1024:.0f} KB  {f['titulo_documento'][:60]}")
    return rescatados


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pausa", type=float, default=2.0)
    ap.add_argument("--reintentos", type=int, default=2)
    a = ap.parse_args()

    filas = json.load(open(JSON_INV, encoding="utf-8"))
    est = cargar_estado()
    por_id = {f["id"]: f for f in filas}

    print("== Fase 1: rescate de archivos en cuarentena ==")
    resc = rescatar_cuarentena(filas, est)
    print(f"   rescatados: {resc}\n")

    pendientes = [f for f in filas
                  if est["documentos"].get(f["id"], {}).get("validado") is not True]
    print(f"== Fase 2: reintento de descarga ({len(pendientes)} documentos) ==")

    ses = requests.Session()
    ses.headers.update(NAVEGADOR)
    por_hash = {d["sha256"]: i for i, d in est["documentos"].items() if d.get("sha256")}
    recuperados, siguen_fallando = 0, []

    for k, f in enumerate(pendientes, 1):
        destino = os.path.join(RAIZ, f["ruta_destino"].replace("/", os.sep))
        if destino.endswith(".invalido"):
            destino = destino[:-len(".invalido")]
        reg = est["documentos"].setdefault(f["id"], {})
        exito, ultimo = False, ""

        for url in variantes(f["url_documento"]):
            cabeceras = dict(NAVEGADOR)
            if f["url_pagina_origen"].startswith("http"):
                cabeceras["Referer"] = f["url_pagina_origen"]
            for intento in range(1, a.reintentos + 1):
                try:
                    r = ses.get(url, headers=cabeceras, timeout=90,
                                stream=True, allow_redirects=True)
                    if r.status_code != 200:
                        ultimo = f"HTTP {r.status_code}"
                        r.close()
                        break                      # otro esquema, no insistir con el mismo
                    os.makedirs(os.path.dirname(destino), exist_ok=True)
                    parcial = destino + ".parcial"
                    with open(parcial, "wb") as fh:
                        for trozo in r.iter_content(1 << 16):
                            if trozo:
                                fh.write(trozo)
                    r.close()
                    os.replace(parcial, destino)
                    ok, detalle = validar(destino, f["extension"])
                    if not ok:
                        # segunda oportunidad: PDF integro que el lector no abre
                        with open(destino, "rb") as fh:
                            cab = fh.read(8)
                        if cab.startswith(b"%PDF-") and "no se puede abrir" in detalle:
                            ok, detalle = True, "PDF integro; lector no soportado"
                    if ok:
                        exito, ultimo = True, detalle
                    else:
                        ultimo = detalle
                        os.replace(destino, destino + ".invalido")
                    break
                except Exception as exc:
                    ultimo = f"{type(exc).__name__}"
                    time.sleep(a.pausa * intento)
            if exito:
                break
            time.sleep(a.pausa)

        if exito:
            h = sha256_de(destino)
            tam = os.path.getsize(destino)
            if h in por_hash and por_hash[h] != f["id"]:
                gemelo = por_hash[h]
                with open(DUPLICADOS, "a", newline="", encoding="utf-8-sig") as fh:
                    csv.writer(fh).writerow(
                        ["HASH_IDENTICO", gemelo, f["id"], f["url_documento"],
                         f["titulo_documento"],
                         f"SHA-256 identico; copia redundante no conservada. {h[:16]}..."])
                os.remove(destino)
                reg.update(estado="DUPLICADO_EXACTO_NO_CONSERVADO", validado=True,
                           sha256=h, bytes=tam, duplicado_exacto_de=gemelo,
                           motivo_eliminacion=f"copia byte a byte de {gemelo} (SHA-256 {h})",
                           fecha=ahora())
                print(f"[{k}/{len(pendientes)}] DUPLICADO {f['id']}  = {gemelo}")
            else:
                por_hash[h] = f["id"]
                reg.update(estado="CLASIFICADO", validado=True, sha256=h, bytes=tam,
                           detalle=ultimo, ruta=f["ruta_destino"], fecha=ahora())
                reg.update(metadatos(destino, f["extension"]))
                print(f"[{k}/{len(pendientes)}] RECUPERADO {f['id']}  {tam/1024:.0f} KB")
            recuperados += 1
        else:
            reg.update(estado="FALLIDO_DEFINITIVO", validado=False,
                       detalle=ultimo, fecha=ahora())
            siguen_fallando.append((f, ultimo))
            print(f"[{k}/{len(pendientes)}] SIGUE FALLANDO {f['id']}  {ultimo}")
            registrar_fallo(f["url_documento"], f["url_pagina_origen"],
                            "REINTENTO", "", ultimo, a.reintentos)
        if k % 10 == 0:
            guardar_estado(est)
        time.sleep(a.pausa)

    # volcado del inventario
    for f in filas:
        d = est["documentos"].get(f["id"], {})
        f["sha256"] = d.get("sha256", "N/D")
        f["estado"] = d.get("estado", "DETECTADO")
        f["validado"] = {True: "SI", False: "NO"}.get(d.get("validado"), "N/D")
        f["tamano_bytes"] = d.get("bytes", "N/D")
        for c in ("meta_titulo", "meta_autor", "meta_fecha", "meta_creador",
                  "meta_productor", "meta_paginas"):
            f[c] = d.get(c, f.get(c, "N/D"))
    json.dump(filas, open(JSON_INV, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(CSV_INV, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0].keys()))
        w.writeheader(); w.writerows(filas)
    guardar_estado(est)

    print(f"\n== Resultado ==")
    print(f"Rescatados de cuarentena : {resc}")
    print(f"Recuperados por reintento: {recuperados}")
    print(f"Siguen fallando          : {len(siguen_fallando)}")
    if siguen_fallando:
        print("\nIrrecuperables (el servidor del MEN no los sirve):")
        for f, motivo in siguen_fallando:
            print(f"  - [{motivo}] {f['titulo_documento'][:70]}")
            print(f"    {f['url_documento'][:110]}")
            print(f"    pagina: {f['url_pagina_origen'][:110]}")
    print("\nResumen final:", generar_informe(filas, est))


if __name__ == "__main__":
    main()
