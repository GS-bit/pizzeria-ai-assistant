"""
Services for managing the customer data in the pizzeria.
"""

from sqlalchemy import select

from database import SessionLocal
import models

def new_customer(phone: str) -> dict:
    """
    Create a new customer in the database.

    Args:
        phone (str): The new customer's phone number.

    Returns:
        dict: Result summary of the operation.
    """

    cleaned_phone = phone.strip()
    if not cleaned_phone:
        return {
            "success": False,
            "message": "Phone number cannot be empty.",
        }

    with SessionLocal() as db:
        existing_customer = db.scalar(
            select(models.Customer).where(models.Customer.phone == cleaned_phone),
        )
        if existing_customer is not None:
            return {
                "success": False,
                "message": f"A customer with phone '{cleaned_phone}' already exists.",
            }
        
        customer = models.Customer(phone=cleaned_phone)
        db.add(customer)
        db.commit()
        db.refresh(customer)

        return {
            "success": True,
            "message": f"Customer created successfully. Its ID is {customer.customer_id}.",
        }

def get_customer_by_phone(customer_phone: str) -> dict:
    """
    Retrieve customer information from the database.

    Args:
        customer_phone (str): Customer's phone.

    Returns:
        dict: Customer information.
    """

    with SessionLocal() as db:
        customer = db.scalar(
            select(models.Customer).where(models.Customer.phone == customer_phone.strip()),
        )
        if customer is None:
            return {}

        return {
            "customer_id": customer.customer_id,
            "name": customer.name,
            "phone": customer.phone,
            "delivery_location": customer.delivery_location,
        }


def set_name(customer_id: int, name: str) -> dict:
    """
    Set the name of a customer in the database.

    Args:
        customer_id (int): The customer's ID.
        name (str): The name to set for the customer.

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

        customer.name = name.strip()
        db.commit()
        db.refresh(customer)

        return {
            "success": True,
            "message": "Customer's name updated successfully.",
        }


def set_delivery_location(customer_id: int, location: str) -> dict:
    """
    Set a customer's delivery location in the database.

    Args:
        customer_id (int): The customer's ID.
        location (str): The delivery location to set for the customer.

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

        customer.delivery_location = location.strip()
        db.commit()
        db.refresh(customer)

        return {
            "success": True,
            "message": "Delivery location updated successfully.",
        }


def submit_feedback(message: str, feedback_type: str) -> dict:
    """
    Submit an anonymous customer feedback (suggestion or complaint) to the database.

    Args:
        message (str): The content of the customer's suggestion or complaint.
        feedback_type (str): The type of feedback. Must be 'Suggestion' or 'Complaint'.

    Returns:
        dict: Result summary of the operation.
    """

    cleaned_message = message.strip()
    if not cleaned_message:
        return {
            "success": False,
            "message": "Feedback message cannot be empty.",
        }

    valid_types = {
        "suggestion": "Suggestion",
        "complaint": "Complaint",
    }
    normalized_type = valid_types.get(feedback_type.strip().lower())
    if normalized_type is None:
        return {
            "success": False,
            "message": "Invalid feedback type. Must be 'Suggestion' or 'Complaint'.",
        }

    with SessionLocal() as db:
        feedback = models.Feedback(
            message=cleaned_message,
            type=normalized_type,
        )
        db.add(feedback)
        db.commit()
        db.refresh(feedback)

        return {
            "success": True,
            "message": f"Anonymous {normalized_type.lower()} submitted successfully.",
        }