
from flask import Flask, jsonify, request
import sqlite3

app = Flask(__name__)

DATABASE = "blackcode.db"


# Database connection
def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# Create database table
def init_db():
    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE
        )
    """)

    conn.commit()
    conn.close()

# Home
@app.route("/")
def home():
    return jsonify({
        "message": "Black Code API is running"
    }), 200


# Get all users
@app.route("/api/users", methods=["GET"])
def get_users():

    conn = get_db_connection()

    users = conn.execute(
        "SELECT * FROM users"
    ).fetchall()

    conn.close()
    
    return jsonify({
        "users": [dict(user) for user in users]
    }), 200
@app.route("/api/users", methods=["POST"])
def create_user():
    if not request.is_json:
        return jsonify({
            "error": "JSON required"
        }), 415
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Invalid JSON"
        }), 400

    username = data.get("username")

    if not isinstance(username, str) or not username.strip():
        return jsonify({
            "error": "Username is required"
        }), 400

    username = username.strip()

    if len(username) > 20:
        return jsonify({
            "error": "Username too long"
        }), 400

    conn = get_db_connection()

    try:
        cursor = conn.execute(
            "INSERT INTO users (username) VALUES (?)",
            (username,)
        )

        conn.commit()

        new_user = {
            "id": cursor.lastrowid,
            "username": username
        }

        return jsonify({
            "message": "User created",
            "user": new_user
        }), 201

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "Username already exists"
        }), 409

    finally:
        conn.close()


# Get user by ID
@app.route("/api/users/<int:user_id>", methods=["GET"])
def get_user(user_id):

    conn = get_db_connection()

    user = conn.execute(
        "SELECT * FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()

    conn.close()

    if user is None:
        return jsonify({
            "error": "User not found"
        }), 404

    return jsonify(dict(user)), 200


# Health check
@app.route("/api/health")
def health():
    return jsonify({
        "status": "online"
    }), 200


if __name__ == "__main__":
    init_db()

    app.run(
        host="127.0.0.1",
        port=8080,
        debug=True
    )

