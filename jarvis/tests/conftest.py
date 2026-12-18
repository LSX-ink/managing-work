import os
import tempfile

# Tests must not reach ntfy.sh or write the phone address file.
os.environ["JARVIS_CALL_ALERTS"] = "false"
os.environ["JARVIS_PHONE_PUSH"] = "false"
# Nor check the real websites and dashboard every few minutes.
os.environ["JARVIS_HEALTH_ALERTS"] = "false"
# Nor send "now playing" song cards from this PC's music into the pages tests open.
os.environ["JARVIS_NOW_PLAYING"] = "false"
# Nor make TikTok videos in the background.
os.environ["JARVIS_CREATOR_DAILY"] = "false"
# Nor start Alfred's Claude Mem worker.
os.environ["JARVIS_ALFRED_MEM"] = "false"
# Nor think out loud in the background.
os.environ["JARVIS_THINKING"] = "false"
# Nor learn facts with an extra model call after each turn.
os.environ["JARVIS_AUTO_LEARN"] = "false"
# Nor record Kinetic mock-up videos with a real browser (the video tests switch it on with fakes).
os.environ["JARVIS_KINETIC_VIDEO"] = "false"
# Nor look up mail servers on the internet before an email (the address tests switch it on with fakes).
os.environ["JARVIS_EMAIL_DNS_CHECK"] = "false"
# Nor touch the real memory folder (saved conversation, facts, reminders).
os.environ["JARVIS_MEMORY_DIR"] = tempfile.mkdtemp(prefix="jarvis-test-memory-")


import shutil  # noqa: E402

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_memory_folder():
    """Each test starts with an empty default memory folder."""
    shutil.rmtree(os.environ["JARVIS_MEMORY_DIR"], ignore_errors=True)
    os.makedirs(os.environ["JARVIS_MEMORY_DIR"])
    yield
