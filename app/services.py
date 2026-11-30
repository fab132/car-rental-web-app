"""Service layer: the business rules.

Routers call these classes; these classes call the repositories.
Every rule from README section 2 "Business rules" that the API enforces
lives here, so there is exactly one place to read and test them.
"""

from datetime import date

from app.errors import ConflictError, NotFoundError
from app.models import (Availability, BookingIn, Car, CarIn, Category, Customer,
                        CustomerIn, Rental, RentalIn, RentalUpdate)
from app.repository import CarRepository, CustomerRepository, RentalRepository


def periods_overlap(a_start: date, a_end: date, b_start: date, b_end: date) -> bool:
    # A car returned on a day can be picked up again that same day.
    return a_start < b_end and b_start < a_end


def same_name(a: str, b: str) -> bool:
    # Differences in capitals or spacing are not a different person.
    return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()


# Allowed status changes. Forward along the workflow, plus ready -> requested
# so a car marked ready by mistake can go back into the yard queue.
# A rental can be cancelled until the keys are handed over (rule 10).
# Handed-over and cancelled rentals are final.
ALLOWED_STATUS_CHANGES = {
    "requested": {"requested", "ready", "cancelled"},
    "ready": {"ready", "requested", "handed_over", "cancelled"},
    "handed_over": {"handed_over"},
    "cancelled": {"cancelled"},
}
FINAL_STATUSES = {"handed_over": "is handed over", "cancelled": "is cancelled"}


class CarService:
    def __init__(self, cars: CarRepository, rentals: RentalRepository):
        self.cars = cars
        self.rentals = rentals

    def list(self) -> list[Car]:
        return [Car(**c) for c in self.cars.all()]

    def get(self, car_id: int) -> Car:
        record = self.cars.get(car_id)
        if record is None:
            raise NotFoundError(f"Car {car_id} not found")
        return Car(**record)

    def _check_plate_unique(self, plate: str, ignore_id: int | None = None) -> None:
        for c in self.cars.all():
            if c["plate"].casefold() == plate.casefold() and c["car_id"] != ignore_id:
                raise ConflictError(f"Plate {plate} is already registered to car {c['car_id']}")

    def create(self, data: CarIn) -> Car:
        self._check_plate_unique(data.plate)
        return Car(**self.cars.add(data.model_dump()))

    def update(self, car_id: int, data: CarIn) -> Car:
        self.get(car_id)
        self._check_plate_unique(data.plate, ignore_id=car_id)
        return Car(**self.cars.replace(car_id, {"car_id": car_id, **data.model_dump()}))

    def delete(self, car_id: int) -> None:
        self.get(car_id)
        used_by = [r["rental_number"] for r in self.rentals.all() if r["car_id"] == car_id]
        if used_by:
            raise ConflictError(f"Car {car_id} is used by rentals {', '.join(used_by)}")
        self.cars.delete(car_id)


class CustomerService:
    def __init__(self, customers: CustomerRepository, rentals: RentalRepository):
        self.customers = customers
        self.rentals = rentals

    def list(self) -> list[Customer]:
        return [Customer(**c) for c in self.customers.all()]

    def get(self, customer_id: int) -> Customer:
        record = self.customers.get(customer_id)
        if record is None:
            raise NotFoundError(f"Customer {customer_id} not found")
        return Customer(**record)

    def _check_licence_unique(self, licence: str, ignore_id: int | None = None) -> None:
        # One record per driving licence, so a returning customer is reused
        # instead of duplicated (open question in README section 3).
        for c in self.customers.all():
            if c["licence_number"].casefold() == licence.casefold() and c["customer_id"] != ignore_id:
                raise ConflictError(
                    f"Licence {licence} already belongs to customer {c['customer_id']}"
                )

    def create(self, data: CustomerIn) -> Customer:
        self._check_licence_unique(data.licence_number)
        return Customer(**self.customers.add(data.model_dump()))

    def update(self, customer_id: int, data: CustomerIn) -> Customer:
        self.get(customer_id)
        self._check_licence_unique(data.licence_number, ignore_id=customer_id)
        return Customer(
            **self.customers.replace(customer_id, {"customer_id": customer_id, **data.model_dump()})
        )

    def delete(self, customer_id: int) -> None:
        self.get(customer_id)
        used_by = [r["rental_number"] for r in self.rentals.all() if r["customer_id"] == customer_id]
        if used_by:
            raise ConflictError(f"Customer {customer_id} has rentals {', '.join(used_by)}")
        self.customers.delete(customer_id)


def _words(text: str) -> list[str]:
    return text.casefold().split()


def _ends_with_words(full_name: str, last_name: str) -> bool:
    wanted = _words(last_name)
    return bool(wanted) and _words(full_name)[-len(wanted):] == wanted


