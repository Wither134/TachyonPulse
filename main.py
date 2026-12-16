from fastapi import FastAPI

app = FastAPI(title="TachyonPulse")

@app.get("/")
def home():
    return {"message": "Welcome to TachyonPulse"}

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "TachyonPulse"
    }
