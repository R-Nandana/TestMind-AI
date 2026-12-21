def average(values: list):
    if not values:
        return 0
    return sum(values) / len(values)


def add_item(value, items=None):
    if items is None:
        items = []
    items.append(value)
    return items


def divide(a: int, b: int):
    if b == 0:
        return None
    return a / b


def first_item(values: list):
    return values[0] if values else None
