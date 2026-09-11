"""Intentional type violation used only by the negative gate suite."""


def integer_result() -> int:
    return "not-an-integer"
