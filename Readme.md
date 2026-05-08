👉 عندك Web App فيها:

🟢 Register
المستخدم يدخل الاسم
يفتح الكاميرا
النظام يصور face
يخزن الصور فـ dataset
يخزن user فـ database
🔴 Login
المستخدم يفتح camera
النظام يتعرف على الوجه
إلا معروف → يدخل dashboard
إلا لا → Unknown
🟡 Dashboard
صفحة user بعد login
🧱 2. Architecture ديال المشروع
Frontend (HTML/CSS/JS)
        ↓
Backend (Python Flask)
        ↓
AI Module (Face Recognition)
        ↓
SQLite Database
        ↓
Dataset (images)
🔥 3. Tools لي غادي تحتاج
🧠 AI / Face
Python
OpenCV
face_recognition (deep learning)
🌐 Backend
Flask (مهم جداً)
💾 Database
SQLite
🎨 Frontend
HTML
CSS
JavaScript (camera access)
📁 4. Structure ديال المشروع
face_project/
│
├── app.py                  # Flask server
├── database.db             # SQLite
│
├── dataset/                # images ديال users
│   └── sara/
│
├── encodings.pkl          # AI features
│
├── templates/             # HTML pages
│   ├── login.html
│   ├── register.html
│   ├── home.html
│
├── static/
│   ├── js/
│   ├── css/
│
├── ai/
│   ├── encode.py
│   ├── recognize.py
│
└── requirements.txt
🟢 5. STEP BY STEP
*********************************
🟢 STEP 1: Install tools
pip install flask opencv-python deepface numpy sqlite3
pip install tensorflow opencv-python flask numpy
pip install tf-keras
********************************
🟢 STEP 2: SQLite Database

📄 database.py

import sqlite3

conn = sqlite3.connect('database.db')
c = conn.cursor()

c.execute('''
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT
)
''')

conn.commit()
conn.close()
🟢 STEP 3: Flask Backend (core)

📄 app.py

from flask import Flask, render_template, request, redirect
import os
import cv2
import sqlite3

app = Flask(__name__)

# home
@app.route('/')
def home():
    return render_template('home.html')


# register page
@app.route('/register')
def register():
    return render_template('register.html')


# save user + capture images
@app.route('/save_user', methods=['POST'])
def save_user():
    name = request.form['name']

    # create folder dataset
    path = f'dataset/{name}'
    if not os.path.exists(path):
        os.makedirs(path)

    # save to database
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("INSERT INTO users (name) VALUES (?)", (name,))
    conn.commit()
    conn.close()

    # capture camera
    cap = cv2.VideoCapture(0)
    count = 0

    while count < 20:
        ret, frame = cap.read()
        if ret:
            cv2.imwrite(f"{path}/img_{count}.jpg", frame)
            count += 1

    cap.release()

    return "User Registered Successfully!"


if __name__ == '__main__':
    app.run(debug=True)
🟢 STEP 4: Register HTML

📄 templates/register.html

<!DOCTYPE html>
<html>
<head>
    <title>Register</title>
</head>
<body>

<h2>Register Face</h2>

<form action="/save_user" method="POST">
    <input type="text" name="name" placeholder="Enter name">
    <button type="submit">Start Camera Register</button>
</form>

</body>
</html>
🟢 STEP 5: Home page
<h1>Face Recognition System</h1>

<a href="/register">Register</a>
<a href="/login">Login</a>
🧠 STEP 6: Encoding faces

📄 ai/encode.py

import face_recognition
import os
import pickle

dataset_path = "dataset"
encodings = []
names = []

for person in os.listdir(dataset_path):
    person_path = os.path.join(dataset_path, person)

    for img_name in os.listdir(person_path):
        img_path = os.path.join(person_path, img_name)

        image = face_recognition.load_image_file(img_path)
        encoding = face_recognition.face_encodings(image)

        if len(encoding) > 0:
            encodings.append(encoding[0])
            names.append(person)

data = {"encodings": encodings, "names": names}

with open("encodings.pkl", "wb") as f:
    pickle.dump(data, f)
🔴 STEP 7: Login (recognition)

📄 ai/recognize.py

import face_recognition
import cv2
import pickle

data = pickle.load(open("encodings.pkl", "rb"))

cap = cv2.VideoCapture(0)

while True:
    ret, frame = cap.read()

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    faces = face_recognition.face_locations(rgb)
    encs = face_recognition.face_encodings(rgb, faces)

    for enc, face in zip(encs, faces):
        matches = face_recognition.compare_faces(data["encodings"], enc)

        name = "Unknown"

        if True in matches:
            matchedIdx = matches.index(True)
            name = data["names"][matchedIdx]

        print("Detected:", name)

    cv2.imshow("Login", frame)

    if cv2.waitKey(1) == 27:
        break

cap.release()
cv2.destroyAllWindows()
🔴 STEP 8: Login HTML (simple)
<h2>Login via Face</h2>
<button onclick="start()">Start Camera Login</button>

<script>
function start(){
    fetch('/login')
}
</script>
🚀 6. How to RUN project
🟢 Step 1
python database.py
🟢 Step 2
python app.py
🟢 Step 3

Open browser:

http://127.0.0.1:5000
🟢 Step 4

Register user → camera → dataset

🟢 Step 5

Run encoding:

python ai/encode.py
🟢 Step 6

Login:

python ai/recognize.py
🎯 7. FINAL FLOW
User → Register (camera)
      ↓
dataset/images saved
      ↓
encode.py
      ↓
encodings.pkl
      ↓
Login (camera)
      ↓
Match → User detected
      ↓
Home page
🔥 8. Résumé simple

✔ Flask = web system
✔ OpenCV = camera
✔ face_recognition = AI brain
✔ SQLite = users
✔ dataset = images register
///////////////////////////////////////////////////////////
REGISTER:
User name
   ↓
Webcam capture
   ↓
dataset/images
   ↓
SQLite user save


LOGIN:
Webcam live
   ↓
Face detection
   ↓
Encoding
   ↓
Compare with dataset
   ↓
Auth result

*************************************************************
🟢 الحل 1: Download manual (أفضل حل)
دخل لهذا الرابط فـ navigateur:

👉
https://github.com/serengil/deepface_models/releases/download/v1.0/arcface_weights.h5

خليه يتحمّل حتى يكمل 100%
🟢 الخطوة 2: حط الملف هنا

دير dossier إلا ما كاينش:

C:\Users\Khawla\.deepface\weights\

وحط فيه:

arcface_weights.h5

📌 مهم بزاف الاسم يكون exact

🟢 الخطوة 3: مسح أي تحميل ناقص

سير ل:

C:\Users\Khawla\.deepface\weights\

إلى لقيتي:

ملف ناقص
أو 0KB
أو corrupted

❌ مسحو

🟢 الخطوة 4: عاود شغل app
python app.py

👉 دابا:
✔ ما غاديش يعاود download
✔ غادي يخدم مباشرة

⚠️ علاش كان كيعـاود كل مرة؟

حيت:

الملف ما تكملش ❌
DeepFace كيشوفو ناقص → كيحاول يعاود download
*********************************************
pip install apscheduler
***********************************