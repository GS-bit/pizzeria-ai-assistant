"""
Services for cooks in the pizzeria.
"""

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from database import SessionLocal
import models
from services import order_services

# =================================
# Function for cook identification:
# =================================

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

# =============================
# Functions for listing orders:
# =============================

def get_cook_orders(cook_id: int) -> list[dict]:
    """
    Retrieve all orders assigned to a specific cook, regardless of status.

    Args:
        cook_id (int): The cook's ID.

    Returns:
        list[dict]: A list of dictionaries representing each order assigned to the cook.
    """

    with SessionLocal() as db:
        stmt = (
            select(models.Order)
            .options(
                selectinload(models.Order.customer),
                selectinload(models.Order.items)
                .selectinload(models.ProductToDeliver.variation)
                .selectinload(models.ProductVariation.product),
            )
            .where(models.Order.responsible_cook == cook_id)
            .order_by(models.Order.order_id)
        )
        orders = db.scalars(stmt).all()

        assigned_orders = []
        for order in orders:
            products_to_prepare = [
                f"{item.variation.product.name} ({item.variation.size}) x{item.quantity}"
                for item in order.items
                if item.variation.product.requires_preparation
            ]

            assigned_orders.append(
                {
                    "order_id": order.order_id,
                    "customer_name": order.customer.name,
                    "products_to_prepare": products_to_prepare,
                    "delivery_location": order.customer.delivery_location,
                    "timestamp": order.timestamp.isoformat(),
                    "status": order.status,
                }
            )

        return assigned_orders
    

def get_available_orders() -> list[dict]:
    """
    Retrieve all available orders for cooks from the database
    ('PENDING', unassigned, and with at least one item requiring preparation).

    Returns:
        list[dict]: A list of dictionaries representing each available order.
    """

    with SessionLocal() as db:
        stmt = (
            select(models.Order)
            .options(
                selectinload(models.Order.customer),
                selectinload(models.Order.items)
                .selectinload(models.ProductToDeliver.variation)
                .selectinload(models.ProductVariation.product),
            )
            .where(
                models.Order.status == "PENDING",
                models.Order.responsible_cook.is_(None),
            )
            .order_by(models.Order.order_id)
        )
        orders = db.scalars(stmt).all()

        available = []
        for order in orders:
            products_to_prepare = [
                f"{item.variation.product.name} ({item.variation.size}) x{item.quantity}"
                for item in order.items
                if item.variation.product.requires_preparation
            ]

            if products_to_prepare:
                available.append(
                    {
                        "order_id": order.order_id,
                        "customer_name": order.customer.name,
                        "products_to_prepare": products_to_prepare,
                        "delivery_location": order.customer.delivery_location,
                        "timestamp": order.timestamp.isoformat(),
                        "status": order.status,
                    }
                )

        return available

# ========================================
# Functions for setting responsible cooks:
# ========================================

def take_order(cook_id: int, order_id: int) -> dict:
    """
    Let a cook take an available order.

    Args:
        cook_id (int): The cook's ID.
        order_id (int): The ID of the order.

    Returns:
        dict: Result summary of the operation.
    """

    was_unassigned = False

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
            select(models.Order)
            .options(
                selectinload(models.Order.items)
                .selectinload(models.ProductToDeliver.variation)
                .selectinload(models.ProductVariation.product)
            )
            .where(models.Order.order_id == order_id)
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

        requires_preparation = any(
            item.variation.product.requires_preparation for item in order.items
        )
        if not requires_preparation:
            return {
                "success": False,
                "message": (
                    f"Order {order_id} does not contain any items that require "
                    f"kitchen preparation."
                ),
            }

        if order.responsible_cook is not None and order.responsible_cook != cook_id:
            return {
                "success": False,
                "message": (
                    f"Order {order_id} is already assigned to cook "
                    f"{order.responsible_cook}."
                ),
            }

        was_unassigned = order.responsible_cook is None
        if was_unassigned:
            order.responsible_cook = cook_id
            db.commit()

    result = order_services.update_order_status(order_id, "PREPARING")

    if was_unassigned and not result.get("success", False):
        with SessionLocal() as db:
            order = db.scalar(
                select(models.Order).where(models.Order.order_id == order_id)
            )
            if order is not None and order.responsible_cook == cook_id:
                order.responsible_cook = None
                db.commit()

    return result


def release_order(cook_id: int, order_id: int) -> dict:
    """
    Release a 'PREPARING' order from a cook, clearing responsible_cook and
    reverting the order status back to 'PENDING'.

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

        if order.responsible_cook != cook_id:
            return {
                "success": False,
                "message": f"Cook {cook_id} is not responsible for order {order_id}.",
            }

        if order.status != "PREPARING":
            return {
                "success": False,
                "message": (
                    f"Order {order_id} can only be released while in 'PREPARING' status "
                    f"(current status: '{order.status}')."
                ),
            }

    result = order_services.update_order_status(order_id, "PENDING")

    if result.get("success", False):
        with SessionLocal() as db:
            order = db.scalar(
                select(models.Order).where(models.Order.order_id == order_id)
            )
            if order is not None and order.responsible_cook == cook_id:
                order.responsible_cook = None
                db.commit()

    return result


# ======================================
# Functions for updating order statuses:
# ======================================

def mark_order_prepared(cook_id: int, order_id: int) -> dict:
    """
    Let a cook turn a 'PREPARING' order assigned to them into 'PREPARED'.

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

        if order.responsible_cook != cook_id:
            return {
                "success": False,
                "message": f"Cook {cook_id} is not responsible for order {order_id}.",
            }

        if order.status != "PREPARING":
            return {
                "success": False,
                "message": (
                    f"Order {order_id} cannot be marked as prepared because "
                    f"its current status is '{order.status}'."
                ),
            }

    return order_services.update_order_status(order_id, "PREPARED")


def back_to_preparation(cook_id: int, order_id: int) -> dict:
    """
    Revert a 'PREPARED' order back to 'PREPARING' status while keeping the cook assigned.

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

        if order.responsible_cook != cook_id:
            return {
                "success": False,
                "message": f"Cook {cook_id} is not responsible for order {order_id}.",
            }

        if order.status != "PREPARED":
            return {
                "success": False,
                "message": (
                    f"Order {order_id} cannot be moved back to 'PREPARING' because "
                    f"its current status is '{order.status}'."
                ),
            }

    return order_services.update_order_status(order_id, "PREPARING")