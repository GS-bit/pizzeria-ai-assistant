"""
Services for managing orders in the pizzeria.
"""

from sqlalchemy import select

from database import SessionLocal
import models


def create_order_from_cart(customer_id: int) -> dict:
    """
    Create an order from the customer's current cart items and clear the cart.

    Args:
        customer_id (int): The customer's ID.

    Returns:
        dict: Result summary of the operation.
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

        missing_fields = []
        if not (customer.name and customer.name.strip()):
            missing_fields.append("name")
        if not (customer.delivery_location and customer.delivery_location.strip()):
            missing_fields.append("delivery_location")

        if missing_fields:
            return {
                "success": False,
                "message": (
                    "Cannot create order yet. Missing customer info: "
                    + ", ".join(missing_fields)
                    + "."
                ),
            }

        cart_items = db.scalars(
            select(models.Cart).where(models.Cart.customer_id == customer_id),
        ).all()

        if not cart_items:
            return {
                "success": False,
                "message": "Cannot create an order with an empty cart.",
            }

        order = models.Order(
            customer_id=customer_id,
            status="PENDING",
        )
        db.add(order)
        db.flush()

        for cart_item in cart_items:
            deliverable = models.ProductToDeliver(
                order_id=order.order_id,
                product_variation_id=cart_item.variation_id,
                quantity=cart_item.quantity,
            )
            db.add(deliverable)
            db.delete(cart_item)

        db.commit()
        db.refresh(order)

        return {
            "success": True,
            "message": f"Order created successfully. Its ID is: {order.order_id}.",
        }


def update_order_status(order_id: int, new_status: str) -> dict:
    """
    Update the status of an existing order.

    Args:
        order_id (int): The ID of the order to update.
        new_status (str): Target status value ("PENDING", "PREPARING", "PREPARED", "OUT FOR DELIVERY" or "DELIVERED").

    Returns:
        dict: Result summary of the status update.
    """

    valid_order_statuses = (
        "PENDING",
        "PREPARING",
        "PREPARED",
        "OUT FOR DELIVERY",
        "DELIVERED",
    )
    
    normalized_status = new_status.strip().upper()
    if normalized_status not in valid_order_statuses:
        return {
            "success": False,
            "message": f"Invalid status '{new_status}'. Allowed: {', '.join(valid_order_statuses)}.",
        }

    with SessionLocal() as db:
        order = db.scalar(
            select(models.Order).where(models.Order.order_id == order_id),
        )
        if order is None:
            return {
                "success": False,
                "message": f"Order {order_id} was not found.",
            }

        order.status = normalized_status
        db.commit()
        db.refresh(order)

        return {
            "success": True,
            "message": "Order status updated successfully.",
        }