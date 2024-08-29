import base64
import random

user_names = ["Alice", "Bob", "Carlos", "Dave", "Eve"]


def generate_meeting_id() -> str:
    """Returns a random meeting id as a base16 string."""
    # Only need weak random numbers here
    meeting_id_bytes = random.randbytes(8)  # noqa: S311
    return base64.b16encode(meeting_id_bytes).decode("utf-8")
