"""One email reminder before a reservation."""


def reminder_body(reservation_time: str) -> str:
    if not reservation_time.strip():
        raise ValueError("A reminder needs the reservation time.")
    return f"Reminder: your equipment reservation is at {reservation_time.strip()}."
