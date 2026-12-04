"""Which lab rooms are free during a chosen week."""

ROOMS = ("Lab A", "Lab B")


def free_rooms(week: str) -> list[str]:
    if not week.strip():
        raise ValueError("Choose a week.")
    return list(ROOMS)
