import sqlite3

conn = sqlite3.connect('database.db', timeout=10)
c = conn.cursor()

# ================= USERS =================
c.execute('''
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT CHECK(role IN ('employee','hr','admin')) DEFAULT 'employee',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
''')

# ================= EMBEDDINGS =================
c.execute('''
CREATE TABLE IF NOT EXISTS embeddings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    embedding BLOB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id)
)
''')

# ================= ATTENDANCE =================
c.execute('''
CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    date DATE,
    check_in TIME,
    check_out TIME,
    status TEXT,
    FOREIGN KEY(user_id) REFERENCES users(id)
)
''')

# ================= LOGS =================
c.execute('''
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    action TEXT,
    status TEXT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id)
)
''')

# ================= DOCUMENTS =================


# ================= NOTIFICATIONS =================
c.execute('''
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    message TEXT,
    is_read INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id)
)
''')

# Ajouter la colonne type si elle n'existe pas
try:
    c.execute("ALTER TABLE notifications ADD COLUMN type TEXT DEFAULT 'info'")
    print("✅ Colonne 'type' ajoutée")
except:
    print("ℹ️ Colonne 'type' existe déjà")

# ================= PLANNING (GLOBAL) =================
c.execute('''
CREATE TABLE IF NOT EXISTS planning (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day_of_week TEXT,
    start_time TEXT,
    end_time TEXT
)
''')
# =======================================================#
c.execute("DROP TABLE IF EXISTS documents")
c.execute('''
CREATE TABLE documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    name TEXT NOT NULL,
    type TEXT CHECK(type IN ('medical','absence','retard','conge','autre')) DEFAULT 'autre',
    filename TEXT,
    filepath TEXT,
    size_kb INTEGER DEFAULT 0,
    comment TEXT,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id)
)
''')
print("✅ Table documents recréée avec toutes les colonnes")

# ================= INSERT DEFAULT PLANNING =================


conn.commit()
conn.close()

print("Database created successfully ✅")