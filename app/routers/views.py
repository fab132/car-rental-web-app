"""HTML view routes for the three staff workflows and the customer status page.

These routes call the same service layer as the JSON API; they add no new
business rules. They are left out of the OpenAPI schema, which documents only
the API under /cars, /customers and /rentals.

Access (app/auth.py, policy in app/security.py): the home page and the
customer status page are public; each staff screen needs its permission, and
each form that changes data also needs the CSRF token from the page.

Errors from the services are shown on the page (an error banner or a form
message) instead of the API's JSON error body.
"""

from datetime import date
from typing import get_args
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError

from app.auth import optional_page_user, require_form, require_page
from app.dependencies import get_car_service, get_customer_service, get_rental_service
from app.errors import ConflictError, NotFoundError
from app.models import BookingIn, Category, CustomerIn, RentalStatus, RentalUpdate
from app.rate_limit import LoginLimiter
from app.services import CarService, CustomerService, RentalService
from app.templating import render

router = APIRouter(tags=["views"], include_in_schema=False)

CATEGORIES = get_args(Category)

FIELD_LABELS = {
    "name": "Customer name",
    "licence_number": "Licence number",
    "pickup_time": "Pickup time",
    "pickup_date": "Pickup date",
    "return_date": "Return date",
    "car_id": "Car",
}

# Required on the New rental form. The browser checks them too, but a request
# that skips the browser must still get a message on the form, not a JSON 422.
REQUIRED_FIELDS = ("name", "licence_number", "pickup_date", "return_date", "pickup_time")


def _render(request: Request, name: str, context: dict) -> HTMLResponse:
    return render(request, name, context)


def _redirect(path: str, **params: str) -> RedirectResponse:
    query = "&".join(f"{k}={quote(v)}" for k, v in params.items())
    return RedirectResponse(f"{path}?{query}" if query else path, status_code=303)


def _missing_fields_message(values: dict[str, str]) -> str | None:
    missing = [FIELD_LABELS[f] for f in REQUIRED_FIELDS if not values[f].strip()]
    return f"Fill in: {', '.join(missing)}." if missing else None


def _validation_message(exc: ValidationError) -> str:
    """Turn the first Pydantic error into one sentence for the form."""
    err = exc.errors()[0]
    field = next((str(p) for p in reversed(err["loc"]) if str(p) in FIELD_LABELS), None)
    message = err["msg"].removeprefix("Value error, ")
    if err["type"] == "string_pattern_mismatch":
        message = "use the format HH:MM, e.g. 09:00"
    if "return_date must be after pickup_date" in message:
        return "Return date must be after pickup date."
    return f"{FIELD_LABELS[field]}: {message}." if field else f"{message}."


def _change_status(rental_svc: RentalService, rental_number: str,
                   status: RentalStatus) -> None:
    rental = rental_svc.get(rental_number)
    rental_svc.update(rental_number, RentalUpdate(
        customer_id=rental.customer_id,
        car_id=rental.car_id,
        pickup_date=rental.pickup_date,
        return_date=rental.return_date,
        pickup_time=rental.pickup_time,
        status=status,
    ))


# ---- home ----

@router.get("/", response_class=HTMLResponse,
            dependencies=[Depends(optional_page_user)])
def home(request: Request):
    return _render(request, "home.html", {"active": "home"})


# ---- overview — Marco hands over keys ----

@router.get("/overview", response_class=HTMLResponse,
            dependencies=[Depends(require_page("rentals:handover"))])
def overview(
    request: Request,
    note: str | None = None,
    error: str | None = None,
    car_svc: CarService = Depends(get_car_service),
    customer_svc: CustomerService = Depends(get_customer_service),
    rental_svc: RentalService = Depends(get_rental_service),
):
    return _render(request, "overview.html", {
        "rentals": rental_svc.list(),
        "cars": {c.car_id: c for c in car_svc.list()},
        "customers": {c.customer_id: c for c in customer_svc.list()},
        "note": note,
        "error": error,
        "active": "overview",
    })


@router.post("/overview/{rental_number}/handover",
            dependencies=[Depends(require_form("rentals:handover"))])
def handover(rental_number: str, rental_svc: RentalService = Depends(get_rental_service)):
    try:
        _change_status(rental_svc, rental_number, "handed_over")
    except (ConflictError, NotFoundError) as exc:
        return _redirect("/overview", error=exc.message)
    return _redirect("/overview", note=f"{rental_number.upper()} handed over")


# ---- cancel — Marco cancels before pickup (rule 10) ----

@router.get("/overview/{rental_number}/cancel", response_class=HTMLResponse,
            dependencies=[Depends(require_page("rentals:cancel"))])
