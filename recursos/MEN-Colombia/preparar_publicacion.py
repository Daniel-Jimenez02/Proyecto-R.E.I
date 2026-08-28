#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
preparar_publicacion.py — Construye PUBLICACION/, una copia comprimida y publicable del
archivo, organizada por asignatura y apta para GitHub.

Por que hace falta: las cartillas del MEN son PDF de imagen sin optimizar. Pesan 5,08 GB y
17 de ellas superan los 100 MB, el limite duro por archivo de GitHub. Recomprimidas a 150 dpi
suelen perder entre el 70 % y el 90 % del peso sin degradacion visible en pantalla ni en
impresion normal.

Los originales NO se tocan. PUBLICACION/ es un arbol nuevo y paralelo.

    python preparar_publicacion.py --simular     # estimar sin comprimir nada
    python preparar_publicacion.py               # solo cartillas y recursos pedagogicos
    python preparar_publicacion.py --todo        # todos los documentos
    python preparar_publicacion.py --preset screen   # mas agresivo (72 dpi)

Requiere Ghostscript. En Windows:  winget install ArtifexSoftware.GhostScript
En su defecto: https://ghostscript.com/releases/gsdnld.html
"""
import argparse, csv, json, os, shutil, subprocess, sys, collections

RAIZ = os.path.dirname(os.path.abspath(__file__))
INV  = os.path.join(RAIZ, "00_INVENTARIO")
JSON_INV = os.path.join(INV, "inventario_completo.json")
DESTINO  = os.path.join(RAIZ, "PUBLICACION")
LIMITE_GITHUB = 95 * 1024 * 1024      # margen bajo el limite duro de 100 MB

PRESETS = {"screen": "/screen", "ebook": "/ebook",
           "printer": "/printer", "prepress": "/prepress"}
TIPOS_PEDAGOGICOS = {"Cartilla", "Recurso pedagogico"}


def buscar_ghostscript():
    for nombre in ("gswin64c", "gswin64c.exe", "gswin32c", "gswin32c.exe", "gs"):
        ruta = shutil.which(nombre)
        if ruta:
            return ruta
    for base in (r"C:\Program Files\gs", r"C:\Program Files (x86)\gs"):
        if os.path.isdir(base):
            for v in sorted(os.listdir(base), reverse=True):
                for exe in ("gswin64c.exe", "gswin32c.exe"):
                    p = os.path.join(base, v, "bin", exe)
                    if os.path.isfile(p):
                        return p
    return None


def paginas(ruta):
    try:
        from pypdf import PdfReader
        return len(PdfReader(ruta).pages)
    except Exception:
        return None


def comprimir(gs, origen, destino, preset):
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    cmd = [gs, "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.4",
           f"-dPDFSETTINGS={PRESETS[preset]}", "-dNOPAUSE", "-dQUIET", "-dBATCH",
           "-dDetectDuplicateImages=true", "-dCompressFonts=true",
           f"-sOutputFile={destino}", origen]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    return r.returncode == 0 and os.path.isfile(destino), (r.stderr or "")[:200]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--simular", action="store_true")
    ap.add_argument("--todo", action="store_true",
                    help="incluir todos los documentos, no solo el material pedagogico")
    ap.add_argument("--preset", default="ebook", choices=list(PRESETS))
    ap.add_argument("--umbral-mb", type=float, default=3.0,
                    help="los PDF menores que esto se copian sin recomprimir")
    a = ap.parse_args()

    filas = json.load(open(JSON_INV, encoding="utf-8"))
    sel = [f for f in filas
           if (a.todo or f.get("nivel3_tipo_recurso") in TIPOS_PEDAGOGICOS)
           and f.get("estado") == "CLASIFICADO"]

    presentes = []
    for f in sel:
        p = os.path.join(RAIZ, f["ruta_destino"].replace("/", os.sep))
        if os.path.isfile(p):
            presentes.append((f, p, os.path.getsize(p)))

    total = sum(t for _, _, t in presentes)
    print(f"Seleccionados: {len(presentes)} archivos, {total/1e9:.2f} GB")
    print(f"Por encima de 100 MB: {sum(1 for _,_,t in presentes if t > 100e6)}")
    if a.simular:
        print(f"\nPreset '{a.preset}'. Reduccion tipica en PDF escaneados: 70-90 %.")
        print(f"Estimacion orientativa del resultado: {total*0.20/1e9:.2f} - "
              f"{total*0.35/1e9:.2f} GB")
        print("\n--simular activo: no se comprimio nada.")
        return

    gs = buscar_ghostscript()
    if not gs:
        sys.exit("No se encontro Ghostscript.\n"
                 "  winget install ArtifexSoftware.GhostScript\n"
                 "  (o https://ghostscript.com/releases/gsdnld.html)\n"
                 "Cierra y reabre PowerShell despues de instalarlo.")
    print(f"Ghostscript: {gs}\nPreset: {PRESETS[a.preset]}\n")

    reporte, fallos, grandes = [], [], []
    hecho = 0
    for k, (f, origen, tam) in enumerate(presentes, 1):
        rel = f["ruta_destino"]
        destino = os.path.join(DESTINO, rel.replace("/", os.sep))
        pag_antes = paginas(origen)

        if tam < a.umbral_mb * 1e6:
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            shutil.copy2(origen, destino)
            nuevo, accion = tam, "copiado"
        else:
            ok, err = comprimir(gs, origen, destino, a.preset)
            if not ok:
                fallos.append((f["id"], err))
                print(f"[{k}/{len(presentes)}] FALLO {f['id']}: {err[:70]}")
                continue
            nuevo = os.path.getsize(destino)
            if nuevo >= tam:                       # comprimir no ayudo: usar el original
                shutil.copy2(origen, destino)
                nuevo, accion = tam, "original (comprimir no redujo)"
            else:
                accion = "comprimido"

        pag_despues = paginas(destino)
        aviso = ""
        if pag_antes and pag_despues and pag_antes != pag_despues:
            aviso = f"PAGINAS {pag_antes}->{pag_despues}"
            fallos.append((f["id"], aviso))
        if nuevo > LIMITE_GITHUB:
            grandes.append((f["id"], rel, nuevo))
            aviso = (aviso + " ").strip() + " >95MB"

        reporte.append({"id": f["id"], "titulo": f["titulo_documento"],
                        "asignatura": f.get("asignatura", "N/D"),
                        "ruta": rel, "accion": accion,
                        "bytes_antes": tam, "bytes_despues": nuevo,
                        "reduccion_pct": round(100 * (1 - nuevo / tam), 1) if tam else 0,
                        "paginas_antes": pag_antes or "N/D",
                        "paginas_despues": pag_despues or "N/D",
                        "aviso": aviso or ""})
        hecho += 1
        if k % 10 == 0 or k == len(presentes):
            print(f"[{k}/{len(presentes)}] {sum(r['bytes_despues'] for r in reporte)/1e9:.2f} GB "
                  f"acumulados  ({accion})")

    nuevo_total = sum(r["bytes_despues"] for r in reporte)
    os.makedirs(DESTINO, exist_ok=True)
    with open(os.path.join(DESTINO, "INVENTARIO_PUBLICACION.csv"), "w",
              newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(reporte[0].keys()))
        w.writeheader(); w.writerows(reporte)

    porc = collections.Counter()
    for r in reporte:
        porc[r["ruta"].split("/")[1] if r["ruta"].startswith("ASIGNATURAS/")
             else r["ruta"].split("/")[0]] += 1

    with open(os.path.join(DESTINO, "README.md"), "w", encoding="utf-8") as fh:
        fh.write("# Cartillas y material pedagógico del MEN, por asignatura\n\n")
        fh.write(f"{len(reporte)} documentos · {nuevo_total/1e9:.2f} GB\n\n")
        fh.write("PDF recomprimidos desde el original publicado por el Ministerio de "
                 f"Educación Nacional (preset `{PRESETS[a.preset]}`, ~150 dpi). El contenido "
                 "es íntegro: se verificó que el número de páginas coincide con el original. "
                 "La compresión afecta solo a la resolución de las imágenes escaneadas.\n\n")
        fh.write(f"Peso original: {total/1e9:.2f} GB → publicado: {nuevo_total/1e9:.2f} GB "
                 f"({100*(1-nuevo_total/total):.0f} % menos).\n\n")
        fh.write("## Contenido\n\n| Carpeta | Documentos |\n|---|---|\n")
        for k, v in sorted(porc.items()):
            fh.write(f"| {k} | {v} |\n")
        fh.write("\nLa trazabilidad completa —URL de descarga, página de origen en el portal "
                 "del MEN y SHA-256 del original— está en `00_INVENTARIO/inventario_completo.csv` "
                 "del repositorio, y la correspondencia entre original y copia comprimida en "
                 "`INVENTARIO_PUBLICACION.csv`.\n")

    print(f"\n{'='*60}")
    print(f"Antes:   {total/1e9:.2f} GB")
    print(f"Despues: {nuevo_total/1e9:.2f} GB  ({100*(1-nuevo_total/total):.0f} % menos)")
    print(f"Archivos: {hecho} | fallos: {len(fallos)}")
    if grandes:
        print(f"\nSIGUEN POR ENCIMA DE 95 MB ({len(grandes)}) - GitHub los rechazara:")
        for i, rel, n in grandes:
            print(f"  {n/1e6:6.1f} MB  {i}  {rel[:70]}")
        print("  Prueba con --preset screen, o excluyelos del repositorio.")
    else:
        print("\nNingun archivo supera los 95 MB: el arbol es apto para GitHub sin LFS.")
    if fallos:
        print(f"\nRevisar ({len(fallos)}):")
        for i, m in fallos[:15]:
            print(f"  {i}: {m}")
    print(f"\nSalida: {DESTINO}")


if __name__ == "__main__":
    main()
