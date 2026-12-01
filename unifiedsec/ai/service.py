"""FastAPI microservice wrapper for ThreatDetector."""
from typing import Any, Dict, List

def _import_fastapi():
    try:
        from fastapi import FastAPI, HTTPException
        from pydantic import BaseModel
        return FastAPI, HTTPException, BaseModel
    except ImportError:
        raise ImportError("FastAPI is required. Install with 'pip install unifiedsec[ai]'")

def create_detection_service(detector: Any) -> Any:
    """
    Creates and returns a FastAPI application that serves the given trained ThreatDetector.
    """
    FastAPI, HTTPException, BaseModel = _import_fastapi()

    if not getattr(detector, 'is_trained', False):
        raise ValueError("The provided detector must be trained before wrapping in a service.")

    app = FastAPI(
        title="UnifiedSec Threat Detection API",
        description="Real-time anomaly detection using Isolation Forest.",
        version="1.0.0"
    )

    class InferenceBatch(BaseModel):
        data: List[Dict[str, Any]]

    @app.post("/detect")
    async def detect(batch: InferenceBatch):
        try:
            detections = detector.detect(batch.data)
            predictions = [item["prediction"] for item in detections]
            return {
                "predictions": predictions,
                "detections": detections,
                "anomaly_count": sum(1 for item in detections if item["is_anomaly"]),
            }
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except Exception:
            raise HTTPException(status_code=500, detail="Detection failed")
            
    @app.get("/health")
    async def health():
        return {
            "status": "healthy",
            "model_trained": detector.is_trained,
            "feature_count": len(getattr(detector, "feature_names", [])),
        }

    return app