class RentalService:
    def __init__(self, rentals: RentalRepository, cars: CarRepository, customers: CustomerRepository):
        self.rentals = rentals
        self.cars = cars
        self.customers = customers

    def list(self, status: str | None = None) -> list[Rental]:
        records = self.rentals.all()
        if status is not None:
            records = [r for r in records if r["status"] == status]
        # Earliest pickup first: the order Luca works the yard queue in.
        records.sort(key=lambda r: (r["pickup_date"], r["pickup_time"]))
        return [Rental(**r) for r in records]

    def get(self, rental_number: str) -> Rental:
        record = self.rentals.get(rental_number.upper())
        if record is None:
            raise NotFoundError(f"Rental {rental_number} not found")
        return Rental(**record)

    def find_for_customer(self, rental_number: str, last_name: str) -> Rental | None:
        """Rule 9: a customer sees a rental only with its number and their last
        name. The last name must equal the end of the stored name (whole words,
        ignoring capitals and extra spaces), so "Keller" and "Nina Keller" match
        "Nina Keller" but "eller" or "Nina" do not. None if either is wrong, so
        the page cannot tell which one was wrong."""
        record = self.rentals.get(rental_number.strip().upper())
        if record is None:
            return None
        customer = self.customers.get(record["customer_id"])
        if customer is None or not _ends_with_words(customer["name"], last_name):
            return None
        return Rental(**record)

    # ----- rules -----

    def _check_references(self, data: RentalIn) -> None:
        if self.customers.get(data.customer_id) is None:
            raise NotFoundError(f"Customer {data.customer_id} not found")
        if self.cars.get(data.car_id) is None:
            raise NotFoundError(f"Car {data.car_id} not found")

    def _blocking_rental(self, car_id: int, start: date, end: date,
                         ignore: str | None = None) -> str | None:
        for r in self.rentals.all():
            if r["car_id"] != car_id or r["rental_number"] == ignore:
                continue
            if r["status"] == "cancelled":
                continue  # rule 10: a cancelled rental frees its car
            if periods_overlap(start, end, date.fromisoformat(r["pickup_date"]),
                               date.fromisoformat(r["return_date"])):
                return r["rental_number"]
        return None

    def _check_car_free(self, data: RentalIn, ignore: str | None = None) -> None:
        # Rule 3: a car is rented to one customer at a time.
        blocking = self._blocking_rental(data.car_id, data.pickup_date, data.return_date, ignore)
        if blocking:
            raise ConflictError(
                f"Car {data.car_id} is already rented in this period (rental {blocking})"
            )

    # ----- queries -----

    def available(self, pickup_date: date, return_date: date,
                  category: Category | None = None) -> Availability:
        free = [Car(**c) for c in self.cars.all()
                if not self._blocking_rental(c["car_id"], pickup_date, return_date)]
        in_category = [c for c in free if category is None or c.category == category]
        other = bool(category) and not in_category
        return Availability(pickup_date=pickup_date, return_date=return_date, category=category,
                            other_categories=other, cars=free if other else in_category)

    # ----- commands -----

    def create(self, data: RentalIn) -> Rental:
        self._check_references(data)
        self._check_car_free(data)
        # Rule 4: a new rental always starts as requested.
        record = {**data.model_dump(mode="json"), "status": "requested"}
        return Rental(**self.rentals.add(record))

    def book(self, data: BookingIn) -> Rental:
        """New rental screen: reuse the customer with this licence or create
        one, then create the rental. Every check runs before the first write,
        so a rejected booking never leaves a new customer behind."""
        if self.cars.get(data.car_id) is None:
            raise NotFoundError(f"Car {data.car_id} not found")
        blocking = self._blocking_rental(data.car_id, data.pickup_date, data.return_date)
        if blocking:
            raise ConflictError(
                f"Car {data.car_id} is already rented in this period (rental {blocking})"
            )
        licence = data.customer.licence_number.casefold()
        existing = next((c for c in self.customers.all()
                         if c["licence_number"].casefold() == licence), None)
        if existing and not same_name(existing["name"], data.customer.name):
            # Rule 8: a mistyped licence must not book under another customer.
            # The message does not disclose the stored name.
            raise ConflictError(
                f"Licence {data.customer.licence_number} is registered to a different name. "
                "Check the name and the licence number."
            )
        customer_id = (existing or self.customers.add(data.customer.model_dump()))["customer_id"]
        return self.create(RentalIn(customer_id=customer_id, car_id=data.car_id,
                                    pickup_date=data.pickup_date, return_date=data.return_date,
                                    pickup_time=data.pickup_time))

    def update(self, rental_number: str, data: RentalUpdate) -> Rental:
        current = self.get(rental_number)
        if current.status in FINAL_STATUSES:
            raise ConflictError(f"Rental {current.rental_number} "
                                f"{FINAL_STATUSES[current.status]} and cannot change")
        if data.status not in ALLOWED_STATUS_CHANGES[current.status]:
            # Rule 6: only a ready rental can be handed over.
            raise ConflictError(
                f"Status cannot change from {current.status} to {data.status}"
            )
        self._check_references(data)
        self._check_car_free(data, ignore=current.rental_number)
        record = {"rental_number": current.rental_number, **data.model_dump(mode="json")}
        return Rental(**self.rentals.replace(current.rental_number, record))

    def cancel(self, rental_number: str) -> Rental:
        """Rule 10: Marco cancels a rental that has not been handed over yet.
        The rental is kept with status cancelled, so its number stays taken
        and the customer still sees what happened; its car is free again."""
        current = self.get(rental_number)
        if current.status in FINAL_STATUSES:
            raise ConflictError(f"Rental {current.rental_number} "
                                f"{FINAL_STATUSES[current.status]} and cannot be cancelled")
        record = {**current.model_dump(mode="json"), "status": "cancelled"}
        return Rental(**self.rentals.replace(current.rental_number, record))

    def delete(self, rental_number: str) -> None:
        current = self.get(rental_number)
        self.rentals.delete(current.rental_number)
