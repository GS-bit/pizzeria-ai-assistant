"""
Services for delivery drivers in the pizzeria.
"""

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from database import SessionLocal
import models
from services import order_services

def get_driver_by_phone(delivery_driver_phone: str) -> dict:
    """
    Retrieve delivery driver information from the database.

    Args:
        delivery_driver_phone (str): Delivery driver's phone.

    Returns:
        dict: Delivery driver information.
    """

    with SessionLocal() as db:
        driver = db.scalar(
            select(models.DeliveryDriver).where(models.DeliveryDriver.phone == delivery_driver_phone)
        )
        if driver is None:
            return {}

        return {
            "delivery_driver_id": driver.delivery_driver_id,
            "name": driver.name,
            "phone": driver.phone,
            "available": driver.available,
        }

def get_available_orders() -> list[dict]:
    """
    Retrieve orders that are ready to be taken by a delivery driver:
    - Status is 'PREPARED' and no driver is assigned; OR
    - Status is 'PENDING', no driver is assigned, and no item requires preparation.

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
                models.Order.responsible_delivery_driver.is_(None),
                models.Order.status.in_(["PREPARED", "PENDING"]),
            )
            .order_by(models.Order.order_id)
        )
        orders = db.scalars(stmt).all()

        available = []
        for order in orders:
            if not order.items:
                continue

            requires_preparation = any(
                item.variation.product.requires_preparation for item in order.items
            )

            if order.status == "PENDING" and requires_preparation:
                continue

            products_to_deliver = [
                f"{item.variation.product.name} ({item.variation.size}) x{item.quantity}"
                for item in order.items
            ]

            available.append(
                {
                    "order_id": order.order_id,
                    "customer_name": order.customer.name,
                    "products_to_deliver": products_to_deliver,
                    "delivery_location": order.customer.delivery_location,
                    "timestamp": order.timestamp.isoformat(),
                    "status": order.status,
                }
            )

        return available


def take_order(delivery_driver_id: int, order_id: int) -> dict:
    """
    Let a delivery driver take an order that is 'PREPARED' (unassigned) or
    'PENDING' with no items requiring preparation, moving it to 'OUT FOR DELIVERY'.

    Args:
        delivery_driver_id (int): The delivery driver's ID.
        order_id (int): The ID of the order.

    Returns:
        dict: Result summary of the operation.
    """

    with SessionLocal() as db:
        delivery_driver = db.scalar(
            select(models.DeliveryDriver).where(
                models.DeliveryDriver.delivery_driver_id == delivery_driver_id
            )
        )
        if delivery_driver is None:
            return {
                "success": False,
                "message": f"Delivery driver {delivery_driver_id} was not found.",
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

        if not order.items:
            return {
                "success": False,
                "message": f"Order {order_id} has no items to deliver.",
            }

        if order.responsible_delivery_driver is not None:
            return {
                "success": False,
                "message": (
                    f"Order {order_id} is already assigned to delivery driver "
                    f"{order.responsible_delivery_driver}."
                ),
            }

        requires_preparation = any(
            item.variation.product.requires_preparation for item in order.items
        )

        can_take_prepared = order.status == "PREPARED"
        can_take_pending_no_prep = (
            order.status == "PENDING" and not requires_preparation
        )

        if not (can_take_prepared or can_take_pending_no_prep):
            if order.status == "PENDING" and requires_preparation:
                reason = (
                    f"Order {order_id} is still 'PENDING' and contains items "
                    f"that require kitchen preparation."
                )
            else:
                reason = (
                    f"Order {order_id} cannot be taken because its current "
                    f"status is '{order.status}'."
                )
            return {"success": False, "message": reason}

        order.responsible_delivery_driver = delivery_driver_id
        db.commit()

    result = order_services.update_order_status(order_id, "OUT FOR DELIVERY")

    if not result.get("success", False):
        with SessionLocal() as db:
            order = db.scalar(
                select(models.Order).where(models.Order.order_id == order_id)
            )
            if order is not None and order.responsible_delivery_driver == delivery_driver_id:
                order.responsible_delivery_driver = None
                db.commit()

    return result


def mark_order_delivered(delivery_driver_id: int, order_id: int) -> dict:
    """
    Let a delivery driver mark an order as delivered.

    Args:
        delivery_driver_id (int): The delivery driver's ID.
        order_id (int): The ID of the order.

    Returns:
        dict: Result summary of the operation.
    """

    with SessionLocal() as db:
        delivery_driver = db.scalar(
            select(models.DeliveryDriver).where(
                models.DeliveryDriver.delivery_driver_id == delivery_driver_id
            )
        )
        if delivery_driver is None:
            return {
                "success": False,
                "message": f"Delivery driver {delivery_driver_id} was not found.",
            }

        order = db.scalar(
            select(models.Order).where(models.Order.order_id == order_id)
        )
        if order is None:
            return {
                "success": False,
                "message": f"Order {order_id} was not found.",
            }

        if order.responsible_delivery_driver != delivery_driver_id:
            return {
                "success": False,
                "message": (
                    f"Delivery driver {delivery_driver_id} is not responsible "
                    f"for order {order_id}."
                ),
            }

        if order.status != "OUT FOR DELIVERY":
            return {
                "success": False,
                "message": (
                    f"Order {order_id} cannot be marked as delivered because "
                    f"its current status is '{order.status}'."
                ),
            }

    return order_services.update_order_status(order_id, "DELIVERED")