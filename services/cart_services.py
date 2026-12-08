"""
Services for managing a customer's cart in the pizzeria.
"""

from decimal import Decimal

from sqlalchemy import delete, select

from database import SessionLocal
import models


def add_to_cart(customer_id: int, variation_id: int, quantity: int) -> dict:
    """
    Add a product to the customer's cart.

    Args:
        customer_id (int): The customer's ID.
        variation_id (int): The ID of the product variation to add.
        quantity (int): The quantity of the product to add.

    Returns:
        dict: Result summary of the cart operation.
    """

    if quantity <= 0:
        return {
            "success": False,
            "message": "Quantity must be greater than zero.",
        }

    with SessionLocal() as db:
        variation = db.scalar(
            select(models.ProductVariation).where(
                models.ProductVariation.variation_id == variation_id,
            ),
        )
        if variation is None:
            return {
                "success": False,
                "message": f"Product variation {variation_id} was not found.",
            }

        existing_item = db.scalar(
            select(models.Cart).where(
                    models.Cart.customer_id == customer_id,
                    models.Cart.variation_id == variation_id,
            ),
        )

        if existing_item is not None:
            existing_item.quantity += quantity
            db.commit()
            db.refresh(existing_item)
            return {
                "success": True,
                "message": "Updated item quantity in the cart.",
            }

        new_item = models.Cart(
            customer_id = customer_id,
            variation_id = variation_id,
            quantity = quantity,
        )
        db.add(new_item)
        db.commit()
        db.refresh(new_item)

        return {
            "success": True,
            "message": "Added item to the cart.",
        }


def get_cart(customer_id: int) -> list[dict]:
    """
    Retrieve the contents of a customer's cart as Python dictionaries.

    Args:
        customer_id (int): The customer's ID.

    Returns:
        list[dict]: A list of dictionaries representing each item in the customer's cart.
    """

    with SessionLocal() as db:
        stmt = (
            select(models.Cart, models.ProductVariation, models.Menu)
            .join(
                models.ProductVariation,
                models.Cart.variation_id == models.ProductVariation.variation_id,
            )
            .join(
                models.Menu,
                models.ProductVariation.product_id == models.Menu.product_id,
            )
            .where(models.Cart.customer_id == customer_id)
        )
        rows = db.execute(stmt).all()

        items: list[dict] = []
        for cart_item, variation, menu_item in rows:
            unit_price = Decimal(str(variation.price))
            subtotal = unit_price * cart_item.quantity
            items.append(
                {
                    "variation_id": variation.variation_id,
                    "product_id": menu_item.product_id,
                    "product_name": menu_item.name,
                    "size": variation.size,
                    "quantity": cart_item.quantity,
                    "unit_price": str(unit_price),
                    "subtotal": str(subtotal),
                },
            )

        return items


def edit_cart(customer_id: int, variation_id: int, new_quantity: int = -1, new_variation_id: int = -1) -> dict:
    """
    Edit the quantity or variation of an item in the customer's cart.

    Args:
        customer_id (int): The customer's ID.
        variation_id (int): The ID of the variation to edit.
        new_quantity (int): The new quantity for the variation, or -1 to keep the current quantity.
        new_variation_id (int): The new variation ID, or -1 to keep the current variation.

    Returns:
        dict: Result summary of the update operation.
    """

    if new_quantity == 0:
        return delete_from_cart(customer_id, variation_id)

    if new_quantity < -1:
        return {
            "success": False,
            "message": "New quantity must be greater or equal than zero; or -1 to keep the quantity value unchanged.",
        }

    with SessionLocal() as db:
        cart_item = db.scalar(
            select(models.Cart).where(
                models.Cart.customer_id == customer_id,
                models.Cart.variation_id == variation_id,
            ),
        )
        if cart_item is None:
            return {
                "success": False,
                "message": "Item not found in the customer's cart.",
            }

        target_variation_id = (
            variation_id if new_variation_id == -1 else new_variation_id
        )
        target_quantity = (
            cart_item.quantity if new_quantity == -1 else new_quantity
        )

        if target_variation_id != variation_id:
            target_variation = db.scalar(
                select(models.ProductVariation).where(
                    models.ProductVariation.variation_id == target_variation_id,
                ),
            )
            if target_variation is None:
                return {
                    "success": False,
                    "message": f"Target variation {target_variation_id} was not found.",
                }

            duplicate_item = db.scalar(
                select(models.Cart).where(
                    models.Cart.customer_id == customer_id,
                    models.Cart.variation_id == target_variation_id,
                ),
            )
            if duplicate_item is not None:
                duplicate_item.quantity += target_quantity
                db.delete(cart_item)
                db.commit()
                db.refresh(duplicate_item)
                return {
                    "success": True,
                    "message": "Merged item into existing cart variation.",
                }

            cart_item.variation_id = target_variation_id

        cart_item.quantity = target_quantity
        db.commit()
        db.refresh(cart_item)

        return {
            "success": True,
            "message": "Cart item updated successfully.",
        }


def delete_from_cart(customer_id: int, variation_id: int) -> dict:
    """
    Remove an item from the customer's cart.

    Args:
        customer_id (int): The customer's ID.
        variation_id (int): The ID of the product variation to remove.

    Returns:
        dict: Result summary of the removal operation.
    """

    with SessionLocal() as db:
        cart_item = db.scalar(
            select(models.Cart).where(
                models.Cart.customer_id == customer_id,
                models.Cart.variation_id == variation_id,
            ),
        )
        if cart_item is None:
            return {
                "success": False,
                "message": "Item not found in the customer's cart.",
            }

        db.delete(cart_item)
        db.commit()

        return {
            "success": True,
            "message": "Item removed from the cart.",
        }


def clear_cart(customer_id: int) -> dict:
    """
    Clear a customer's cart.

    Args:
        customer_id (int): The customer's ID.

    Returns:
        dict: Result summary of the removal operation.
    """

    with SessionLocal() as db:
        customer = db.scalar(
            select(models.Customer).where(models.Customer.customer_id == customer_id),
        )
        if customer is None:
            return {
                "success": False,
                "message": f"Customer {customer_id} was not found.",
            }

        result = db.execute(
            delete(models.Cart).where(models.Cart.customer_id == customer_id),
        )
        db.commit()

        if result.rowcount == 0:
            return {
                "success": True,
                "message": "Cart was already empty.",
            }

        return {
            "success": True,
            "message": "Cart cleared successfully.",
        }