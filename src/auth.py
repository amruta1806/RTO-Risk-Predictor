"""Seller accounts: sign up / login (SQLite, PBKDF2-hashed passwords). Prototype-level security."""
import hmac, hashlib, os, re, secrets, sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "data", "users.db")


def _conn():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB)
    c.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, salt TEXT, pw TEXT)")
    return c


def _hash(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 120_000).hex()


def create_user(name, email, pw):
    email = email.strip().lower()
    if not name.strip():
        return False, "Enter your name."
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        return False, "Enter a valid email."
    if len(pw) < 6:
        return False, "Password must be at least 6 characters."
    salt = secrets.token_hex(16)
    try:
        with _conn() as c:
            c.execute("INSERT INTO users(name,email,salt,pw) VALUES(?,?,?,?)", (name.strip(), email, salt, _hash(pw, salt)))
        return True, "Account created. You can log in now."
    except sqlite3.IntegrityError:
        return False, "This email is already registered."


def login(email, pw):
    with _conn() as c:
        r = c.execute("SELECT id,name,email,salt,pw FROM users WHERE email=?", (email.strip().lower(),)).fetchone()
    if r and hmac.compare_digest(_hash(pw, r[3]), r[4]):
        return {"id": r[0], "name": r[1], "email": r[2]}
    return None


def ensure_demo():
    create_user("Demo Seller", "demo@rto.com", "demo123")


def seller_dir(uid):
    d = os.path.join(ROOT, "data", "sellers", str(uid))
    os.makedirs(d, exist_ok=True)
    return d
