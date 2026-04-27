from flask import Flask, render_template, request, redirect, session
import sqlite3
import random

app = Flask(__name__)
app.secret_key = "smartquizsecret"

# ---------- DATABASE ----------
def connect_db():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn

def create_tables():
    conn = connect_db()

    conn.execute('''
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT
    )
    ''')

    conn.execute('''
    CREATE TABLE IF NOT EXISTS questions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        question TEXT,
        option1 TEXT,
        option2 TEXT,
        option3 TEXT,
        option4 TEXT,
        answer TEXT
    )
    ''')

    conn.execute('''
    CREATE TABLE IF NOT EXISTS leaderboard(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        score INTEGER
    )
    ''')

    conn.commit()
    conn.close()

create_tables()

# ---------- HOME ----------
@app.route('/')
def home():
    conn = connect_db()
    total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    total_questions = conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
    conn.close()
    return render_template("home.html", total_users=total_users, total_questions=total_questions)

# ---------- REGISTER ----------
@app.route('/register', methods=['GET', 'POST'])
def register():
    msg = ""
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = connect_db()
        try:
            conn.execute("INSERT INTO users(username,password) VALUES (?,?)", (username, password))
            conn.commit()
            msg = "Registered Successfully! Go Login."
        except:
            msg = "Username already exists!"
        conn.close()

    return render_template("register.html", msg=msg)

# ---------- LOGIN ----------
@app.route('/login', methods=['GET', 'POST'])
def login():
    msg = ""
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = connect_db()
        user = conn.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password)).fetchone()
        questions = conn.execute("SELECT * FROM questions").fetchall()
        conn.close()

        if user:
            if len(questions) == 0:
                msg = "No quiz questions added yet. Please add questions first."
                return render_template("login.html", msg=msg)

            session['user'] = username
            session['score'] = 0
            session['qno'] = 0
            session['questions'] = random.sample([dict(q) for q in questions], min(10, len(questions)))

            return redirect('/dashboard')
        else:
            msg = "Invalid Username or Password"

    return render_template("login.html", msg=msg)

# ---------- DASHBOARD ----------
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect('/login')
    return render_template("dashboard.html", user=session['user'], total=len(session['questions']))

# ---------- QUIZ ----------
@app.route('/quiz', methods=['GET', 'POST'])
def quiz():
    if 'user' not in session:
        return redirect('/login')

    if request.method == 'POST':
        selected = request.form.get('answer')
        current_question = session['questions'][session['qno']]

        if selected == current_question['answer']:
            session['score'] += 1

        session['qno'] += 1

    if session['qno'] >= len(session['questions']):
        conn = connect_db()
        conn.execute("INSERT INTO leaderboard(username, score) VALUES (?,?)", (session['user'], session['score']))
        conn.commit()
        conn.close()
        return redirect('/result')

    question = session['questions'][session['qno']]
    return render_template("quiz.html", question=question, qno=session['qno']+1, score=session['score'], total=len(session['questions']))

# ---------- RESULT ----------
@app.route('/result')
def result():
    if 'user' not in session:
        return redirect('/login')
    return render_template("result.html", score=session['score'])

# ---------- PLAY AGAIN ----------
@app.route('/play_again')
def play_again():
    conn = connect_db()
    questions = conn.execute("SELECT * FROM questions").fetchall()
    conn.close()

    session['score'] = 0
    session['qno'] = 0
    session['questions'] = random.sample([dict(q) for q in questions], min(10, len(questions)))

    return redirect('/quiz')

# ---------- LOGOUT ----------
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

# ---------- ADD QUESTION ----------
@app.route('/add_question', methods=['GET', 'POST'])
def add_question():
    msg = ""
    if request.method == 'POST':
        question = request.form['question']
        option1 = request.form['option1']
        option2 = request.form['option2']
        option3 = request.form['option3']
        option4 = request.form['option4']
        answer = request.form['answer']

        conn = connect_db()
        conn.execute("INSERT INTO questions(question,option1,option2,option3,option4,answer) VALUES (?,?,?,?,?,?)",
                     (question, option1, option2, option3, option4, answer))
        conn.commit()
        conn.close()
        msg = "Question Added Successfully!"

    return render_template("add_question.html", msg=msg)

# ---------- VIEW QUESTIONS ----------
@app.route('/view_questions')
def view_questions():
    conn = connect_db()
    questions = conn.execute("SELECT * FROM questions").fetchall()
    conn.close()
    return render_template("view_questions.html", questions=questions)

# ---------- DELETE QUESTION ----------
@app.route('/delete_question/<int:id>')
def delete_question(id):
    conn = connect_db()
    conn.execute("DELETE FROM questions WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect('/view_questions')

# ---------- LEADERBOARD ----------
@app.route('/leaderboard')
def leaderboard():
    conn = connect_db()
    scores = conn.execute("SELECT * FROM leaderboard ORDER BY score DESC").fetchall()
    conn.close()
    return render_template("leaderboard.html", scores=scores)

if __name__ == '__main__':
    app.run(debug=True)