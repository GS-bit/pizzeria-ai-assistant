"""
Database seeding script.
"""

from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.orm import Session

import models

def seed_database(db: Session) -> None:
    """
    Insert initial menu items, variations, staff and sample data into the database tables if empty.

    Args:
        db (Session): The SQLAlchemy session.
    """

    existing_menu = db.execute(select(models.Menu).limit(1)).scalar_one_or_none()
    if existing_menu is None:
        pizzas_data = [
            {
                "name": "Margherita",
                "description": "Classic tomato sauce, fresh mozzarella, basil and olive oil.",
                "requires_preparation": True,
                "prices": {"Small": Decimal("10.99"), "Medium": Decimal("14.99"), "Large": Decimal("18.99")},
            },
            {
                "name": "Pepperoni",
                "description": "Tomato sauce, melted mozzarella and crispy pepperoni slices.",
                "requires_preparation": True,
                "prices": {"Small": Decimal("11.99"), "Medium": Decimal("16.49"), "Large": Decimal("20.99")},
            },
            {
                "name": "Hawaiian",
                "description": "Tomato sauce, mozzarella, ham and sweet pineapple chunks.",
                "requires_preparation": True,
                "prices": {"Small": Decimal("11.49"), "Medium": Decimal("15.99"), "Large": Decimal("19.99")},
            },
            {
                "name": "BBQ Chicken",
                "description": "Tangy BBQ sauce, grilled chicken, red onions, cilantro and mozzarella.",
                "requires_preparation": True,
                "prices": {"Small": Decimal("12.49"), "Medium": Decimal("17.49"), "Large": Decimal("21.99")},
            },
            {
                "name": "Four Cheese",
                "description": "Mozzarella, parmesan, gorgonzola and provolone blend.",
                "requires_preparation": True,
                "prices": {"Small": Decimal("11.99"), "Medium": Decimal("16.99"), "Large": Decimal("20.99")},
            },
            {
                "name": "Veggie Supreme",
                "description": "Bell peppers, mushrooms, black olives, red onions, tomatoes and mozzarella.",
                "requires_preparation": True,
                "prices": {"Small": Decimal("11.49"), "Medium": Decimal("15.99"), "Large": Decimal("19.99")},
            },
        ]

        for item in pizzas_data:
            menu_item = models.Menu(
                name=item["name"],
                description=item["description"],
                requires_preparation=item["requires_preparation"],
            )
            menu_item.variations = [
                models.ProductVariation(size=size, price=price)
                for size, price in item["prices"].items()
            ]
            db.add(menu_item)

        drinks_data = [
            {
                "name": "Cola",
                "description": "Chilled classic cola soft drink.",
                "price": Decimal("2.49"),
            },
            {
                "name": "Lemon-Lime Soda",
                "description": "Crisp and refreshing citrus soda.",
                "price": Decimal("2.49"),
            },
            {
                "name": "Sparkling Water",
                "description": "Carbonated mineral water.",
                "price": Decimal("1.99"),
            },
            {
                "name": "Iced Tea",
                "description": "Cold brewed unsweetened or lightly sweetened tea.",
                "price": Decimal("2.79"),
            },
        ]

        for drink in drinks_data:
            drink_item = models.Menu(
                name=drink["name"],
                description=drink["description"],
                requires_preparation=False,
            )
            drink_item.variations = [
                models.ProductVariation(size="Standard", price=drink["price"])
            ]
            db.add(drink_item)

    existing_driver = db.execute(select(models.DeliveryDriver).limit(1)).scalar_one_or_none()
    if existing_driver is None:
        drivers = [
            models.DeliveryDriver(
                name="Liam Miller",
                phone="+15550000001",
                available=True,
            ),
            models.DeliveryDriver(
                name="Noah Anderson",
                phone="+15550000002",
                available=True,
            ),
        ]
        db.add_all(drivers)

    existing_cook = db.execute(select(models.Cook).limit(1)).scalar_one_or_none()
    if existing_cook is None:
        cooks = [
            models.Cook(
                name="Oliver Brown",
                phone="+15550000003",
                available=True,
            ),
            models.Cook(
                name="Lucas Taylor",
                phone="+15550000004",
                available=True,
            ),
        ]
        db.add_all(cooks)

    db.commit()