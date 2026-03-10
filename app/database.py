"""
Database module for storing person information.
Uses SQLite for relational data and FAISS for vector similarity search.
"""

import sqlite3
import os
import json
import numpy as np
import faiss
import threading

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "persons.db")
FAISS_INDEX_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "face_index.faiss")
FAISS_ID_MAP_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "id_map.json")

# Thread lock for database operations
_lock = threading.Lock()

# FAISS index (global)
_faiss_index = None
_id_map = []  # Maps FAISS internal IDs to person IDs


def get_db():
    """Get database connection."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize the database tables."""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS persons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT,
            phone TEXT,
            address TEXT,
            social_links TEXT,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS face_images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            person_id INTEGER NOT NULL,
            image_path TEXT NOT NULL,
            embedding_json TEXT,
            confidence REAL DEFAULT 0.0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (person_id) REFERENCES persons(id) ON DELETE CASCADE
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS search_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            search_image_path TEXT NOT NULL,
            results_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.commit()
    conn.close()
    
    # Initialize FAISS index
    _init_faiss_index()


def _init_faiss_index():
    """Initialize or load the FAISS index."""
    global _faiss_index, _id_map
    
    os.makedirs(os.path.dirname(FAISS_INDEX_PATH), exist_ok=True)
    
    if os.path.exists(FAISS_INDEX_PATH) and os.path.exists(FAISS_ID_MAP_PATH):
        _faiss_index = faiss.read_index(FAISS_INDEX_PATH)
        with open(FAISS_ID_MAP_PATH, "r") as f:
            _id_map = json.load(f)
    else:
        # Create a new index with 128 dimensions (FaceNet embedding size)
        _faiss_index = faiss.IndexFlatL2(128)
        _id_map = []


def _save_faiss_index():
    """Save FAISS index and ID map to disk."""
    os.makedirs(os.path.dirname(FAISS_INDEX_PATH), exist_ok=True)
    faiss.write_index(_faiss_index, FAISS_INDEX_PATH)
    with open(FAISS_ID_MAP_PATH, "w") as f:
        json.dump(_id_map, f)


def add_person(name, email="", phone="", address="", social_links="", notes=""):
    """Add a new person to the database."""
    with _lock:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO persons (name, email, phone, address, social_links, notes) VALUES (?, ?, ?, ?, ?, ?)",
            (name, email, phone, address, social_links, notes)
        )
        person_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return person_id


def add_face_image(person_id, image_path, embedding, confidence=0.0):
    """Add a face image and its embedding to the database."""
    global _faiss_index, _id_map
    
    with _lock:
        # Store in SQLite
        conn = get_db()
        cursor = conn.cursor()
        embedding_json = json.dumps(embedding.tolist() if isinstance(embedding, np.ndarray) else embedding)
        cursor.execute(
            "INSERT INTO face_images (person_id, image_path, embedding_json, confidence) VALUES (?, ?, ?, ?)",
            (person_id, image_path, embedding_json, confidence)
        )
        conn.commit()
        conn.close()
        
        # Add to FAISS index
        embedding_np = np.array(embedding, dtype=np.float32).reshape(1, -1)
        _faiss_index.add(embedding_np)
        _id_map.append(person_id)
        _save_faiss_index()


def search_similar_faces(query_embedding, top_k=10):
    """Search for similar faces using FAISS."""
    global _faiss_index, _id_map
    
    if _faiss_index is None or _faiss_index.ntotal == 0:
        return []
    
    query_np = np.array(query_embedding, dtype=np.float32).reshape(1, -1)
    
    k = min(top_k, _faiss_index.ntotal)
    distances, indices = _faiss_index.search(query_np, k)
    
    results = []
    for i, (dist, idx) in enumerate(zip(distances[0], indices[0])):
        if idx < 0 or idx >= len(_id_map):
            continue
        person_id = _id_map[idx]
        # Convert L2 distance to similarity score (0-100%)
        similarity = max(0, 100 - (dist * 10))
        results.append({
            "person_id": person_id,
            "distance": float(dist),
            "similarity": round(similarity, 2),
            "rank": i + 1
        })
    
    return results


def get_person(person_id):
    """Get person details by ID."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM persons WHERE id = ?", (person_id,))
    person = cursor.fetchone()
    
    if person:
        person_dict = dict(person)
        # Get face images
        cursor.execute("SELECT * FROM face_images WHERE person_id = ?", (person_id,))
        images = [dict(row) for row in cursor.fetchall()]
        person_dict["images"] = images
        conn.close()
        return person_dict
    
    conn.close()
    return None


def get_all_persons():
    """Get all persons."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM persons ORDER BY created_at DESC")
    persons = [dict(row) for row in cursor.fetchall()]
    
    for person in persons:
        cursor.execute("SELECT COUNT(*) as count FROM face_images WHERE person_id = ?", (person["id"],))
        person["image_count"] = cursor.fetchone()["count"]
        # Get first image as thumbnail
        cursor.execute("SELECT image_path FROM face_images WHERE person_id = ? LIMIT 1", (person["id"],))
        img = cursor.fetchone()
        person["thumbnail"] = img["image_path"] if img else None
    
    conn.close()
    return persons


def delete_person(person_id):
    """Delete a person and rebuild FAISS index."""
    global _faiss_index, _id_map
    
    with _lock:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM face_images WHERE person_id = ?", (person_id,))
        cursor.execute("DELETE FROM persons WHERE id = ?", (person_id,))
        conn.commit()
        conn.close()
        
        # Rebuild FAISS index
        _rebuild_faiss_index()


def _rebuild_faiss_index():
    """Rebuild the FAISS index from database."""
    global _faiss_index, _id_map
    
    _faiss_index = faiss.IndexFlatL2(128)
    _id_map = []
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT person_id, embedding_json FROM face_images WHERE embedding_json IS NOT NULL")
    
    for row in cursor.fetchall():
        embedding = json.loads(row["embedding_json"])
        embedding_np = np.array(embedding, dtype=np.float32).reshape(1, -1)
        _faiss_index.add(embedding_np)
        _id_map.append(row["person_id"])
    
    conn.close()
    _save_faiss_index()


def add_search_history(search_image_path, results):
    """Save search history."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO search_history (search_image_path, results_json) VALUES (?, ?)",
        (search_image_path, json.dumps(results))
    )
    conn.commit()
    conn.close()


def get_search_history(limit=20):
    """Get recent search history."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM search_history ORDER BY created_at DESC LIMIT ?", (limit,))
    history = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return history


def get_stats():
    """Get database statistics."""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) as count FROM persons")
    total_persons = cursor.fetchone()["count"]
    
    cursor.execute("SELECT COUNT(*) as count FROM face_images")
    total_images = cursor.fetchone()["count"]
    
    cursor.execute("SELECT COUNT(*) as count FROM search_history")
    total_searches = cursor.fetchone()["count"]
    
    conn.close()
    
    return {
        "total_persons": total_persons,
        "total_images": total_images,
        "total_searches": total_searches,
        "faiss_index_size": _faiss_index.ntotal if _faiss_index else 0
    }
