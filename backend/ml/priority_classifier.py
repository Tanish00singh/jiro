import os
import logging
import joblib
import numpy as np

logger = logging.getLogger(__name__)

# Keywords for rule-based matching
CRITICAL_KEYWORDS = {"critical", "crash", "blocker", "broken", "outage", "emergency", "fatal", "down"}
HIGH_KEYWORDS = {"high", "urgent", "major", "exploit", "security", "fail", "slowdown"}
LOW_KEYWORDS = {"low", "minor", "trivial", "typo", "cosmetic", "color", "nice to have", "spelling"}

class PriorityClassifier:
    def __init__(self):
        # Resolve path to priority_model.pkl
        current_dir = os.path.dirname(os.path.abspath(__file__))
        self.model_path = os.path.join(current_dir, "priority_model.pkl")
        self.model = None

        if os.path.exists(self.model_path):
            try:
                self.model = joblib.load(self.model_path)
                logger.info("Successfully loaded ML Priority Classifier model.")
            except Exception as e:
                logger.error(f"Failed to load ML model file: {e}")
        else:
            logger.warning(
                f"Model file {self.model_path} not found. Priority Classifier running in rule-only mode."
            )

    def predict(self, title: str, description: str) -> tuple[str, float]:
        """
        Predict priority and confidence for an issue.
        Checks deterministic keyword rules first, then falls back to LogisticRegression probabilities.
        """
        combined_text = f"{title} {description}".lower()

        # Rule 1: CRITICAL Check
        if any(keyword in combined_text for keyword in CRITICAL_KEYWORDS):
            return "CRITICAL", 1.0

        # Rule 2: HIGH Check
        if any(keyword in combined_text for keyword in HIGH_KEYWORDS):
            return "HIGH", 0.9

        # Rule 3: LOW Check
        if any(keyword in combined_text for keyword in LOW_KEYWORDS):
            return "LOW", 0.8

        # Fallback to ML Model if loaded
        if self.model is not None:
            try:
                # Predict probability distribution
                text_input = [f"{title} {description}"]
                probs = self.model.predict_proba(text_input)[0]
                classes = self.model.classes_

                max_idx = np.argmax(probs)
                predicted_class = classes[max_idx]
                confidence = float(probs[max_idx])

                return predicted_class, confidence
            except Exception as e:
                logger.warning(f"Error executing ML model prediction: {e}")

        # Default fallback
        return "MEDIUM", 0.5
