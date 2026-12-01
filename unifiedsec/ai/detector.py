"""AI-driven threat detection using IsolationForest."""
from typing import Any, Dict, List

def _import_sklearn_pandas():
    try:
        from sklearn.ensemble import IsolationForest
        import pandas as pd
        import numpy as np
        return IsolationForest, pd, np
    except ImportError:
        raise ImportError("scikit-learn, pandas, and numpy are required. Install with 'pip install unifiedsec[ai]'")

class ThreatDetector:
    """
    Unsupervised detector that preserves numeric outliers and one-hot encodes
    categorical telemetry such as protocol names, ports labels, or log sources.
    """
    def __init__(self, contamination: float = 0.01, random_state: int = 42):
        IsolationForest, pd, np = _import_sklearn_pandas()
        if not 0 < contamination <= 0.5:
            raise ValueError("contamination must be greater than 0 and at most 0.5")

        self.contamination = contamination
        self.model = IsolationForest(
            contamination=self.contamination, 
            random_state=random_state,
            n_jobs=-1
        )
        self.is_trained = False
        self._columns: List[str] | None = None

    @property
    def feature_names(self) -> List[str]:
        return list(self._columns or [])

    def _preprocess(self, data: List[Dict[str, Any]], *, training: bool = False):
        _, pd, np = _import_sklearn_pandas()
        if not data:
            raise ValueError("data must contain at least one telemetry record")

        df = pd.DataFrame(data)

        categorical_columns = list(df.select_dtypes(include=["object", "category", "bool"]).columns)
        if categorical_columns:
            df = pd.get_dummies(df, columns=categorical_columns, dummy_na=True)

        for column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce")
        df = df.replace([np.inf, -np.inf], np.nan).fillna(0.0)

        if training:
            self._columns = list(df.columns)
        elif self._columns is not None:
            df = df.reindex(columns=self._columns, fill_value=0)

        return df

    def fit(self, training_data: List[Dict[str, Any]]):
        df = self._preprocess(training_data, training=True)
        self.model.fit(df)
        self.is_trained = True
        return self

    def fit_predict(self, training_data: List[Dict[str, Any]]) -> List[int]:
        self.fit(training_data)
        return self.predict(training_data)

    def predict(self, inference_data: List[Dict[str, Any]]) -> List[int]:
        """
        Returns a list of predictions:
         1 = Normal
        -1 = Anomaly
        """
        if not self.is_trained:
            raise ValueError("Model must be trained with .fit() before calling .predict()")
            
        df = self._preprocess(inference_data)
        predictions = self.model.predict(df)
        return predictions.tolist()

    def score(self, inference_data: List[Dict[str, Any]]) -> List[float]:
        """
        Return anomaly scores where higher values are more suspicious.
        """
        if not self.is_trained:
            raise ValueError("Model must be trained with .fit() before calling .score()")

        df = self._preprocess(inference_data)
        scores = -self.model.decision_function(df)
        return [float(score) for score in scores.tolist()]

    def detect(self, inference_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        predictions = self.predict(inference_data)
        scores = self.score(inference_data)
        return [
            {
                "prediction": prediction,
                "is_anomaly": prediction == -1,
                "score": score,
            }
            for prediction, score in zip(predictions, scores)
        ]
