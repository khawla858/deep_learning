from flask import Flask, render_template, request, jsonify, redirect, session, send_file
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import date, datetime
import base64
import cv2
import numpy as np
import os
import sqlite3
from deepface import DeepFace
import hashlib
import threading
from werkzeug.utils import secure_filename


app = Flask(__name__)
app.secret_key = "secret"

db_lock = threading.Lock()

UPLOAD_FOLDER = 'uploads/documents'
ALLOWED_EXTENSIONS = {'pdf', 'jpg', 'jpeg', 'png', 'docx', 'doc'}

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def init_db():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA synchronous=NORMAL")
    conn.commit()
    conn.close()

# ================= NOTIFICATIONS =================
def create_notification(user_id, message, notif_type='info'):
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("""
                INSERT INTO notifications (user_id, message, type, is_read)
                VALUES (?, ?, ?, 0)
            """, (user_id, message, notif_type))
            conn.commit()
        except Exception as e:
            print(f"❌ Erreur notification: {e}")
        finally:
            conn.close()

def get_unread_notifications_count(user_id):
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0", (user_id,))
            count = c.fetchone()[0]
        except Exception as e:
            print(f"❌ Erreur count: {e}")
            count = 0
        finally:
            conn.close()
        return count

def check_and_notify_late(user_id, diff_minutes):
    create_notification(user_id,
        f"⚠️ Vous avez été marqué en retard aujourd'hui ({diff_minutes} min de retard)", 'warning')

def check_and_notify_streak(user_id):
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("""
                SELECT status FROM attendance
                WHERE user_id=? AND status IN ('present','late')
                ORDER BY date DESC LIMIT 5
            """, (user_id,))
            last5 = c.fetchall()
            if len(last5) >= 5 and all(s[0] == 'present' for s in last5):
                create_notification(user_id,
                    "🎉 Félicitations ! Vous êtes à l'heure depuis 5 jours consécutifs !", 'success')
        except Exception as e:
            print(f"❌ Erreur streak: {e}")
        finally:
            conn.close()

def check_and_notify_absences_count(user_id):
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            first_day = date.today().replace(day=1)
            c.execute("""
                SELECT COUNT(*) FROM attendance
                WHERE user_id=? AND date >= ? AND status='absent'
            """, (user_id, first_day))
            absences = c.fetchone()[0]
            if absences >= 3:
                create_notification(user_id,
                    f"⚠️ Vous avez {absences} absences non justifiées ce mois-ci", 'danger')
            elif absences == 1:
                create_notification(user_id,
                    f"⚠️ Vous avez {absences} absence non justifiée ce mois-ci", 'warning')
        except Exception as e:
            print(f"❌ Erreur absences: {e}")
        finally:
            conn.close()

def notify_checkout(user_id, checkout_time):
    create_notification(user_id,
        f"✅ Votre check-out a été enregistré à {checkout_time}", 'success')

# ================= ATTENDANCE =================
def mark_attendance(user_id):
    with db_lock:
        conn = None
        try:
            conn = sqlite3.connect('database.db', timeout=20)
            c = conn.cursor()
            today = date.today()
            day_name = today.strftime("%A")
            now_time = datetime.now()
            now_str = now_time.strftime("%H:%M:%S")

            c.execute("SELECT start_time, end_time FROM planning WHERE day_of_week=?", (day_name,))
            planning = c.fetchone()

            status = "present"
            diff_minutes = 0
            if planning and planning[0]:
                h, m = map(int, planning[0].split(":"))
                planned = now_time.replace(hour=h, minute=m, second=0, microsecond=0)
                diff_minutes = (now_time - planned).seconds // 60
                if diff_minutes > 10:
                    status = "late"

            c.execute("SELECT id, check_in FROM attendance WHERE user_id=? AND date=?", (user_id, today))
            row = c.fetchone()

            if not row:
                c.execute("""
                    INSERT INTO attendance (user_id, date, check_in, status)
                    VALUES (?, ?, ?, ?)
                """, (user_id, today, now_str, status))
                print(f"✅ Check-in créé: {now_str} - Status: {status}")
                if status == "late":
                    threading.Thread(target=check_and_notify_late, args=(user_id, diff_minutes)).start()
                threading.Thread(target=check_and_notify_streak, args=(user_id,)).start()
                threading.Thread(target=check_and_notify_absences_count, args=(user_id,)).start()
            else:
                c.execute("""
                    UPDATE attendance SET check_out=?, status=? WHERE id=?
                """, (now_str, status, row[0]))
                print(f"✅ Check-out mis à jour: {now_str} - Status: {status}")
                threading.Thread(target=notify_checkout, args=(user_id, now_str)).start()

            conn.commit()
        except sqlite3.OperationalError as e:
            print(f"❌ DB verrouillée: {e}")
            if conn: conn.rollback()
        except Exception as e:
            print(f"❌ Erreur mark_attendance: {e}")
            if conn: conn.rollback()
        finally:
            if conn: conn.close()

