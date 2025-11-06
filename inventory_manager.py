"""
Smart Inventory Manager - Mini Project
--------------------------------------

Features:
• Add Product (Name, Price, Quantity)
• View All Products (Searchable table)
• Delete Product
• SQLite Database – inventory.db (auto create)

Run:
python inventory_manager.py
"""

import sqlite3
from tkinter import *
from tkinter import ttk, messagebox

# Database Handling
def connect_db():
    conn = sqlite3.connect("inventory.db")
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        price REAL,
        qty INTEGER
        )
    """)
    conn.commit()
    conn.close()

connect_db()

# Add product
def add_product():
    if name_var.get() == "" or price_var.get() == "" or qty_var.get() == "":
        messagebox.showwarning("Input Error", "All fields required!")
        return
    
    conn = sqlite3.connect("inventory.db")
    cur = conn.cursor()
    cur.execute("INSERT INTO products(name, price, qty) VALUES (?, ?, ?)",
                (name_var.get(), price_var.get(), qty_var.get()))
    conn.commit()
    conn.close()
    
    show_products()
    clear_fields()
    messagebox.showinfo("Success", "Product Added!")

# Fetch & Show products in Table
def show_products():
    conn = sqlite3.connect("inventory.db")
    cur = conn.cursor()
    cur.execute("SELECT * FROM products")
    rows = cur.fetchall()
    table.delete(*table.get_children())
    for row in rows:
        table.insert("", END, values=row)
    conn.close()

def clear_fields():
    name_var.set("")
    price_var.set("")
    qty_var.set("")

# Search product
def search_product():
    key = search_var.get()
    conn = sqlite3.connect("inventory.db")
    cur = conn.cursor()
    cur.execute("SELECT * FROM products WHERE name LIKE ?", ('%' + key + '%',))
    rows = cur.fetchall()
    table.delete(*table.get_children())
    for row in rows:
        table.insert("", END, values=row)
    conn.close()

# Delete Product
def delete_product():
    selected = table.selection()
    if not selected:
        messagebox.showwarning("Select Product", "Please select a product to delete")
        return
    
    product_id = table.item(selected)["values"][0]
    
    conn = sqlite3.connect("inventory.db")
    cur = conn.cursor()
    cur.execute("DELETE FROM products WHERE id=?", (product_id,))
    conn.commit()
    conn.close()
    
    show_products()
    messagebox.showinfo("Deleted", "Product removed!")

# GUI Start
root = Tk()
root.title("Smart Inventory Manager")
root.geometry("700x500")
root.config(bg="lightblue")

# Variables
name_var = StringVar()
price_var = StringVar()
qty_var = StringVar()
search_var = StringVar()

Label(root, text="Smart Inventory Manager", font=("Arial", 20, "bold"), bg="lightblue").pack(pady=10)

frame = Frame(root, bg="lightblue")
frame.pack()

Label(frame, text="Product Name:", bg="lightblue").grid(row=0, column=0, padx=10, pady=5)
Entry(frame, textvariable=name_var).grid(row=0, column=1)

Label(frame, text="Price:", bg="lightblue").grid(row=1, column=0, padx=10, pady=5)
Entry(frame, textvariable=price_var).grid(row=1, column=1)

Label(frame, text="Quantity:", bg="lightblue").grid(row=2, column=0, padx=10, pady=5)
Entry(frame, textvariable=qty_var).grid(row=2, column=1)

Button(frame, text="Add Product", command=add_product, bg="green", fg="white").grid(row=3, column=0, pady=10)
Button(frame, text="Clear", command=clear_fields, bg="orange", fg="white").grid(row=3, column=1)

# Search Bar
Label(root, text="Search:", bg="lightblue").pack()
Entry(root, textvariable=search_var).pack()
Button(root, text="Search", command=search_product, bg="purple", fg="white").pack(pady=5)

# Product Table
table = ttk.Treeview(root, columns=("ID", "Name", "Price", "Qty"), show="headings", height=10)
table.pack(pady=10)

table.heading("ID", text="ID")
table.heading("Name", text="Name")
table.heading("Price", text="Price")
table.heading("Qty", text="Qty")

Button(root, text="Delete Selected", command=delete_product, bg="red", fg="white").pack(pady=10)

show_products()
root.mainloop()
