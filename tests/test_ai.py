import pytest

pytest.importorskip("pandas")
pytest.importorskip("sklearn")

from unifiedsec.ai.detector import ThreatDetector

def test_threat_detector():
    detector = ThreatDetector(contamination=0.1, random_state=42)
    
    # Dummy training data representing standard network traffic (e.g. packet sizes)
    training_data = [
        {"bytes": 100}, {"bytes": 120}, {"bytes": 90}, {"bytes": 110}, {"bytes": 105},
        {"bytes": 95}, {"bytes": 102}, {"bytes": 115}, {"bytes": 108}, {"bytes": 98}
    ]
    
    detector.fit(training_data)
    assert detector.is_trained is True
    
    # Inference data: a massive spike representing an anomaly
    inference_data = [
        {"bytes": 101},  # Normal
        {"bytes": 15000} # Anomalous outlier
    ]
    
    predictions = detector.predict(inference_data)
    
    assert len(predictions) == 2
    assert predictions[0] == 1   # Normal traffic
    assert predictions[1] == -1  # Detected Anomaly


def test_threat_detector_encodes_categorical_features():
    detector = ThreatDetector(contamination=0.2, random_state=42)
    detector.fit([
        {"bytes": 100, "protocol": "tcp"},
        {"bytes": 105, "protocol": "tcp"},
        {"bytes": 95, "protocol": "udp"},
        {"bytes": 110, "protocol": "tcp"},
        {"bytes": 102, "protocol": "udp"},
    ])

    assert "protocol_tcp" in detector.feature_names
    assert "protocol_udp" in detector.feature_names
    detections = detector.detect([{"bytes": 10000, "protocol": "icmp"}])
    assert detections[0]["prediction"] in (1, -1)
    assert isinstance(detections[0]["score"], float)
