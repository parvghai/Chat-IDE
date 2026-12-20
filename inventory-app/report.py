from inventory import Product, stock

LOW_STOCK = 5


def low_stock(items: list[Product]):
    return [
        item for item in items
        if item.quantity < LOW_STOCK
    ]


def print_report(items):
    for item in low_stock(items):
        print(item.name, item.quantity)


if __name__ == "__main__":
    print_report(stock)
