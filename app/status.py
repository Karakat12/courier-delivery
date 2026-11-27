"""Жеткізу мәртебелерінің күй машинасы (state machine)."""

STATUSES = ("CREATED", "ASSIGNED", "PICKED_UP", "IN_TRANSIT", "DELIVERED", "CANCELLED")
FINAL_STATUSES = {"DELIVERED", "CANCELLED"}

# Рұқсат етілген ауысулар: ағымдағы мәртебе -> келесі мүмкін мәртебелер
TRANSITIONS = {
    "CREATED": {"ASSIGNED", "CANCELLED"},
    "ASSIGNED": {"PICKED_UP", "CANCELLED"},
    "PICKED_UP": {"IN_TRANSIT"},
    "IN_TRANSIT": {"DELIVERED"},
    "DELIVERED": set(),
    "CANCELLED": set(),
}


class InvalidTransition(ValueError):
    pass


def validate_transition(current: str, new: str) -> None:
    if new not in STATUSES:
        raise InvalidTransition(f"unknown status: {new}")
    if new not in TRANSITIONS[current]:
        raise InvalidTransition(f"transition {current} -> {new} is not allowed")
