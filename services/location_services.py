"""
Services for geocoding, delivery travel time and route estimation
using Google Routes API (computeRoutes).
"""

from datetime import datetime, timezone
import os

from dotenv import load_dotenv
import requests

def get_delivery_time(customer_address: str) -> dict:
    """
    Calculate the estimated driving time (in minutes)
    from the pizzeria address to the customer's address.

    Args:
        customer_address (str): The customer's delivery address.

    Returns:
        dict: Operation result.
    """

    load_dotenv()

    routes_api_url = "https://routes.googleapis.com/directions/v2:computeRoutes"
    request_timeout_seconds = 10
    pizzeria_address = os.getenv("PIZZERIA_ADDRESS", "").strip()

    api_key = os.getenv("GOOGLE_MAPS_API_KEY")
    if not api_key:
        return {
            "success": False,
            "message": "GOOGLE_MAPS_API_KEY is not configured in the environment.",
        }

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "routes.duration,geocodingResults",
    }

    payload = {
        "origin": {"address": pizzeria_address},
        "destination": {"address": customer_address.strip()},
        "travelMode": "DRIVE",
    }

    try:
        response = requests.post(
            routes_api_url,
            json=payload,
            headers=headers,
            timeout=request_timeout_seconds,
        )
    except requests.Timeout:
        return {
            "success": False,
            "message": "Routes API request timed out.",
        }
    except requests.RequestException as exc:
        return {
            "success": False,
            "message": f"Network error while contacting Routes API: {exc}",
        }

    if response.status_code == 429:
        return {
            "success": False,
            "message": "Daily quota limit reached for the Google Maps API key.",
        }

    if response.status_code in (401, 403):
        return {
            "success": False,
            "message": "Invalid API key or Routes API is not enabled for this key.",
        }

    if not response.ok:
        try:
            error_msg = response.json().get("error", {}).get("message", response.text)
        except ValueError:
            error_msg = response.text
        return {
            "success": False,
            "message": f"Routes API returned HTTP {response.status_code}: {error_msg}",
        }

    data = response.json()

    geocoding = data.get("geocodingResults", {})
    origin_info = geocoding.get("origin", {})
    destination_info = geocoding.get("destination", {})

    origin_failed = origin_info.get("geocoderStatus", {}).get("code", 0) != 0
    destination_failed = destination_info.get("geocoderStatus", {}).get("code", 0) != 0

    if destination_failed:
        return {
            "success": False,
            "message": f"Could not identify the customer address: '{customer_address}'.",
        }

    if origin_failed:
        return {
            "success": False,
            "message": "Could not identify the pizzeria address.",
        }

    routes = data.get("routes", [])
    if not routes:
        return {
            "success": False,
            "message": "No drivable route was found between the pizzeria and the customer address.",
        }

    duration_str = routes[0].get("duration")
    if not duration_str:
        return {
            "success": False,
            "message": "Routes API returned a route without duration data.",
        }

    duration_minutes = round(float(duration_str.rstrip("s")) / 60, 1)

    return {
        "success": True,
        "duration_minutes": duration_minutes,
        "message": f"Estimated delivery time is {duration_minutes} minutes.",
    }


def sort_deliveries(orders: list[dict]) -> dict:
    """
    Sort a list of active orders into a recommended delivery sequence (first to last),
    combining each order's waiting time (from timestamp) and travel time from the pizzeria.

    Args:
        orders (list[dict]): Orders containing 'order_id', 'delivery_location' and 'timestamp'.

    Returns:
        dict: Result with 'success', 'message', 'ordered_deliveries' and 'unroutable_orders'.
    """

    load_dotenv()

    pizzeria_address = os.getenv("PIZZERIA_ADDRESS", "").strip()

    def _parse_utc_timestamp(raw_timestamp: str | datetime) -> datetime:
        """
        Convert an ISO timestamp string or datetime into a UTC-aware datetime.
        """
        
        dt = (
            datetime.fromisoformat(raw_timestamp)
            if isinstance(raw_timestamp, str)
            else raw_timestamp
        )
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt

    if not pizzeria_address:
        return {
            "success": False,
            "message": "Pizzeria address is not configured (set PIZZERIA_ADDRESS in .env).",
        }

    if not orders:
        return {
            "success": False,
            "message": "There are no orders to prioritize.",
        }

    now_utc = datetime.now(timezone.utc)
    scored_orders = []
    unroutable_orders = []

    for order in orders:
        location = order.get("delivery_location")
        if not location:
            unroutable_orders.append(
                {
                    "order_id": order.get("order_id"),
                    "reason": "Customer has no delivery location set.",
                }
            )
            continue

        estimate = get_delivery_time(location)

        if not estimate.get("success"):
            unroutable_orders.append(
                {
                    "order_id": order.get("order_id"),
                    "delivery_location": location,
                    "reason": estimate.get("message", "Could not estimate delivery time."),
                }
            )
            continue

        order_time = _parse_utc_timestamp(order["timestamp"])
        age_minutes = round(max(0.0, (now_utc - order_time).total_seconds() / 60.0), 1)
        travel_minutes = estimate["duration_minutes"]
        priority_score = round(age_minutes + travel_minutes, 1)

        scored_orders.append(
            {
                "order_id": order["order_id"],
                "customer_name": order.get("customer_name"),
                "delivery_location": location,
                "products_to_deliver": order.get("products_to_deliver", []),
                "order_age_minutes": age_minutes,
                "estimated_travel_minutes": travel_minutes,
                "priority_score": priority_score,
            }
        )

    if not scored_orders:
        return {
            "success": False,
            "message": "Could not calculate delivery priority for any of the active orders.",
            "unroutable_orders": unroutable_orders,
        }

    scored_orders.sort(
        key=lambda item: (item["priority_score"], item["order_age_minutes"]),
        reverse=True,
    )

    ordered_deliveries = [
        {"stop_number": idx, **item}
        for idx, item in enumerate(scored_orders, start=1)
    ]

    return {
        "success": True,
        "message": f"Delivery sequence generated for {len(ordered_deliveries)} order(s).",
        "ordered_deliveries": ordered_deliveries,
        "unroutable_orders": unroutable_orders,
    }