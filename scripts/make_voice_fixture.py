# -*- coding: utf-8 -*-
"""The voice check's plan for the phone app's mock engine (2026-11-30).

    python scripts/make_voice_fixture.py           # write app/dev/voice_fixture.json
    python scripts/make_voice_fixture.py --check   # 1 when the file is not this output

The phone shows the engine's words for each recording and holds none of its
own. So the mock's voice check is the ENGINE's answer for a day with nothing
recorded (services/voice_session.check_state over an empty store), shaped by
the engine's response model. A phone test that walks this file walks what the
engine sends. tests/test_voice_fixture.py fails when the file is stale.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for extra in (ROOT, ROOT / "api"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

OUT = ROOT / "app" / "dev" / "voice_fixture.json"
DAY = date(2026, 10, 20)


class _EmptyStore:
    def get_voice_takes(self) -> list:
        return []


def render() -> str:
    from healthapi.schemas_voice import VoiceCheckOut
    from services import voice_session

    answer = VoiceCheckOut.model_validate(voice_session.check_state(_EmptyStore(), DAY))
    return json.dumps(answer.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str]) -> int:
    text = render()
    if "--check" in argv:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            print("app/dev/voice_fixture.json is stale: run python scripts/make_voice_fixture.py")
            return 1
        return 0
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
