def inventory_total(products):
    return sum(price * count for name, (price, count) in products.iteritems())


def contains(products, key):
    return products.has_key(key)
