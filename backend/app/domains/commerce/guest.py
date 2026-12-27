"""Atomically merge public guest product selections, once per merge ID."""
from contextlib import closing
from fastapi import HTTPException
from app.core import database
from app.domains.commerce import user_data


def merge(user_id, data):
    items = {x.product_id: x.quantity for x in data.items}
    if len(items)!=len(data.items) or len(set(data.wishlist))!=len(data.wishlist):
        raise ValueError("Guest selections must be unique.")
    with closing(database.get_writable_connection()) as conn:
        conn.execute("BEGIN IMMEDIATE")
        if not conn.execute("SELECT 1 FROM users WHERE user_id=? AND is_active=1",(user_id,)).fetchone():
            raise PermissionError("Account unavailable.")
        prior=conn.execute("SELECT * FROM v3_guest_merges WHERE merge_id=?",(data.merge_id,)).fetchone()
        if prior and prior["user_id"]!=user_id:
            raise HTTPException(409,"This guest cart has already been linked to another account.")
        adjustments=prior["adjustments"] if prior else 0
        if prior is None:
            for pid,qty in items.items():
                stock=conn.execute("SELECT stock FROM products WHERE id=?",(pid,)).fetchone()
                old=conn.execute("SELECT quantity FROM cart_items WHERE user_id=? AND product_id=?",(user_id,pid)).fetchone()
                if not stock or stock["stock"]<=0:
                    adjustments+=1
                    continue
                original=old["quantity"] if old else 0
                added=max(0,min(qty,stock["stock"]-original,1000-original))
                if added!=qty:
                    adjustments+=1
                if added:
                    conn.execute("""INSERT INTO cart_items(user_id,product_id,quantity) VALUES(?,?,?)
                        ON CONFLICT(user_id,product_id) DO UPDATE SET quantity=excluded.quantity""",(user_id,pid,original+added))
            for pid in data.wishlist:
                if conn.execute("SELECT 1 FROM products WHERE id=?",(pid,)).fetchone():
                    conn.execute("INSERT OR IGNORE INTO wishlists(user_id,product_id) VALUES(?,?)",(user_id,pid))
                else:
                    adjustments+=1
            conn.execute("INSERT INTO v3_guest_merges VALUES(?,?,?)",(data.merge_id,user_id,adjustments))
        conn.commit()
    return {"cart":user_data.get_cart(user_id),"wishlist":user_data.get_wishlist(user_id),"adjustments":adjustments}
