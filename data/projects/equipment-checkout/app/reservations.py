"""Student reservations for a single time window."""

from dataclasses import dataclass


@dataclass
class Reservation:
    reservation_id: str
    item_name: str
    window: str


def reserve(item_name: str, window: str) -> Reservation:
    if not item_name.strip() or not window.strip():
        raise ValueError("A reservation needs an item and one time window.")
    return Reservation(
        reservation_id=f"{item_name}-{window}",
        item_name=item_name.strip(),
        window=window.strip(),
    )
