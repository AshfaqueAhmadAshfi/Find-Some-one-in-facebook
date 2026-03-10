"""
FastAPI Main Application - Face Recognition & Person Search System
"""

import os
import sys
import uuid
import shutil
import json
import logging
from datetime import datetime

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# App setup
app = FastAPI(
    title="Face Recognition & Person Search",
    description="Advanced face recognition system with similarity search",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")
UPLOAD_DIR = os.path.join(BASE_DIR, "data", "uploads")
SEARCH_DIR = os.path.join(BASE_DIR, "data", "searches")

# Ensure directories exist
os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(TEMPLATE_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(SEARCH_DIR, exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")
app.mount("/searches", StaticFiles(directory=SEARCH_DIR), name="searches")

# Templates
templates = Jinja2Templates(directory=TEMPLATE_DIR)

# Import modules
from app.database import init_db, add_person, add_face_image, search_similar_faces, get_person, get_all_persons, delete_person, add_search_history, get_search_history, get_stats
from app.face_engine import detect_faces, get_face_embedding, analyze_face, compare_faces, draw_face_boxes, ensure_dirs


@app.on_event("startup")
async def startup():
    """Initialize on startup."""
    init_db()
    ensure_dirs()
    logger.info("✅ Face Recognition System initialized!")


# ==================== PAGES ====================

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Main dashboard page."""
    return templates.TemplateResponse("index.html", {"request": request})


# ==================== API ENDPOINTS ====================

@app.post("/api/register")
async def register_person(
    name: str = Form(...),
    email: str = Form(""),
    phone: str = Form(""),
    address: str = Form(""),
    social_links: str = Form(""),
    notes: str = Form(""),
    images: list[UploadFile] = File(...)
):
    """Register a new person with face images."""
    try:
        # Create person record
        person_id = add_person(name, email, phone, address, social_links, notes)
        
        processed_images = []
        for image in images:
            # Save image
            ext = os.path.splitext(image.filename)[1] or ".jpg"
            filename = f"person_{person_id}_{uuid.uuid4().hex[:8]}{ext}"
            filepath = os.path.join(UPLOAD_DIR, filename)
            
            with open(filepath, "wb") as f:
                content = await image.read()
                f.write(content)
            
            # Generate embedding
            embedding = get_face_embedding(filepath)
            
            if embedding is not None:
                add_face_image(person_id, filename, embedding)
                processed_images.append({
                    "filename": filename,
                    "status": "success",
                    "embedding_size": len(embedding)
                })
            else:
                processed_images.append({
                    "filename": filename,
                    "status": "no_face_detected"
                })
        
        return JSONResponse({
            "success": True,
            "person_id": person_id,
            "name": name,
            "images_processed": processed_images,
            "message": f"Person '{name}' has been registered successfully!"
        })
        
    except Exception as e:
        logger.error(f"Registration error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/search")
async def search_face(image: UploadFile = File(...)):
    """Search for a person by uploading their face image."""
    try:
        # Save search image
        ext = os.path.splitext(image.filename)[1] or ".jpg"
        filename = f"search_{uuid.uuid4().hex[:8]}{ext}"
        filepath = os.path.join(SEARCH_DIR, filename)
        
        with open(filepath, "wb") as f:
            content = await image.read()
            f.write(content)
        
        # Detect faces
        faces = detect_faces(filepath)
        
        # Get embedding
        embedding = get_face_embedding(filepath)
        
        if embedding is None:
            return JSONResponse({
                "success": False,
                "message": "No face detected! Please upload a clear photo.",
                "faces_detected": 0
            })
        
        # Analyze face
        analysis = analyze_face(filepath)
        
        # Search in database
        matches = search_similar_faces(embedding, top_k=10)
        
        # Enrich results with person details
        enriched_results = []
        for match in matches:
            person = get_person(match["person_id"])
            if person:
                enriched_results.append({
                    **match,
                    "name": person["name"],
                    "email": person.get("email", ""),
                    "phone": person.get("phone", ""),
                    "address": person.get("address", ""),
                    "social_links": person.get("social_links", ""),
                    "thumbnail": person.get("images", [{}])[0].get("image_path", "") if person.get("images") else ""
                })
        
        # Draw face boxes on search image
        if faces:
            annotated_filename = f"annotated_{filename}"
            annotated_path = os.path.join(SEARCH_DIR, annotated_filename)
            draw_face_boxes(filepath, faces, annotated_path)
        else:
            annotated_filename = filename
        
        # Save search history
        add_search_history(filename, enriched_results)
        
        return JSONResponse({
            "success": True,
            "search_image": filename,
            "annotated_image": annotated_filename if faces else filename,
            "faces_detected": len(faces),
            "face_analysis": analysis,
            "matches": enriched_results,
            "total_matches": len(enriched_results),
            "message": f"{len(enriched_results)} match(es) found!"
        })
        
    except Exception as e:
        logger.error(f"Search error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/analyze")
async def analyze_uploaded_face(image: UploadFile = File(...)):
    """Analyze a face image for attributes."""
    try:
        ext = os.path.splitext(image.filename)[1] or ".jpg"
        filename = f"analyze_{uuid.uuid4().hex[:8]}{ext}"
        filepath = os.path.join(SEARCH_DIR, filename)
        
        with open(filepath, "wb") as f:
            content = await image.read()
            f.write(content)
        
        # Detect faces
        faces = detect_faces(filepath)
        
        # Analyze
        analysis = analyze_face(filepath)
        
        # Draw boxes
        if faces:
            annotated_filename = f"annotated_{filename}"
            annotated_path = os.path.join(SEARCH_DIR, annotated_filename)
            draw_face_boxes(filepath, faces, annotated_path)
        
        return JSONResponse({
            "success": True,
            "image": filename,
            "annotated_image": f"annotated_{filename}" if faces else filename,
            "faces_detected": len(faces),
            "faces": [{"confidence": f["confidence"], "area": f["facial_area"]} for f in faces],
            "analysis": analysis
        })
        
    except Exception as e:
        logger.error(f"Analysis error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/persons")
async def list_persons():
    """List all registered persons."""
    try:
        persons = get_all_persons()
        return JSONResponse({
            "success": True,
            "persons": persons,
            "total": len(persons)
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/persons/{person_id}")
async def get_person_details(person_id: int):
    """Get details of a specific person."""
    person = get_person(person_id)
    if not person:
        raise HTTPException(status_code=404, detail="Person not found")
    return JSONResponse({"success": True, "person": person})


@app.delete("/api/persons/{person_id}")
async def remove_person(person_id: int):
    """Delete a person."""
    try:
        delete_person(person_id)
        return JSONResponse({
            "success": True,
            "message": "Person has been deleted successfully!"
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/history")
async def search_history_list():
    """Get search history."""
    history = get_search_history()
    return JSONResponse({"success": True, "history": history})


@app.get("/api/stats")
async def system_stats():
    """Get system statistics."""
    stats = get_stats()
    return JSONResponse({"success": True, "stats": stats})


@app.post("/api/compare")
async def compare_two_faces(
    image1: UploadFile = File(...),
    image2: UploadFile = File(...)
):
    """Compare two face images."""
    try:
        # Save images
        for img, prefix in [(image1, "cmp1"), (image2, "cmp2")]:
            ext = os.path.splitext(img.filename)[1] or ".jpg"
            filename = f"{prefix}_{uuid.uuid4().hex[:8]}{ext}"
            filepath = os.path.join(SEARCH_DIR, filename)
            with open(filepath, "wb") as f:
                content = await img.read()
                f.write(content)
            if prefix == "cmp1":
                path1, fname1 = filepath, filename
            else:
                path2, fname2 = filepath, filename
        
        result = compare_faces(path1, path2)
        
        return JSONResponse({
            "success": True,
            "image1": fname1,
            "image2": fname2,
            "result": result
        })
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
