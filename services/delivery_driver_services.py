"""
Services for delivery drivers in the pizzeria.
"""

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from database import SessionLocal
import models
from services import location_services, order_services

# ============================================
# Function for delivery driver identification:
# ============================================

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

# =============================
# Functions for listing orders:
# =============================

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
    

def get_driver_orders(delivery_driver_id: int) -> list[dict]:
    """
    Retrieve all orders assigned to a specific delivery driver, regardless of status.

    Args:
        delivery_driver_id (int): The delivery driver's ID.

    Returns:
        list[dict]: A list of dictionaries representing each order assigned to the driver.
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
            .where(models.Order.responsible_delivery_driver == delivery_driver_id)
            .order_by(models.Order.order_id)
        )
        orders = db.scalars(stmt).all()

        assigned_orders = []
        for order in orders:
            products_to_deliver = [
                f"{item.variation.product.name} ({item.variation.size}) x{item.quantity}"
                for item in order.items
            ]
            requires_preparation = any(
                item.variation.product.requires_preparation for item in order.items
            )

            assigned_orders.append(
                {
                    "order_id": order.order_id,
                    "customer_name": order.customer.name,
                    "products_to_deliver": products_to_deliver,
                    "delivery_location": order.customer.delivery_location,
                    "timestamp": order.timestamp.isoformat(),
                    "status": order.status,
                    "requires_preparation": requires_preparation,
                }
            )

        return assigned_orders
    

def get_smart_delivery_priority(delivery_driver_id: int) -> dict:
    """
    Retrieve the recommended delivery sequence (from first stop to last) for a
    delivery driver's active ('OUT FOR DELIVERY') orders, considering travel time
    and each order's creation timestamp.

    Args:
        delivery_driver_id (int): The delivery driver's ID.

    Returns:
        dict: Result containing the ordered list of deliveries.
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

    driver_orders = get_driver_orders(delivery_driver_id)
    active_deliveries = [
        order for order in driver_orders if order["status"] == "OUT FOR DELIVERY"
    ]

    if not active_deliveries:
        return {
            "success": False,
            "message": (
                f"Delivery driver {delivery_driver_id} has no orders currently "
                f"in 'OUT FOR DELIVERY' status."
            ),
        }

    return location_services.sort_deliveries(active_deliveries)

# ===================================================
# Functions for setting responsible delivery drivers:
# ===================================================

def take_order(delivery_driver_id: int, order_id: int) -> dict:
    """
    Let a delivery driver take an order that is 'PREPARED' (unassigned or already assigned to this driver) or
    'PENDING' with no items requiring preparation, moving it to 'OUT FOR DELIVERY'.

    Args:
        delivery_driver_id (int): The delivery driver's ID.
        order_id (int): The ID of the order.

    Returns:
        dict: Result summary of the operation.
    """

    was_unassigned = False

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

        if (
            order.responsible_delivery_driver is not None
            and order.responsible_delivery_driver != delivery_driver_id
        ):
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

        was_unassigned = order.responsible_delivery_driver is None
        if was_unassigned:
            order.responsible_delivery_driver = delivery_driver_id
            db.commit()

    result = order_services.update_order_status(order_id, "OUT FOR DELIVERY")

    if was_unassigned and not result.get("success", False):
        with SessionLocal() as db:
            order = db.scalar(
                select(models.Order).where(models.Order.order_id == order_id)
            )
            if order is not None and order.responsible_delivery_driver == delivery_driver_id:
                order.responsible_delivery_driver = None
                db.commit()

    return result


def release_order(delivery_driver_id: int, order_id: int) -> dict:
    """
    Release an order from a delivery driver, clearing responsible_delivery_driver.
    If the order is 'OUT FOR DELIVERY', its status reverts to 'PREPARED' (or 'PENDING'
    if no items require preparation). If it is currently with the kitchen, its status is preserved.

    Args:
        delivery_driver_id (int): The delivery driver's ID.
        order_id (int): The ID of the order.

    Returns:
        dict: Result summary of the operation.
    """

    target_status = None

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

        if order.responsible_delivery_driver != delivery_driver_id:
            return {
                "success": False,
                "message": (
                    f"Delivery driver {delivery_driver_id} is not responsible "
                    f"for order {order_id}."
                ),
            }

        if order.status == "DELIVERED":
            return {
                "success": False,
                "message": (
                    f"Order {order_id} is already 'DELIVERED' and cannot be released. "
                    f"Move it back to 'OUT FOR DELIVERY' first if needed."
                ),
            }

        if order.status == "OUT FOR DELIVERY":
            requires_preparation = any(
                item.variation.product.requires_preparation for item in order.items
            )
            target_status = "PREPARED" if requires_preparation else "PENDING"
        else:
            current_status = order.status
            order.responsible_delivery_driver = None
            db.commit()
            return {
                "success": True,
                "message": (
                    f"Delivery driver {delivery_driver_id} released order {order_id}. "
                    f"Order status remains '{current_status}'."
                ),
            }

    result = order_services.update_order_status(order_id, target_status)

    if result.get("success", False):
        with SessionLocal() as db:
            order = db.scalar(
                select(models.Order).where(models.Order.order_id == order_id)
            )
            if order is not None and order.responsible_delivery_driver == delivery_driver_id:
                order.responsible_delivery_driver = None
                db.commit()

    return result

# ======================================
# Functions for updating order statuses:
# ======================================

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


def back_to_cook(delivery_driver_id: int, order_id: int) -> dict:
    """
    Send an order back to the kitchen for re-preparation while keeping the
    delivery driver assigned as responsible for the delivery.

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

        if order.responsible_delivery_driver != delivery_driver_id:
            return {
                "success": False,
                "message": (
                    f"Delivery driver {delivery_driver_id} is not responsible "
                    f"for order {order_id}."
                ),
            }

        if order.status not in ("OUT FOR DELIVERY", "PREPARED"):
            return {
                "success": False,
                "message": (
                    f"Order {order_id} cannot be sent back to the kitchen because "
                    f"its current status is '{order.status}'."
                ),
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

        target_status = "PREPARING" if order.responsible_cook is not None else "PENDING"

    return order_services.update_order_status(order_id, target_status)


def back_to_delivery(delivery_driver_id: int, order_id: int) -> dict:
    """
    Revert a 'DELIVERED' order back to 'OUT FOR DELIVERY' while keeping
    the delivery driver assigned.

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

        if order.status != "DELIVERED":
            return {
                "success": False,
                "message": (
                    f"Order {order_id} cannot be moved back to 'OUT FOR DELIVERY' "
                    f"because its current status is '{order.status}'."
                ),
            }

    return order_services.update_order_status(order_id, "OUT FOR DELIVERY")