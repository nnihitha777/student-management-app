from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3
from datetime import date

app = Flask(__name__)
app.secret_key = "secret123"
DB_NAME = "student.db"


# ----------------------------
# DATABASE CONNECTION
# ----------------------------
def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


# ----------------------------
# CREATE TABLES
# ----------------------------
def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            roll TEXT UNIQUE,
            name TEXT,
            dept TEXT,
            email TEXT,
            phone TEXT,
            address TEXT,
            present INTEGER DEFAULT 0,
            total INTEGER DEFAULT 0
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            date TEXT,
            status TEXT,
            UNIQUE(student_id, date),
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
    """)

    conn.commit()
    conn.close()


# ----------------------------
# HOME
# ----------------------------
@app.route('/')
def home():
    return render_template('home.html')


# ----------------------------
# LOGIN
# ----------------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        u = request.form['username']
        p = request.form['password']

        if u == "admin" and p == "1234":
            session['user'] = u
            session['role'] = 'admin'
            return redirect(url_for('dashboard'))

        elif u == "teacher" and p == "abcd":
            session['user'] = u
            session['role'] = 'teacher'
            return redirect(url_for('dashboard'))

        return render_template('login.html', error="Invalid credentials")

    return render_template('login.html')


# ----------------------------
# LOGOUT
# ----------------------------
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))


# ----------------------------
# DASHBOARD
# ----------------------------
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))

    conn = get_db()
    students = conn.execute("SELECT * FROM students").fetchall()
    conn.close()

    total_students = len(students)
    total_percentage = 0
    low_attendance = 0

    for s in students:
        if s['total'] > 0:
            percent = (s['present'] / s['total']) * 100
            total_percentage += percent
            if percent < 75:
                low_attendance += 1

    avg_attendance = round(
        total_percentage / total_students, 2
    ) if total_students > 0 else 0

    return render_template(
        'dashboard.html',
        role=session['role'],
        total_students=total_students,
        avg_attendance=avg_attendance,
        low_attendance=low_attendance
    )


# ----------------------------
# RECORDS
# ----------------------------
@app.route('/records')
def records():
    if 'user' not in session:
        return redirect(url_for('login'))

    conn = get_db()
    students = conn.execute("SELECT * FROM students").fetchall()
    conn.close()

    return render_template('records.html', students=students)


# ----------------------------
# ADD STUDENT (ADMIN)
# ----------------------------
@app.route('/students/add', methods=['GET', 'POST'])
def add_student():
    if 'user' not in session:
        return redirect(url_for('login'))

    if session['role'] != 'admin':
        return render_template('access_denied.html'), 403

    if request.method == 'POST':
        try:
            conn = get_db()
            conn.execute("""
                INSERT INTO students
                (roll, name, dept, email, phone, address)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                request.form['roll'],
                request.form['name'],
                request.form['dept'],
                request.form['email'],
                request.form['phone'],
                request.form['address']
            ))
            conn.commit()
            conn.close()
            return redirect(url_for('records'))

        except sqlite3.IntegrityError:
            return render_template(
                'students_add.html',
                error="Roll number already exists"
            )

    return render_template('students_add.html')


# ----------------------------
# EDIT STUDENT (ADMIN)
# ----------------------------
@app.route('/students/edit/<int:id>', methods=['GET', 'POST'])
def edit_student(id):
    if 'user' not in session:
        return redirect(url_for('login'))

    if session['role'] != 'admin':
        return render_template('access_denied.html'), 403

    conn = get_db()
    student = conn.execute(
        "SELECT * FROM students WHERE id=?", (id,)
    ).fetchone()

    if request.method == 'POST':
        conn.execute("""
            UPDATE students SET
            roll=?, name=?, dept=?, email=?, phone=?, address=?
            WHERE id=?
        """, (
            request.form['roll'],
            request.form['name'],
            request.form['dept'],
            request.form['email'],
            request.form['phone'],
            request.form['address'],
            id
        ))
        conn.commit()
        conn.close()
        return redirect(url_for('records'))

    conn.close()
    return render_template('students_edit.html', student=student)


# ----------------------------
# DELETE STUDENT (ADMIN)
# ----------------------------
@app.route('/delete/<int:id>')
def delete(id):
    if 'user' not in session:
        return redirect(url_for('login'))

    if session['role'] != 'admin':
        return render_template('access_denied.html'), 403

    conn = get_db()
    conn.execute("DELETE FROM students WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('records'))


# ----------------------------
# MARK PRESENT (TEACHER)
# ----------------------------
@app.route('/attendance/present/<int:id>')
def mark_present(id):
    if 'user' not in session:
        return redirect(url_for('login'))

    if session['role'] != 'teacher':
        return render_template('access_denied.html'), 403

    today = date.today().isoformat()
    conn = get_db()

    already = conn.execute("""
        SELECT * FROM attendance
        WHERE student_id=? AND date=?
    """, (id, today)).fetchone()

    if already:
        conn.close()
        return redirect(url_for('records'))

    conn.execute("""
        INSERT INTO attendance (student_id, date, status)
        VALUES (?, ?, 'Present')
    """, (id, today))

    conn.execute("""
        UPDATE students
        SET present = present + 1,
            total = total + 1
        WHERE id=?
    """, (id,))

    conn.commit()
    conn.close()
    return redirect(url_for('records'))


# ----------------------------
# MARK ABSENT (TEACHER)
# ----------------------------
@app.route('/attendance/absent/<int:id>')
def mark_absent(id):
    if 'user' not in session:
        return redirect(url_for('login'))

    if session['role'] != 'teacher':
        return render_template('access_denied.html'), 403

    today = date.today().isoformat()
    conn = get_db()

    already = conn.execute("""
        SELECT * FROM attendance
        WHERE student_id=? AND date=?
    """, (id, today)).fetchone()

    if already:
        conn.close()
        return redirect(url_for('records'))

    conn.execute("""
        INSERT INTO attendance (student_id, date, status)
        VALUES (?, ?, 'Absent')
    """, (id, today))

    conn.execute("""
        UPDATE students
        SET total = total + 1
        WHERE id=?
    """, (id,))

    conn.commit()
    conn.close()
    return redirect(url_for('records'))


# ----------------------------
# ATTENDANCE REPORT
# ----------------------------
@app.route('/attendance-report')
def attendance_report():
    if 'user' not in session:
        return redirect(url_for('login'))

    conn = get_db()
    students = conn.execute("SELECT * FROM students").fetchall()
    conn.close()

    report = []
    for s in students:
        percent = (s['present'] / s['total']) * 100 if s['total'] > 0 else 0
        report.append({**dict(s), "percentage": round(percent, 2)})

    return render_template('attendance_report.html', students=report)


# ----------------------------
# START APP
# ----------------------------
if __name__ == '__main__':
    init_db()
    app.run(debug=True)