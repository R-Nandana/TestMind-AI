DEMO="""def average(values: list):
    return sum(values) / len(values)


def add_item(value, items=[]):
    items.append(value)
    return items


def divide(a: int, b: int):
    return a / b


def first_item(values: list):
    return values[0]
"""
FIXED="""def average(values: list):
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
"""
DEMO_CASES=[
{"name":"Average of values","function":"average","args":[[1,2,3]],"expected":2,"expected_set":True,"raises":""},
{"name":"Average of empty list","function":"average","args":[[]],"expected":0,"expected_set":True,"raises":""},
{"name":"First call of add_item","function":"add_item","args":[1],"expected":[1],"expected_set":True,"raises":""},
{"name":"Independent call of add_item","function":"add_item","args":[2],"expected":[2],"expected_set":True,"raises":""},
{"name":"Normal division","function":"divide","args":[8,2],"expected":4,"expected_set":True,"raises":""},
{"name":"Division by zero","function":"divide","args":[8,0],"expected":None,"expected_set":True,"raises":""},
{"name":"First item of list","function":"first_item","args":[[3,4]],"expected":3,"expected_set":True,"raises":""},
{"name":"First item of empty list","function":"first_item","args":[[]],"expected":None,"expected_set":True,"raises":""},
]

# A fixed, deterministic requirement-verification example. The public route accepts no source.
DISCOUNT_REQUIREMENT = "Purchases of 1,000 units or more receive a 10% discount; smaller purchases receive zero."
DISCOUNT_BEFORE = """def calculate_discount(amount):
    if amount > 1000:
        return amount * 0.10
    return 0
"""
DISCOUNT_AFTER = """def calculate_discount(amount):
    if amount >= 1000:
        return amount * 0.10
    return 0
"""
DISCOUNT_CASES = [
    {"name": "Below boundary", "function": "calculate_discount", "args": [999], "expected": 0, "expected_set": True, "raises": ""},
    {"name": "At boundary", "function": "calculate_discount", "args": [1000], "expected": 100, "expected_set": True, "raises": ""},
    {"name": "Above boundary", "function": "calculate_discount", "args": [1100], "expected": 110, "expected_set": True, "raises": ""},
    {"name": "Larger purchase", "function": "calculate_discount", "args": [2000], "expected": 200, "expected_set": True, "raises": ""},
]
