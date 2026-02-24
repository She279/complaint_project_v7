# CampusVoice — Campus Complaint Portal

A full Django web application for filing and managing campus complaints.

---

## 🚀 Quick Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Run migrations
```bash
python manage.py makemigrations
python manage.py migrate
```

### 3. Start the server
```bash
python manage.py runserver
```

### 4. Open in browser
```
http://127.0.0.1:8000/
```

---

## 📁 Project Structure

```
complaint_project/
├── core/                  # Django project settings & URLs
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── complaints/            # Main app
│   ├── models.py          # Student, Authority, Complaint models
│   ├── views.py           # All views
│   ├── urls.py            # URL routes
│   └── templates/
│       └── complaints/
│           ├── base.html
│           ├── home.html
│           ├── student_signup.html
│           ├── student_login.html
│           ├── student_dashboard.html
│           ├── file_complaint.html
│           ├── authority_signup.html
│           ├── authority_login.html
│           ├── authority_dashboard.html
│           └── _complaint_table.html
├── media/                 # Uploaded proof images stored here
├── manage.py
└── requirements.txt
```

---

## 🗃️ Database Models

### Student
| Field       | Type         | Notes         |
|-------------|--------------|---------------|
| first_name  | CharField    |               |
| last_name   | CharField    |               |
| email       | EmailField   | Unique        |
| password    | CharField    | Plain text*   |
| created_at  | DateTimeField| Auto          |

### Authority
| Field       | Type         | Notes         |
|-------------|--------------|---------------|
| name        | CharField    |               |
| email       | EmailField   | Unique        |
| password    | CharField    | Plain text*   |
| created_at  | DateTimeField| Auto          |

### Complaint
| Field        | Type         | Notes                                      |
|--------------|--------------|--------------------------------------------|
| student      | FK → Student |                                            |
| title        | CharField    |                                            |
| description  | TextField    |                                            |
| category     | CharField    | Classroom/Garbage/Ground/Water/Restroom/StaffRoom |
| proof        | ImageField   | Optional photo upload                      |
| status       | CharField    | pending / solved                           |
| created_at   | DateTimeField| Auto                                       |
| resolved_at  | DateTimeField| Null until solved                          |
| resolved_by  | FK → Authority| Null until solved                         |

---

## ✨ Features

- **Student**: Sign up, login, file complaint (with optional photo proof), view All / Solved / Pending tabs
- **Authority**: Sign up, login, view all student complaints, mark as solved
- **Real-time status**: When authority marks solved → student sees it as Solved immediately
- **Categories**: Classroom, Garbage, Ground, Water Issue, Restroom, Staff Room

---

*Note: Passwords stored as plain text for simplicity. For production, use Django's built-in `make_password` / `check_password`.*

---

## 🤖 AI Photo Validation Setup

Photo validation uses the Claude Vision API. To enable it:

### Set your Anthropic API key as an environment variable:

**Windows (Command Prompt):**
```cmd
set ANTHROPIC_API_KEY=your-api-key-here
python manage.py runserver
```

**Windows (PowerShell):**
```powershell
$env:ANTHROPIC_API_KEY="your-api-key-here"
python manage.py runserver
```

**Mac/Linux:**
```bash
export ANTHROPIC_API_KEY=your-api-key-here
python manage.py runserver
```

> If no API key is set, photo validation is skipped and all uploads are accepted (useful for development/testing).

Get your API key at: https://console.anthropic.com

---

## 🔍 Transparency Feature

All students can now see **all complaints** filed by all students campus-wide (with student names visible). This promotes accountability and prevents duplicate complaints.
