"""
SmartMart Inventory Manager
---------------------------------
SQL + Python Mini Project (GUI)
- Tech: Python 3.x, Tkinter (ttk), SQLite3, CSV
- Features:
    • Product CRUD (add/update/delete)
    • Purchase / Sale / Adjust stock with automatic quantity update
    • Search & filter
    • Low-stock highlighting + Dashboard KPIs
    • Export products / transactions to CSV
    • Sample seed data auto-inserted on first run

How to run:
    python smartmart_inventory.py

File is self-contained and will create 'smartmart.db' in the same folder.
"""

import os
import csv
import sqlite3
from datetime import datetime, date
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

DB_FILE = "smartmart.db"

# ------------------------------
# Database Layer
# ------------------------------
class DB:
    def __init__(self, path=DB_FILE):
        self.path = path
        self.conn = sqlite3.connect(self.path)
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self.init()

    def init(self):
        cur = self.conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT,
                price REAL NOT NULL CHECK(price >= 0),
                quantity INTEGER NOT NULL DEFAULT 0 CHECK(quantity >= 0),
                reorder_level INTEGER NOT NULL DEFAULT 5 CHECK(reorder_level >= 0),
                added_on TEXT NOT NULL,
                updated_on TEXT NOT NULL
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                type TEXT NOT NULL CHECK(type IN ('PURCHASE','SALE','ADJUST')),
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                unit_price REAL NOT NULL CHECK(unit_price >= 0),
                total REAL NOT NULL CHECK(total >= 0),
                ts TEXT NOT NULL,
                note TEXT,
                FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
            );
            """
        )
        self.conn.commit()
        self.seed()

    def seed(self):
        cur = self.conn.cursor()
        cur.execute("SELECT COUNT(*) FROM products;")
        count = cur.fetchone()[0]
        if count == 0:
            now = datetime.now().isoformat(sep=" ", timespec="seconds")
            products = [
                ("Parle-G Biscuit 100g", "Grocery", 10.0, 120, 20, now, now),
                ("Amul Milk 500ml", "Dairy", 30.0, 80, 25, now, now),
                ("Fortune Oil 1L", "Grocery", 140.0, 40, 10, now, now),
                ("Maggi Noodles Pack", "Snacks", 14.0, 200, 30, now, now),
                ("Dettol Soap 75g", "Toiletries", 40.0, 65, 10, now, now),
            ]
            cur.executemany(
                """
                INSERT INTO products(name, category, price, quantity, reorder_level, added_on, updated_on)
                VALUES(?,?,?,?,?,?,?)
                """,
                products,
            )
            self.conn.commit()

    # Product CRUD
    def add_product(self, name, category, price, quantity, reorder_level):
        now = datetime.now().isoformat(sep=" ", timespec="seconds")
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO products(name, category, price, quantity, reorder_level, added_on, updated_on)
            VALUES(?,?,?,?,?,?,?)
            """,
            (name, category, price, quantity, reorder_level, now, now),
        )
        self.conn.commit()
        return cur.lastrowid

    def update_product(self, pid, name, category, price, quantity, reorder_level):
        now = datetime.now().isoformat(sep=" ", timespec="seconds")
        self.conn.execute(
            """
            UPDATE products
            SET name=?, category=?, price=?, quantity=?, reorder_level=?, updated_on=?
            WHERE id=?
            """,
            (name, category, price, quantity, reorder_level, now, pid),
        )
        self.conn.commit()

    def delete_product(self, pid):
        self.conn.execute("DELETE FROM products WHERE id=?", (pid,))
        self.conn.commit()

    def list_products(self, keyword=""):
        cur = self.conn.cursor()
        if keyword:
            kw = f"%{keyword.strip()}%"
            cur.execute(
                """
                SELECT id, name, category, price, quantity, reorder_level, added_on, updated_on
                FROM products
                WHERE name LIKE ? OR category LIKE ?
                ORDER BY name
                """,
                (kw, kw),
            )
        else:
            cur.execute(
                """
                SELECT id, name, category, price, quantity, reorder_level, added_on, updated_on
                FROM products
                ORDER BY name
                """
            )
        return cur.fetchall()

    def get_product(self, pid):
        cur = self.conn.cursor()
        cur.execute(
            "SELECT id, name, category, price, quantity, reorder_level FROM products WHERE id=?",
            (pid,),
        )
        return cur.fetchone()

    # Transactions & stock movement
    def add_transaction(self, product_id, ttype, quantity, unit_price, note=""):
        assert ttype in ("PURCHASE", "SALE", "ADJUST")
        cur = self.conn.cursor()
        cur.execute("SELECT quantity FROM products WHERE id=?", (product_id,))
        row = cur.fetchone()
        if not row:
            raise ValueError("Product not found")
        current_qty = row[0]

        if ttype == "PURCHASE":
            new_qty = current_qty + quantity
        elif ttype == "SALE":
            if quantity > current_qty:
                raise ValueError("Not enough stock")
            new_qty = current_qty - quantity
        else:  # ADJUST
            new_qty = quantity
            if new_qty < 0:
                raise ValueError("Qty cannot be negative")

        now = datetime.now().isoformat(sep=" ", timespec="seconds")
        self.conn.execute(
            "UPDATE products SET quantity=?, updated_on=? WHERE id=?",
            (new_qty, now, product_id),
        )

        total = quantity * unit_price

        self.conn.execute(
            """
            INSERT INTO transactions(product_id, type, quantity, unit_price, total, ts, note)
            VALUES(?,?,?,?,?,?,?)
            """,
            (product_id, ttype, quantity, unit_price, total, now, note),
        )
        self.conn.commit()

    def list_transactions(self, date_from=None, date_to=None, keyword=""):
        cur = self.conn.cursor()
        base = (
            "SELECT t.id, p.name, t.type, t.quantity, t.unit_price, t.total, t.ts, t.note "
            "FROM transactions t JOIN products p ON p.id=t.product_id WHERE 1=1"
        )
        params = []
        if date_from:
            base += " AND date(t.ts) >= date(?)"
            params.append(date_from)
        if date_to:
            base += " AND date(t.ts) <= date(?)"
            params.append(date_to)
        if keyword:
            base += " AND p.name LIKE ?"
            params.append(f"%{keyword}%")
        base += " ORDER BY t.ts DESC"
        cur.execute(base, params)
        return cur.fetchall()

    # Dashboard Stats
    def kpis(self):
        cur = self.conn.cursor()
        cur.execute("SELECT COUNT(*) FROM products")
        total_products = cur.fetchone()[0]

        cur.execute("SELECT SUM(quantity*price) FROM products")
        inv_value = cur.fetchone()[0] or 0.0

        today = date.today().isoformat()
        cur.execute(
            "SELECT SUM(total) FROM transactions WHERE type='SALE' AND date(ts)=date(?)",
            (today,),
        )
        today_sales = cur.fetchone()[0] or 0.0

        cur.execute("SELECT COUNT(*) FROM products WHERE quantity <= reorder_level")
        low_stock = cur.fetchone()[0]

        return {
            "total_products": total_products,
            "inventory_value": inv_value,
            "today_sales": today_sales,
            "low_stock": low_stock,
        }


