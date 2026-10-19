# 🔐 FaceAttend — Smart Biometric Attendance System

## 📌 À propos du projet

**FaceAttend** est une application web de gestion des présences des employés basée sur la **reconnaissance faciale** deep learning  CNN ==> DeepFace + ArcFace.

Le système utilise une authentification en deux étapes :

1. **Email + mot de passe**
2. **Vérification du visage**

Après authentification, le système enregistre automatiquement la présence de l'employé et détermine son statut selon son planning : **présent, en retard ou absent**.

---

## ✨ Fonctionnalités

- 👤 Inscription des employés
- 📷 Capture du visage avec la webcam
- 🔐 Authentification par email et mot de passe
- 🧠 Reconnaissance faciale avec **DeepFace + ArcFace**
- ✅ Enregistrement automatique des présences
- ⏰ Détection des retards selon le planning
- ❌ Enregistrement automatique des absences
- 📅 Gestion du planning de travail
- 📊 Historique des présences
- ⏱️ Calcul des heures travaillées
- 👥 Gestion des rôles : Employee / HR / Admin
- 📈 Dashboard employé

---

## 🧠 Comment fonctionne le système ?

### Inscription

```text
Utilisateur
    ↓
Nom + Email + Password
    ↓
Enregistrement SQLite
    ↓
Capture Webcam
    ↓
Images du visage
    ↓
dataset/<email>/
```

### Connexion

```text
Email + Password
        ↓
Vérification
        ↓
Capture du visage
        ↓
DeepFace + ArcFace
        ↓
Reconnaissance
        ↓
Présence / Retard
        ↓
Dashboard
```

À la fin de la journée, **APScheduler** vérifie les employés qui n'ont aucune présence enregistrée et les marque automatiquement comme **absents**.

---

## 🛠️ Technologies utilisées

| Technologie | Utilisation |
|---|---|
| Python | Langage principal |
| Flask | Backend Web |
| DeepFace | Reconnaissance faciale |
| ArcFace | Modèle de reconnaissance |
| OpenCV | Webcam et traitement d'images |
| SQLite | Base de données |
| APScheduler | Gestion automatique des absences |
| HTML / CSS | Interface utilisateur |
| JavaScript | Webcam et interactions frontend |

---

## 🏗️ Architecture

```text
HTML / CSS / JavaScript
          ↓
        Flask
       ↙     ↘
DeepFace       SQLite
ArcFace        Database
OpenCV
   ↓
dataset/
```

---

## 💾 Base de données

Le projet utilise **SQLite** avec les principales tables :

- `users` — utilisateurs et rôles
- `attendance` — présences, retards et absences
- `planning` — horaires des employés
- `logs` — journal des actions
- `documents` — documents
- `notifications` — notifications
- `embeddings` — données biométriques prévues par l'architecture

---

## 📁 Structure du projet

```text
deep_learning/
│
├── dataset/
│   ├── ds_model_arcface_...
│   ├── ds_model_arcface_...
│   └── ds_model_facenet_...
│
├── static/
│
├── templates/
│   ├── admin_dashboard.html
│   ├── attendance.html
│   ├── employee_dashboard.html
│   ├── employees.html
│   ├── face_login.html
│   ├── home.html
│   ├── hr_dashboard.html
│   ├── login.html
│   ├── planning.html
│   └── register.html
│
├── uploads/
│   └── documents/
│
├── app.py
├── database.db
├── database.py
├── encodings.pkl
├── README.md
├── requirements.txt
└── run_once.py
```

---

## ⚙️ Installation

### 1. Cloner le projet

```bash
git clone https://github.com/khawla858/deep_learning.git
cd deep_learning
```

### 2. Créer l'environnement

```bash
conda create -n face python=3.10
conda activate face
```

### 3. Installer les dépendances

```bash
pip install flask opencv-python deepface numpy tensorflow tf-keras apscheduler
```

> SQLite est inclus avec Python, il n'est normalement pas nécessaire d'installer `sqlite3` avec pip.

### 4. Initialiser la base de données

```bash
python database.py
```

### 5. Lancer l'application

```bash
python app.py
```

Puis ouvrir :

```text
http://127.0.0.1:5000/login
```

---

## 📊 Logique de présence

Le statut de l'employé est calculé selon son planning :

```text
Connexion à l'heure      → PRESENT
Retard > 10 minutes      → LATE
Aucune présence du jour  → ABSENT
```

L'historique est conservé dans la table `attendance`.

---

## 🔒 Sécurité

Les mots de passe sont stockés sous forme de hash et la reconnaissance faciale constitue une deuxième étape d'authentification.

Les données locales sensibles ne doivent pas être publiées sur GitHub :

```gitignore
database.db
dataset/
__pycache__/
*.pyc
.env
```

---

## 🚀 Améliorations futures

- Dashboard RH complet
- Dashboard administrateur
- Gestion des congés
- Modification des plannings
- Export PDF / Excel
- Notifications RH
- Rapports mensuels
- Statistiques de présence
- Déploiement avec Docker

---



Projet de Génie Informatique combinant **développement web, reconnaissance faciale et gestion intelligente des présences**.
