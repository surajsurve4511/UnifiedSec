import pytest

pytest.importorskip("fastapi")
pytest.importorskip("pandas")
pytest.importorskip("sklearn")

from fastapi.testclient import TestClient
from unifiedsec.ai.detector import ThreatDetector
from unifiedsec.ai.service import create_detection_service

@pytest.fixture
def test_client():
    detector = ThreatDetector(contamination=0.1)
    
    training_data = [{"bytes": 100}, {"bytes": 110}, {"bytes": 90}] * 10
    detector.fit(training_data)
    
    app = create_detection_service(detector)
    return TestClient(app)

def test_health_check(test_client):
    response = test_client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["model_trained"] is True
    assert response.json()["feature_count"] > 0

def test_detect_endpoint(test_client):
    payload = {
        "data": [
            {"bytes": 100},
            {"bytes": 50000}
        ]
    }
    
    response = test_client.post("/detect", json=payload)
    assert response.status_code == 200
    
    predictions = response.json().get("predictions")
    assert predictions is not None
    assert len(predictions) == 2
    assert predictions[0] == 1   # Normal
    assert predictions[1] == -1  # Anomaly
    assert response.json()["anomaly_count"] == 1
