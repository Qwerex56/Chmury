import os
import tempfile

# Cache map na dysku: w testach w katalogu tymczasowym, nigdy w /data.
os.environ.setdefault("PREDICTION_CACHE_DIR", tempfile.mkdtemp(prefix="prediction-cache-"))
os.environ.setdefault("FINDING_EVENTS", "0")
