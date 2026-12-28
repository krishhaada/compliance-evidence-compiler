import os
import tempfile
# Never run live model calls, or mutate a real local assessment database, during pytest.
_test_dir = tempfile.TemporaryDirectory(prefix="cec-test-")
os.environ["VAR_DIR"] = _test_dir.name
os.environ["MODEL_MODE"] = "offline"