# ================= ROUTES =================
@app.route('/')
def home():
    return render_template('home.html')

@app.route('/register')
def register_page():
    return render_template("register.html")

@app.route('/save_user', methods=['POST'])
def save_user():
    name = request.form['name']
    email = request.form['email']
    password = request.form['password']
    password_hash = hash_password(password)

    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("SELECT id FROM users WHERE email=?", (email,))
            existing = c.fetchone()
            if existing:
                user_id = existing[0]
            else:
                c.execute("INSERT INTO users (name, email, password_hash, role) VALUES (?,?,?,?)",
                          (name, email, password_hash, 'employee'))
                conn.commit()
                user_id = c.lastrowid
        except Exception as e:
            print(f"❌ Erreur save_user: {e}")
            return "Erreur lors de l'enregistrement"
        finally:
            conn.close()

    folder = f"dataset/{email}"
    os.makedirs(folder, exist_ok=True)
    cap = cv2.VideoCapture(0)
    count = 0
    while count < 10:
        ret, frame = cap.read()
        if ret:
            cv2.imwrite(f"{folder}/{count}.jpg", frame)
            count += 1
    cap.release()
    return redirect('/login')

@app.route('/login')
def login_page():
    return render_template("login.html")

@app.route('/login_auth', methods=['POST'])
def login_auth():
    email = request.form['email']
    password = request.form['password']
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("SELECT * FROM users WHERE email=?", (email,))
            user = c.fetchone()
        except Exception as e:
            return "Erreur de base de données"
        finally:
            conn.close()
    if not user:
        return "User not found"
    if user[3] != hash_password(password):
        return "Wrong password"
    session["pending_user_id"] = user[0]
    session["pending_email"] = user[2]
    session["pending_role"] = user[4]
    return redirect("/face_check")

@app.route('/face_check')
def face_check():
    return render_template("face_login.html")

