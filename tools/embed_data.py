#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
embed_data.py - embed a Copernicus DEM (.asc) and XGM2019e grids into GeoDataManager.html

Put this file in the same folder as:
    GeoDataManager.html
    your DEM            (Arc ASCII Grid, e.g. COP30_AOI24KM.asc)
    your XGM grids      (the ICGEM .zip, e.g. XGM2019e_2159.zip, or a folder of .txt files)

Run:   python embed_data.py          -> opens a window with a RUN button
       python embed_data.py --run    -> no window, uses the files found in this folder

What RUN does
    1. If the HTML holds no embedded data yet, keeps a clean copy as GeoDataManager.original.html
       (replaced each time you run it on a clean HTML; untouched once data has been embedded).
    2. Patches GeoDataManager.html so it can read embedded data (done once; safe to repeat).
    3. Compresses the DEM and all XGM grids (gzip) and stores them inside the HTML.
    4. Reads the result back and checks it.

After that, open GeoDataManager.html and press Calculate with the file fields left empty.
Files selected in the page still override the embedded ones.
Running the tool again replaces the embedded data.
"""
import argparse
import base64
import datetime
import gzip
import hashlib
import html as htmllib
import json
import os
import queue
import re
import shutil
import sys
import threading
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
HTML_NAME = "GeoDataManager.html"
BACKUP_NAME = "GeoDataManager.original.html"
BEGIN = "<!--EMBED-DATA-BEGIN-->"
END = "<!--EMBED-DATA-END-->"
JS_MARK = "/*embed-loader*/"

# ----------------------------------------------------------------------------------------
# JavaScript that is added to the page (once)
# ----------------------------------------------------------------------------------------
JS_LOADER = JS_MARK + r"""let _emb;
function loadEmbedded(){if(_emb)return _emb;const e=document.getElementById('emb');if(!e||!e.textContent.trim())return Promise.resolve(null);
_emb=(async()=>{if(typeof DecompressionStream==='undefined')throw Error("This browser cannot unpack the embedded data. Select the files manually or use a current Chrome, Edge, Firefox or Safari.");
const bin=atob(e.textContent.trim()),u=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)u[i]=bin.charCodeAt(i);
const txt=await new Response(new Blob([u]).stream().pipeThrough(new DecompressionStream('gzip'))).text(),J=JSON.parse(txt);
return{dem:J.dem.text,dn:J.dem.name,xt:J.xgm}})();return _emb}
{const e=document.getElementById('emb');if(e)$('st').textContent="Embedded data: "+e.dataset.dem+" and "+e.dataset.xgm+" XGM grids. Leave the file fields empty to use it, or select files to override it."}
"""

PATCHES = [
    (
        r'''if(!$('fd').files[0]||!$('fx').files.length)throw Error("Select a DEM file and XGM grid files first.");''',
        r'''let E=null;try{E=await loadEmbedded()}catch(err){if(!$('fd').files[0]||!$('fx').files.length)throw err}if(!E&&(!$('fd').files[0]||!$('fx').files.length))throw Error("Select a DEM file and XGM grid files first.");''',
    ),
    (
        r'''const dem=await $('fd').files[0].text(),xt=await rd($('fx').files);''',
        r'''const dem=$('fd').files[0]?await $('fd').files[0].text():E.dem,xt=$('fx').files.length?await rd($('fx').files):E.xt,dn=$('fd').files[0]?$('fd').files[0].name:E.dn;''',
    ),
    (
        r'''show(compute(dem,xt,LAT,LON,RD,$('fd').files[0].name).S)''',
        r'''show(compute(dem,xt,LAT,LON,RD,dn).S)''',
    ),
    (
        r'''$('go').onclick=async()=>{''',
        JS_LOADER + r'''$('go').onclick=async()=>{''',
    ),
]


# ----------------------------------------------------------------------------------------
# Reading and checking the data
# ----------------------------------------------------------------------------------------
def parse_dem_header(text):
    head = {}
    lines = text.split("\n")
    body_start = 0
    for i, line in enumerate(lines):
        p = line.split()
        if not p:
            continue
        if len(p) >= 2 and re.match(r"^[A-Za-z_]+$", p[0]):
            try:
                head[p[0].lower()] = float(p[1])
            except ValueError:
                raise ValueError("Unreadable DEM header line: " + line.strip())
            body_start = i + 1
            continue
        body_start = i
        break
    return head, lines, body_start


def round_token(tok, decimals):
    s = "%.*f" % (decimals, float(tok))
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def read_dem(path, round_dem, log):
    text = Path(path).read_text(encoding="utf-8-sig")
    head, lines, i0 = parse_dem_header(text)
    for k in ("ncols", "nrows", "cellsize"):
        if k not in head:
            raise ValueError("DEM header has no '%s'." % k)
    if "xllcorner" not in head or "yllcorner" not in head:
        raise ValueError("DEM header must use xllcorner/yllcorner (the page does not read xllcenter/yllcenter).")
    nc, nr = int(head["ncols"]), int(head["nrows"])
    body = "\n".join(lines[i0:])
    tokens = body.split()
    if len(tokens) != nc * nr:
        raise ValueError("DEM has %d values; header says %d x %d = %d." % (len(tokens), nc, nr, nc * nr))
    nodata = head.get("nodata_value", -9999.0)
    bad = sum(1 for t in tokens if float(t) == nodata)
    log("DEM  %s: %d x %d cells, cellsize %.10g deg, %d no-data cells" % (Path(path).name, nc, nr, head["cellsize"], bad))
    if round_dem:
        log("DEM  rounding heights to 0.001 m ...")
        out_lines = lines[:i0]
        for line in lines[i0:]:
            if line.strip():
                out_lines.append(" ".join(round_token(t, 3) for t in line.split()))
        text = "\n".join(out_lines) + "\n"
    ext = {
        "lon": (head["xllcorner"] + 0.5 * head["cellsize"], head["xllcorner"] + (nc - 0.5) * head["cellsize"]),
        "lat": (head["yllcorner"] + 0.5 * head["cellsize"], head["yllcorner"] + (nr - 0.5) * head["cellsize"]),
    }
    return {"name": Path(path).name, "text": text}, ext


def header_of(text):
    h = {}
    for line in text.split("\n"):
        if "end_of_head" in line:
            return h
        m = re.match(r"^\s*(\w+)\s+(.*)$", line)
        if m and m.group(1) not in h:
            h[m.group(1)] = m.group(2).strip()
        if len(h) > 80:
            break
    return None


def read_xgm(src, log):
    src = Path(src)
    raw = {}
    if src.is_dir():
        for f in sorted(src.rglob("*.txt")):
            raw[f.name] = f.read_text(encoding="utf-8-sig")
    elif src.suffix.lower() == ".zip":
        with zipfile.ZipFile(src) as z:
            for n in sorted(z.namelist()):
                if n.lower().endswith(".txt") and not n.endswith("/"):
                    raw[Path(n).name] = z.read(n).decode("utf-8-sig")
    elif src.suffix.lower() == ".txt":
        raw[src.name] = src.read_text(encoding="utf-8-sig")
    else:
        raise ValueError("XGM source must be a .zip, a .txt or a folder.")
    grids, boxes, seen = {}, [], {}
    for name, text in raw.items():
        h = header_of(text)
        if not h or "functional" not in h:
            log("XGM  skipped (not an ICGEM grid): " + name)
            continue
        fn = h["functional"].split()[0]
        if fn in seen:
            log("XGM  skipped duplicate functional %s: %s (already have %s)" % (fn, name, seen[fn]))
            continue
        seen[fn] = name
        grids[name] = text
        try:
            boxes.append((float(h["latlimit_south"]), float(h["latlimit_north"]),
                          float(h["longlimit_west"]), float(h["longlimit_east"])))
        except (KeyError, ValueError):
            pass
    if not grids:
        raise ValueError("No ICGEM grid files found in " + str(src))
    log("XGM  %d grids: %s" % (len(grids), ", ".join(sorted(seen))))
    return grids, boxes


def check_overlap(ext, boxes, log):
    if not boxes:
        return
    s = max(b[0] for b in boxes)
    n = min(b[1] for b in boxes)
    w = max(b[2] for b in boxes)
    e = min(b[3] for b in boxes)
    log("XGM  common extent: lat %.4f..%.4f, lon %.4f..%.4f" % (s, n, w, e))
    inside = ext["lat"][0] >= s and ext["lat"][1] <= n and ext["lon"][0] >= w and ext["lon"][1] <= e
    if not inside:
        log("WARNING: the DEM is not fully inside the XGM grids. Points near the DEM edge may return N/A.")


# ----------------------------------------------------------------------------------------
# Patching the HTML
# ----------------------------------------------------------------------------------------
def apply_patches(html, log):
    if JS_MARK in html:
        log("HTML page code already patched.")
        return html
    for i, (old, new) in enumerate(PATCHES, 1):
        n = html.count(old)
        if n != 1:
            raise ValueError("Cannot patch the HTML: code anchor %d found %d times (expected 1). "
                             "The HTML differs from the version this tool was written for." % (i, n))
        html = html.replace(old, new)
    log("HTML page code patched (embedded data loader added).")
    return html


def make_block(b64, dem_name, n_xgm):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    return (BEGIN + '<script id="emb" type="text/plain" data-dem="%s" data-xgm="%d" data-built="%s">'
            % (htmllib.escape(dem_name, quote=True), n_xgm, stamp) + b64 + "</script>" + END)


def put_block(html, block):
    pat = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.S)
    if pat.search(html):
        return pat.sub(lambda m: block, html, count=1), True
    if html.count("</main>") != 1:
        raise ValueError("Cannot place the data: '</main>' not found exactly once in the HTML.")
    return html.replace("</main>", "</main>" + block, 1), False


def embed(html_path, dem_path, xgm_path, round_dem, log, backup=True):
    html_path = Path(html_path)
    raw = html_path.read_bytes()
    html = raw.decode("utf-8")

    dem, ext = read_dem(dem_path, round_dem, log)
    grids, boxes = read_xgm(xgm_path, log)
    check_overlap(ext, boxes, log)

    html = apply_patches(html, log)

    payload = {"dem": dem, "xgm": grids}
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    gz = gzip.compress(data, compresslevel=9, mtime=0)
    b64 = base64.b64encode(gz).decode("ascii")
    log("DATA %.1f MB text -> %.1f MB gzip -> %.1f MB base64" % (len(data) / 1e6, len(gz) / 1e6, len(b64) / 1e6))

    html, replaced = put_block(html, make_block(b64, dem["name"], len(grids)))

    if backup and BEGIN not in raw.decode("utf-8"):
        # the file is still clean (no embedded data yet): keep a copy of exactly this version
        copy = html_path.with_name(BACKUP_NAME)
        shutil.copyfile(html_path, copy)
        log("Clean copy saved: " + copy.name)

    tmp = html_path.with_name(html_path.name + ".tmp")
    tmp.write_bytes(html.encode("utf-8"))
    os.replace(str(tmp), str(html_path))
    log("%s %s (%.1f MB)" % (html_path.name, "updated, old data replaced" if replaced else "updated", html_path.stat().st_size / 1e6))

    # read back and verify
    out = html_path.read_text(encoding="utf-8")
    m = re.search(re.escape(BEGIN) + r'<script id="emb"[^>]*>(.*?)</script>' + re.escape(END), out, re.S)
    if not m or out.count(BEGIN) != 1:
        raise RuntimeError("Check failed: embedded block not found exactly once.")
    back = json.loads(gzip.decompress(base64.b64decode(m.group(1))).decode("utf-8"))
    same_dem = hashlib.sha256(back["dem"]["text"].encode()).hexdigest() == hashlib.sha256(dem["text"].encode()).hexdigest()
    same_xgm = back["xgm"].keys() == grids.keys() and all(back["xgm"][k] == grids[k] for k in grids)
    if not (same_dem and same_xgm):
        raise RuntimeError("Check failed: data read back differs from the data written.")
    log("CHECK read back OK: DEM %s and %d XGM grids are identical to the sources." % (dem["name"], len(grids)))
    log("DONE  Open %s and press Calculate with the file fields empty." % html_path.name)


# ----------------------------------------------------------------------------------------
# Finding files in this folder
# ----------------------------------------------------------------------------------------
def autodetect():
    html = next((p for p in (HERE / HTML_NAME, HERE / "index.html") if p.exists()), HERE / HTML_NAME)
    dems = sorted(HERE.glob("*.asc"), key=lambda p: p.stat().st_mtime, reverse=True)
    xgm = None
    zips = sorted([p for p in HERE.glob("*.zip") if "xgm" in p.name.lower()], key=lambda p: p.stat().st_mtime, reverse=True)
    if zips:
        xgm = zips[0]
    else:
        for d in sorted(p for p in HERE.iterdir() if p.is_dir()):
            if any(d.glob("*XGM*.txt")):
                xgm = d
                break
    return (html if html.exists() else None), (dems[0] if dems else None), xgm


# ----------------------------------------------------------------------------------------
# Window with RUN button
# ----------------------------------------------------------------------------------------
def run_gui():
    import tkinter as tk
    from tkinter import filedialog, ttk

    html, dem, xgm = autodetect()
    root = tk.Tk()
    root.title("GeoDataManager - embed data")
    root.geometry("820x520")
    v_html = tk.StringVar(value=str(html or ""))
    v_dem = tk.StringVar(value=str(dem or ""))
    v_xgm = tk.StringVar(value=str(xgm or ""))
    v_round = tk.BooleanVar(value=False)
    q = queue.Queue()

    frm = ttk.Frame(root, padding=10)
    frm.pack(fill="both", expand=True)
    frm.columnconfigure(1, weight=1)

    def row(r, label, var, buttons):
        ttk.Label(frm, text=label).grid(row=r, column=0, sticky="w", pady=3)
        ttk.Entry(frm, textvariable=var).grid(row=r, column=1, sticky="ew", padx=6)
        col = 2
        for text, cmd in buttons:
            ttk.Button(frm, text=text, command=cmd).grid(row=r, column=col, padx=2)
            col += 1

    def pick_html():
        p = filedialog.askopenfilename(initialdir=str(HERE), title="GeoDataManager.html", filetypes=[("HTML", "*.html")])
        if p:
            v_html.set(p)

    def pick_dem():
        p = filedialog.askopenfilename(initialdir=str(HERE), title="DEM (.asc)", filetypes=[("Arc ASCII Grid", "*.asc"), ("All", "*.*")])
        if p:
            v_dem.set(p)

    def pick_xgm_file():
        p = filedialog.askopenfilename(initialdir=str(HERE), title="XGM grids (.zip or .txt)", filetypes=[("ZIP or TXT", "*.zip *.txt"), ("All", "*.*")])
        if p:
            v_xgm.set(p)

    def pick_xgm_dir():
        p = filedialog.askdirectory(initialdir=str(HERE), title="Folder with XGM .txt files")
        if p:
            v_xgm.set(p)

    row(0, "HTML", v_html, [("Browse", pick_html)])
    row(1, "DEM (.asc)", v_dem, [("Browse", pick_dem)])
    row(2, "XGM grids", v_xgm, [("ZIP / TXT", pick_xgm_file), ("Folder", pick_xgm_dir)])
    ttk.Checkbutton(frm, text="Round DEM heights to 0.001 m (smaller file; default keeps every digit)", variable=v_round).grid(row=3, column=1, sticky="w", pady=4)

    btn = ttk.Button(frm, text="RUN")
    btn.grid(row=4, column=1, sticky="w", pady=6)
    bar = ttk.Progressbar(frm, mode="indeterminate")
    bar.grid(row=4, column=1, sticky="e", padx=6)
    box = tk.Text(frm, height=18, wrap="word", state="disabled")
    box.grid(row=5, column=0, columnspan=4, sticky="nsew", pady=6)
    frm.rowconfigure(5, weight=1)

    def write(msg):
        box.configure(state="normal")
        box.insert("end", msg + "\n")
        box.see("end")
        box.configure(state="disabled")

    def pump():
        try:
            while True:
                kind, msg = q.get_nowait()
                if kind == "log":
                    write(msg)
                elif kind == "end":
                    bar.stop()
                    btn.configure(state="normal")
        except queue.Empty:
            pass
        root.after(100, pump)

    def work(h, d, x, rnd):
        try:
            embed(h, d, x, rnd, lambda m: q.put(("log", m)))
        except Exception as e:  # shown in the window, nothing is written on failure
            q.put(("log", "ERROR: %s" % e))
        q.put(("end", ""))

    def on_run():
        h, d, x = v_html.get().strip(), v_dem.get().strip(), v_xgm.get().strip()
        miss = [n for n, p in (("HTML", h), ("DEM", d), ("XGM", x)) if not p or not Path(p).exists()]
        if miss:
            write("ERROR: file not found: " + ", ".join(miss))
            return
        btn.configure(state="disabled")
        bar.start(12)
        write("---- RUN ----")
        threading.Thread(target=work, args=(h, d, x, v_round.get()), daemon=True).start()

    btn.configure(command=on_run)
    if not (html and dem and xgm):
        write("Some files were not found in this folder. Fill in the paths above, then press RUN.")
    else:
        write("Found in this folder: %s, %s, %s. Press RUN." % (html.name, dem.name, xgm.name))
    pump()
    root.mainloop()


# ----------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Embed DEM and XGM2019e grids into GeoDataManager.html")
    ap.add_argument("--run", action="store_true", help="no window; use the files found in this folder")
    ap.add_argument("--html")
    ap.add_argument("--dem")
    ap.add_argument("--xgm", help=".zip, .txt or folder")
    ap.add_argument("--round", action="store_true", help="round DEM heights to 0.001 m")
    ap.add_argument("--no-backup", action="store_true", help="do not write GeoDataManager.original.html")
    a = ap.parse_args()

    headless = a.run or a.html or a.dem or a.xgm
    if not headless:
        try:
            import tkinter  # noqa: F401
        except ImportError:
            print("tkinter is not installed; running without a window.")
            headless = True
    if not headless:
        run_gui()
        return 0

    h0, d0, x0 = autodetect()
    h = a.html or h0
    d = a.dem or d0
    x = a.xgm or x0
    for name, p in (("HTML", h), ("DEM (.asc)", d), ("XGM (.zip/.txt/folder)", x)):
        if not p or not Path(p).exists():
            print("ERROR: %s not found. Use --html / --dem / --xgm or put the files next to this script." % name)
            return 2
    try:
        embed(h, d, x, a.round, print, backup=not a.no_backup)
    except Exception as e:
        print("ERROR:", e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
