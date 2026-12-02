"""When a board is declared dead.

Death is the one transition nothing on a schedule undoes, so a false one
silently drops a live board from the feed for good.
"""

import pytest

from argus.core import db
from argus.registry import boards


@pytest.fixture()
def conn(tmp_path):
    c = db.init_db(tmp_path / "t.db")
    c.execute("""INSERT INTO boards (ats, slug, status, tier, first_seen_at)
                 VALUES ('bamboohr','proven','active',1,0),
                        ('bamboohr','guess','unvalidated',1,0)""")
    boards.mark_ok(c, "bamboohr", "proven", 5)
    return c


def status(conn, slug):
    return conn.execute("SELECT status FROM boards WHERE slug=?", (slug,)).fetchone()["status"]


def test_a_never_seen_slug_dies_on_its_first_404(conn):
    assert boards.mark_failure(conn, "bamboohr", "guess", "404", permanent=True) == "dead"
    assert status(conn, "guess") == "dead"


def test_a_board_that_has_answered_survives_a_single_404(conn):
    assert boards.mark_failure(conn, "bamboohr", "proven", "404", permanent=True) == "backoff"
    assert status(conn, "proven") == "active"


def test_repeated_404s_still_kill_a_board_that_has_answered(conn):
    outcomes = [
        boards.mark_failure(conn, "bamboohr", "proven", "404", permanent=True) for _ in range(3)
    ]
    assert outcomes == ["backoff", "backoff", "dead"]
    assert status(conn, "proven") == "dead"


def test_one_success_resets_the_count(conn):
    boards.mark_failure(conn, "bamboohr", "proven", "404", permanent=True)
    boards.mark_failure(conn, "bamboohr", "proven", "404", permanent=True)
    boards.mark_ok(conn, "bamboohr", "proven", 5)
    assert boards.mark_failure(conn, "bamboohr", "proven", "404", permanent=True) == "backoff"
