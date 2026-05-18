"""
DiskSpy - Disk Space Analyzer
Save this file anywhere, then run:  python diskspy.py
No extra installs needed — uses only built-in Python libraries.
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import time


# ── Colors ────────────────────────────────────────────────────────────────────
BG          = "#0d1117"
PANEL       = "#161b22"
CARD        = "#21262d"
BORDER      = "#30363d"
ACCENT      = "#58a6ff"
GREEN       = "#3fb950"
YELLOW      = "#d29922"
RED         = "#f85149"
TEXT        = "#e6edf3"
MUTED       = "#8b949e"
DIM         = "#484f58"


def fmt_bytes(b):
    for u in ["B","KB","MB","GB","TB"]:
        if b < 1024: return f"{b:.1f} {u}"
        b /= 1024
    return f"{b:.1f} TB"


def tag_for_size(b):
    gb = b / 1024**3
    mb = b / 1024**2
    if gb >= 5:   return "red"
    if gb >= 1:   return "yellow"
    if mb >= 100: return "blue"
    return "normal"


def folder_size(path, stop_ev):
    total = 0
    try:
        for e in os.scandir(path):
            if stop_ev.is_set(): return 0
            try:
                if e.is_file(follow_symlinks=False):
                    total += e.stat(follow_symlinks=False).st_size
                elif e.is_dir(follow_symlinks=False):
                    total += folder_size(e.path, stop_ev)
            except: pass
    except: pass
    return total


def scan_path(path, stop_ev, on_progress):
    items = []
    try:
        entries = list(os.scandir(path))
    except: return []

    for e in entries:
        if stop_ev.is_set(): break
        try:
            is_dir = e.is_dir(follow_symlinks=False)
            if is_dir:
                on_progress(e.path)
                size = folder_size(e.path, stop_ev)
            else:
                size = e.stat(follow_symlinks=False).st_size
            items.append({"name": e.name, "path": e.path,
                          "size": size, "is_dir": is_dir})
        except: pass

    items.sort(key=lambda x: x["size"], reverse=True)
    return items


# ── App ───────────────────────────────────────────────────────────────────────
class DiskSpy:
    def __init__(self, root):
        self.root = root
        self.root.title("DiskSpy — Disk Space Analyzer")
        self.root.geometry("950x650")
        self.root.configure(bg=BG)
        self.root.minsize(700, 480)

        self.stop_ev  = threading.Event()
        self.results  = []
        self.history  = []
        self.cur_path = r"C:\\" if sys.platform == "win32" else "/"

        self._build()
        self._apply_styles()

    def _build(self):
        # ── Header ──
        hdr = tk.Frame(self.root, bg=PANEL, height=52)
        hdr.pack(fill=tk.X)
        hdr.pack_propagate(False)

        tk.Label(hdr, text="💾 DiskSpy", bg=PANEL, fg=TEXT,
                 font=("Consolas", 16, "bold"), padx=16).pack(side=tk.LEFT, pady=10)
        tk.Label(hdr, text="Find what's eating your disk",
                 bg=PANEL, fg=MUTED, font=("Consolas", 9)).pack(side=tk.LEFT)

        # legend
        leg = tk.Frame(hdr, bg=PANEL)
        leg.pack(side=tk.RIGHT, padx=16)
        for c, t in [(RED,"≥5 GB"),(YELLOW,"≥1 GB"),(ACCENT,"≥100 MB")]:
            tk.Label(leg, text="●", bg=PANEL, fg=c, font=("Arial",11)).pack(side=tk.LEFT)
            tk.Label(leg, text=t+"  ", bg=PANEL, fg=MUTED,
                     font=("Consolas",8)).pack(side=tk.LEFT)

        # ── Toolbar ──
        tb = tk.Frame(self.root, bg=CARD, height=46)
        tb.pack(fill=tk.X)
        tb.pack_propagate(False)

        self.btn_back = tk.Button(tb, text="◀ Back", bg=CARD, fg=MUTED,
            relief=tk.FLAT, font=("Consolas",9), padx=10, cursor="hand2",
            activebackground=BORDER, activeforeground=TEXT,
            command=self._back, state=tk.DISABLED)
        self.btn_back.pack(side=tk.LEFT, padx=6, pady=8)

        self.path_var = tk.StringVar(value=self.cur_path)
        pe = tk.Entry(tb, textvariable=self.path_var, bg=BG, fg=TEXT,
                      insertbackground=TEXT, relief=tk.FLAT,
                      font=("Consolas",10), width=45)
        pe.pack(side=tk.LEFT, padx=6, pady=10, ipady=3)
        pe.bind("<Return>", lambda e: self._scan(self.path_var.get()))

        tk.Button(tb, text="📂 Browse", bg=BORDER, fg=TEXT,
            relief=tk.FLAT, font=("Consolas",9,"bold"), padx=12, cursor="hand2",
            activebackground=DIM, command=self._browse).pack(side=tk.LEFT, padx=3, pady=8)

        self.btn_scan = tk.Button(tb, text="🔍 SCAN", bg=ACCENT, fg=BG,
            relief=tk.FLAT, font=("Consolas",9,"bold"), padx=14, cursor="hand2",
            activebackground="#79b8ff",
            command=lambda: self._scan(self.path_var.get()))
        self.btn_scan.pack(side=tk.LEFT, padx=3, pady=8)

        self.btn_stop = tk.Button(tb, text="⏹ Stop", bg=RED, fg=TEXT,
            relief=tk.FLAT, font=("Consolas",9,"bold"), padx=10, cursor="hand2",
            activebackground="#c0392b", command=self._stop, state=tk.DISABLED)
        self.btn_stop.pack(side=tk.LEFT, padx=3, pady=8)

        tk.Button(tb, text="💾 Export CSV", bg=CARD, fg=MUTED,
            relief=tk.FLAT, font=("Consolas",9), padx=10, cursor="hand2",
            activebackground=BORDER, activeforeground=TEXT,
            command=self._export).pack(side=tk.RIGHT, padx=10, pady=8)

        # ── Status bar ──
        sb = tk.Frame(self.root, bg=PANEL, height=28)
        sb.pack(fill=tk.X)
        sb.pack_propagate(False)

        self.status_var = tk.StringVar(value="  Ready. Enter a path and click SCAN.")
        tk.Label(sb, textvariable=self.status_var, bg=PANEL, fg=MUTED,
                 font=("Consolas",9), anchor="w").pack(side=tk.LEFT, fill=tk.X, padx=8)

        self.prog = ttk.Progressbar(sb, mode="indeterminate", length=160)
        self.prog.pack(side=tk.RIGHT, padx=10, pady=5)

        # ── Stat cards ──
        sc = tk.Frame(self.root, bg=BG)
        sc.pack(fill=tk.X, padx=12, pady=8)

        self.s_total   = self._card(sc, "Total Size",    "—")
        self.s_items   = self._card(sc, "Items Found",   "—")
        self.s_biggest = self._card(sc, "Biggest Item",  "—", RED)
        self.s_free    = self._card(sc, "Scan Time",     "—", GREEN)

        # ── Main area ──
        main = tk.Frame(self.root, bg=BG)
        main.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0,12))

        # Tree
        tf = tk.Frame(main, bg=CARD)
        tf.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        cols = ("size","pct","type","path")
        self.tree = ttk.Treeview(tf, columns=cols, show="tree headings",
                                  selectmode="browse")

        self.tree.heading("#0",   text="  Name",      command=lambda:self._sort("name"))
        self.tree.heading("size", text="Size",        command=lambda:self._sort("size"), anchor="e")
        self.tree.heading("pct",  text="% Share",     anchor="center")
        self.tree.heading("type", text="Type",        anchor="center")
        self.tree.heading("path", text="Full Path")

        self.tree.column("#0",   width=220, minwidth=140)
        self.tree.column("size", width=90,  minwidth=70,  anchor="e",      stretch=False)
        self.tree.column("pct",  width=80,  minwidth=60,  anchor="center", stretch=False)
        self.tree.column("type", width=65,  minwidth=50,  anchor="center", stretch=False)
        self.tree.column("path", width=260, minwidth=100)

        ys = ttk.Scrollbar(tf, orient=tk.VERTICAL,   command=self.tree.yview)
        xs = ttk.Scrollbar(tf, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")
        tf.grid_rowconfigure(0, weight=1)
        tf.grid_columnconfigure(0, weight=1)

        self.tree.bind("<<TreeviewSelect>>", self._on_sel)
        self.tree.bind("<Double-1>",         self._on_dbl)

        # Side panel
        sp = tk.Frame(main, bg=CARD, width=230)
        sp.pack(side=tk.RIGHT, fill=tk.Y, padx=(10,0))
        sp.pack_propagate(False)

        tk.Label(sp, text="DETAILS", bg=CARD, fg=MUTED,
                 font=("Consolas",8,"bold"), anchor="w",
                 padx=12, pady=8).pack(fill=tk.X)

        ttk.Separator(sp).pack(fill=tk.X)

        self.detail = tk.Text(sp, bg=CARD, fg=TEXT, font=("Consolas",9),
                              relief=tk.FLAT, padx=12, pady=10,
                              state=tk.DISABLED, wrap=tk.WORD, cursor="arrow",
                              height=12)
        self.detail.pack(fill=tk.X)

        ttk.Separator(sp).pack(fill=tk.X)

        tk.Label(sp, text="🔥 TOP SPACE HOGS", bg=CARD, fg=YELLOW,
                 font=("Consolas",8,"bold"), anchor="w",
                 padx=12, pady=8).pack(fill=tk.X)

        self.hogs = tk.Frame(sp, bg=CARD)
        self.hogs.pack(fill=tk.BOTH, expand=True, padx=10, pady=4)

        # Double-click hint
        tk.Label(sp, text="💡 Double-click folder to drill in",
                 bg=CARD, fg=DIM, font=("Consolas",8),
                 wraplength=200, justify=tk.LEFT, padx=12, pady=6).pack(fill=tk.X)

    def _card(self, parent, label, val, color=TEXT):
        f = tk.Frame(parent, bg=CARD, padx=14, pady=8)
        f.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4)
        tk.Label(f, text=label, bg=CARD, fg=MUTED, font=("Consolas",8)).pack(anchor="w")
        v = tk.Label(f, text=val, bg=CARD, fg=color, font=("Consolas",13,"bold"))
        v.pack(anchor="w")
        return v

    def _apply_styles(self):
        s = ttk.Style()
        s.theme_use("default")
        s.configure("Treeview",
            background=CARD, foreground=TEXT, fieldbackground=CARD,
            borderwidth=0, rowheight=24, font=("Consolas",9))
        s.configure("Treeview.Heading",
            background=PANEL, foreground=MUTED,
            borderwidth=0, font=("Consolas",9,"bold"), relief=tk.FLAT)
        s.map("Treeview",
            background=[("selected","#1f6feb")],
            foreground=[("selected",TEXT)])
        s.map("Treeview.Heading",
            background=[("active",BORDER)])
        s.configure("Vertical.TScrollbar",
            background=PANEL, troughcolor=BG, borderwidth=0, arrowcolor=MUTED)
        s.configure("Horizontal.TScrollbar",
            background=PANEL, troughcolor=BG, borderwidth=0, arrowcolor=MUTED)
        s.configure("TProgressbar",
            background=ACCENT, troughcolor=BG, borderwidth=0, thickness=3)
        s.configure("TSeparator", background=BORDER)

        self.tree.tag_configure("red",    foreground=RED)
        self.tree.tag_configure("yellow", foreground=YELLOW)
        self.tree.tag_configure("blue",   foreground=ACCENT)
        self.tree.tag_configure("normal", foreground=TEXT)
        self.tree.tag_configure("dim",    foreground=MUTED)

    # ── Actions ───────────────────────────────────────────────────────────────

    def _browse(self):
        p = filedialog.askdirectory(title="Select folder to scan")
        if p: self.path_var.set(p)

    def _scan(self, path=None):
        path = (path or self.path_var.get()).strip()
        if not path:
            messagebox.showwarning("No path", "Enter a folder path first.")
            return
        if not os.path.isdir(path):
            messagebox.showerror("Invalid path", f"Not a valid folder:\n{path}")
            return

        # stop old scan
        self.stop_ev.set()
        self.stop_ev = threading.Event()

        self.cur_path = path
        self.path_var.set(path)

        for i in self.tree.get_children(): self.tree.delete(i)
        self.results = []
        self._set_detail("Scanning…")
        self._clear_hogs()

        self.btn_scan.config(state=tk.DISABLED)
        self.btn_stop.config(state=tk.NORMAL)
        self.prog.start(12)
        self._status(f"Scanning {path} …")
        self._t0 = time.time()

        ev = self.stop_ev
        threading.Thread(
            target=lambda: self.root.after(0, self._done,
                scan_path(path, ev, self._prog_cb), time.time()-self._t0),
            daemon=True
        ).start()

    def _prog_cb(self, p):
        short = ("…" + p[-55:]) if len(p) > 55 else p
        self.root.after(0, self._status, f"Scanning: {short}")

    def _stop(self):
        self.stop_ev.set()
        self.prog.stop()
        self.btn_scan.config(state=tk.NORMAL)
        self.btn_stop.config(state=tk.DISABLED)
        self._status("Stopped.")

    def _done(self, results, elapsed):
        self.results = results
        self.prog.stop()
        self.btn_scan.config(state=tk.NORMAL)
        self.btn_stop.config(state=tk.DISABLED)

        if not results:
            self._status("No results — permission denied or empty folder.")
            return

        total = sum(r["size"] for r in results) or 1
        files   = sum(1 for r in results if not r["is_dir"])
        folders = sum(1 for r in results if r["is_dir"])

        self.s_total.config(text=fmt_bytes(total))
        self.s_items.config(text=f"{len(results):,}  ({folders}📁 {files}📄)")
        self.s_biggest.config(text=results[0]["name"][:18] if results else "—")
        self.s_free.config(text=f"{elapsed:.1f}s")

        self._fill_tree(results, "", total)
        self._fill_hogs(results, total)
        self._status(
            f"✅ Done — {len(results)} items | {fmt_bytes(total)} total | {elapsed:.1f}s  "
            f"| 🔴 ≥5GB  🟡 ≥1GB  🔵 ≥100MB")

        if not self.history or self.history[-1] != self.cur_path:
            self.history.append(self.cur_path)
        self.btn_back.config(state=tk.NORMAL if len(self.history)>1 else tk.DISABLED)

    def _fill_tree(self, items, parent, total):
        for r in items:
            tag = tag_for_size(r["size"])
            ico = "📁" if r["is_dir"] else "📄"
            pct = f"{r['size']/total*100:.1f}%"
            ext = ("DIR" if r["is_dir"]
                   else (Path(r["name"]).suffix.upper() or "FILE"))
            self.tree.insert(parent, "end",
                text=f"  {ico}  {r['name']}",
                values=(fmt_bytes(r["size"]), pct, ext, r["path"]),
                tags=(tag,))

    def _fill_hogs(self, results, total):
        self._clear_hogs()
        for r in results[:6]:
            pct = r["size"]/total
            col = RED if r["size"]/1024**3 >= 5 else (
                  YELLOW if r["size"]/1024**3 >= 1 else ACCENT)
            ico = "📁" if r["is_dir"] else "📄"

            row = tk.Frame(self.hogs, bg=CARD)
            row.pack(fill=tk.X, pady=3)

            tk.Label(row, text=f"{ico} {r['name'][:20]}", bg=CARD, fg=col,
                     font=("Consolas",8,"bold"), anchor="w").pack(fill=tk.X)

            bar_bg = tk.Frame(row, bg=BG, height=3)
            bar_bg.pack(fill=tk.X, pady=(1,0))
            bar_bg.update_idletasks()
            w = int(bar_bg.winfo_width() * min(pct, 1))
            tk.Frame(bar_bg, bg=col, height=3, width=max(w,4)).place(x=0, y=0)

            tk.Label(row, text=f"{fmt_bytes(r['size'])}  ({pct*100:.1f}%)",
                     bg=CARD, fg=MUTED, font=("Consolas",7), anchor="w").pack(fill=tk.X)

    def _clear_hogs(self):
        for w in self.hogs.winfo_children(): w.destroy()

    def _on_sel(self, _):
        sel = self.tree.selection()
        if not sel: return
        vals = self.tree.item(sel[0], "values")
        name = self.tree.item(sel[0], "text").strip()
        path = vals[3] if len(vals)>3 else ""
        size = vals[0] if vals else "—"
        pct  = vals[1] if len(vals)>1 else "—"

        is_dir = os.path.isdir(path) if path else False
        kind   = "Directory" if is_dir else "File"

        lines = [
            f"Name:\n  {name.lstrip('📁📄 ')}\n",
            f"Type:  {kind}",
            f"Size:  {size}",
            f"Share: {pct}\n",
            f"Path:\n  {path}\n",
        ]

        if is_dir:
            try:
                n = len(list(os.scandir(path)))
                lines.append(f"Children: {n} items")
            except: lines.append("Children: (no access)")
            lines.append("\n💡 Double-click to drill in")
        else:
            try:
                mt = time.strftime("%Y-%m-%d %H:%M",
                     time.localtime(os.path.getmtime(path)))
                lines.append(f"Modified: {mt}")
            except: pass

        try:
            gb = float(vals[0].split()[0]) if "GB" in vals[0] else 0
            if gb >= 5:
                lines.append(f"\n🔴 MASSIVE HOG!\n   {size} — consider deleting\n   or moving this.")
            elif gb >= 1:
                lines.append(f"\n🟡 LARGE item.\n   Review if still needed.")
        except: pass

        self._set_detail("\n".join(lines))

    def _on_dbl(self, _):
        sel = self.tree.selection()
        if not sel: return
        vals = self.tree.item(sel[0], "values")
        path = vals[3] if len(vals)>3 else ""
        if path and os.path.isdir(path):
            self._scan(path)

    def _back(self):
        if len(self.history) > 1:
            self.history.pop()
            self._scan(self.history.pop())
        if len(self.history) <= 1:
            self.btn_back.config(state=tk.DISABLED)

    def _sort(self, col):
        rev = True
        if col == "name":
            self.results.sort(key=lambda x: x["name"].lower(), reverse=False)
            rev = False
        else:
            self.results.sort(key=lambda x: x["size"], reverse=True)
        for i in self.tree.get_children(): self.tree.delete(i)
        total = sum(r["size"] for r in self.results) or 1
        self._fill_tree(self.results, "", total)

    def _export(self):
        if not self.results:
            messagebox.showinfo("Nothing to export", "Run a scan first.")
            return
        p = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV","*.csv"),("All","*.*")],
            title="Save results as CSV")
        if not p: return
        try:
            with open(p,"w",encoding="utf-8") as f:
                f.write("Name,Path,Bytes,Size,Type\n")
                for r in self.results:
                    ext = "Folder" if r["is_dir"] else Path(r["name"]).suffix
                    f.write(f'"{r["name"]}","{r["path"]}",{r["size"]},'
                            f'"{fmt_bytes(r["size"])}",{ext}\n')
            messagebox.showinfo("Exported!", f"Saved to:\n{p}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _status(self, msg):
        self.status_var.set(f"  {msg}")

    def _set_detail(self, txt):
        self.detail.config(state=tk.NORMAL)
        self.detail.delete("1.0", tk.END)
        self.detail.insert(tk.END, txt)
        self.detail.config(state=tk.DISABLED)


# ── Run ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    app  = DiskSpy(root)
    root.mainloop()
