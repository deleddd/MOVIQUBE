from datetime import date

from backend.plan import recommend


def test_packing_order():
    day = date(2027, 2, 1)
    items = [{"decision": "KEEP", "eligible_for_packing": True, "status": None}]
    boxes: list[dict] = []

    def next_step(move=day):
        return recommend(day, move, [], items, boxes)["type"]

    assert next_step() == "newbox"
    boxes.append({"id": 1, "status": "EMPTY"})
    assert next_step() == "fill"
    items[0]["eligible_for_packing"] = False
    for status in ("IN_PROGRESS", "PACKED", "LOADED", "DELIVERED"):
        boxes[0]["status"] = status
        assert next_step() == status
        if status == "PACKED":
            assert next_step(date(2027, 2, 2)) == "wait_move"
    boxes[0]["status"] = "UNPACKED"
    assert next_step() == "review"