def cancel_confirm(
    rental_number: str,
    request: Request,
    car_svc: CarService = Depends(get_car_service),
    customer_svc: CustomerService = Depends(get_customer_service),
    rental_svc: RentalService = Depends(get_rental_service),
):
    """Ask before cancelling: there is no undo."""
    try:
        rental = rental_svc.get(rental_number)
    except NotFoundError as exc:
        return _redirect("/overview", error=exc.message)
    if rental.status not in ("requested", "ready"):
        return _redirect("/overview", error=f"Rental {rental.rental_number} cannot be cancelled.")
    return _render(request, "cancel_rental.html", {
        "rental": rental,
        "car": car_svc.get(rental.car_id),
        "customer": customer_svc.get(rental.customer_id),
        "active": "overview",
    })


@router.post("/overview/{rental_number}/cancel",
            dependencies=[Depends(require_form("rentals:cancel"))])
def cancel(rental_number: str, rental_svc: RentalService = Depends(get_rental_service)):
    try:
        rental = rental_svc.cancel(rental_number)
    except (ConflictError, NotFoundError) as exc:
        return _redirect("/overview", error=exc.message)
    return _redirect("/overview", note=f"{rental.rental_number} cancelled; the car is free again")


# ---- yard queue — Luca fetches cars ----

@router.get("/queue", response_class=HTMLResponse,
            dependencies=[Depends(require_page("rentals:prepare"))])
def yard_queue(
    request: Request,
    note: str | None = None,
    error: str | None = None,
    car_svc: CarService = Depends(get_car_service),
    customer_svc: CustomerService = Depends(get_customer_service),
    rental_svc: RentalService = Depends(get_rental_service),
):
    return _render(request, "yard_queue.html", {
        "rentals": rental_svc.list(status="requested"),
        "cars": {c.car_id: c for c in car_svc.list()},
        "customers": {c.customer_id: c for c in customer_svc.list()},
        "note": note,
        "error": error,
        "active": "queue",
    })


@router.get("/queue/{rental_number}", response_class=HTMLResponse,
            dependencies=[Depends(require_page("rentals:prepare"))])
def rental_detail(
    rental_number: str,
    request: Request,
    car_svc: CarService = Depends(get_car_service),
    customer_svc: CustomerService = Depends(get_customer_service),
    rental_svc: RentalService = Depends(get_rental_service),
):
    try:
        rental = rental_svc.get(rental_number)
    except NotFoundError as exc:
        return _redirect("/queue", error=exc.message)
    return _render(request, "rental_detail.html", {
        "rental": rental,
        "car": car_svc.get(rental.car_id),
        "customer": customer_svc.get(rental.customer_id),
        "active": "queue",
    })


@router.post("/queue/{rental_number}/ready",
            dependencies=[Depends(require_form("rentals:prepare"))])
def mark_ready(rental_number: str, rental_svc: RentalService = Depends(get_rental_service)):
    try:
        _change_status(rental_svc, rental_number, "ready")
    except (ConflictError, NotFoundError) as exc:
        return _redirect("/queue", error=exc.message)
    return _redirect("/queue", note=f"{rental_number.upper()} marked ready")


# ---- new rental — Marco creates a rental ----

@router.get("/new-rental", response_class=HTMLResponse,
            dependencies=[Depends(require_page("rentals:create"))])
def new_rental_form(request: Request):
    return _render(request, "new_rental.html", {"active": "new-rental"})


@router.post("/new-rental", response_class=HTMLResponse,
            dependencies=[Depends(require_form("rentals:create"))])
def new_rental_post(
    request: Request,
    name: str = Form(""),
    licence_number: str = Form(""),
    pickup_date: str = Form(""),
    return_date: str = Form(""),
    pickup_time: str = Form(""),
    category: str = Form(""),
    step: str = Form("search"),
    car_id: int | None = Form(None),
    rental_svc: RentalService = Depends(get_rental_service),
):
    ctx = {
        "active": "new-rental",
        "name": name,
        "licence_number": licence_number,
        "pickup_date": pickup_date,
        "return_date": return_date,
        "pickup_time": pickup_time,
        "category": category,
    }

    if missing := _missing_fields_message(ctx):
        return _render(request, "new_rental.html", {**ctx, "error": missing})

    try:
        p = date.fromisoformat(pickup_date)
        r = date.fromisoformat(return_date)
    except ValueError:
        return _render(request, "new_rental.html", {**ctx, "error_dates": "Enter valid dates."})
    if r <= p:
        return _render(request, "new_rental.html", {
            **ctx, "error_dates": "Return date must be after pickup date."})
    if category not in CATEGORIES:
        return _render(request, "new_rental.html", {**ctx, "error": "Choose a car category."})

    def with_availability(extra: dict) -> HTMLResponse:
        availability = rental_svc.available(p, r, category)
        return _render(request, "new_rental.html", {
            **ctx, **extra,
            "available_cars": availability.cars,
            "other_categories": availability.other_categories,
        })

    if step != "create" or car_id is None:
        return with_availability({})

    try:
        booking = BookingIn(
            customer=CustomerIn(name=name, licence_number=licence_number),
            car_id=car_id, pickup_date=p, return_date=r, pickup_time=pickup_time,
        )
    except ValidationError as exc:
        return with_availability({"error": _validation_message(exc)})

    try:
        rental = rental_svc.book(booking)
    except (ConflictError, NotFoundError) as exc:
        # Usually the car was just booked by someone else: show fresh availability.
        return with_availability({"error": exc.message})

    return RedirectResponse(f"/new-rental/done/{rental.rental_number}", status_code=303)


