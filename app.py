from flask import Flask, render_template, request, redirect, url_for, flash, session
import sqlite3
import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

app = Flask(__name__)
app.secret_key = "bloodbank_secret_key_2024"

DATABASE = "bloodbank.db"

# ================= DATABASE =================

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'user',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS donors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            blood_group TEXT,
            age INTEGER,
            contact TEXT,
            city TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS blood_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_name TEXT,
            blood_group TEXT,
            quantity INTEGER,
            hospital_name TEXT,
            contact TEXT,
            city TEXT,
            status TEXT DEFAULT 'Pending'
        )
    """)

    conn.commit()
    conn.close()

# ================= ROUTES =================

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/donor-register")
def donor_register():
    return render_template("donor_register.html")

@app.route("/submit-donor", methods=["POST"])
def submit_donor():
    data = (
        request.form["name"],
        request.form["blood_group"],
        request.form["age"],
        request.form["contact"],
        request.form["city"]
    )

    conn = get_db_connection()
    conn.execute("""
        INSERT INTO donors (name, blood_group, age, contact, city)
        VALUES (?, ?, ?, ?, ?)
    """, data)
    conn.commit()
    conn.close()

    flash("Donor registered successfully!", "success")
    return redirect(url_for("home"))

@app.route("/request-blood")
def request_blood():
    return render_template("request_blood.html")

@app.route("/submit-request", methods=["POST"])
def submit_request():
    data = (
        request.form["patient_name"],
        request.form["blood_group"],
        request.form["quantity"],
        request.form["hospital_name"],
        request.form["contact"],
        request.form["city"]
    )

    conn = get_db_connection()
    conn.execute("""
        INSERT INTO blood_requests
        (patient_name, blood_group, quantity, hospital_name, contact, city)
        VALUES (?, ?, ?, ?, ?, ?)
    """, data)
    conn.commit()
    conn.close()

    flash("Blood request submitted!", "success")
    return redirect(url_for("home"))

@app.route("/admin-dashboard")
def admin_dashboard():
    conn = get_db_connection()

    # Get statistics
    total_donors = conn.execute("SELECT COUNT(*) FROM donors").fetchone()[0]
    total_requests = conn.execute("SELECT COUNT(*) FROM blood_requests").fetchone()[0]
    total_hospitals = conn.execute("SELECT COUNT(DISTINCT hospital_name) FROM blood_requests").fetchone()[0]
    pending_requests = conn.execute("SELECT COUNT(*) FROM blood_requests WHERE status = 'Pending'").fetchone()[0]

    conn.close()

    return render_template("admin_dashboard.html",
                         total_donors=total_donors,
                         total_requests=total_requests,
                         total_hospitals=total_hospitals,
                         pending_requests=pending_requests)

@app.route("/hospital-dashboard")
def hospital_dashboard():
    conn = get_db_connection()

    # Get donor statistics by blood group
    donor_stats = {}
    rows = conn.execute("SELECT blood_group, COUNT(*) as count FROM donors GROUP BY blood_group").fetchall()
    for row in rows:
        donor_stats[row['blood_group']] = row['count']

    # Get all donors with registration dates
    donors = conn.execute("SELECT *, datetime('now') as registration_date FROM donors ORDER BY id DESC").fetchall()

    # Get all blood requests with request dates
    requests = conn.execute("SELECT *, datetime('now') as request_date FROM blood_requests ORDER BY id DESC").fetchall()

    # Get statistics
    total_donors = conn.execute("SELECT COUNT(*) FROM donors").fetchone()[0]
    total_requests = conn.execute("SELECT COUNT(*) FROM blood_requests").fetchone()[0]
    pending_requests = conn.execute("SELECT COUNT(*) FROM blood_requests WHERE status = 'Pending'").fetchone()[0]
    fulfilled_requests = conn.execute("SELECT COUNT(*) FROM blood_requests WHERE status = 'Fulfilled'").fetchone()[0]

    conn.close()

    return render_template("hospital_dashboard.html",
                         donor_stats=donor_stats,
                         donors=donors,
                         requests=requests,
                         total_donors=total_donors,
                         total_requests=total_requests,
                         pending_requests=pending_requests,
                         fulfilled_requests=fulfilled_requests)

@app.route("/view-donors")
def view_donors():
    conn = get_db_connection()
    donors = conn.execute("SELECT *, datetime('now') as registration_date FROM donors").fetchall()
    conn.close()
    return render_template("view_donor.html", donors=donors)

@app.route("/view-requests")
def view_requests():
    conn = get_db_connection()
    requests = conn.execute("SELECT *, datetime('now') as request_date FROM blood_requests").fetchall()
    conn.close()
    return render_template("view_requeste.html", requests=requests)

@app.route("/donor-dashboard")
def donor_dashboard():
    # For demo, get the last registered donor
    conn = get_db_connection()
    donor = conn.execute("SELECT *, datetime('now') as registration_date FROM donors ORDER BY id DESC LIMIT 1").fetchone()

    if donor:
        # Get matching requests
        requests = conn.execute("""
            SELECT *, datetime('now') as request_date
            FROM blood_requests
            WHERE blood_group = ? AND city = ? AND status = 'Pending'
        """, (donor['blood_group'], donor['city'])).fetchall()
    else:
        requests = []

    conn.close()

    if donor:
        return render_template("donor_dashboard.html", donor=donor, requests=requests)
    else:
        flash("No donor found. Please register first.", "danger")
        return redirect(url_for("donor_register"))

@app.route("/delete-donor/<int:donor_id>")
def delete_donor(donor_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM donors WHERE id = ?", (donor_id,))
    conn.commit()
    conn.close()
    flash("Donor deleted successfully!", "success")
    return redirect(url_for("view_donors"))

@app.route("/delete-request/<int:request_id>")
def delete_request(request_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM blood_requests WHERE id = ?", (request_id,))
    conn.commit()
    conn.close()
    flash("Request deleted successfully!", "success")
    return redirect(url_for("view_requests"))

@app.route("/blood-needs")
def blood_needs():
    conn = get_db_connection()
    requests = conn.execute("SELECT *, datetime('now') as request_date FROM blood_requests WHERE status = 'Pending' ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("blood_needs.html", requests=requests)

@app.route("/update-request-status/<int:request_id>/<status>")
def update_request_status(request_id, status):
    if status not in ['Pending', 'Fulfilled', 'Cancelled']:
        flash("Invalid status!", "danger")
        return redirect(url_for("hospital_dashboard"))

    conn = get_db_connection()
    conn.execute("UPDATE blood_requests SET status = ? WHERE id = ?", (status, request_id))
    conn.commit()
    conn.close()

    flash(f"Request status updated to {status}!", "success")
    return redirect(url_for("hospital_dashboard"))

@app.route("/hospital-delete-donor/<int:donor_id>")
def hospital_delete_donor(donor_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM donors WHERE id = ?", (donor_id,))
    conn.commit()
    conn.close()
    flash("Donor deleted successfully!", "success")
    return redirect(url_for("hospital_dashboard"))

@app.route("/hospital-delete-request/<int:request_id>")
def hospital_delete_request(request_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM blood_requests WHERE id = ?", (request_id,))
    conn.commit()
    conn.close()
    flash("Request deleted successfully!", "success")
    return redirect(url_for("hospital_dashboard"))

# ================= AUTHENTICATION ROUTES =================

@app.route("/login")
def login():
    return render_template("login.html")

@app.route("/signup")
def signup():
    return render_template("signup.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out successfully.", "success")
    return redirect(url_for("home"))

@app.route("/submit-login", methods=["POST"])
def submit_login():
    username = request.form.get("username")
    password = request.form.get("password")

    if not username or not password:
        flash("Please provide both username and password.", "danger")
        return redirect(url_for("login"))

    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()

    if user and check_password_hash(user['password_hash'], password):
        session['user_id'] = user['id']
        session['username'] = user['username']
        session['role'] = user['role']
        flash(f"Welcome back, {user['username']}!", "success")
        return redirect(url_for("home"))
    else:
        flash("Invalid username or password.", "danger")
        return redirect(url_for("login"))

@app.route("/submit-signup", methods=["POST"])
def submit_signup():
    username = request.form.get("username")
    email = request.form.get("email")
    password = request.form.get("password")
    confirm_password = request.form.get("confirm_password")

    if not username or not email or not password or not confirm_password:
        flash("Please fill in all fields.", "danger")
        return redirect(url_for("signup"))

    if password != confirm_password:
        flash("Passwords do not match.", "danger")
        return redirect(url_for("signup"))

    if len(password) < 6:
        flash("Password must be at least 6 characters long.", "danger")
        return redirect(url_for("signup"))

    conn = get_db_connection()
    try:
        password_hash = generate_password_hash(password)
        conn.execute("""
            INSERT INTO users (username, email, password_hash)
            VALUES (?, ?, ?)
        """, (username, email, password_hash))
        conn.commit()
        flash("Account created successfully! Please log in.", "success")
        return redirect(url_for("login"))
    except sqlite3.IntegrityError:
        flash("Username or email already exists.", "danger")
        return redirect(url_for("signup"))
    finally:
        conn.close()

# ================= MAIN =================

if __name__ == "__main__":
    init_db()
    app.run(debug=True)



