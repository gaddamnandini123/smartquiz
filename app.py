<<<<<<< HEAD
from flask import Flask, render_template, request, redirect, session
import sqlite3
import os

# ---------------- APP SETUP ----------------
template_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'templates')
static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static')

app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)
app.secret_key = os.environ.get("SECRET_KEY", "smartquizsecretkey")

# ---------------- DATABASE ----------------
def connect_db():
    conn = sqlite3.connect('database.db', timeout=10)
    conn.row_factory = sqlite3.Row
    return conn

# ---------------- CREATE TABLES ----------------
def create_tables():
    conn = connect_db()
    cur = conn.cursor()

    # USERS TABLE (FIXED)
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
        username TEXT UNIQUE,
        score INTEGER
    )
    """)

    conn.commit()
    conn.close()

create_tables()

# ---------------- HOME ----------------
@app.route('/')
def home():
    conn = connect_db()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM users")
    total_users = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM questions")
    total_questions = cur.fetchone()[0]

    conn.close()

    return render_template('home.html',
                           total_users=total_users,
                           total_questions=total_questions)

# ---------------- REGISTER ----------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        try:
            name = request.form.get('name')
            email = request.form.get('email')
            password = request.form.get('password')
            role = request.form.get('role')
            admin_code = request.form.get('admin_code', '')

            # ADMIN CHECK
            if role == 'admin':
                if admin_code != "SMARTADMIN123":
                    return "Invalid Admin Secret Code"

            conn = connect_db()
            cur = conn.cursor()

            cur.execute("""
            INSERT INTO users(name,email,password,role,admin_code)
            VALUES(?,?,?,?,?)
            """, (name, email, password, role, admin_code))

            conn.commit()
            conn.close()

            return redirect('/login')

        except Exception as e:
            return f"Register Error: {e}"

    return render_template('register.html')

# ---------------- LOGIN ----------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        try:
            email = request.form.get('email')
            password = request.form.get('password')

            conn = connect_db()
            cur = conn.cursor()

            cur.execute("SELECT * FROM users WHERE email=? AND password=?", (email, password))
            user = cur.fetchone()

            conn.close()

            if user:
                session['user'] = user['name']
                session['role'] = user['role']
                session['score'] = 0
                session['qno'] = 0
                session['saved'] = False
                return redirect('/dashboard')
            else:
                return "Invalid Login Details"

        except Exception as e:
            return f"Login Error: {e}"

    return render_template('login.html')

# ---------------- DASHBOARD ----------------
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect('/login')

    conn = connect_db()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM questions")
    total = cur.fetchone()[0]

    conn.close()

    return render_template('dashboard.html',
                           user=session['user'],
                           role=session['role'],
                           total=total)

# ---------------- ADD QUESTION ----------------
@app.route('/add_question', methods=['GET', 'POST'])
def add_question():
    if session.get('role') != 'admin':
        return "Access Denied!"

    if request.method == 'POST':
        try:
            question = request.form.get('question')
            a = "A. " + request.form.get('option_a')
            b = "B. " + request.form.get('option_b')
            c = "C. " + request.form.get('option_c')
            d = "D. " + request.form.get('option_d')

            answer = request.form.get('answer')  # FIXED (A/B/C/D)

            conn = connect_db()
            cur = conn.cursor()

            cur.execute("""
            INSERT INTO questions(question,option_a,option_b,option_c,option_d,answer)
            VALUES(?,?,?,?,?,?)
            """, (question, a, b, c, d, answer))

            conn.commit()
            conn.close()

            return redirect('/view_questions')

        except Exception as e:
            return f"Add Question Error: {e}"

    return render_template('add_question.html')

# ---------------- VIEW QUESTIONS ----------------
@app.route('/view_questions')
def view_questions():
    if session.get('role') != 'admin':
        return "Access Denied!"

    conn = connect_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM questions")
    data = cur.fetchall()

    conn.close()

    return render_template('view_questions.html', questions=data)

# ---------------- DELETE QUESTION ----------------
@app.route('/delete_question/<int:id>')
def delete_question(id):
    if session.get('role') != 'admin':
        return "Access Denied!"

    conn = connect_db()
    cur = conn.cursor()

    cur.execute("DELETE FROM questions WHERE id=?", (id,))

    conn.commit()
    conn.close()

    return redirect('/view_questions')

# ---------------- QUIZ ----------------
@app.route('/quiz', methods=['GET', 'POST'])
def quiz():
    if 'user' not in session:
        return redirect('/login')

    conn = connect_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM questions")
    questions = cur.fetchall()

    conn.close()

    qno = session.get('qno', 0)

    if qno >= len(questions):
        return redirect('/results')

    current = questions[qno]

    if request.method == 'POST':
        selected = request.form.get('option')

        if selected == current['answer']:
            session['score'] += 1

        session['qno'] += 1
        return redirect('/quiz')

    return render_template('quiz.html',
                           q=current,
                           qno=qno + 1,
                           score=session['score'],
                           total=len(questions))

# ---------------- RESULTS ----------------
@app.route('/results')
def results():
    try:
        if 'user' not in session:
            return redirect('/login')

        final_score = session.get('score', 0)
        username = session.get('user', 'Anonymous')

        if 'saved' not in session:
            session['saved'] = False

        if session['saved'] == False:
            conn = connect_db()
            cur = conn.cursor()

            cur.execute("""
            INSERT OR REPLACE INTO scores(username,score)
            VALUES(?,?)
            """, (username, final_score))

            conn.commit()
            conn.close()

            session['saved'] = True

        return render_template('results.html', score=final_score)

    except Exception as e:
        return f"RESULTS ERROR: {e}"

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
    conn = connect_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM scores ORDER BY score DESC")
    leaders = cur.fetchall()

    conn.close()

    return render_template('leaderboard.html', leaders=leaders)

# ---------------- LOGOUT ----------------
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

# ---------------- RUN ----------------
if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "").strip() in ("1", "true", "True", "yes")

=======
from flask import Flask, render_template, request, redirect, session
import sqlite3
import os

# ---------------- APP SETUP ----------------
template_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'templates')
static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static')

app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)
app.secret_key = os.environ.get("SECRET_KEY", "smartquizsecretkey")

# ---------------- DATABASE ----------------
def connect_db():
    conn = sqlite3.connect('database.db', timeout=10)
    conn.row_factory = sqlite3.Row
    return conn

# ---------------- CREATE TABLES ----------------
def create_tables():
    conn = connect_db()
    cur = conn.cursor()

    # USERS TABLE (FIXED)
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
        username TEXT UNIQUE,
        score INTEGER
    )
    """)

    conn.commit()
    conn.close()

