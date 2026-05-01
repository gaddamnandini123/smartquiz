from flask import Flask, render_template, request, redirect, session
import sqlite3
import os

# ---------------- APP SETUP ----------------
template_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)
app.secret_key = "smartquizsecretkey"

# ---------------- DATABASE ----------------
def connect_db():
    conn = sqlite3.connect("database.db", timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

# ---------------- CREATE TABLES ----------------
def create_tables():
    with connect_db() as conn:
        cur = conn.cursor()

        cur.execute("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT UNIQUE,
            password TEXT,
            role TEXT,
            admin_code TEXT
        )
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS questions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT,
            option_a TEXT,
            option_b TEXT,
            option_c TEXT,
            option_d TEXT,
            answer TEXT
        )
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS scores(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            score INTEGER
        )
        """)

create_tables()

# ---------------- HOME ----------------
@app.route('/')
def home():
    with connect_db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM users")
        total_users = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM questions")
        total_questions = cur.fetchone()[0]

    return render_template("home.html",
                           total_users=total_users,
                           total_questions=total_questions)

# ---------------- REGISTER ----------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role')
        admin_code = request.form.get('admin_code', '')

        if role == "admin" and admin_code != "SMARTADMIN123":
            return "Invalid Admin Secret Code"

        with connect_db() as conn:
            cur = conn.cursor()

            cur.execute("SELECT * FROM users WHERE email=?", (email,))
            if cur.fetchone():
                return "Email already registered. Please Login."

            cur.execute("""
            INSERT INTO users(name,email,password,role,admin_code)
            VALUES(?,?,?,?,?)
            """, (name, email, password, role, admin_code))

        return redirect('/login')

    return render_template("register.html")

# ---------------- LOGIN ----------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        with connect_db() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM users WHERE email=? AND password=?", (email, password))
            user = cur.fetchone()

        if user:
            session.clear()
            session['user'] = user['name']
            session['role'] = user['role']
            session['score'] = 0
            session['qno'] = 0
            session['saved'] = False
            return redirect('/dashboard')
        else:
            return "Invalid Login Details"

    return render_template("login.html")

# ---------------- DASHBOARD ----------------
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect('/login')

    with connect_db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM questions")
        total = cur.fetchone()[0]

    return render_template("dashboard.html",
                           user=session['user'],
                           role=session['role'],
                           total=total)

# ---------------- ADD QUESTION ----------------
@app.route('/add_question', methods=['GET', 'POST'])
def add_question():
    if session.get('role') != 'admin':
        return "Access Denied! Admin only."

    if request.method == 'POST':
        question = request.form.get('question').strip()
        a = request.form.get('option_a').strip()
        b = request.form.get('option_b').strip()
        c = request.form.get('option_c').strip()
        d = request.form.get('option_d').strip()
        answer = request.form.get('answer').strip()

        if answer == "A":
            final_answer = a
        elif answer == "B":
            final_answer = b
        elif answer == "C":
            final_answer = c
        else:
            final_answer = d

        with connect_db() as conn:
            cur = conn.cursor()
            cur.execute("""
            INSERT INTO questions(question,option_a,option_b,option_c,option_d,answer)
            VALUES(?,?,?,?,?,?)
            """, (question, a, b, c, d, final_answer))

        return redirect('/view_questions')

    return render_template("add_question.html")

# ---------------- VIEW QUESTIONS ----------------
@app.route('/view_questions')
def view_questions():
    if session.get('role') != 'admin':
        return "Access Denied! Admin only."

    with connect_db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM questions")
        questions = cur.fetchall()

    return render_template("view_questions.html", questions=questions)

# ---------------- DELETE QUESTION ----------------
@app.route('/delete_question/<int:id>')
def delete_question(id):
    if session.get('role') != 'admin':
        return "Access Denied! Admin only."

    with connect_db() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM questions WHERE id=?", (id,))

    return redirect('/view_questions')

# ---------------- QUIZ ----------------
@app.route('/quiz', methods=['GET', 'POST'])
def quiz():
    if 'user' not in session:
        return redirect('/login')

    if session.get('role') == 'admin':
        return "Admins cannot play quiz."

    with connect_db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM questions")
        questions = cur.fetchall()

    total = len(questions)
    qno = session.get('qno', 0)

    if qno >= total:
        return redirect('/results')

    current = questions[qno]

    if request.method == 'POST':
        selected = request.form.get('option', '').strip()

        if selected == current['answer'].strip():
            session['score'] = session.get('score', 0) + 1

        session['qno'] = qno + 1
        return redirect('/quiz')

    return render_template("quiz.html",
                           q=current,
                           qno=qno+1,
                           score=session.get('score', 0),
                           total=total)

# ---------------- RESULTS ----------------
@app.route('/results')
def results():
    if 'user' not in session:
        return redirect('/login')

    final_score = session.get('score', 0)
    username = session.get('user')

    if session.get('saved') == False:
        with connect_db() as conn:
            cur = conn.cursor()
            cur.execute("INSERT INTO scores(username, score) VALUES(?, ?)",
                        (username, final_score))
        session['saved'] = True

    return render_template("results.html", score=final_score)

# ---------------- PLAY AGAIN ----------------
@app.route('/play_again')
def play_again():
    session['score'] = 0
    session['qno'] = 0
    session['saved'] = False
    return redirect('/quiz')

# ---------------- LEADERBOARD ----------------
@app.route('/leaderboard')
def leaderboard():
    with connect_db() as conn:
        cur = conn.cursor()
        cur.execute("""
        SELECT username, MAX(score) as score
        FROM scores
        GROUP BY username
        ORDER BY score DESC
        """)
        leaders = cur.fetchall()

    return render_template("leaderboard.html", leaders=leaders)

# ---------------- LOGOUT ----------------
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)