import os
from flask import Flask, render_template, request, redirect, url_for, flash
import mysql.connector

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-me")


def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "todo_user"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "todo_notes")
    )


@app.route("/")
def index():
    filter_type = request.args.get("type", "all")

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if filter_type in ("todo", "note"):
        cursor.execute(
            """SELECT * FROM notes
               WHERE type = %s
               ORDER BY created_at DESC""",
            (filter_type,)
        )
    else:
        filter_type = "all"
        cursor.execute(
            "SELECT * FROM notes ORDER BY created_at DESC"
        )

    notes = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        "index.html",
        notes=notes,
        filter_type=filter_type
    )


@app.route("/add", methods=["POST"])
def add_note():
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    note_type = request.form.get("type", "todo")

    if not title:
        flash("Title is required.", "error")
        return redirect(url_for("index"))

    if len(title) > 150:
        flash("Title must be 150 characters or fewer.", "error")
        return redirect(url_for("index"))

    if note_type not in ("todo", "note"):
        flash("Invalid type.", "error")
        return redirect(url_for("index"))

    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute(
        """INSERT INTO notes (title, content, type, completed)
           VALUES (%s, %s, %s, %s)""",
        (title, content or None, note_type, False)
    )

    connection.commit()
    cursor.close()
    connection.close()

    flash("Record added successfully.", "success")
    return redirect(url_for("index"))


@app.route("/complete/<int:note_id>", methods=["POST"])
def complete_note(note_id):
    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute(
        """UPDATE notes
           SET completed = NOT completed
           WHERE id = %s AND type = 'todo'""",
        (note_id,)
    )

    connection.commit()
    cursor.close()
    connection.close()

    return redirect(url_for("index"))


@app.route("/delete/<int:note_id>", methods=["POST"])
def delete_note(note_id):
    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute(
        "DELETE FROM notes WHERE id = %s",
        (note_id,)
    )

    connection.commit()
    cursor.close()
    connection.close()

    flash("Record deleted.", "success")
    return redirect(url_for("index"))


@app.route("/edit/<int:note_id>", methods=["POST"])
def edit_note(note_id):
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()

    if not title:
        flash("Title is required.", "error")
        return redirect(url_for("index"))

    if len(title) > 150:
        flash("Title must be 150 characters or fewer.", "error")
        return redirect(url_for("index"))

    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute(
        """UPDATE notes
           SET title = %s,
               content = %s,
               updated_at = CURRENT_TIMESTAMP
           WHERE id = %s""",
        (title, content or None, note_id)
    )

    connection.commit()
    cursor.close()
    connection.close()

    flash("Record updated successfully.", "success")
    return redirect(url_for("index"))


@app.route("/health")
def health():
    connection = get_db_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT 1")
    cursor.fetchone()
    cursor.close()
    connection.close()

    return {"status": "healthy"}, 200


if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    app.run(host=host, port=port)
