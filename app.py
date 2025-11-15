# app.py
import os
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from sqlalchemy import create_engine, Integer, String, Boolean, Column, Text
from sqlalchemy.orm import declarative_base, Session
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import SQLAlchemyError

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"

# SQLAlchemy setup
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False}, echo=False, future=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, future=True)
Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    degree = Column(String(200), nullable=True)
    university = Column(String(200), nullable=True)
    skills = Column(Text, nullable=True)  # comma separated

class Task(Base):
    __tablename__ = "tasks"
    id = Column(Integer, primary_key=True)
    text = Column(String(500), nullable=False)
    done = Column(Boolean, default=False)
    position = Column(Integer, nullable=False, index=True)  # ordering

# Create DB & tables if needed
def init_db():
    Base.metadata.create_all(bind=engine)
    # seed user if not present
    with SessionLocal() as sess:
        u = sess.query(User).first()
        if not u:
            seed = User(
                name="Muhammad Imran shah",
                degree="BS Computer Science",
                university="COMSATS University",
                skills="Java, Python, SQL, HTML, CSS"
            )
            sess.add(seed)
            # add a couple of sample tasks
            t1 = Task(text="Finish assignment on databases", done=False, position=1)
            t2 = Task(text="Practice Java OOP problems", done=False, position=2)
            sess.add_all([t1, t2])
            sess.commit()

# Flask app
app = Flask(__name__, static_folder="static", static_url_path="/")
CORS(app)

@app.route("/")
def index():
    # serve the frontend single page
    return send_from_directory(app.static_folder, "index.html")

# --- User endpoints ---
@app.route("/api/user", methods=["GET"])
def get_user():
    with SessionLocal() as sess:
        u = sess.query(User).first()
        if not u:
            return jsonify({"error":"No user found"}), 404
        return jsonify({
            "id": u.id,
            "name": u.name,
            "degree": u.degree,
            "university": u.university,
            "skills": u.skills
        })

@app.route("/api/user", methods=["PUT"])
def update_user():
    data = request.json or {}
    with SessionLocal() as sess:
        u = sess.query(User).first()
        if not u:
            return jsonify({"error":"No user found"}), 404
        u.name = data.get("name", u.name)
        u.degree = data.get("degree", u.degree)
        u.university = data.get("university", u.university)
        u.skills = data.get("skills", u.skills)
        sess.commit()
        return jsonify({"success": True})

# --- Task endpoints ---
@app.route("/api/tasks", methods=["GET"])
def list_tasks():
    with SessionLocal() as sess:
        tasks = sess.query(Task).order_by(Task.position).all()
        out = [{"id": t.id, "text": t.text, "done": bool(t.done), "position": t.position} for t in tasks]
        return jsonify(out)

@app.route("/api/tasks", methods=["POST"])
def create_task():
    data = request.json or {}
    text = (data.get("text") or "").strip()
    if not text:
        return jsonify({"error":"text required"}), 400
    with SessionLocal() as sess:
        # compute next position (max + 1)
        max_pos = sess.query(Task).order_by(Task.position.desc()).first()
        next_pos = (max_pos.position + 1) if max_pos else 1
        t = Task(text=text, done=False, position=next_pos)
        sess.add(t)
        sess.commit()
        return jsonify({"id": t.id, "text": t.text, "done": t.done, "position": t.position}), 201

@app.route("/api/tasks/<int:task_id>", methods=["PUT"])
def update_task(task_id):
    data = request.json or {}
    with SessionLocal() as sess:
        t = sess.get(Task, task_id)
        if not t:
            return jsonify({"error":"not found"}), 404
        if "text" in data:
            t.text = data["text"]
        if "done" in data:
            t.done = bool(data["done"])
        sess.commit()
        return jsonify({"success": True})

@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    with SessionLocal() as sess:
        t = sess.get(Task, task_id)
        if not t:
            return jsonify({"error":"not found"}), 404
        sess.delete(t)
        sess.commit()
        # optionally reindex positions to be contiguous
        reindex_positions(sess)
        return jsonify({"success": True})

@app.route("/api/tasks/reorder", methods=["POST"])
def reorder():
    """
    Accepts JSON: { "order": [task_id1, task_id2, ...] }
    Sets positions to match list order (1-based).
    """
    data = request.json or {}
    order = data.get("order") or []
    if not isinstance(order, list):
        return jsonify({"error":"order must be list"}), 400
    with SessionLocal() as sess:
        try:
            for idx, tid in enumerate(order, start=1):
                t = sess.get(Task, tid)
                if t:
                    t.position = idx
            sess.commit()
            return jsonify({"success": True})
        except SQLAlchemyError as e:
            sess.rollback()
            return jsonify({"error": str(e)}), 500

def reindex_positions(sess):
    tasks = sess.query(Task).order_by(Task.position).all()
    for idx, t in enumerate(tasks, start=1):
        t.position = idx
    sess.commit()

# run
if __name__ == "__main__":
    init_db()
    # production-ready host
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