# ------------------------------
# GUI Layer
# ------------------------------
class SmartMartApp:
    def __init__(self, root):
        self.root = root
        self.root.title("SmartMart Inventory Manager")
        self.root.geometry("1150x720")
        self.db = DB()

        style = ttk.Style()
        style.theme_use("clam")

        self.make_header()
        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.make_dashboard_tab()
        self.make_products_tab()
        self.make_transactions_tab()

        self.refresh_dashboard()

    # Header
    def make_header(self):
        bar = ttk.Frame(self.root)
        bar.pack(fill=tk.X)
        ttk.Label(bar, text="SmartMart Inventory Manager", font=("Segoe UI", 18, "bold")).pack(side=tk.LEFT, padx=10, pady=8)

    # Dashboard Tab
    def make_dashboard_tab(self):
        self.tab_dash = ttk.Frame(self.nb)
        self.nb.add(self.tab_dash, text="Dashboard")

        kpi_frame = ttk.Frame(self.tab_dash)
        kpi_frame.pack(fill=tk.X, padx=10, pady=10)

        self.kpi_total = self.kpi_card(kpi_frame, "Total Products", "0")
        self.kpi_value = self.kpi_card(kpi_frame, "Inventory Value (₹)", "0.00")
        self.kpi_today = self.kpi_card(kpi_frame, "Today's Sales (₹)", "0.00")
        self.kpi_low = self.kpi_card(kpi_frame, "Low Stock Items", "0")

        # low stock table
        table_frame = ttk.LabelFrame(self.tab_dash, text="Low Stock (<= Reorder Level)")
        table_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        cols = ("ID", "Name", "Category", "Price", "Qty", "Reorder")
        self.tv_low = ttk.Treeview(table_frame, columns=cols, show="headings", height=12)
        for c in cols:
            self.tv_low.heading(c, text=c)
        self.tv_low.pack(fill=tk.BOTH, expand=True)

    def kpi_card(self, parent, title, value):
        frame = ttk.Frame(parent)
        frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=8)
        ttk.Label(frame, text=title, font=("Segoe UI", 11)).pack(anchor=tk.W, pady=(8, 0))
        lbl = ttk.Label(frame, text=value, font=("Segoe UI", 20, "bold"))
        lbl.pack(anchor=tk.W, pady=(2, 8))
        return lbl

    def refresh_dashboard(self):
        k = self.db.kpis()
        self.kpi_total.config(text=str(k["total_products"]))
        self.kpi_value.config(text=f"{k['inventory_value']:.2f}")
        self.kpi_today.config(text=f"{k['today_sales']:.2f}")
        self.kpi_low.config(text=str(k["low_stock"]))

        for r in self.tv_low.get_children():
            self.tv_low.delete(r)
        for row in self.db.list_products():
            pid, name, cat, price, qty, rl, *_ = row
            if qty <= rl:
                self.tv_low.insert("", tk.END, values=(pid, name, cat, price, qty, rl))

    # Products Tab
    def make_products_tab(self):
        self.tab_prod = ttk.Frame(self.nb)
        self.nb.add(self.tab_prod, text="Products")

        top = ttk.Frame(self.tab_prod)
        top.pack(fill=tk.X, padx=10, pady=6)

        self.ent_search = ttk.Entry(top, width=20)
        self.ent_search.pack(side=tk.LEFT)
        ttk.Button(top, text="Search", command=self.refresh_products).pack(side=tk.LEFT, padx=6)

        mid = ttk.Frame(self.tab_prod)
        mid.pack(fill=tk.X, padx=10)

        form = ttk.LabelFrame(mid, text="Product Details")
        form.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10), pady=8)

        self.var_pid = tk.StringVar()
        self.var_name = tk.StringVar()
        self.var_cat = tk.StringVar()
        self.var_price = tk.StringVar()
        self.var_qty = tk.StringVar()
        self.var_rl = tk.StringVar()

        def add_row(label, widget):
            row = ttk.Frame(form)
            row.pack(fill=tk.X, padx=10, pady=4)
            ttk.Label(row, text=label, width=16).pack(side=tk.LEFT)
            widget.pack(side=tk.LEFT, fill=tk.X, expand=True)

        add_row("Product ID", ttk.Entry(form, textvariable=self.var_pid, state="readonly"))
        add_row("Name *", ttk.Entry(form, textvariable=self.var_name))
        add_row("Category", ttk.Entry(form, textvariable=self.var_cat))
        add_row("Price (₹) *", ttk.Entry(form, textvariable=self.var_price))
        add_row("Quantity *", ttk.Entry(form, textvariable=self.var_qty))
        add_row("Reorder Level", ttk.Entry(form, textvariable=self.var_rl))

        btns = ttk.Frame(form)
        btns.pack(fill=tk.X, padx=10, pady=(6, 10))
        ttk.Button(btns, text="Add", command=self.add_product).pack(side=tk.LEFT)
        ttk.Button(btns, text="Update", command=self.update_product).pack(side=tk.LEFT, padx=6)
        ttk.Button(btns, text="Delete", command=self.delete_product).pack(side=tk.LEFT)
        ttk.Button(btns, text="Clear", command=self.clear_form).pack(side=tk.LEFT, padx=6)

        # Table
        table_frame = ttk.LabelFrame(mid, text="Products")
        table_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, pady=8)

        cols = ("ID", "Name", "Category", "Price", "Qty", "Reorder", "Added", "Updated")
        self.tv_prod = ttk.Treeview(table_frame, columns=cols, show="headings")
        for c in cols:
            self.tv_prod.heading(c, text=c)
        self.tv_prod.pack(fill=tk.BOTH, expand=True)
        self.tv_prod.bind("<<TreeviewSelect>>", self.on_select_product)

        self.refresh_products()

    def refresh_products(self):
        keyword = self.ent_search.get().strip()
        for r in self.tv_prod.get_children():
            self.tv_prod.delete(r)
        for row in self.db.list_products(keyword=keyword):
            self.tv_prod.insert("", tk.END, values=row)
        self.refresh_dashboard()

    def on_select_product(self, event=None):
        sel = self.tv_prod.selection()
        if not sel:
            return
        values = self.tv_prod.item(sel[0], "values")
        pid, name, cat, price, qty, rl, *_ = values
        self.var_pid.set(pid)
        self.var_name.set(name)
        self.var_cat.set(cat)
        self.var_price.set(str(price))
        self.var_qty.set(str(qty))
        self.var_rl.set(str(rl))

    def clear_form(self):
        for v in (self.var_pid, self.var_name, self.var_cat, self.var_price, self.var_qty, self.var_rl):
            v.set("")
        self.tv_prod.selection_remove(self.tv_prod.selection())

    def add_product(self):
        try:
            name = self.var_name.get().strip()
            if not name:
                raise ValueError("Name is required")
            category = self.var_cat.get().strip()
            price = float(self.var_price.get())
            qty = int(self.var_qty.get())
            rl = int(self.var_rl.get() or 5)
            self.db.add_product(name, category, price, qty, rl)
            self.refresh_products()
              messagebox.showinfo("Added", "Product added")



