import sqlite3, hashlib

def hash_password(p):
    return hashlib.sha256(p.encode()).hexdigest()

conn = sqlite3.connect('database.db')
c = conn.cursor()
c.execute("INSERT INTO users (name, email, password_hash, role) VALUES (?,?,?,?)",
    ("Admin", "admin@company.ma", hash_password("admin123"), "admin"))
conn.commit()
conn.close()
print("Admin créé ✅")