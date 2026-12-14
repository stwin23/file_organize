import json
import math
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog
import core

# Цвета и шрифт
BG, CARD, HOVER = "#24141c", "#201417", "#471f2c"
FG, MUTED = "#e8eaf0", "#8b90a0"
ACCENT, ACCENT_L = "#0f5209", "#114d28"
PALETTE = ["#0e5e20", "#4fd1a5", "#ffb454", "#ff6b8b", "#b48cff", "#4fc3f7", "#c3e66b"]
FONT = "Segoe UI"
STYLES = {
    "primary": (ACCENT, ACCENT_L, "#ffffff"),
    "card": (CARD, HOVER, FG),
    "ghost": (BG, CARD, MUTED),
    "inline": (CARD, HOVER, MUTED),
}

LANGS = ["ru", "en", "es"]
SETTINGS = Path(__file__).with_name("settings.json")  # сохранённый язык
_T = {  # ключ: (русский, английский, испанский)
    "app_title": ("FolderFlow — органайзер файлов", "FolderFlow — file organizer", "FolderFlow — organizador de archivos"),
    "title": ("FolderFlow", "FolderFlow", "FolderFlow"),
    "tagline": ("Наведите порядок в папке одним нажатием", "Tidy up your folder in one click",
                "Ordena tu carpeta con un solo clic"),
    "hero": ("Упорядочить", "Organize", "Organizar"),
    "working": ("Работаю…", "Working…", "Trabajando…"),
    "folder_label": ("Папка для сортировки", "Folder to organize", "Carpeta a organizar"),
    "dry": ("Пробный запуск — только показать, ничего не перемещать",
            "Dry run — preview only, move nothing", "Prueba — solo mostrar, no mover nada"),
    "categories_btn": ("Категории", "Categories", "Categorías"),
    "back": ("←  Назад", "←  Back", "←  Atrás"),
    "undo_all": ("Отменить всё", "Undo all", "Deshacer todo"),
    "undo": ("Отменить", "Undo", "Deshacer"),
    "done": ("Готово", "Done", "Listo"),
    "dry_title": ("Пробный запуск", "Dry run", "Prueba"),
    "nothing": ("Нечего сортировать", "Nothing to organize", "Nada que organizar"),
    "sub_dry": ("Найдено файлов: {n} — ничего не перемещено", "Files found: {n} — nothing was moved",
                "Archivos encontrados: {n} — no se movió nada"),
    "sub_done": ("Перемещено файлов: {n}", "Files moved: {n}", "Archivos movidos: {n}"),
    "skipped": ("Пропущено (заняты другой программой): {names}",
                "Skipped (in use by another program): {names}",
                "Omitidos (en uso por otro programa): {names}"),
    "error": ("Ошибка: {e}", "Error: {e}", "Error: {e}"),
    "err_title": ("Ошибка", "Error", "Error"),
    "folder_missing": ("Папка не найдена:\n{p}", "Folder not found:\n{p}", "Carpeta no encontrada:\n{p}"),
    "undo_fail": ("Не удалось отменить", "Could not undo", "No se pudo deshacer"),
    "cat_title": ("Категории", "Categories", "Categorías"),
    "ext_label": ("Расширения через запятую", "Extensions, comma-separated", "Extensiones separadas por comas"),
    "save": ("Сохранить", "Save", "Guardar"),
    "new": ("Новая", "New", "Nueva"),
    "delete": ("Удалить", "Delete", "Eliminar"),
    "reset": ("Сбросить", "Reset", "Restablecer"),
    "saved": ("Сохранено", "Saved", "Guardado"),
    "new_cat": ("Новая категория", "New category", "Nueva categoría"),
    "name": ("Название:", "Name:", "Nombre:"),
    "other": ("Другое", "Other", "Otros"),
}
TEXT = {lang: {k: v[i] for k, v in _T.items()} for i, lang in enumerate(LANGS)}
def load_lang() -> str:
    try:
        lang = json.loads(SETTINGS.read_text(encoding="utf-8")).get("lang")
    except (OSError, ValueError, AttributeError):
        return "ru"
    return lang if lang in LANGS else "ru"
