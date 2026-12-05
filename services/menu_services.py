"""
Services for managing the menu in the pizzeria.
"""

from sqlalchemy import select

from database import SessionLocal
import models


def get_menu_items() -> list[dict]:
    """
    Retrieve all menu items from the database.

    Returns:
        list[dict]: A list of dictionaries representing each menu item.
    """

    with SessionLocal() as db:
        stmt = select(models.Menu)
        items = list(db.scalars(stmt).all())

        return [
            {
                "product_id": item.product_id,
                "name": item.name,
                "description": item.description,
                "requires_preparation": item.requires_preparation,
            }
            for item in items
        ]


def get_product_variations(product_id: int) -> list[dict]:
    """
    Retrieve all variations of a specific menu item.

    Args:
        product_id (int): The ID of the menu item.

    Returns:
        list[dict]: A list of dictionaries representing each product variation.
    """

    with SessionLocal() as db:
        stmt = select(models.ProductVariation).where(
            models.ProductVariation.product_id == product_id,
        )
        variations = list(db.scalars(stmt).all())

        return [
            {
                "variation_id": variation.variation_id,
                "product_id": variation.product_id,
                "size": variation.size,
                "price": float(variation.price),
            }
            for variation in variations
        ]