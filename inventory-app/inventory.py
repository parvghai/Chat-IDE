from dataclasses import dataclass


@dataclass
class Product:
    name: str
    quantity: int


stock = [Product("Keyboard", 3), Product("Mouse", 12), Product("Monitor", 2)]
