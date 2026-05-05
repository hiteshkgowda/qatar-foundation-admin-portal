# Qatar Foundation — Admin Portal

A web-based admin portal for managing opportunities and certifications, built with Python and Flask on the backend and a clean HTML/CSS/JS frontend.

---

## What's inside

- Admin signup, login, and forgot password
- Session management with "Remember Me" support
- Full opportunity management — create, view, edit, delete
- Each admin only sees their own opportunities
- SQLite database, so no external setup needed

---

## How to run it

**1. Clone the repo**

```bash
git clone https://github.com/hiteshkgowda/qatar-foundation-admin-portal.git
cd qatar-foundation-admin-portal
```

**2. Install dependencies**

Make sure you have Python 3 installed, then run:

```bash
pip install -r requirements.txt
```

**3. Start the server**

```bash
python app.py
```

**4. Open in your browser**

```
http://localhost:8080
```

That's it. The database file (`portal.db`) gets created automatically on first run — no extra setup needed.

---

## Tech stack

- **Backend** — Python, Flask
- **Database** — SQLite
- **Frontend** — HTML, CSS, Vanilla JS (pre-built UI, no changes made)
