"""
Face Detection and Feature Extraction Engine.
Uses DeepFace for face detection, analysis, and embedding generation.
"""

import os
import cv2
import numpy as np
from PIL import Image
from deepface import DeepFace
import logging

logger = logging.getLogger(__name__)

# Configuration
EMBEDDING_MODEL = "Facenet"  # Produces 128-dimensional embeddings
DETECTOR_BACKEND = "opencv"  # Fast and reliable
DISTANCE_METRIC = "euclidean_l2"

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "uploads")
SEARCH_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "searches")


def ensure_dirs():
    """Ensure upload directories exist."""
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    os.makedirs(SEARCH_DIR, exist_ok=True)


def detect_faces(image_path):
    """
    Detect faces in an image.
    Returns list of face data with bounding boxes and confidence.
    """
    try:
        faces = DeepFace.extract_faces(
            img_path=image_path,
            detector_backend=DETECTOR_BACKEND,
            enforce_detection=False,
            align=True
        )
        
        results = []
        for i, face in enumerate(faces):
            if face.get("confidence", 0) > 0.5:
                results.append({
                    "index": i,
                    "confidence": float(face.get("confidence", 0)),
                    "facial_area": face.get("facial_area", {}),
                    "face_array": face.get("face", None)
                })
        
        return results
    except Exception as e:
        logger.error(f"Face detection error: {e}")
        return []


def get_face_embedding(image_path):
    """
    Generate face embedding vector from an image.
    Returns a 128-dimensional vector (FaceNet).
    """
    try:
        embeddings = DeepFace.represent(
            img_path=image_path,
            model_name=EMBEDDING_MODEL,
            detector_backend=DETECTOR_BACKEND,
            enforce_detection=False
        )
        
        if embeddings and len(embeddings) > 0:
            embedding = embeddings[0].get("embedding", [])
            return np.array(embedding, dtype=np.float32)
        
        return None
    except Exception as e:
        logger.error(f"Embedding generation error: {e}")
        return None


def get_all_face_embeddings(image_path):
    """
    Generate embeddings for ALL faces detected in an image.
    Returns list of (embedding, facial_area, confidence).
    """
    try:
        embeddings = DeepFace.represent(
            img_path=image_path,
            model_name=EMBEDDING_MODEL,
            detector_backend=DETECTOR_BACKEND,
            enforce_detection=False
        )
        
        results = []
        for emb_data in embeddings:
            embedding = np.array(emb_data.get("embedding", []), dtype=np.float32)
            facial_area = emb_data.get("facial_area", {})
            results.append({
                "embedding": embedding,
                "facial_area": facial_area
            })
        
        return results
    except Exception as e:
        logger.error(f"Multi-embedding generation error: {e}")
        return []


def analyze_face(image_path):
    """
    Analyze face attributes (age, gender, emotion, race).
    """
    try:
        analysis = DeepFace.analyze(
            img_path=image_path,
            actions=["age", "gender", "emotion", "race"],
            detector_backend=DETECTOR_BACKEND,
            enforce_detection=False
        )
        
        if analysis and len(analysis) > 0:
            result = analysis[0]
            return {
                "age": result.get("age"),
                "gender": result.get("dominant_gender"),
                "gender_confidence": result.get("gender", {}),
                "emotion": result.get("dominant_emotion"),
                "emotion_scores": result.get("emotion", {}),
                "race": result.get("dominant_race"),
                "race_scores": result.get("race", {})
            }
        
        return None
    except Exception as e:
        logger.error(f"Face analysis error: {e}")
        return None


def compare_faces(img1_path, img2_path):
    """
    Compare two faces and return similarity.
    """
    try:
        result = DeepFace.verify(
            img1_path=img1_path,
            img2_path=img2_path,
            model_name=EMBEDDING_MODEL,
            detector_backend=DETECTOR_BACKEND,
            distance_metric=DISTANCE_METRIC,
            enforce_detection=False
        )
        
        return {
            "verified": result.get("verified", False),
            "distance": result.get("distance", 0),
            "threshold": result.get("threshold", 0),
            "similarity": round(max(0, (1 - result.get("distance", 1))) * 100, 2)
        }
    except Exception as e:
        logger.error(f"Face comparison error: {e}")
        return None


def draw_face_boxes(image_path, faces, output_path=None):
    """
    Draw bounding boxes around detected faces.
    Returns the path to the annotated image.
    """
    img = cv2.imread(image_path)
    if img is None:
        return None
    
    for face in faces:
        area = face.get("facial_area", {})
        x = area.get("x", 0)
        y = area.get("y", 0)
        w = area.get("w", 0)
        h = area.get("h", 0)
        conf = face.get("confidence", 0)
        
        # Draw rectangle
        cv2.rectangle(img, (x, y), (x + w, y + h), (0, 255, 0), 2)
        
        # Draw confidence label
        label = f"{conf:.1%}"
        cv2.putText(img, label, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    
    if output_path is None:
        base, ext = os.path.splitext(image_path)
        output_path = f"{base}_detected{ext}"
    
    cv2.imwrite(output_path, img)
    return output_path


def preprocess_image(image_path, max_size=800):
    """
    Preprocess image for better face detection.
    Resize if too large, normalize contrast.
    """
    img = cv2.imread(image_path)
    if img is None:
        return image_path
    
    h, w = img.shape[:2]
    
    # Resize if too large
    if max(h, w) > max_size:
        scale = max_size / max(h, w)
        new_w = int(w * scale)
        new_h = int(h * scale)
        img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
    
    # Save preprocessed
    preprocessed_path = image_path.replace(".", "_preprocessed.", 1)
    cv2.imwrite(preprocessed_path, img)
    
    return preprocessed_path
