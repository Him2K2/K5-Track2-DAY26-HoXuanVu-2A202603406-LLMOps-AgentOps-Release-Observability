"""B1 — test tự viết cho StickyRouter (canary giữ nguyên bundle theo session)."""

from lab.canary import StickyRouter

SESSIONS = [f"TCK-{i:04d}" for i in range(400)]


def test_ramp_up_never_moves_open_sessions():
    """Tăng 5% -> 25% -> 50%: session đã mở giữ nguyên cohort ở MỌI lượt sau.

    Nếu assign bốc thăm lại theo tỉ lệ hiện tại, các session stable có bucket trong [5, 50) sẽ bị
    đổi sang canary khi tăng tỉ lệ -> test này fail.
    """
    r = StickyRouter()
    r.set_percent(5)
    first = {s: r.assign(s) for s in SESSIONS}
    moved_candidates = [s for s in SESSIONS if first[s] == "stable" and 5 <= r.bucket(s) < 50]
    assert moved_candidates, "bộ session phải có ca dễ bị đổi khi ramp-up"
    for pct in (25, 50):
        r.set_percent(pct)
        for s in SESSIONS:
            assert r.assign(s) == first[s]


def test_new_sessions_follow_current_percent_and_closed_session_can_be_reassigned():
    r = StickyRouter()
    r.set_percent(5)
    s = next(x for x in SESSIONS if 5 <= r.bucket(x) < 50)
    assert r.assign(s) == "stable"
    r.set_percent(50)
    assert r.assign(s) == "stable"          # vẫn sticky khi ticket chưa đóng
    r.end_session(s)
    assert r.assign(s) == "canary"          # ticket mới (session mới) theo tỉ lệ hiện tại


def test_abort_drains_canary_and_routes_new_sessions_to_stable():
    r = StickyRouter()
    r.set_percent(50)
    assigned = {s: r.assign(s) for s in SESSIONS[:100]}
    expected_drain = sorted(s for s, c in assigned.items() if c == "canary")
    assert expected_drain
    drained = r.abort()
    assert drained == expected_drain
    assert r.canary_percent == 0 and r.aborted
    # session cũ giữ cohort (drain có kiểm soát), session mới luôn stable dù bucket nhỏ
    for s in SESSIONS[:100]:
        assert r.assign(s) == assigned[s]
    fresh = [s for s in SESSIONS[100:] if r.bucket(s) < 50]
    assert fresh and all(r.assign(s) == "stable" for s in fresh)
    r.set_percent(50)                       # kể cả khi ai đó đặt lại tỉ lệ sau abort
    assert all(r.assign(s) == "stable" for s in SESSIONS[300:] if r.bucket(s) < 50)
