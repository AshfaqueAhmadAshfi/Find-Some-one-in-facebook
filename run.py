"""
Startup script for Face Recognition & Person Search System
Run this file to start the server: python run.py
"""
import uvicorn

if __name__ == "__main__":
    print("=" * 60)
    print("  🔍 FaceSearch - AI-Powered Face Recognition System")
    print("  Starting server at http://localhost:8000")
    print("=" * 60)
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
