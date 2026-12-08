"""List the Gemini models your API key can use, and test which ones answer right now.

    uv run python experiments/decision_guard/eval/list_models.py
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from common import _get_client  # noqa: E402  (also loads .env)

client = _get_client()
names = sorted(m.id.removeprefix("models/") for m in client.models.list())
flash = [n for n in names if "flash" in n or "pro" in n]
print("Models with 'flash' or 'pro' in the name:\n  " + "\n  ".join(flash))
print("\nQuick test (one tiny call each):")
for n in [n for n in flash if "gemini" in n and not any(x in n for x in ("tts", "image", "audio", "live", "embedding"))][:12]:
    start = time.time()
    try:
        r = client.chat.completions.create(model=n, messages=[{"role": "user", "content": "Reply OK."}], max_tokens=512)
        print(f"  OK    {n:40s} {time.time() - start:5.1f} s  {(r.choices[0].message.content or '').strip()[:20]!r}")
    except Exception as e:
        print(f"  FAIL  {n:40s} {time.time() - start:5.1f} s  {str(e)[:80]}")
