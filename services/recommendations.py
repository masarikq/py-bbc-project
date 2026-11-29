def score(item, region=None, category=None, budget=None, duration=None):
    value = item.rating / 5 * 10
    if region and region.lower() in item.city.lower(): value += 35
    if category and category.lower() == item.category.lower(): value += 25
    if budget: value += 20 if item.price <= budget else max(0, 20 - (item.price - budget) / max(budget, 1) * 20)
    if duration: value += max(0, 10 - abs(item.duration - duration) * 2)
    return round(value, 2)

