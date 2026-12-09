"""
Tables for the database.
"""

from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from database import Base

# ==============================================
# Tables for products available in the pizzeria:
# ==============================================

class Menu(Base):
    """
    It represents a menu item in the pizzeria.
    """

    __tablename__ = "menu"

    product_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requires_preparation: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    variations: Mapped[List["ProductVariation"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )


class ProductVariation(Base):
    """
    It represents a variation of a menu item in the pizzeria.
    """

    __tablename__ = "product_variations"

    variation_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("menu.product_id"), nullable=False)
    size: Mapped[str] = mapped_column(String(64), default="Standard", nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)

    product: Mapped["Menu"] = relationship(back_populates="variations")

# ======================================================
# Tables for people involved in the pizzeria operations:
# ======================================================


class Customer(Base):
    """
    It represents a customer of the pizzeria.
    """

    __tablename__ = "customers"

    customer_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=True)
    phone: Mapped[str] = mapped_column(String(32), unique=True, nullable=True)
    delivery_location: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    orders: Mapped[List["Order"]] = relationship(back_populates="customer")
    cart_items: Mapped[List["Cart"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )


class DeliveryDriver(Base):
    """
    It represents a delivery driver of the pizzeria.
    """

    __tablename__ = "delivery_drivers"

    delivery_driver_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    orders: Mapped[List["Order"]] = relationship(back_populates="delivery_driver")


class Cook(Base):
    """
    It represents a cook of the pizzeria.
    """

    __tablename__ = "cooks"

    cook_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    orders: Mapped[List["Order"]] = relationship(back_populates="cook")


# ============================
# Tables for order operations:
# ============================

class Order(Base):
    """
    It represents an order placed by a customer in the pizzeria.
    """

    __tablename__ = "orders"

    order_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.customer_id"), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    # Possible status: "PENDING", "PREPARING", "PREPARED", "OUT FOR DELIVERY", "DELIVERED"
    status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    
    # These attributes can begin as None until a delivery driver or cook takes the order:
    responsible_delivery_driver: Mapped[Optional[int]] = mapped_column(
        ForeignKey("delivery_drivers.delivery_driver_id"), nullable=True
    )
    responsible_cook: Mapped[Optional[int]] = mapped_column(
        ForeignKey("cooks.cook_id"), nullable=True
    )

    customer: Mapped["Customer"] = relationship(back_populates="orders")
    delivery_driver: Mapped[Optional["DeliveryDriver"]] = relationship(back_populates="orders")
    cook: Mapped[Optional["Cook"]] = relationship(back_populates="orders")
    items: Mapped[List["ProductToDeliver"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    messages: Mapped[List["OrderMessage"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class ProductToDeliver(Base):
    """
    It represents a product that is part of an order to be delivered.
    """

    __tablename__ = "products_to_deliver"

    products_to_deliver_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.order_id"), nullable=False)
    product_variation_id: Mapped[int] = mapped_column(
        ForeignKey("product_variations.variation_id"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items")
    variation: Mapped["ProductVariation"] = relationship()


class Cart(Base):
    """
    It represents the cart of a customer in the pizzeria.
    """

    __tablename__ = "cart"

    cart_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.customer_id"), nullable=False)
    variation_id: Mapped[int] = mapped_column(
        ForeignKey("product_variations.variation_id"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    customer: Mapped["Customer"] = relationship(back_populates="cart_items")
    variation: Mapped["ProductVariation"] = relationship()


# =========================================================================================
# Tables for communication involving customers, delivery drivers and cooks in the pizzeria:
# =========================================================================================

class Feedback(Base):
    """
    It represents an anonymous feedback from a customer in the pizzeria.
    """

    __tablename__ = "feedbacks"

    feedback_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False)  # "Suggestion" or "Complaint"
    timestamp: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )


class OrderMessage(Base):
    """
    It represents a message exchanged between a customer, delivery driver and cook regarding an order in the pizzeria.
    """

    __tablename__ = "order_messages"

    message_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.order_id"), nullable=False)
    
    # People that can be senders and receivers:
    customer_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("customers.customer_id"), nullable=True
    )
    delivery_drivers_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("delivery_drivers.delivery_driver_id"), nullable=True
    )
    cook_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("cooks.cook_id"), nullable=True
    )

    # 1 indicates a message from a customer to a delivery driver, 
    # 2 indicates a message from a delivery driver to a customer,
    # 3 indicates a message from a delivery driver to a cook, 
    # 4 indicates a message from a cook to a delivery driver:
    type_of_message: Mapped[int] = mapped_column(Integer, nullable=False)

    message: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    order: Mapped["Order"] = relationship(back_populates="messages")