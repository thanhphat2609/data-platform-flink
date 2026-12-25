from app.queries.changelog import LiveRows


def test_a_changed_row_keeps_its_place() -> None:
    live = LiveRows(10)
    live.apply("INSERT", ["hanoi", 1])
    live.apply("INSERT", ["hcmc", 1])
    live.apply("UPDATE_BEFORE", ["hanoi", 1])
    live.apply("UPDATE_AFTER", ["hanoi", 2])
    assert live.rows == [["hanoi", 2], ["hcmc", 1]]


def test_a_deleted_row_is_gone() -> None:
    live = LiveRows(10)
    live.apply("INSERT", ["hanoi", 1])
    live.apply("DELETE", ["hanoi", 1])
    assert live.rows == []


def test_an_update_without_its_old_row_is_a_new_row() -> None:
    live = LiveRows(10)
    live.apply("UPDATE_AFTER", ["hanoi", 1])
    assert live.rows == [["hanoi", 1]]


def test_it_stops_at_the_limit() -> None:
    live = LiveRows(2)
    for number in range(2):
        live.apply("INSERT", [number])
    assert not live.full
    live.apply("INSERT", [2])
    assert live.full and len(live.rows) == 2
