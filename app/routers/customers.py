"""Presentation layer for customers: HTTP in, service call, HTTP out."""

from fastapi import APIRouter, Depends, Response, status

from app.api_docs import AUTH_RESPONSES, RecordId, created, error
from app.auth import require_api
from app.dependencies import get_customer_service
from app.models import Customer, CustomerIn
from app.services import CustomerService

router = APIRouter(prefix="/customers", tags=["customers"], responses=AUTH_RESPONSES)

NOT_FOUND = error("Customer not found")


@router.get("", operation_id="listCustomers", response_model=list[Customer],
            dependencies=[Depends(require_api("customers:read"))])
def list_customers(service: CustomerService = Depends(get_customer_service)):
    return service.list()


@router.get("/{customer_id}", operation_id="readCustomer", response_model=Customer,
            dependencies=[Depends(require_api("customers:read"))],
            responses={404: NOT_FOUND})
def get_customer(customer_id: RecordId, service: CustomerService = Depends(get_customer_service)):
    return service.get(customer_id)


@router.post("", operation_id="createCustomer", response_model=Customer,
             status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_api("admin:write"))],
             responses={201: created("Customer created"),
                        409: error("Licence number already registered")})
def create_customer(data: CustomerIn, response: Response,
                    service: CustomerService = Depends(get_customer_service)):
    customer = service.create(data)
    response.headers["Location"] = f"/customers/{customer.customer_id}"
    return customer


@router.put("/{customer_id}", operation_id="replaceCustomer", response_model=Customer,
            dependencies=[Depends(require_api("admin:write"))],
            responses={404: NOT_FOUND, 409: error("Licence number already registered")})
def update_customer(customer_id: RecordId, data: CustomerIn,
                    service: CustomerService = Depends(get_customer_service)):
    return service.update(customer_id, data)


@router.delete("/{customer_id}", operation_id="deleteCustomer",
               status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[Depends(require_api("admin:write"))],
               responses={404: NOT_FOUND, 409: error("Customer has rentals")})
def delete_customer(customer_id: RecordId, service: CustomerService = Depends(get_customer_service)):
    service.delete(customer_id)
