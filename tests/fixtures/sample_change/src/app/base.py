"""One shape for a test we found."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TestCase:
    key: str  # "com.shop.UserTest#saves"
    name: str  # "saves"
