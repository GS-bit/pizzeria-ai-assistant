"""
Services for cooks in the pizzeria.
"""

from sqlalchemy import select

from database import SessionLocal
import models
from services import order_services


def get_cook_by_phone(cook_phone: str) -> dict:
    """
    Retrieve cook information from the database.

    Args:
        cook_phone (str): Cook's phone.

    Returns:
        dict: Cook information.
    """

    with SessionLocal() as db:
        cook = db.scalar(
            select(models.Cook).where(models.Cook.phone == cook_phone)
        )
        if cook is None:
            return {}

        return {
            "cook_id": cook.cook_id,
            "name": cook.name,
            "phone": cook.phone,
            "available": cook.available,
        }
    

def get_available_orders() -> list[dict]:
    """
    Retrieve all available orders for cooks from the database.

    Returns:
        list[dict]: A list of dictionaries representing each available order.
    """

    with SessionLocal() as db:
        stmt = (
            select(models.Order, models.Customer)
            .join(models.Customer, models.Order.customer_id == models.Customer.customer_id)
            .where(models.Order.status == "PENDING")
            .order_by(models.Order.order_id)
        )
        rows = db.execute(stmt).all()

        available = []
        for order, customer in rows:
            items = db.scalars(
                select(models.ProductToDeliver).where(
                    models.ProductToDeliver.order_id == order.order_id
                )
            ).all()

            products_to_prepare = [
                f"{item.variation.product.name} ({item.variation.size}) x{item.quantity}"
                for item in items
                if item.variation.product.requires_preparation
            ]

            if products_to_prepare:
                available.append(
                    {
                        "order_id": order.order_id,
                        "customer_name": customer.name,
                        "products_to_prepare": products_to_prepare,
                        "delivery_location": customer.delivery_location,
                        "timestamp": order.timestamp.isoformat(),
                        "status": order.status,
                    }
                )

        return available


def take_order(cook_id: int, order_id: int) -> dict:
    """
    Let a cook take an available order.

    Args:
        cook_id (int): The cook's ID.
        order_id (int): The ID of the order.

    Returns:
        dict: Result summary of the operation.
    """

    with SessionLocal() as db:
        cook = db.scalar(
            select(models.Cook).where(models.Cook.cook_id == cook_id)
        )
        if cook is None:
            return {
                "success": False,
                "message": f"Cook {cook_id} was not found.",
            }

        order = db.scalar(
            select(models.Order).where(models.Order.order_id == order_id)
        )
        if order is None:
            return {
                "success": False,
                "message": f"Order {order_id} was not found.",
            }

        if order.status != "PENDING":
            return {
                "success": False,
                "message": f"Order {order_id} is not in 'PENDING' status.",
            }

        if order.responsible_cook is not None and order.responsible_cook != cook_id:
            return {
                "success": False,
                "message": (
                    f"Order {order_id} is already assigned to cook "
                    f"{order.responsible_cook}."
                ),
            }

        order.responsible_cook = cook_id
        db.commit()

    return order_services.update_order_status(order_id, "PREPARING")


def mark_order_prepared(cook_id: int, order_id: int) -> dict:
    """
    Let a cook turn a "PREPARING" order assigned to him into "PREPARED".

    Args:
        cook_id (int): The cook's ID.
        order_id (int): The ID of the order.

    Returns:
        dict: Result summary of the operation.
    """

    with SessionLocal() as db:
        order = db.scalar(
            select(models.Order).where(models.Order.order_id == order_id)
        )
        if order is None:
            return {
                "success": False,
                "message": f"Order {order_id} was not found.",
            }

        if order.responsible_cook != cook_id or order.status != "PREPARING":
            return {
                "success": False,
                "message": (
                    f"Cook {cook_id} is not responsible for order {order_id} "
                    f"or this order is not in 'PREPARING' status."
                ),
            }

    return order_services.update_order_status(order_id, "PREPARED")