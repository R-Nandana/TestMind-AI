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