create_tables()

# ---------------- HOME ----------------
@app.route('/')
def home():
    conn = connect_db()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM users")
    total_users = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM questions")
    total_questions = cur.fetchone()[0]

    conn.close()

    return render_template('home.html',
                           total_users=total_users,
                           total_questions=total_questions)

# ---------------- REGISTER ----------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        try:
            name = request.form.get('name')
            email = request.form.get('email')
            password = request.form.get('password')
            role = request.form.get('role')
            admin_code = request.form.get('admin_code', '')

            # ADMIN CHECK
            if role == 'admin':
                if admin_code != "SMARTADMIN123":
                    return "Invalid Admin Secret Code"

            conn = connect_db()
            cur = conn.cursor()

            cur.execute("""
            INSERT INTO users(name,email,password,role,admin_code)
            VALUES(?,?,?,?,?)
            """, (name, email, password, role, admin_code))

            conn.commit()
            conn.close()

            return redirect('/login')

        except Exception as e:
            return f"Register Error: {e}"

    return render_template('register.html')

# ---------------- LOGIN ----------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        try:
            email = request.form.get('email')
            password = request.form.get('password')

            conn = connect_db()
            cur = conn.cursor()

            cur.execute("SELECT * FROM users WHERE email=? AND password=?", (email, password))
            user = cur.fetchone()

            conn.close()

            if user:
                session['user'] = user['name']
                session['role'] = user['role']
                session['score'] = 0
                session['qno'] = 0
                session['saved'] = False
                return redirect('/dashboard')
            else:
                return "Invalid Login Details"

        except Exception as e:
            return f"Login Error: {e}"

    return render_template('login.html')

