"""Owner, 22 Dec 2026: "alfreds not hearing the best", "im having to repeat myself", "improve that"."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

MAIN = Path(__file__).resolve().parents[1] / "frontend" / "main.js"
SCRIPT = """
const src = require('fs').readFileSync(process.argv[1], 'utf8').replace(/\\r\\n/g, '\\n');
const a = src.indexOf('// pickHeard start'), b = src.indexOf('// pickHeard end');
eval(src.slice(a, b).replace('function pickHeard', 'globalThis.pickHeard = function')
     .replace('function unsure', 'globalThis.unsure = function')
     .replace('const UNSURE_BELOW', 'globalThis.UNSURE_BELOW').replace('const YES_CHECK', 'globalThis.YES_CHECK')
     .replace('const NO_CHECK', 'globalThis.NO_CHECK'));
const known = (t) => /alfred/i.test(t);
console.log(JSON.stringify([
  pickHeard([{transcript: 'all fed pause wren', confidence: 0.6}, {transcript: 'Alfred pause Wren', confidence: 0.5}], known),
  pickHeard([{transcript: ' open notepad ', confidence: 0.9}], known),
  pickHeard([], known),
  [unsure(0.3, 'open the dm list'), unsure(0.9, 'open the dm list'), unsure(0, 'open the dm list'), unsure(0.3, 'hi')],
  ['yes', 'Yeah that is it', 'no', 'nope', 'know what'].map((t) => [YES_CHECK.test(t), NO_CHECK.test(t)]),
]));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_picks_the_guess_alfred_understands_and_checks_unsure_ones():
    out = json.loads(subprocess.run(["node", "-e", SCRIPT, str(MAIN)], capture_output=True, text=True,
                                    check=True).stdout)
    assert out[0] == {"text": "Alfred pause Wren", "confidence": 0.5}
    assert out[1] == {"text": "open notepad", "confidence": 0.9}
    assert out[2] == {"text": "", "confidence": 0}
    assert out[3] == [True, False, False, False]
    assert out[4] == [[True, False], [True, False], [False, True], [False, True], [False, False]]


def test_waits_longer_and_asks_for_more_guesses():
    src = MAIN.read_text(encoding="utf-8")
    assert "const END_SILENCE_MS = 1400;" in src
    assert "recognition.maxAlternatives = 3;" in src
    assert "Did you say: ${text}?" in src