@router.get("/new-rental/done/{rental_number}", response_class=HTMLResponse,
            dependencies=[Depends(require_page("rentals:create"))])
def rental_created(
    rental_number: str,
    request: Request,
    car_svc: CarService = Depends(get_car_service),
    customer_svc: CustomerService = Depends(get_customer_service),
    rental_svc: RentalService = Depends(get_rental_service),
):
    try:
        rental = rental_svc.get(rental_number)
    except NotFoundError:
        return RedirectResponse("/new-rental", status_code=303)
    return _render(request, "rental_created.html", {
        "rental": rental,
        "car": car_svc.get(rental.car_id),
        "customer": customer_svc.get(rental.customer_id),
        "active": "new-rental",
    })


# ---- customer status — Nina checks her rental ----

# Decision of the 16.11 coaching: the rental number alone is sequential and
# easy to guess, so the status needs the customer's last name as well. The
# lookup is a POST, so neither value ends up in the address bar or the history.
STATUS_NOT_FOUND = ("No rental matches this rental number and last name. "
                    "Check your confirmation.")
STATUS_TOO_LONG = "Check the rental number and last name; one of them is too long."
# The same limits as the maxlength of the form fields (status.html). Longer
# input is refused before the attempt count, so it never fills that memory.
MAX_RENTAL_NUMBER_LENGTH = 20
MAX_LAST_NAME_LENGTH = 80
STATUS_TOO_MANY = ("Too many attempts with this rental number or last name. "
                   "Wait 15 minutes and try again, or ask at the service desk.")


def get_status_limiter(request: Request) -> LoginLimiter:
    return request.app.state.status_limiter


def _status_keys(rental_number: str, last_name: str) -> tuple[str, str]:
    """Failed lookups count against the rental number AND the last name, so
    neither guessing names for one number nor trying numbers with one name
    gets far. Only the last word of the name counts, so "x Keller" and
    "Keller" share one count. Visitors are not told apart by IP address:
    behind Railway's proxy that address is not reliable."""
    return f"number:{rental_number}", f"name:{last_name.split()[-1]}"


@router.get("/status", response_class=HTMLResponse)
def status_form(request: Request):
    return _render(request, "status.html", {})


@router.get("/status/{rental_number}", response_class=HTMLResponse)
def status_form_prefilled(rental_number: str, request: Request):
    """Link from the confirmation: the number is filled in, the status is not shown."""
    return _render(request, "status.html", {"rental_number": rental_number.strip().upper()[:20]})


@router.post("/status", response_class=HTMLResponse)
def status_post(
    request: Request,
    rental_number: str = Form(""),
    last_name: str = Form(""),
    car_svc: CarService = Depends(get_car_service),
    rental_svc: RentalService = Depends(get_rental_service),
    limiter: LoginLimiter = Depends(get_status_limiter),
):
    form = {"rental_number": rental_number.strip().upper(), "last_name": last_name.strip()}
    if (len(form["rental_number"]) > MAX_RENTAL_NUMBER_LENGTH
            or len(form["last_name"]) > MAX_LAST_NAME_LENGTH):
        shortened = {"rental_number": form["rental_number"][:MAX_RENTAL_NUMBER_LENGTH],
                     "last_name": form["last_name"][:MAX_LAST_NAME_LENGTH]}
        return render(request, "status.html", {**shortened, "error": STATUS_TOO_LONG},
                      status_code=400)
    if not form["rental_number"]:
        return _render(request, "status.html", {
            **form, "error_field": "rental_number",
            "error": "Enter the rental number from your confirmation."})
    if not form["last_name"]:
        return _render(request, "status.html", {
            **form, "error_field": "last_name", "error": "Enter your last name."})
    keys = _status_keys(form["rental_number"], form["last_name"])
    if any(limiter.blocked(k) for k in keys):
        # Checked before the lookup, so even the right pair shows nothing now.
        return render(request, "status.html", {**form, "error": STATUS_TOO_MANY},
                      status_code=429)
    rental = rental_svc.find_for_customer(form["rental_number"], form["last_name"])
    if rental is None:
        for k in keys:
            limiter.record_failure(k)
        return _render(request, "status.html", {**form, "error": STATUS_NOT_FOUND})
    return _render(request, "status_result.html", {
        **form, "rental": rental, "car": car_svc.get(rental.car_id),
    })