@app.route('/login_face', methods=['POST'])
def login_face():
    if "pending_user_id" not in session:
        return jsonify({"result": "Password required first"})
    data_json = request.get_json()
    if not data_json:
        return jsonify({"result": "No image data"})
    img_data = data_json.get("image")
    if not img_data:
        return jsonify({"result": "Image missing"})
    img_data = img_data.split(",")[1]
    img_bytes = base64.b64decode(img_data)
    np_arr = np.frombuffer(img_bytes, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if frame is None:
        return jsonify({"result": "Invalid image"})
    try:
        result = DeepFace.find(img_path=frame, db_path="dataset",
                               model_name="ArcFace", enforce_detection=False)
        if len(result) > 0 and len(result[0]) > 0:
            identity_path = result[0].iloc[0]["identity"]
            email = identity_path.split("\\")[1]
            if email != session["pending_email"]:
                return jsonify({"result": "Face does not match account"})
            with db_lock:
                conn = sqlite3.connect('database.db', timeout=20)
                c = conn.cursor()
                try:
                    c.execute("SELECT * FROM users WHERE email=?", (email,))
                    user = c.fetchone()
                except Exception as e:
                    return jsonify({"result": "Database error"})
                finally:
                    conn.close()
            if not user:
                return jsonify({"result": "User not found"})
            session["user_id"] = user[0]
            session["user"] = user[1]
            session["role"] = user[4]
            threading.Thread(target=mark_attendance, args=(user[0],)).start()
            session.pop("pending_user_id", None)
            session.pop("pending_email", None)
            session.pop("pending_role", None)
            if user[4] == "admin":
                return jsonify({"redirect": "/admin"})
            elif user[4] == "hr":
                return jsonify({"redirect": "/hr"})
            else:
                return jsonify({"redirect": "/employee"})
        else:
            return jsonify({"result": "Unknown face"})
    except Exception as e:
        print("ERROR:", e)
        return jsonify({"result": "error"})

@app.route('/employee')
def employee():
    if "user_id" not in session:
        return redirect("/login")
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("SELECT name, email FROM users WHERE id=?", (session["user_id"],))
            user = c.fetchone()
            c.execute("""
                SELECT date, check_in, check_out, status FROM attendance
                WHERE user_id=? ORDER BY date DESC
            """, (session["user_id"],))
            attendance = c.fetchall()
        except Exception as e:
            print(f"❌ Erreur employee: {e}")
            user = None
            attendance = []
        finally:
            conn.close()
    return render_template("employee_dashboard.html", user=user, attendance=attendance)

@app.route('/hr')
def hr():
    return "HR Dashboard 🧑‍💼"

@app.route('/admin')
def admin():
    if "user_id" not in session or session.get("role") != "admin":
        return redirect("/login")
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("SELECT id, name, email, role, created_at FROM users ORDER BY created_at DESC")
            users = c.fetchall()
        finally:
            conn.close()
    return render_template("admin_dashboard.html", users=users)

@app.route('/admin/api/users')
def admin_api_users():
    if session.get("role") != "admin":
        return jsonify([]), 403
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        c.execute("SELECT id, name, email, role, created_at FROM users ORDER BY created_at DESC")
        rows = c.fetchall()
        conn.close()
    return jsonify([{"id":r[0],"name":r[1],"email":r[2],"role":r[3],"created_at":r[4]} for r in rows])

@app.route('/admin/api/attendance_all')
def admin_api_attendance_all():
    if session.get("role") != "admin":
        return jsonify([]), 403
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        c.execute("SELECT user_id, date, check_in, check_out, status FROM attendance ORDER BY date DESC")
        rows = c.fetchall()
        conn.close()
    return jsonify([{"user_id":r[0],"date":str(r[1]),"check_in":r[2],"check_out":r[3],"status":r[4]} for r in rows])

@app.route('/admin/add_user', methods=['POST'])
def admin_add_user():
    if session.get("role") != "admin":
        return jsonify({"error": "Unauthorized"}), 403
    data = request.get_json()
    name = data.get("name", "").strip()
    email = data.get("email", "").strip()
    password = data.get("password", "")
    role = data.get("role", "employee")
    if not name or not email or not password:
        return jsonify({"error": "Champs manquants"}), 400
    if role not in ("employee", "hr", "admin"):
        return jsonify({"error": "Rôle invalide"}), 400
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("INSERT INTO users (name, email, password_hash, role) VALUES (?,?,?,?)",
                      (name, email, hash_password(password), role))
            conn.commit()
            user_id = c.lastrowid
        except sqlite3.IntegrityError:
            return jsonify({"error": "Email déjà utilisé"}), 409
        finally:
            conn.close()
    os.makedirs(f"dataset/{email}", exist_ok=True)
    return jsonify({"success": True, "id": user_id})

@app.route('/admin/update_user/<int:uid>', methods=['POST'])
def admin_update_user(uid):
    if session.get("role") != "admin":
        return jsonify({"error": "Unauthorized"}), 403
    data = request.get_json()
    name = data.get("name", "").strip()
    email = data.get("email", "").strip()
    role = data.get("role", "employee")
    password = data.get("password", "")
    if role not in ("employee", "hr", "admin"):
        return jsonify({"error": "Rôle invalide"}), 400
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            if password:
                c.execute("UPDATE users SET name=?, email=?, role=?, password_hash=? WHERE id=?",
                          (name, email, role, hash_password(password), uid))
            else:
                c.execute("UPDATE users SET name=?, email=?, role=? WHERE id=?", (name, email, role, uid))
            conn.commit()
        except sqlite3.IntegrityError:
            return jsonify({"error": "Email déjà utilisé"}), 409
        finally:
            conn.close()
    return jsonify({"success": True})

@app.route('/admin/delete_user/<int:uid>', methods=['POST'])
def admin_delete_user(uid):
    if session.get("role") != "admin":
        return jsonify({"error": "Unauthorized"}), 403
    if uid == session["user_id"]:
        return jsonify({"error": "Vous ne pouvez pas vous supprimer vous-même"}), 400
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("SELECT email FROM users WHERE id=?", (uid,))
            row = c.fetchone()
            if row:
                import shutil
                folder = f"dataset/{row[0]}"
                if os.path.exists(folder):
                    shutil.rmtree(folder)
            c.execute("DELETE FROM attendance WHERE user_id=?", (uid,))
            c.execute("DELETE FROM notifications WHERE user_id=?", (uid,))
            c.execute("DELETE FROM documents WHERE user_id=?", (uid,))
            c.execute("DELETE FROM users WHERE id=?", (uid,))
            conn.commit()
        finally:
            conn.close()
    return jsonify({"success": True})

# ================= API EMPLOYEE =================
@app.route('/api/profile')
def profile():
    if "user_id" not in session:
        return jsonify({"error": "not logged in"}), 401
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("SELECT name, email, role FROM users WHERE id=?", (session["user_id"],))
            user = c.fetchone()
        except Exception as e:
            user = None
        finally:
            conn.close()
    return jsonify({
        "name": user[0] if user else "Inconnu",
        "email": user[1] if user else "",
        "role": user[2] if user else "employee"
    })

@app.route('/api/attendance')
def attendance_api():
    if "user_id" not in session:
        return jsonify({"error": "not logged in"}), 401
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("""
                SELECT date, check_in, check_out, status FROM attendance
                WHERE user_id=? ORDER BY date DESC
            """, (session["user_id"],))
            data = c.fetchall()
        except Exception as e:
            data = []
        finally:
            conn.close()
    return jsonify(data)

@app.route('/api/work_hours')
def work_hours():
    if "user_id" not in session:
        return jsonify({"error": "not logged in"}), 401
    user_id = session["user_id"]

    def to_minutes(t):
        if not t: return None
        parts = t.split(":")
        if len(parts) < 2: return None
        return int(parts[0]) * 60 + int(parts[1])

    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("""
                SELECT check_in, check_out FROM attendance
                WHERE user_id=? AND check_out IS NOT NULL
            """, (user_id,))
            rows = c.fetchall()
            total_minutes = 0
            for cin, cout in rows:
                s = to_minutes(cin)
                e = to_minutes(cout)
                if s is not None and e is not None:
                    total_minutes += (e - s)
            c.execute("""
                SELECT day_of_week, start_time, end_time FROM planning
                ORDER BY CASE day_of_week
                    WHEN 'Monday' THEN 1 WHEN 'Tuesday' THEN 2
                    WHEN 'Wednesday' THEN 3 WHEN 'Thursday' THEN 4
                    WHEN 'Friday' THEN 5 WHEN 'Saturday' THEN 6
                    WHEN 'Sunday' THEN 7 END
            """)
            planning = c.fetchall()
        except Exception as e:
            total_minutes = 0
            planning = []
        finally:
            conn.close()
    return jsonify({
        "total_hours": total_minutes // 60,
        "total_minutes": total_minutes % 60,
        "planning": planning
    })

@app.route('/api/planning')
def planning():
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("SELECT day_of_week, start_time, end_time FROM planning")
            data = c.fetchall()
        except Exception as e:
            data = []
        finally:
            conn.close()
    return jsonify(data)

# ================= NOTIFICATIONS API =================
@app.route('/api/notifications')
def get_notifications():
    if "user_id" not in session:
        return jsonify({"error": "not logged in"}), 401
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("""
                SELECT id, message, type, is_read, created_at FROM notifications
                WHERE user_id=? ORDER BY created_at DESC LIMIT 50
            """, (session["user_id"],))
            notifs = c.fetchall()
        except Exception as e:
            notifs = []
        finally:
            conn.close()
    return jsonify([{
        "id": n[0], "message": n[1], "type": n[2] if len(n) > 2 else "info",
        "is_read": n[3] if len(n) > 3 else 0,
        "created_at": n[4] if len(n) > 4 else None
    } for n in notifs])

@app.route('/api/notifications/unread_count')
def unread_notifications_count():
    if "user_id" not in session:
        return jsonify({"count": 0})
    count = get_unread_notifications_count(session["user_id"])
    return jsonify({"count": count})

@app.route('/api/notifications/mark_read', methods=['POST'])
def mark_notification_read():
    if "user_id" not in session:
        return jsonify({"error": "not logged in"}), 401
    data = request.get_json()
    notif_id = data.get('id')
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("UPDATE notifications SET is_read=1 WHERE id=? AND user_id=?",
                      (notif_id, session["user_id"]))
            conn.commit()
        except Exception as e:
            print(f"❌ Erreur mark_read: {e}")
        finally:
            conn.close()
    return jsonify({"success": True})

@app.route('/api/notifications/mark_all_read', methods=['POST'])
def mark_all_notifications_read():
    if "user_id" not in session:
        return jsonify({"error": "not logged in"}), 401
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("UPDATE notifications SET is_read=1 WHERE user_id=? AND is_read=0",
                      (session["user_id"],))
            conn.commit()
        except Exception as e:
            print(f"❌ Erreur mark_all: {e}")
        finally:
            conn.close()
    return jsonify({"success": True})

# ================= DOCUMENTS API =================
@app.route('/api/documents', methods=['GET'])
def get_documents():
    if "user_id" not in session:
        return jsonify({"error": "not logged in"}), 401
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("""
                SELECT id, name, type, filename, size_kb, comment, uploaded_at
                FROM documents WHERE user_id=? ORDER BY uploaded_at DESC
            """, (session["user_id"],))
            rows = c.fetchall()
        except Exception as e:
            print(f"❌ Erreur get_documents: {e}")
            rows = []
        finally:
            conn.close()
    return jsonify([{
        "id": r[0], "name": r[1], "type": r[2],
        "filename": r[3], "size_kb": r[4],
        "comment": r[5], "uploaded_at": r[6]
    } for r in rows])

@app.route('/api/documents/upload', methods=['POST'])
def upload_document():
    if "user_id" not in session:
        return jsonify({"error": "not logged in"}), 401
    if 'file' not in request.files:
        return jsonify({"error": "Fichier manquant"}), 400
    file = request.files['file']
    if not file.filename or not allowed_file(file.filename):
        return jsonify({"error": "Format non autorisé (PDF, JPG, PNG, DOCX uniquement)"}), 400
    doc_type = request.form.get('type', 'autre')
    doc_name = request.form.get('name', '').strip() or file.filename
    comment = request.form.get('comment', '').strip()
    user_id = session["user_id"]
    folder = os.path.join(UPLOAD_FOLDER, str(user_id))
    os.makedirs(folder, exist_ok=True)
    filename = secure_filename(file.filename)
    filepath = os.path.join(folder, filename)
    file.save(filepath)
    size_kb = os.path.getsize(filepath) // 1024
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("""
                INSERT INTO documents (user_id, name, type, filename, filepath, size_kb, comment)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (user_id, doc_name, doc_type, filename, filepath, size_kb, comment))
            conn.commit()
            doc_id = c.lastrowid
        except Exception as e:
            print(f"❌ Erreur upload: {e}")
            return jsonify({"error": "Erreur base de données"}), 500
        finally:
            conn.close()
    return jsonify({"success": True, "id": doc_id})

@app.route('/api/documents/<int:doc_id>/download')
def download_document(doc_id):
    if "user_id" not in session:
        return jsonify({"error": "not logged in"}), 401
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("SELECT filepath, filename FROM documents WHERE id=? AND user_id=?",
                      (doc_id, session["user_id"]))
            row = c.fetchone()
        finally:
            conn.close()
    if not row or not os.path.exists(row[0]):
        return jsonify({"error": "Document introuvable"}), 404
    return send_file(row[0], as_attachment=True, download_name=row[1])

@app.route('/api/documents/<int:doc_id>/delete', methods=['POST'])
def delete_document(doc_id):
    if "user_id" not in session:
        return jsonify({"error": "not logged in"}), 401
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            c.execute("SELECT filepath FROM documents WHERE id=? AND user_id=?",
                      (doc_id, session["user_id"]))
            row = c.fetchone()
            if row and os.path.exists(row[0]):
                os.remove(row[0])
            c.execute("DELETE FROM documents WHERE id=? AND user_id=?",
                      (doc_id, session["user_id"]))
            conn.commit()
        except Exception as e:
            print(f"❌ Erreur delete: {e}")
        finally:
            conn.close()
    return jsonify({"success": True})

# ================= SCHEDULER =================
def mark_absent_users():
    with db_lock:
        conn = sqlite3.connect('database.db', timeout=20)
        c = conn.cursor()
        try:
            today = date.today()
            c.execute("SELECT id FROM users")
            users = c.fetchall()
            for (user_id,) in users:
                c.execute("SELECT id, check_in FROM attendance WHERE user_id=? AND date=?", (user_id, today))
                row = c.fetchone()
                if not row:
                    c.execute("INSERT INTO attendance (user_id, date, status) VALUES (?,?,?)",
                              (user_id, today, "absent"))
                elif row[1] is None:
                    c.execute("UPDATE attendance SET status='absent' WHERE user_id=? AND date=? AND check_in IS NULL",
                              (user_id, today))
            conn.commit()
            print(f"✅ Absence marking completed for {today}")
        except Exception as e:
            print(f"❌ Erreur mark_absent_users: {e}")
            conn.rollback()
        finally:
            conn.close()

scheduler = BackgroundScheduler()
scheduler.add_job(mark_absent_users, 'cron', hour=23, minute=59)

# ================= RUN =================
init_db()
if __name__ == "__main__":
    init_db()
    scheduler.start()
    app.run(debug=False)