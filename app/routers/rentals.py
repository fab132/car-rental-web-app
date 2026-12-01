"""Presentation layer for rentals: HTTP in, service call, HTTP out."""

from fastapi import APIRouter, Depends, Response, status

from app.api_docs import AUTH_RESPONSES, created, error
from app.auth import require_api
from app.dependencies import get_rental_service
from app.models import Rental, RentalIn, RentalStatus, RentalUpdate
from app.services import RentalService

router = APIRouter(prefix="/rentals", tags=["rentals"], responses=AUTH_RESPONSES)

NOT_FOUND = error("Rental, car or customer not found")


@router.get("", operation_id="listRentals", response_model=list[Rental],
            dependencies=[Depends(require_api("rentals:read"))])
def list_rentals(status: RentalStatus | None = None,
                 service: RentalService = Depends(get_rental_service)):
    """All rentals, earliest pickup first. ?status=requested gives the yard queue."""
    return service.list(status)


@router.get("/{rental_number}", operation_id="readRental", response_model=Rental,
            dependencies=[Depends(require_api("rentals:read"))],
            responses={404: NOT_FOUND})
def get_rental(rental_number: str, service: RentalService = Depends(get_rental_service)):
    return service.get(rental_number)


@router.post("", operation_id="createRental", response_model=Rental,
             status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_api("rentals:create"))],
             responses={201: created("Rental created with status requested"),
                        404: NOT_FOUND, 409: error("Car already rented in this period")})
def create_rental(data: RentalIn, response: Response,
                  service: RentalService = Depends(get_rental_service)):
    """Creates a rental with status requested and the next rental number."""
    rental = service.create(data)
    response.headers["Location"] = f"/rentals/{rental.rental_number}"
    return rental


@router.put("/{rental_number}", operation_id="replaceRental", response_model=Rental,
            dependencies=[Depends(require_api("admin:write"))],
            responses={404: NOT_FOUND,
                       409: error("Car taken, status change not allowed, or handed over or cancelled")})
def update_rental(rental_number: str, data: RentalUpdate,
                  service: RentalService = Depends(get_rental_service)):
    return service.update(rental_number, data)


@router.post("/{rental_number}/cancel", operation_id="cancelRental", response_model=Rental,
             dependencies=[Depends(require_api("rentals:cancel"))],
             responses={404: NOT_FOUND,
                        409: error("Rental already handed over or cancelled")})
def cancel_rental(rental_number: str, service: RentalService = Depends(get_rental_service)):
    """Cancels a rental that has not been handed over yet (rule 10). The rental
    is kept with status cancelled, so its number is never reused, and its car
    is free again for that period."""
    return service.cancel(rental_number)


@router.delete("/{rental_number}", operation_id="deleteRental",
               status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[Depends(require_api("admin:write"))],
               responses={404: NOT_FOUND})
def delete_rental(rental_number: str, service: RentalService = Depends(get_rental_service)):
    service.delete(rental_number)