# ---------------- DASHBOARD ----------------
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect('/login')

    conn = connect_db()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM questions")
    total = cur.fetchone()[0]

    conn.close()

    return render_template('dashboard.html',
                           user=session['user'],
                           role=session['role'],
                           total=total)

# ---------------- ADD QUESTION ----------------
@app.route('/add_question', methods=['GET', 'POST'])
def add_question():
    if session.get('role') != 'admin':
        return "Access Denied!"

    if request.method == 'POST':
        try:
            question = request.form.get('question')
            a = "A. " + request.form.get('option_a')
            b = "B. " + request.form.get('option_b')
            c = "C. " + request.form.get('option_c')
            d = "D. " + request.form.get('option_d')

            answer = request.form.get('answer')  # FIXED (A/B/C/D)

            conn = connect_db()
            cur = conn.cursor()

            cur.execute("""
            INSERT INTO questions(question,option_a,option_b,option_c,option_d,answer)
            VALUES(?,?,?,?,?,?)
            """, (question, a, b, c, d, answer))

            conn.commit()
            conn.close()

            return redirect('/view_questions')

        except Exception as e:
            return f"Add Question Error: {e}"

    return render_template('add_question.html')

# ---------------- VIEW QUESTIONS ----------------
@app.route('/view_questions')
def view_questions():
    if session.get('role') != 'admin':
        return "Access Denied!"

    conn = connect_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM questions")
    data = cur.fetchall()

    conn.close()

    return render_template('view_questions.html', questions=data)

# ---------------- DELETE QUESTION ----------------
@app.route('/delete_question/<int:id>')
def delete_question(id):
    if session.get('role') != 'admin':
        return "Access Denied!"

    conn = connect_db()
    cur = conn.cursor()

    cur.execute("DELETE FROM questions WHERE id=?", (id,))

    conn.commit()
    conn.close()

    return redirect('/view_questions')

# ---------------- QUIZ ----------------
@app.route('/quiz', methods=['GET', 'POST'])
def quiz():
    if 'user' not in session:
        return redirect('/login')

    conn = connect_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM questions")
    questions = cur.fetchall()

    conn.close()

    qno = session.get('qno', 0)

    if qno >= len(questions):
        return redirect('/results')

    current = questions[qno]

    if request.method == 'POST':
        selected = request.form.get('option')

        if selected == current['answer']:
            session['score'] += 1

        session['qno'] += 1
        return redirect('/quiz')

    return render_template('quiz.html',
                           q=current,
                           qno=qno + 1,
                           score=session['score'],
                           total=len(questions))

# ---------------- RESULTS ----------------
@app.route('/results')
def results():
    try:
        if 'user' not in session:
            return redirect('/login')

        final_score = session.get('score', 0)
        username = session.get('user', 'Anonymous')

        if 'saved' not in session:
            session['saved'] = False

        if session['saved'] == False:
            conn = connect_db()
            cur = conn.cursor()

            cur.execute("""
            INSERT OR REPLACE INTO scores(username,score)
            VALUES(?,?)
            """, (username, final_score))

            conn.commit()
            conn.close()

            session['saved'] = True

        return render_template('results.html', score=final_score)

    except Exception as e:
        return f"RESULTS ERROR: {e}"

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
    conn = connect_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM scores ORDER BY score DESC")
    leaders = cur.fetchall()

    conn.close()

    return render_template('leaderboard.html', leaders=leaders)

# ---------------- LOGOUT ----------------
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

# ---------------- RUN ----------------
if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "").strip() in ("1", "true", "True", "yes")

>>>>>>> bb15616f4603c24fe9d6aefc75011a5efe376b3e
    app.run(host='0.0.0.0', port=port, debug=debug)
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)