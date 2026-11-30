"""Presentation layer for cars: HTTP in, service call, HTTP out."""

from datetime import date

from fastapi import APIRouter, Depends, Response, status
from fastapi.exceptions import RequestValidationError

from app.api_docs import AUTH_RESPONSES, RecordId, created, error
from app.auth import require_api
from app.dependencies import get_car_service, get_rental_service
from app.models import Availability, Car, CarIn, Category
from app.services import CarService, RentalService

router = APIRouter(prefix="/cars", tags=["cars"], responses=AUTH_RESPONSES)

NOT_FOUND = error("Car not found")


@router.get("", operation_id="listCars", response_model=list[Car],
            dependencies=[Depends(require_api("rentals:read"))])
def list_cars(service: CarService = Depends(get_car_service)):
    return service.list()


@router.get("/available", operation_id="listAvailableCars", response_model=Availability,
            dependencies=[Depends(require_api("rentals:read"))])
def available_cars(pickup_date: date, return_date: date, category: Category | None = None,
                   service: RentalService = Depends(get_rental_service)):
    """Cars free for the whole period. If the category is full, free cars
    from other categories are returned with other_categories = true."""
    if return_date <= pickup_date:
        # Same 422 shape as every other invalid field.
        raise RequestValidationError([{
            "type": "value_error",
            "loc": ("query", "return_date"),
            "msg": "return_date must be after pickup_date",
            "input": return_date.isoformat(),
        }])
    return service.available(pickup_date, return_date, category)


@router.get("/{car_id}", operation_id="readCar", response_model=Car,
            dependencies=[Depends(require_api("rentals:read"))],
            responses={404: NOT_FOUND})
def get_car(car_id: RecordId, service: CarService = Depends(get_car_service)):
    return service.get(car_id)


@router.post("", operation_id="createCar", response_model=Car,
             status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_api("admin:write"))],
             responses={201: created("Car added"), 409: error("Plate already registered")})
def create_car(data: CarIn, response: Response, service: CarService = Depends(get_car_service)):
    car = service.create(data)
    response.headers["Location"] = f"/cars/{car.car_id}"
    return car


@router.put("/{car_id}", operation_id="replaceCar", response_model=Car,
            dependencies=[Depends(require_api("admin:write"))],
            responses={404: NOT_FOUND, 409: error("Plate already registered")})
def update_car(car_id: RecordId, data: CarIn, service: CarService = Depends(get_car_service)):
    return service.update(car_id, data)


@router.delete("/{car_id}", operation_id="deleteCar", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[Depends(require_api("admin:write"))],
               responses={404: NOT_FOUND, 409: error("Car is used by a rental")})
def delete_car(car_id: RecordId, service: CarService = Depends(get_car_service)):
    service.delete(car_id)
