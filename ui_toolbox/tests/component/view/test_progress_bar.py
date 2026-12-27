"""진행 막대의 흐름 - 전체 수를 알 때와 모를 때의 표시

입력 파일 없음
"""

from __future__ import annotations

from ui_toolbox.component.view._progress import Progress_Bar


def test_progress_bar_flow():
    _b = Progress_Bar()

    # step : 전체 수를 아는 경우 - 범위, 값, 문자열
    _b.Report(3, 10, "detect")
    assert (_b.minimum(), _b.maximum(), _b.value()) == (0, 10, 3), "known: range, value"
    assert _b.text() == "detect : 3 / 10", "known: text"
    _b.Report(3, 10)
    assert _b.text() == "3 / 10", "known: without text"

    # step : 전체 수를 모르는 경우 - 불확정 상태, 처리한 수만
    _b.Report(42, 0, "counting")
    assert (_b.minimum(), _b.maximum()) == (0, 0), "unknown: range 0"
    assert _b.format() == "counting (42)", "unknown: text"
    _b.Report(0, 0)
    assert _b.format() == "", "unknown: no count, no text"