def mix(c1: str, c2: str, k: float) -> str:
    """Смешивает два цвета #rrggbb: k=0 даёт c1, k=1 даёт c2."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * k) for x, y in zip(a, b))

class Btn(tk.Label):

    def __init__(self, parent, text, command, style="primary", **kw):
        self._bg, self._hv, fg = STYLES[style]
        kw.setdefault("padx", 20)
        kw.setdefault("pady", 10)
        super().__init__(parent, text=text, bg=self._bg, fg=fg, cursor="hand2",
                         font=(FONT, 11, "bold"), **kw)
        self.bind("<Button-1>", lambda e: command())
        self.bind("<Enter>", lambda e: self.config(bg=self._hv))
        self.bind("<Leave>", lambda e: self.config(bg=self._bg))

class App(tk.Tk):
    def __init__(self):
        #jryj
        super().__init__()
        self.title("Органайзер файлов")
        self.geometry("560x720")
        self.minsize(480, 600)
        self.configure(bg=BG)
        self.lang = load_lang()
        self.categories = core.load_categories(self.lang)
        self.labels = []       # (виджет, ключ текста) для смены языка
        self.folder = str(Path.home() / "Downloads")
        self.dry = False       # режим «только показать»
        self.busy = False      # идёт сортировка
        self.result = None     # результат работы потока
        self.t = 0             # счётчик кадров анимации
        self.t0 = 0.0
        self.screen = "home"
        self.cards = {}        # карточка -> (откуда, куда, элементы)
        self.skipped, self.error = [], None
        self.dry_shown = False
        self.build_home()
        self.build_results()
        self.show("home")
        self.apply_lang()
        self.bind_all("<MouseWheel>", lambda e: self.scroll(-2 if e.delta > 0 else 2))
        self.bind_all("<Button-4>", lambda e: self.scroll(-2))
        self.bind_all("<Button-5>", lambda e: self.scroll(2))
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.tick_id = self.after(33, self.tick)

    def build_home(self):
        h = self.home = tk.Frame(self, bg=BG)
        lbar = tk.Frame(h, bg=BG)
        lbar.pack(anchor="e", padx=20, pady=(14, 0))
        self.lang_lbls = {}
        for code in LANGS:
            lb = tk.Label(lbar, text=code.upper(), font=(FONT, 9, "bold"), padx=8, pady=3, cursor="hand2")
            lb.pack(side="left", padx=1)
            lb.bind("<Button-1>", lambda e, c=code: self.set_lang(c))
            self.lang_lbls[code] = lb
        self.reg(tk.Label(h, font=(FONT, 24, "bold"), bg=BG, fg=FG), "title").pack(pady=(14, 0))
        self.reg(tk.Label(h, font=(FONT, 11), bg=BG, fg=MUTED), "tagline").pack(pady=(4, 0))

        c = self.hero = tk.Canvas(h, width=300, height=300, bg=BG, highlightthickness=0)
        c.pack(expand=True)
        c.create_oval(50, 50, 250, 250, fill=ACCENT, outline="", tags=("hero", "disc"))
        c.create_text(150, 150, text="Упорядочить", fill="#ffffff",
                      font=(FONT, 15, "bold"), tags=("hero", "label"))
        c.tag_bind("hero", "<Button-1>", lambda e: self.start())
        c.tag_bind("hero", "<Enter>", lambda e: (c.itemconfig("disc", fill=ACCENT_L), c.config(cursor="hand2")))
        c.tag_bind("hero", "<Leave>", lambda e: (c.itemconfig("disc", fill=ACCENT), c.config(cursor="")))

        self.reg(tk.Label(h, font=(FONT, 10), bg=BG, fg=MUTED), "folder_label").pack()
        self.folder_btn = Btn(h, self.short(self.folder), self.choose, style="card")
        self.folder_btn.pack(pady=(6, 14))
        self.dry_lbl = tk.Label(h, font=(FONT, 10), bg=BG, fg=MUTED, cursor="hand2")
        self.dry_lbl.pack()
        self.dry_lbl.bind("<Button-1>", lambda e: self.toggle_dry())
        self.draw_dry()
        self.reg(Btn(h, "", self.settings, style="ghost"), "categories_btn").pack(pady=(10, 28))

    def build_results(self):
        r = self.results = tk.Frame(self, bg=BG)
        head = tk.Frame(r, bg=BG)
        head.pack(fill="x", padx=24, pady=(28, 12))
        self.title_lbl = tk.Label(head, font=(FONT, 20, "bold"), bg=BG, fg=FG, anchor="w")
        self.title_lbl.pack(fill="x")
        self.sub_lbl = tk.Label(head, font=(FONT, 11), bg=BG, fg=MUTED, anchor="w", justify="left")
        self.sub_lbl.pack(fill="x")
        bar = tk.Frame(r, bg=BG)
        bar.pack(side="bottom", fill="x", padx=16, pady=16)
        self.reg(Btn(bar, "", lambda: self.show("home"), style="ghost"), "back").pack(side="left")
        self.undo_all_btn = self.reg(Btn(bar, "", self.undo_all, style="primary"), "undo_all")
        cv = self.cv = tk.Canvas(r, bg=BG, highlightthickness=0, yscrollincrement=40)
        cv.pack(fill="both", expand=True)
        self.inner = tk.Frame(cv, bg=BG)
        cv.create_window((0, 0), window=self.inner, anchor="nw", tags="win")
        self.inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: cv.itemconfig("win", width=e.width))

    def show(self, name):
        self.home.pack_forget()
        self.results.pack_forget()
        (self.home if name == "home" else self.results).pack(fill="both", expand=True)
        self.screen = name

    def reg(self, widget, key):
        self.labels.append((widget, key))
        widget.config(text=self.tr(key))
        return widget

    """Яз"""
    def tr(self, key, **kw): 
        return TEXT[self.lang][key].format(**kw)
    def apply_lang(self):
        self.title(self.tr("app_title"))
        for w, key in list(self.labels):
            try:
                w.config(text=self.tr(key))
            except tk.TclError: 
                self.labels.remove((w, key))
        self.hero.itemconfig("label", text=self.tr("working" if self.busy else "hero"))
        self.draw_dry()
        self.title_lbl.config(text=self.tr("dry_title" if self.dry_shown else "done"))
        self.update_sub()
        for code, lb in self.lang_lbls.items():
            on = code == self.lang
            lb.config(bg=ACCENT if on else BG, fg="#ffffff" if on else MUTED)
    def set_lang(self, code):
        self.lang = code
        try:
            SETTINGS.write_text(json.dumps({"lang": code}), encoding="utf-8")
        except OSError:
            pass
        self.categories = core.load_categories(code)
        self.apply_lang()
    def tick(self):
        """Дуга"""
        self.t += 1
        if self.screen == "home":
            c = self.hero
            c.delete("fx")
            if self.busy:
                for a in (0, 180):
                    c.create_arc(32, 32, 268, 268, start=-self.t * 7 + a, extent=80, style="arc",
                                 width=4, outline=ACCENT_L, tags="fx")
            else:
                p = (math.sin(self.t / 16) + 1) / 2
                r = 112 + 16 * p
                c.create_oval(150 - r, 150 - r, 150 + r, 150 + r, width=2, tags="fx",
                              outline=mix(BG, ACCENT, 0.7 - 0.55 * p))
        self.tick_id = self.after(33, self.tick)
    def paint(self, items, k):
        for w, bg, fg in items:
            w.config(bg=mix(BG, bg, k))
            if fg:
                w.config(fg=mix(BG, fg, k))
    def fade(self, items, a, b, then=None, step=0):
        p = (step + 1) / 9
        try:
            self.paint(items, a + (b - a) * p * p * (3 - 2 * p))
        except tk.TclError:  
            return
        if step < 8:
            self.after(16, self.fade, items, a, b, then, step + 1)
        elif then:
            then()
    def short(self, path):
        return path if len(path) <= 36 else "…" + path[-35:]
    def choose(self):
        path = filedialog.askdirectory(initialdir=self.folder)
        if path:
            self.folder = path
            self.folder_btn.config(text=self.short(path))
    def draw_dry(self):
        self.dry_lbl.config(text=("●" if self.dry else "○") + "  " + self.tr("dry"))
    def toggle_dry(self):
        self.dry = not self.dry
        self.draw_dry()
    def start(self):
        if self.busy:
            return
        folder = Path(self.folder).expanduser()
        if not folder.is_dir():
            messagebox.showerror(self.tr("err_title"), self.tr("folder_missing", p=folder))
            return
        self.busy = True
        self.result = None
        self.t0 = time.monotonic()
        self.hero.itemconfig("label", text=self.tr("working"))
        threading.Thread(target=self.work, args=(folder, self.dry), daemon=True).start()
        self.after(60, self.poll)


    
    def work(self, folder, dry):
        done, skipped, error = [], [], None
        try:
            moves = core.plan(folder, self.categories, self.tr("other"))
        except OSError as err:
            moves, error = [], err
        for src, dst in moves:
            try:
                if not dry:
                    core.move_file(src, dst)
                done.append((src, dst))
            except OSError:
                skipped.append(src.name)  
        self.result = (done, dry, skipped, error)

    def poll(self):
        if self.result is None or time.monotonic() - self.t0 < 0.7:
            self.after(60, self.poll)
            return
        self.busy = False
        self.hero.itemconfig("label", text=self.tr("hero"))
        self.show_results(*self.result)


    """"результ ф"""
    def show_results(self, done, dry, skipped, error):
        for w in self.inner.winfo_children():
            w.destroy()
        self.cards.clear()
        self.dry_shown, self.skipped, self.error = dry, skipped, error
        self.cv.yview_moveto(0)
        self.title_lbl.config(text=self.tr("dry_title" if dry else "done"))
        if dry:
            self.undo_all_btn.pack_forget()
        else:
            self.undo_all_btn.pack(side="right")
        if not done:
            tk.Label(self.inner, text=self.tr("nothing"), font=(FONT, 12),
                     bg=BG, fg=MUTED).pack(pady=60)
        for i, (src, dst) in enumerate(done):
            self.add_card(src, dst, dry, i)
        self.update_sub(len(done))
        self.show("results")
    def update_sub(self, n=None):
        n = len(self.cards) if n is None else n
        text = self.tr("sub_dry" if self.dry_shown else "sub_done", n=n)
        if self.skipped:
            names = ", ".join(self.skipped[:3]) + ("…" if len(self.skipped) > 3 else "")
            text += "\n" + self.tr("skipped", names=names)
        if self.error:
            text += "\n" + self.tr("error", e=self.error)
        self.sub_lbl.config(text=text)


    """а"""
    def add_card(self, src, dst, dry, i):
        cat = dst.parent.name
        names = list(self.categories)
        col = PALETTE[names.index(cat) % len(PALETTE)] if cat in names else MUTED
        row = tk.Frame(self.inner)
        row.pack(fill="x", padx=20, pady=3)
        stripe = tk.Frame(row, width=4)
        stripe.pack(side="left", fill="y")
        items = [(row, CARD, None), (stripe, col, None)]
        if not dry:
            undo = self.reg(Btn(row, "", lambda: self.undo_one(row), style="inline", padx=12, pady=6), "undo")
            undo.pack(side="right", padx=8)
            items.append((undo, CARD, MUTED))
        body = tk.Frame(row)
        body.pack(side="left", fill="both", expand=True, padx=14, pady=10)
        shown = dst.name if len(dst.name) <= 46 else dst.name[:45] + "…"
        name = tk.Label(body, text=shown, anchor="w", font=(FONT, 11, "bold"))
        name.pack(fill="x")
        chip = tk.Label(body, text=f"→ {cat}", anchor="w", font=(FONT, 10))
        chip.pack(fill="x")
        items += [(body, CARD, None), (name, CARD, FG), (chip, CARD, col)]
        self.paint(items, 0)
        self.cards[row] = (src, dst, items)
        self.after(min(i, 14) * 40, self.fade, items, 0, 1)
    def undo_one(self, row):
        if row not in self.cards:
            return
        src, dst, items = self.cards[row]
        try:
            core.undo_move(src, dst)
        except OSError as err:
            messagebox.showerror(self.tr("undo_fail"), f"{dst.name}: {err}")
            return
        del self.cards[row]
        self.fade(items, 1, 0, row.destroy)
        self.update_sub()

    """отмена"""
    def undo_all(self):
        for row in list(self.cards):
            self.undo_one(row)
    def scroll(self, d):
        if self.screen == "results" and self.inner.winfo_height() > self.cv.winfo_height():
            self.cv.yview_scroll(d, "units")


    def settings(self):
        win = tk.Toplevel(self, bg=BG)
        win.title(self.tr("cat_title"))
        win.geometry("620x340")
        win.transient(self)
        win.grab_set()
        lst = tk.Listbox(win, exportselection=False, bg=CARD, fg=FG, width=16, bd=0,
                         selectbackground=ACCENT, selectforeground="#ffffff",
                         highlightthickness=0, activestyle="none", font=(FONT, 11))
        lst.pack(side="left", fill="y", padx=(16, 8), pady=16)
        for name in self.categories:
            lst.insert("end", name)
        right = tk.Frame(win, bg=BG)
        right.pack(side="left", fill="both", expand=True, padx=(8, 16), pady=16)
        tk.Label(right, text=self.tr("ext_label"), bg=BG, fg=MUTED,
                 font=(FONT, 10), anchor="w").pack(fill="x", pady=(0, 6))
        exts = tk.Text(right, height=6, wrap="word", bg=CARD, fg=FG, insertbackground=FG,
                       highlightthickness=0, bd=0, font=(FONT, 11), padx=10, pady=10)
        exts.pack(fill="both", expand=True)

        def current():
            sel = lst.curselection()
            return lst.get(sel[0]) if sel else None
        def show(_event=None):
            name = current()
            if name:
                exts.delete("1.0", "end")
                exts.insert("1.0", ", ".join(self.categories[name]))
        def save():
            name = current()
            if not name:
                return
            items = exts.get("1.0", "end").replace("\n", ",").split(",")
            items = [e.strip().lower() for e in items if e.strip()]
            self.categories[name] = [e if e.startswith(".") else "." + e for e in items]
            core.save_categories(self.categories)
            messagebox.showinfo(self.tr("done"), self.tr("saved"), parent=win)
        def add():
            name = (simpledialog.askstring(self.tr("new_cat"), self.tr("name"), parent=win) or "").strip()
            if name and name not in self.categories and name != self.tr("other"):
                self.categories[name] = []
                lst.insert("end", name)
                core.save_categories(self.categories)
        def delete():
            name = current()
            if name:
                del self.categories[name]
                lst.delete(lst.curselection()[0])
                exts.delete("1.0", "end")
                core.save_categories(self.categories)
        def reset():
            core.CONFIG.unlink(missing_ok=True)
            self.categories = core.load_categories(self.lang)
            lst.delete(0, "end")
            for n in self.categories:
                lst.insert("end", n)
            exts.delete("1.0", "end")

        lst.bind("<<ListboxSelect>>", show)
        bar = tk.Frame(right, bg=BG)
        bar.pack(fill="x", pady=(10, 0))
        Btn(bar, self.tr("save"), save, style="primary", padx=14, pady=7).pack(side="left")
        Btn(bar, self.tr("new"), add, style="card", padx=14, pady=7).pack(side="left", padx=6)
        Btn(bar, self.tr("delete"), delete, style="card", padx=14, pady=7).pack(side="left")
        Btn(bar, self.tr("reset"), reset, style="card", padx=14, pady=7).pack(side="left", padx=6)

    def close(self):
        self.after_cancel(self.tick_id)
        self.destroy()

if __name__ == "__main__":
    App().mainloop()
