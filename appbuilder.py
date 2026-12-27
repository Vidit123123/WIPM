"""Build complete record-keeping desktop apps (CustomTkinter + SQLite).

    /app books: title, author, rating

Each app can add, edit, delete and search records. It cannot build other
kinds of application.
"""

import os
import re

APPS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "apps")
USAGE = (
    "Usage: /app name: field, field, field\n"
    "Example: /app books: title, author, rating\n"
    "The app stores records you can add, edit, delete and search."
)

APP_CODE = '''"""__TITLE__: built by WIPM. Run with: python __FILE__"""
import os
import sqlite3
from tkinter import messagebox, ttk

import customtkinter as ctk

TITLE = __TITLE_REPR__
FIELDS = __FIELDS__
DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.db")


class App(ctk.CTk):
    def __init__(self):
        ctk.set_appearance_mode("dark")
        super().__init__()
        self.title(TITLE)
        self.geometry("900x560")
        self.db = sqlite3.connect(DB_FILE)
        columns = ", ".join(f'"{name}" TEXT' for name in FIELDS)
        self.db.execute(
            f"CREATE TABLE IF NOT EXISTS items (id INTEGER PRIMARY KEY, {columns})")
        self.selected = None
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        form = ctk.CTkFrame(self)
        form.grid(row=0, column=0, rowspan=2, sticky="ns", padx=10, pady=10)
        self.entries = {}
        for name in FIELDS:
            label = name.replace("_", " ").title()
            ctk.CTkLabel(form, text=label).pack(anchor="w", padx=12)
            entry = ctk.CTkEntry(form, width=220)
            entry.pack(padx=12, pady=(0, 8))
            self.entries[name] = entry
        for text, command in (("Save", self.save), ("Clear", self.clear),
                              ("Delete", self.delete)):
            ctk.CTkButton(form, text=text, command=command).pack(padx=12, pady=4)

        self.query = ctk.CTkEntry(self, placeholder_text="Search...")
        self.query.grid(row=0, column=1, sticky="ew", padx=(0, 10), pady=10)
        self.query.bind("<KeyRelease>", lambda _event: self.refresh())

        self.table = ttk.Treeview(self, columns=FIELDS, show="headings")
        for name in FIELDS:
            self.table.heading(name, text=name.replace("_", " ").title())
            self.table.column(name, width=120)
        self.table.grid(row=1, column=1, sticky="nsew", padx=(0, 10), pady=(0, 10))
        self.table.bind("<<TreeviewSelect>>", self.select)
        self.refresh()

    def refresh(self):
        self.table.delete(*self.table.get_children())
        wanted = self.query.get().casefold()
        columns = ", ".join(f'"{name}"' for name in FIELDS)
        for row in self.db.execute(f"SELECT id, {columns} FROM items ORDER BY id"):
            if not wanted or any(wanted in str(v).casefold() for v in row[1:]):
                self.table.insert("", "end", iid=str(row[0]), values=row[1:])

    def select(self, _event=None):
        chosen = self.table.selection()
        if not chosen:
            return
        self.selected = int(chosen[0])
        columns = ", ".join(f'"{name}"' for name in FIELDS)
        row = self.db.execute(
            f"SELECT {columns} FROM items WHERE id = ?", (self.selected,)).fetchone()
        for name, value in zip(FIELDS, row):
            self.entries[name].delete(0, "end")
            self.entries[name].insert(0, value)

    def save(self):
        values = [self.entries[name].get().strip() for name in FIELDS]
        if not any(values):
            messagebox.showinfo(TITLE, "Fill in at least one field.")
            return
        with self.db:
            if self.selected is None:
                columns = ", ".join(f'"{name}"' for name in FIELDS)
                marks = ", ".join("?" for _ in FIELDS)
                self.db.execute(
                    f"INSERT INTO items ({columns}) VALUES ({marks})", values)
            else:
                changes = ", ".join(f'"{name}" = ?' for name in FIELDS)
                self.db.execute(f"UPDATE items SET {changes} WHERE id = ?",
                                (*values, self.selected))
        self.clear()
        self.refresh()

    def clear(self):
        self.selected = None
        for entry in self.entries.values():
            entry.delete(0, "end")
        self.table.selection_set(())

    def delete(self):
        if self.selected is None:
            return
        if messagebox.askyesno(TITLE, "Delete this record?"):
            with self.db:
                self.db.execute("DELETE FROM items WHERE id = ?", (self.selected,))
            self.clear()
            self.refresh()


if __name__ == "__main__":
    App().mainloop()
'''


def _identifier(text: str) -> str:
    """Lower-case letters, digits and underscores only."""
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def build(request: str, apps_dir: str = APPS_DIR) -> str:
    """Create a new app from 'name: field, field'. Never overwrites."""
    name_part, separator, field_part = request.partition(":")
    name = _identifier(name_part)[:40]
    fields = list(dict.fromkeys(
        f for f in (_identifier(p)[:30] for p in field_part.split(",")) if f))
    if not separator or not name or not fields:
        return USAGE
    if "id" in fields:
        return "Please use another name than 'id' for that field."
    if len(fields) > 8:
        return "Please use 8 fields or fewer."

    folder = os.path.join(apps_dir, name)
    file_name = f"{name}_app.py"
    title = name.replace("_", " ").title()
    code = (APP_CODE.replace("__TITLE_REPR__", repr(title))
            .replace("__TITLE__", title)
            .replace("__FILE__", file_name)
            .replace("__FIELDS__", repr(tuple(fields))))
    compile(code, file_name, "exec")  # syntax check before saving
    try:
        os.makedirs(folder)
        with open(os.path.join(folder, file_name), "x", encoding="utf-8") as handle:
            handle.write(code)
    except FileExistsError:
        return f"An app called {name} already exists. Choose another name."
    except OSError as error:
        return f"Could not create the app: {error}"
    return (f"Built your {title} app with fields: {', '.join(fields)}.\n"
            f'Run it with:\npython3 "{os.path.join(folder, file_name)}"')
