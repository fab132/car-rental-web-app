<p align="center">
  <img src="app/static/img/logo.svg" alt="CityCar Rental logo" width="120" height="120">
</p>

# CityCar Rental — car-rental-web-app

**Current stage:** Milestone 4, submission readiness. The coaching on 7 December asked for extras for a top grade, which are done (see the outcome under [Progress and questions for coaching](#progress-and-questions-for-coaching)). Staff sign in with a passkey through Pocket ID or with a password; every staff screen and API route checks the role's permission (see [Security and access](#security-and-access)). 257 tests (36 API, 38 workflow screens, 28 customer status page, 20 cancellation, 1 concurrency, 60 sign-in and access checks, 21 hardening, 12 API contract, 12 identity, id and error-page checks, 3 deployment configuration, 23 search engine optimisation and logo, 3 README checks), run by GitHub Actions on every push. Live on Railway since 30.11: <https://car-rental-web-app-production-1a5178a8.up.railway.app> (see [Deployment on Railway](#deployment-on-railway)). This README is the living project document; milestones are added to it rather than to separate files.

**Contents**

- [Project overview](#project-overview)
  - [Team and responsibilities](#team-and-responsibilities)
- [1. Analysis](#1-analysis)
  - [Scenario, users and goals](#scenario-users-and-goals)
  - [User stories and first workflow](#user-stories-and-first-workflow)
- [2. Design](#2-design)
  - [Screens and navigation](#screens-and-navigation)
  - [Domain concepts and example data](#domain-concepts-and-example-data)
  - [Business rules and possible operations](#business-rules-and-possible-operations)
  - [Inspiration from existing apps or APIs — optional](#inspiration-from-existing-apps-or-apis--optional)
  - [Current workflow and progress](#current-workflow-and-progress)
  - [Screenshots of the running app](#screenshots-of-the-running-app)
  - [Trace one API operation and one interaction](#trace-one-api-operation-and-one-interaction)
  - [Run the current version](#run-the-current-version)
  - [Deployment on Railway](#deployment-on-railway)
  - [Record what you checked](#record-what-you-checked)
  - [API contract and architecture](#api-contract-and-architecture)
  - [Security and access](#security-and-access)
  - [Search engine optimisation](#search-engine-optimisation)
  - [Known limitations](#known-limitations)
- [3. Project management](#3-project-management)
  - [Decisions, open questions and next steps](#decisions-open-questions-and-next-steps)
  - [Progress and questions for coaching](#progress-and-questions-for-coaching)
  - [Milestone progress](#milestone-progress)
- [4. References and acknowledgements](#4-references-and-acknowledgements)

## Project overview

CityCar Rental is a small car rental branch. Rentals are agreed at the service desk, but the cars stand in a yard behind the building, and a second employee has to fetch them. Today that handover runs on shouting across the yard and paper notes, so cars are fetched in the wrong order, the desk cannot tell a waiting customer whether their car is ready, and customers queue at the desk to ask.

This web application replaces those notes with one shared status per rental. The service desk creates a rental and picks a free car; the request appears immediately in the yard worker's queue with the parking spot; when the car is at the pickup area the yard worker marks it ready, and both the desk and the customer see that at once. Customers check their own rental on their phone with the rental number instead of asking at the desk.

**Intended users:** service-desk staff and yard staff (staff app on a tablet), and rental customers (status page on a phone).

**Initial scope:** the three workflows below — create a rental, prepare the car, check the status. Payment, insurance options, online self-booking, returns, cleaning logs and damage reports are deliberately out of scope for the first version.

### Team and responsibilities

| Member | Milestone 1 | Milestone 2 | Milestone 3 | Milestone 4 |
|---|---|---|---|---|
| Fabian | Repository setup, README, data model, workflows, sketches, clickable prototype, example JSON | Code review | Concurrency fix (`BEGIN IMMEDIATE`), workflow screen test suite, error-handling corrections | Sign-in with Pocket ID passkeys and passwords, JWT, roles and permissions on every screen and API route, CSRF, failed-sign-in limit, security headers, status page with last name, OpenAPI contract file and tests, diagrams, GitHub Actions, Railway configuration, README; after the coaching on 7.12: search engine optimisation of the login page (meta tags, structured data, `robots.txt`, sitemap), logo, README rework with contents list and screenshots of the running app, security test before submission with the fix for oversized status-page input, Pocket ID hardening, protection of the `main` branch |
| Samson | Workflow analysis, review of sketches and example data | FastAPI project skeleton, Pydantic models, CRUD API for cars/customers/rentals, service layer with business rules, 36 API tests, SQLite migration via SQLAlchemy 2.0, README documentation | Jinja2 workflow screens for all three workflows, POST/redirect/GET flow, form error handling, README updates | Passkey sign-in fix: an identity without a confirmed verified email is now refused (test added), README corrections; attempt limit on the customer status page (5 failed lookups per rental number or last name in 15 minutes, 7 tests); cancelling a rental (rule 10: status, screen with confirmation, API route, permission, 20 tests) and the fix that rental numbers are never reused |

The project is a two-person team, so the template's four suggested roles are shared between us rather than split further. Both of us reviewed every workflow, sketch and decision together — the table records who drove each part, not who understands it.

## 1. Analysis

### Scenario, users and goals

- **Situation or problem:** the service desk and the yard do not share a live view of a rental. Requests are passed on informally, so cars are prepared in the wrong order, and nobody at the desk can answer "is my car ready?" without walking into the yard.
- **Intended users:** *Marco*, service desk — needs to record a rental quickly and see which cars are ready to hand over. *Luca*, yard — needs to know which car to fetch next and where it is parked. *Nina*, customer — wants to know when her car is ready without queuing at the desk.
- **Proposed benefit:** one status per rental, visible to all three roles at the same time. Fewer wrong cars fetched, no repeated questions at the desk, and a customer who can wait comfortably instead of standing in line.
- **Initial scope:** one rental holds one customer and one car. The first workflow to explore is creating a rental, because the other two depend on the data it produces.

### User stories and first workflow

- As a **service-desk employee**, I want to create a rental with a car that is actually free, so that the yard receives a complete and correct request.
- As a **yard worker**, I want to see which cars are requested and where they are parked, so that I fetch the right car next without searching the yard.
- As a **customer**, I want to check whether my car is ready, so that I do not have to ask at the desk.

**Out of scope for now:** changing a rental after submitting (cancelling it was added in Milestone 4, rule 10), returns and mileage, payment and insurance, damage reporting, and any customer self-service booking.

#### Workflow 1 — Marco creates a rental (the first workflow)

| Step | User / role | Action | Information needed | Expected result or feedback |
|---|---|---|---|---|
| 1 | Marco, service desk | Enter the customer's name and licence number | Customer name, licence number | Inputs are kept ready; nothing is saved yet |
| 2 | Marco | Choose pickup date, return date and car category | Pickup date, return date, category | Only cars free in that category for that period are listed |
| 3 | Marco | Select a car and submit | Selected car | All fields filled, return date after pickup date, car still free |
| 4 · success | Marco | Read the confirmation | — | Rental number and plate are shown; the rental enters the yard queue as *Requested* |
| 3a · alternative | Marco | Submit with the licence number missing | — | "Enter the licence number" next to the field; other inputs kept; no rental created |
| 2a · alternative | Marco | No car is free in the chosen category | — | The app says so and lists free cars from other categories |

#### Workflow 2 — Luca brings the car

| Step | User / role | Action | Information needed | Expected result or feedback |
|---|---|---|---|---|
| 1 | Luca, yard | Open the yard queue | — | Requested rentals, earliest pickup first, with plate, parking spot and customer name |
| 2 | Luca | Choose the next rental | Rental number | Car details and where the car is parked |
| 3 · success | Luca | Bring the car to the front and mark it *Ready* | — | Status updates so Marco and Nina see the car is waiting; the rental leaves the queue |
| 1a · alternative | Luca | Open an empty queue | — | "No cars are requested right now" |

#### Workflow 3 — Nina checks her status

| Step | User / role | Action | Information needed | Expected result or feedback |
|---|---|---|---|---|
| 1 | Nina, customer | Open the status page and enter her rental number and last name | Rental number, last name | Hints below the fields explain where to find them |
| 2 | Nina | Submit both | — | The number and the last name are checked together (rule 9) |
| 3 · success | Nina | Read the status | — | Car, plate and status; when *Ready*, told to go to the pickup area |
| 2a · alternative | Nina | Submit a wrong rental number or last name | — | "No rental matches this rental number and last name. Check your confirmation."; input kept for correction |
| 2b · alternative | Nina | Submit a wrong pair for the sixth time within 15 minutes | — | "Too many attempts with this rental number or last name. Wait 15 minutes and try again, or ask at the service desk."; no status shown, even for the right pair |

#### Added in Milestone 4 — Marco cancels a rental

| Step | User / role | Action | Information needed | Expected result or feedback |
|---|---|---|---|---|
| 1 | Marco, service desk | On the Overview, choose *Cancel* next to a *Requested* or *Ready* rental | Rental number | A confirmation page shows customer, car and dates and says the cancellation cannot be undone |
| 2 · success | Marco | Confirm with *Yes, cancel rental* | — | "R-105 cancelled; the car is free again"; the rental leaves the yard queue, Nina sees "Cancelled" |
| 2a · alternative | Marco | Choose *Keep rental* | — | Back to the Overview; nothing changed |
| 1a · alternative | Marco | The rental was handed over meanwhile | — | "Rental R-101 cannot be cancelled."; nothing changed |

**Exception worth discussing:** the "no car free in this category" case. We show free cars from other categories instead of an empty list, but it is open whether Marco may simply book across categories at the same price, or whether that needs a supervisor's approval. See the open questions in section 3.

## 2. Design

### Screens and navigation

**Live project site:** <https://fab132.github.io/car-rental-web-app/> — the clickable prototype and the sketches, served from the `docs/` folder of this repository.

The sketches cover the shared layout plus one page per workflow, each with its alternative states. Click an image to open it full size — the pages are wide, because every state of a workflow is drawn side by side.

**Shared identity and navigation**

[![Home screen, colour and status conventions, and the navigation map](docs/sketches/sketch-0-home-and-identity.png)](docs/sketches/sketch-0-home-and-identity.png)

Identity, colour roles (navy for navigation, yellow for the main action, green for *Ready*, red for errors, grey for hints and *Handed over*), the three status badges, the staff Home screen and the navigation map.

**Workflow 1 — Marco rents a car (tablet)**

[![Marco's five screens: input, success, overview, missing licence and no car free](docs/sketches/sketch-1-marco-rent-a-car.png)](docs/sketches/sketch-1-marco-rent-a-car.png)

States drawn: *1 Input*, *2 Success*, *3 Overview*, and the two alternatives *2a Missing input* and *2b No car free*. The red arrows show which input leads to which alternative.

**Workflow 2 — Luca brings the car (tablet)**

[![Luca's screens: yard queue, rental details, success and empty queue](docs/sketches/sketch-2-luca-bring-the-car.png)](docs/sketches/sketch-2-luca-bring-the-car.png)

States drawn: *1 Yard queue*, *2 Rental details*, *3 Success*, and the alternative *1a Empty queue*.

**Workflow 3 — Nina checks her status (phone)**

[![Nina's phone screens: input, being prepared, ready and wrong number](docs/sketches/sketch-3-nina-check-status.png)](docs/sketches/sketch-3-nina-check-status.png)

States drawn: *1 Input*, *2 Being prepared*, *3 Ready*, and the alternative *2a Wrong number*.

Each sketch page carries two notes in its lower half — *Missing details we found* and *Group decisions* — which are the source of the decisions table in section 3.

**Sources and earlier iteration.** The editable originals are [`docs/sketches/car-rental-sketches.drawio`](docs/sketches/car-rental-sketches.drawio). Our first iteration is kept alongside them in [`docs/sketches/first-version/`](docs/sketches/first-version/) with its source file, so the change is visible: it had no shared identity page and no Overview screen, and both were added once we noticed Marco had nowhere to see which cars were ready.

**Clickable prototype (exercise 3).** **[Open the prototype](https://fab132.github.io/car-rental-web-app/prototype/)** — 16 static screens plus a start page, built with Bootstrap Studio and published with GitHub Pages, so no download is needed. The source is in [`docs/prototype/`](docs/prototype/). Buttons lead to the next screen; nothing is saved. Follow the suggested journey: Marco creates R-104 → Luca marks the car ready → Nina checks her phone → Marco marks it handed over.

**Navigation.** Staff work on a tablet with four top-level entries: Home, New rental, Overview, Yard queue. The customer page is a phone screen with no navigation at all — Nina only ever sees the check form and her own status, reached from a link on her confirmation.

**Main inputs, actions and feedback.** The staff app has exactly three actions that change data: *Create rental*, *Mark ready*, *Mark handed over*; Milestone 4 added a fourth, *Cancel*, which asks for confirmation first because it cannot be undone. Each one leads to a confirmation screen that restates what happened and names the next person in the chain ("Sent to the yard queue. Luca brings the car to the front."), because the three roles never see each other's screens. Errors appear next to the field that caused them and keep the other inputs. Status is shown as a coloured badge throughout — grey *Requested*, green *Ready*, grey *Handed over* — so the same rental reads the same way on every screen.

### Domain concepts and example data

Three things: **cars**, **customers** and **rentals**. A rental references one car and one customer.

**Data model (as implemented in SQLite).** The three domain tables plus `users` for staff sign-in, defined in [`app/orm_models.py`](app/orm_models.py). The database enforces the primary keys, the unique plate, licence and email, and the two foreign keys; the rules that compare rows (free car, allowed status change) are in the service layer.

```mermaid
erDiagram
    CUSTOMERS ||--o{ RENTALS : "books"
    CARS ||--o{ RENTALS : "is rented in"
    CARS {
        int car_id PK
        string make
        string model
        string plate UK "AG 123 456"
        string category "compact, suv or estate"
        string parking_spot "B12"
    }
    CUSTOMERS {
        int customer_id PK
        string name
        string licence_number UK "CH 1234567"
    }
    RENTALS {
        string rental_number PK "R-104"
        int customer_id FK
        int car_id FK
        string pickup_date "ISO date"
        string return_date "after pickup_date"
        string pickup_time "HH:MM"
        string status "requested, ready, handed_over or cancelled"
    }
    USERS {
        string username PK
        string role "desk, yard or admin"
        string email UK "Pocket ID email, optional"
        string password_hash "Argon2, optional"
    }
```

`users` has no link to the domain tables: staff accounts are not customers, and a rental does not record who created it. A car or customer that a rental uses cannot be deleted (`409`).

**Rental status.** The one value all three roles share. Allowed changes are checked in `RentalService` ([`app/services.py`](app/services.py)); any other change is rejected with `409`.

```mermaid
stateDiagram-v2
    [*] --> requested: Marco creates the rental
    requested --> ready: Luca marks it ready
    ready --> requested: Luca undoes a wrong Ready
    ready --> handed_over: Marco hands over the keys
    requested --> cancelled: Marco cancels
    ready --> cancelled: Marco cancels
    handed_over --> [*]
    cancelled --> [*]
```

- [`data/examples/cars.json`](data/examples/cars.json) — 5 cars
- [`data/examples/customers.json`](data/examples/customers.json) — 4 customers
- [`data/examples/rentals.json`](data/examples/rentals.json) — 4 rentals

All values are fictional. The files are consistent with each other and with the prototype screens: `rentals.json` references `car_id` from `cars.json` and `customer_id` from `customers.json`.

The example data is a snapshot of the Overview screen on 24 September, after Luca has marked R-104 ready: R-101 is handed over, R-104 is ready and R-105 is still requested. The prototype journey starts one step earlier, when Marco creates R-104 and its status is still `requested`. R-102 is not part of the sample, so the rental numbers are not continuous.

**Important fields and value types**

| Object | Field | Type | Note |
|---|---|---|---|
| car | `car_id` | integer | Internal identifier, never shown to users |
| car | `plate` | string | What staff and customers actually recognise, e.g. `"AG 123 456"` |
| car | `category` | string, one of `compact` / `suv` / `estate` | Marco filters by this |
| car | `parking_spot` | string | Where the car stands in the yard, e.g. `"B12"`; Luca needs it |
| customer | `licence_number` | string | Required; kept as text because of country prefixes like `"CH 1234567"` |
| rental | `rental_number` | string | Human-readable, e.g. `"R-104"`; spoken aloud and typed by the customer |
| rental | `pickup_date`, `return_date` | string, ISO 8601 date | Stored as `2026-09-24`, shown as `24.09.2026` |
| rental | `pickup_time` | string, `HH:MM` | Sorts the yard queue |
| rental | `status` | string, one of `requested` / `ready` / `handed_over` / `cancelled` | The one value all three roles share |

**Marked uncertainties**

- Cars deliberately have **no `available` flag**. Availability is derived from rentals whose period overlaps the requested one — otherwise two sources could disagree. In the example data, `R-103` holds the only SUV from 23 to 28 September, which is exactly why Marco's "No SUV is free for these dates" screen is correct for a 24–27 September request.
- `pickup_date` and `pickup_time` are separate fields. One combined timestamp may be cleaner; we kept them apart because the sketches show a date picker and a queue sorted by time of day.
- `parking_spot` sits on the car, not on the rental. Once Luca moves the car to the pickup area the stored spot is stale. Whether the pickup area is just another spot value is open.
- `rental_number` is currently the only identifier for a rental. Whether it also needs an internal numeric id is open.
- The customer sees **"Being prepared"** while the stored status is still `requested`. The display label and the stored value are intentionally not the same, because "Requested" means little to a customer.

### Business rules and possible operations

**Rules**

1. Customer name and licence number are required; without them no rental is created.
2. The return date must be after the pickup date.
3. Only cars free for the whole period may be selected. If the chosen category has none free, free cars from other categories are offered instead of an empty list.
4. A new rental always starts as `requested` and appears in the yard queue.
5. A rental leaves the yard queue when it is marked `ready`.
6. Only a rental with status `ready` can be marked `handed_over`.
7. One customer and one car per rental in the first version; no editing after submitting (cancelling: rule 10).
8. An existing licence number can only be booked under the name stored for it, ignoring capitals and extra spaces; otherwise no rental is created.
9. A customer sees a rental's status only with its rental number **and** their last name (decided at the coaching on 16.11). The last name must match the end of the stored name in whole words, ignoring capitals and extra spaces (`Keller` or `Nina Keller`, not `eller`). A wrong number and a wrong name give the same message, so the page does not reveal which rental numbers exist.
10. Marco can cancel a rental until the keys are handed over. A cancelled rental is kept with status `cancelled` and is final: its number is never issued again, the customer sees "Cancelled" on the status page, and its car is free again for that period. Added in Milestone 4.

**Rule and exception in plain language.** A car may only be rented to one customer at a time, so a car whose rental overlaps the requested dates is not offered. The exception is the category: when nothing in the requested category is free, the app does not refuse the rental — it shows what *is* free elsewhere and lets Marco decide. In the implementation the rule lives in the service layer (`RentalService._check_car_free` in [`app/services.py`](app/services.py)); see "Trace one API operation and one interaction" below.

**Proposed operations** (draft intentions, not implemented endpoints)

| User goal | Proposed action | Example input | Expected output | Open question |
|---|---|---|---|---|
| See which cars Marco may pick | Read the free cars for a period and category | `category=compact`, `2026-09-24` to `2026-09-27` | List of free cars with plate and category | Should a full category return other categories, or should the caller ask again? |
| Create a rental | Create a rental | `{"customer_name": "Nina Keller", "licence_number": "CH 1234567", "car_id": 1, "pickup_date": "2026-09-24", "return_date": "2026-09-27", "pickup_time": "09:00"}` | Rental number, plate and status `requested` | Should an existing customer be reused instead of created again? |
| Fetch the next car | Read all rentals with status `requested`, sorted by pickup time | — | Rental number, plate, parking spot, customer name | Only today's, or all future ones? |
| See where one car is parked | Read one rental | `R-104` | Car, parking spot, customer, pickup time, status | — |
| Report the car as ready | Change a rental's status to `ready` | `R-104` | Updated status, visible to all three roles | What if Luca marks the wrong rental ready? |
| See today's rentals at the desk | Read today's rentals sorted by pickup time | `2026-09-24` | Rental number, time, customer, car, status | — |
| Hand over the keys | Change a rental's status to `handed_over` | `R-104` | Updated status | Reject when the rental is not yet `ready`? |
| Let the customer check her rental | Read the public status of one rental | `R-104` | Car, plate, dates and a customer-friendly status | Is the rental number alone enough to identify her? |

This table records the intended behaviour from the design stage; the implemented endpoints are listed under "API contract and architecture" below.

### Inspiration from existing apps or APIs — optional

Parcel-tracking pages (for example Swiss Post) show one shipment reduced to a single status plus a short sentence on what happens next, with no login. Nina's status page copies that idea: one number in, one status and one instruction out. What we would improve is honesty about time — a tracking page often shows a stale status without saying when it was last updated, so we added an explicit *Refresh status* button rather than implying the page is live.

### Current workflow and progress

Following the coaching feedback, the first implementation step was an admin API with full CRUD for the three domain objects, first stored in JSON files and since migrated to SQLite (see the design decisions below). The workflow screens (Milestone 3) call the same service layer.

#### Current workflow and backend progress

- **User goal supported:** the API holds the data behind all three workflows: Marco creates a rental, Luca works the yard queue and marks it ready, Nina reads its status. The sample data is in [`data/examples/`](data/examples/).
- **Working:** all 17 CRUD endpoints listed below (16 from Milestone 2 plus `POST /rentals/{rental_number}/cancel` from Milestone 4), implemented and covered by the API, contract, access and cancellation tests.
- **Partly implemented:** `POST /rentals` only accepts an existing `customer_id`. Creating a customer together with a rental exists in `RentalService.book`, which only the New rental screen uses.
- **Access checks:** every endpoint except `/health` needs a Bearer token and the right permission; see [Security and access](#security-and-access).
- **Changed from the design draft or after the first coaching:** an admin API with full CRUD came first, as agreed at the first coaching. Storage moved from JSON files to SQLite. A `ready -> requested` status change was added so a wrong *Ready* can be undone. The proposed customer fields on a rental became a `customer_id` reference.

#### Current workflow and frontend choice

**User and goal.** The connected journey starts with Marco at the service desk, who creates a rental for a customer with a car that is actually free ([sketch](docs/sketches/sketch-1-marco-rent-a-car.png), current screen at `/new-rental`). Luca's queue and Nina's status page continue the same rental.

**Why this approach fits.** Every step is a form or a page change that ends in saved data, and nothing needs to update without a page load, so server-rendered pages cover the journey without custom JavaScript. The screens and the API run as one application and share the same rules.

**Frontend approach.** The screens are server-rendered Jinja2 templates served by the same FastAPI app ([`app/routers/views.py`](app/routers/views.py), [`app/templates/`](app/templates/)), styled with Bootstrap and the CityCar CSS from the prototype. The assessment permits server-rendered templates when the approach is documented and the API covers at least one core entity; here the API covers all three. The view routes call the same service classes as the API routes, so every business rule is enforced in one place. They are excluded from the OpenAPI schema, which documents only the API.

| Screen | User | Request | Service call | Stored data |
|---|---|---|---|---|
| New rental (`/new-rental`) | Marco | `POST /new-rental` form: search, then create | `RentalService.available`, then `RentalService.book` | Reuses the customer with the same licence or inserts one, then inserts a `requested` rental, in one transaction |
| Yard queue (`/queue`, `/queue/{n}`) | Luca | `POST /queue/{n}/ready` | `RentalService.update` | Rental status `requested -> ready` |
| Overview (`/overview`) | Marco | `POST /overview/{n}/handover` | `RentalService.update` | Rental status `ready -> handed_over` |
| Cancel (`/overview/{n}/cancel`) | Marco | `GET` asks for confirmation, then `POST /overview/{n}/cancel` | `RentalService.cancel` | Rental status `requested` or `ready` `-> cancelled`; the car is free again |
| Status (`/status`) | Nina | `POST /status` with rental number and last name; `GET /status/{n}` only fills in the number | `RentalService.find_for_customer` | Read only |

Form posts answer with a `303` redirect to the updated page (post/redirect/get), so a browser refresh does not repeat the action. When a service rejects an action (409 or 404 in the API), the screen shows the message as a banner or form error instead of the API's JSON body; invalid form input is shown next to the form instead of a 422.

**Tools used.** The running application is custom code: FastAPI routes, Jinja2 templates, the service layer and SQLAlchemy with SQLite. It uses no low-code or no-code platform. The code was written with the help of the AI coding assistant Claude Code (see [Use of AI tools](#4-references-and-acknowledgements)). The templates load the Bootstrap 5 CSS toolkit from a CDN and our own `app/static/css/styles.css`, and contain no custom JavaScript. Bootstrap Studio, a visual editor, was used only for the clickable prototype in `docs/prototype/`.

**External components and what is our own work.** Passkey sign-in uses [Pocket ID](https://pocket-id.org), an open-source, self-hosted OpenID Connect provider, unchanged, as a separate service (locally with [`docker-compose.pocketid.yml`](docker-compose.pocketid.yml), on Railway from Railway's Pocket ID template). Pocket ID stores the passkeys and confirms *who* someone is; it holds no CityCar data. The only setup it needs is one OIDC client with CityCar's callback URL and the staff members' emails (see [Security and access](#security-and-access)); there is nothing to export. Libraries do the standard parts: Authlib (OpenID Connect with PKCE), PyJWT (signing tokens), pwdlib (Argon2 password hashes). **What we built ourselves (with Claude Code, see [References](#4-references-and-acknowledgements)), rather than taking from Pocket ID or a library,** is everything that decides *what someone may do*: the roles and permissions, mapping a confirmed email to a local account, the app's own token and cookie, the CSRF check, the failed-sign-in limit, the response headers, the access checks on every screen and route, and the tests for all of these. The browser sends ordinary HTML forms to the FastAPI view routes, which call the service classes directly in the same process and return finished HTML, so template routes and API routes share one set of business rules and one database.

**What changed from the sketches or after the backend coaching**

- Storage moved from JSON files to SQLite after the backend coaching, without changing the API contract.
- *Mark ready* and *Hand over* show a short note on the updated page instead of the separate confirmation screens in the sketches, and the note does not name the next person. *Create rental* keeps its full confirmation page.
- The Overview lists all rentals, earliest pickup first, rather than only today's.
- A missing required field is caught by the browser's own message rather than the sketched "Enter the licence number".
- Backend changes during integration: `RentalService.book` creates or reuses the customer and creates the rental in one transaction, and `BEGIN IMMEDIATE` keeps simultaneous bookings from getting the same rental number.

**What is connected, simulated, incomplete or planned**

| State | Parts |
|---|---|
| Connected | Create rental, mark ready, hand over and cancel save to SQLite; the status page reads the saved rental |
| Simulated | Nothing in the running application. The clickable prototype in [`docs/prototype/`](docs/prototype/) remains a design artefact and saves nothing |
| Incomplete | Nina reaches her status page from the public start page (*Check rental status*), not from a link in her confirmation as in the design. Marco has no customer search. Undoing a wrong *Ready* (`ready -> requested`) is only possible through the API |
| Planned | No further features before submission. Done since this table was first written: deployment on Railway (30.11, see [Deployment on Railway](#deployment-on-railway)) and the status lookup with the last name (rule 9) |

### Screenshots of the running app

The finished screens, taken on 11.12.2026: the sign-in page from the [live site on Railway](#deployment-on-railway), the others from a local copy with the [example data](#domain-concepts-and-example-data), signed in as `admin` (who sees every menu entry). They follow the same rental through the three workflows, R-106 for Lena Graf, so they can be compared with the [sketches](#screens-and-navigation) above. Click a screenshot to see it full size.

<table>
<tr>
<td width="50%" valign="top"><a href="docs/screenshots/1-login.jpg"><img src="docs/screenshots/1-login.jpg" alt="Staff sign-in page with the CityCar logo, passkey button and password form"></a><br><sub><b>Sign in</b> (<code>/login</code>) — passkey through Pocket ID or password; public and optimised for search engines</sub></td>
<td width="50%" valign="top"><a href="docs/screenshots/2-new-rental.jpg"><img src="docs/screenshots/2-new-rental.jpg" alt="New rental form for Lena Graf with dates, category and the free compact cars"></a><br><sub><b>Workflow 1 · Marco</b> — New rental: customer, dates and category, then only the cars free for that period</sub></td>
</tr>
<tr>
<td width="50%" valign="top"><a href="docs/screenshots/3-rental-created.jpg"><img src="docs/screenshots/3-rental-created.jpg" alt="Confirmation that rental R-106 was created for Lena Graf with status Requested"></a><br><sub><b>Workflow 1 · Marco</b> — confirmation with the rental number; the rental goes to the yard queue as <i>Requested</i></sub></td>
<td width="50%" valign="top"><a href="docs/screenshots/4-yard-queue.jpg"><img src="docs/screenshots/4-yard-queue.jpg" alt="Yard queue listing the requested rentals R-105 and R-106 with parking spots"></a><br><sub><b>Workflow 2 · Luca</b> — Yard queue with parking spot and status</sub></td>
</tr>
<tr>
<td width="50%" valign="top"><a href="docs/screenshots/5-rental-detail.jpg"><img src="docs/screenshots/5-rental-detail.jpg" alt="Rental R-106 details for the yard: car, parking spot B12, customer and the Mark ready button"></a><br><sub><b>Workflow 2 · Luca</b> — where the car is parked, then <i>Mark ready</i></sub></td>
<td width="50%" valign="top"><a href="docs/screenshots/6-overview.jpg"><img src="docs/screenshots/6-overview.jpg" alt="Overview of all rentals with status badges, Hand over and Cancel buttons"></a><br><sub><b>Marco</b> — Overview: rentals that are ready are highlighted with <i>Hand over</i>; <i>Cancel</i> until handover (rule 10)</sub></td>
</tr>
</table>

<p><a href="docs/screenshots/7-customer-status.jpg"><img src="docs/screenshots/7-customer-status.jpg" alt="Customer status page on a phone showing rental R-104 as Ready" width="300"></a><br><sub><b>Workflow 3 · Nina</b> — status page on her phone after entering R-104 and her last name (rule 9)</sub></p>

### Trace one API operation and one interaction

#### API operation: create a rental

**API request → input validation → business rule → storage → response**, for creating a rental:

| Part | What happens in our project | Relevant code or data |
|---|---|---|
| API | `POST /rentals` with `{"customer_id": 1, "car_id": 2, "pickup_date": "2026-10-20", "return_date": "2026-10-23", "pickup_time": "09:00"}` | `create_rental` in [`app/routers/rentals.py`](app/routers/rentals.py) |
| Input validation | Field types are checked, unknown fields are rejected and the return date must be after pickup. A failure returns `422` and the service is not called | `RentalIn` in [`app/models.py`](app/models.py) |
| Business logic | The customer and car must exist, otherwise `404`. The car must be free for the whole period (rule 3), otherwise `409`. A new rental always starts as `requested` (rule 4) | `RentalService.create`, `_check_references` and `_check_car_free` in [`app/services.py`](app/services.py) |
| Storage | The next rental number is assigned and one row is inserted into SQLite. The session commits at the end of a successful request and rolls back on an error | `RentalRepository.add` in [`app/repository.py`](app/repository.py), `get_session` in [`app/dependencies.py`](app/dependencies.py), `data/carrental.db` |
| Response | `201` with the stored rental, including `"rental_number": "R-106"` on a freshly seeded database and `"status": "requested"` | `Rental` in [`app/models.py`](app/models.py) |

Each part has one responsibility: routers handle HTTP, models check the shape of the input, services apply the rules and repositories talk to the database. They run in one application. Only the objects used during a single request are held in memory; cars, customers and rentals remain in `data/carrental.db` after a restart.

#### Interface interaction: Marco creates a rental

**User action → interface → request → business rule → storage → response → visible result**, for Marco creating a rental. The HTML is produced on the server by Jinja2. The interface makes no HTTP call to the JSON API: the view route calls the same service class as the API route, in the same process.

| Step | What happens in our project | Relevant code or data |
|---|---|---|
| User action | Marco enters `Lena Graf`, licence `CH 9988776`, 16 to 18 November and Compact, chooses the VW Golf and presses *Create rental* | [`app/templates/new_rental.html`](app/templates/new_rental.html) |
| Request | The browser sends the form as `POST /new-rental` with `car_id=1` and `step=create` | `new_rental_post` in [`app/routers/views.py`](app/routers/views.py) |
| Processing and storage | The return date must be after pickup and `BookingIn` validates the fields. `RentalService.book` checks that the car is free (rule 3) and that the name matches an existing licence (rule 8), reuses or inserts the customer and inserts a `requested` rental (rule 4), in one transaction in `data/carrental.db` | `RentalService.book` in [`app/services.py`](app/services.py), [`app/repository.py`](app/repository.py) |
| Result | The server answers `303` to `/new-rental/done/R-106`, and the browser loads a page built from the stored rental: "R-106 created for Lena Graf" | [`app/templates/rental_created.html`](app/templates/rental_created.html) |
| Error case | If the car has been taken in the meantime, `book` raises `ConflictError`. The route renders the form again with the message and the cars still free, and nothing is saved | `new_rental_post` in [`app/routers/views.py`](app/routers/views.py) |

### Run the current version

These are the only setup instructions; the screens and the API run together in one process. Dependencies are listed in [`requirements.txt`](requirements.txt). Checked with Python 3.13. [`requirements-lock.txt`](requirements-lock.txt) pins the exact versions of the last tested environment; install it instead to reproduce that environment exactly.

Run all commands from the repository root (`car-rental-web-app/`):

```bash
python3 -m venv .venv
source .venv/bin/activate         # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # then set CARRENTAL_SECRET_KEY in .env (command in the file)
python scripts/seed.py            # load data/examples/ into data/carrental.db (safe to re-run)
python scripts/create_user.py admin admin     # asks for a password (15–128 characters)
python scripts/create_user.py marco desk      # optional: one account per role
python scripts/create_user.py luca yard
uvicorn app.main:app --reload --env-file .env # keep this running
```

The app refuses to start without `CARRENTAL_SECRET_KEY`. Passwords are typed into the script and stored only as hashes; they are never in the repository. Passkey sign-in is optional locally: see *Passkeys with Pocket ID* under [Security and access](#security-and-access).

| What | Where |
|---|---|
| Start page and staff sign-in (browser entry point) | `http://localhost:8000` |
| Customer status page (public) | `http://localhost:8000/status` |
| API documentation (Swagger UI) | `http://localhost:8000/docs`, then **Authorize** with a staff username and password |
| Tests, in a second terminal with the environment activated | `pytest` (257 tests; no `.env` needed). GitHub Actions runs the same tests on every push ([`.github/workflows/tests.yml`](.github/workflows/tests.yml)) |

In Codespaces, run the same commands and open port 8000 from the **Ports** tab, adding `/docs` for the API. The pages load Bootstrap and the Inter font from the internet, so without a connection they work but lose most of their styling.

**Sample data.** The app stores its data in the SQLite file `data/carrental.db`, created empty on first start; `scripts/seed.py` fills it with the fictional example data, so the JSON files in the repository never change. Without the seed step the app starts with no cars, customers or rentals. To reset, delete `data/carrental.db` and run the seed script again. Set `CARRENTAL_DB_URL` to use another database file. Tests use a fresh in-memory database and never touch `data/carrental.db`.

**Check a saved result.** Read it back with `GET /rentals/{rental_number}` in `/docs` after **Authorize**, or open `data/carrental.db` with a SQLite viewer.

### Deployment on Railway

**Live (deployed 30.11):** **<https://car-rental-web-app-production-1a5178a8.up.railway.app>** — staff sign-in at `/login`, customer status at `/status`, API documentation at `/docs`. Passkeys through Pocket ID at <https://pocket-id-production-79903798.up.railway.app>. Local setup stays the reference for the assessment; Railway is the optional public deployment. Staff accounts on the live site are created by the team; ask us for a demo account or use the local setup.

| Service | Source | Volume | Public address |
|---|---|---|---|
| `car-rental-web-app` (this app) | This GitHub repository, branch `main`; start command in [`railpack.json`](railpack.json), Python version in [`.python-version`](.python-version) | `/data` (SQLite file) | `https://car-rental-web-app-production-1a5178a8.up.railway.app` |
| `pocket-id` | Official Docker image `ghcr.io/pocket-id/pocket-id:latest`, unchanged | `/app/data` (passkeys, Pocket ID users) | `https://pocket-id-production-79903798.up.railway.app` |

**Build and start.** Railway builds the app with Railpack: it installs [`requirements.txt`](requirements.txt) on Python 3.13 and starts the command from [`railpack.json`](railpack.json): `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Railpack cannot guess this command, because the app is `app/main.py`, not `main.py` in the project root. Railway sets `PORT`. In the dashboard (service → *Settings*): **Healthcheck Path** `/health`, one replica. Keep one replica: SQLite allows one writer, and the volume belongs to one instance.

**Variables of `car-rental-web-app`** (Railway → service → Variables; names as in [`.env.example`](.env.example), values never in the repository; secrets are *sealed*, so the dashboard no longer shows them):

| Variable | Value |
|---|---|
| `CARRENTAL_SECRET_KEY` | new random value, not the local one: `python3 -c "import secrets; print(secrets.token_urlsafe(48), end='')" \| pbcopy` (sealed) |
| `CARRENTAL_DB_URL` | `sqlite:////data/carrental.db` (four slashes: absolute path on the volume) |
| `CARRENTAL_COOKIE_SECURE` | `true` |
| `CARRENTAL_PUBLIC_URL` | `https://${{RAILWAY_PUBLIC_DOMAIN}}` (Railway fills in the service's own address) |
| `POCKETID_ISSUER` | `https://pocket-id-production-79903798.up.railway.app` (no slash at the end) |
| `POCKETID_CLIENT_ID`, `POCKETID_CLIENT_SECRET` | from the OIDC client in Pocket ID (secret sealed) |

**Variables of `pocket-id`:** `APP_URL=https://${{RAILWAY_PUBLIC_DOMAIN}}`, `TRUST_PROXY=true` (Railway's proxy terminates HTTPS), `PORT=1411`, and `ENCRYPTION_KEY` from `openssl rand -base64 32` (sealed). `APP_URL` and `ENCRYPTION_KEY` must never change: passkeys are bound to the address, and the key decrypts Pocket ID's data. Domain generated on port 1411.

**How it was set up, in this order**

1. **CityCar service:** *New Project → Deploy from GitHub repo*, attach a volume at `/data`, generate the domain, set the variables, deploy. The first build fails until `CARRENTAL_SECRET_KEY` is set; the app refuses to start without it.
2. **Data and first account** in the service's **Console** tab (a shell in the running container). The app's Python is in `/app/.venv`, not on the shell's path; check `echo $CARRENTAL_DB_URL` first, otherwise the data lands in the container instead of the volume:
   ```bash
   /app/.venv/bin/python scripts/seed.py
   /app/.venv/bin/python scripts/create_user.py admin admin --email <the admin's email in Pocket ID>
   ```
3. **Pocket ID service:** *+ Add → Docker Image* `ghcr.io/pocket-id/pocket-id:latest`, volume at `/app/data`, domain on port 1411, variables, deploy. Open `/setup` **at once** (the first visitor becomes Pocket ID's admin) and register the admin passkey with the same email as the CityCar account.
4. **OIDC client in Pocket ID** (*Administration → OIDC Clients → Add*): name `CityCar Rental`, *Confidential client*, callback `https://car-rental-web-app-production-1a5178a8.up.railway.app/auth/callback`; then *PKCE* on. Three things that blocked the first attempt:
   - *Access* starts as "selected user groups" with none selected, so nobody can sign in. We chose **All Users**: only people added to Pocket ID can sign in there at all, and CityCar still admits only emails that have a CityCar account.
   - Pocket ID shows the client secret **only once**, right after creating it. If it was not copied, add a new secret under *Credentials* and delete the old one.
   - A user's email starts as **unverified** (this Pocket ID sends no emails), and CityCar refuses unverified emails. An admin marks the email as verified under *Users → Edit*.
5. Put issuer, client ID and secret into CityCar's variables and deploy. The passkey button appears only when all three are set.
6. **Harden Pocket ID** (*Administration → Application Configuration*): switch off *Enable Self-Account Editing*, so nobody can change their own email to another staff member's (added 11.12 after the [security test](#security-and-access)). Open sign-ups stay off.

**Checked on the live site (30.11)**, following the hosting annex (09A, A8):

| Check | How | Result |
|---|---|---|
| **Open** | Start, status, login and `/docs` pages; `/health` | All `200`; `/health` answers `{"status":"ok"}` |
| **Complete** | Admin signs in with a password, then with a **passkey** through Pocket ID; status page with `R-104` and `Keller` | Both sign-ins land on CityCar as `admin`; status shows "Ready" |
| **Reject** | `/overview` without sign-in; `GET /rentals` without token; status page with `R-104` and the wrong last name; a password under 15 characters for a new account | Redirect to `/login` over https; `401`; "No rental matches…"; refused |
| **Retain** | Two new deployments (code change and settings change), then status page and admin sign-in again | R-104, R-105 and the admin account still there |
| **Security settings** | Response headers of `/` | Content-Security-Policy, `X-Frame-Options: DENY`, `nosniff`, `no-referrer`, `no-store`, and `Strict-Transport-Security` (HTTPS only) |
| **Passkey redirect** | `/login/passkey` | To Pocket ID's `/authorize` with the registered https callback, PKCE `S256`, `state` and `nonce` |

**What went wrong, and the fix.** A redeploy failed with *"No start command detected"*: Railway stopped reading the start command from `railway.json` (deprecated), and Railpack only guesses a FastAPI command for `main.py` in the project root. The visitors never noticed — Railway keeps the previous deployment running when a build fails — and the data on the volume was unaffected. Fix: the start command moved to [`railpack.json`](railpack.json), the health check path to the dashboard, and [`tests/test_deploy_config.py`](tests/test_deploy_config.py) keeps the start command in the repository.

**Known limits of this setup.** A copy of the SQLite file is not a backup: download it from the volume before larger changes. The Railway addresses are long and generated; a custom domain is optional. Pocket ID uses the `latest` image, so a redeploy may bring a new Pocket ID version.

### Record what you checked

#### API

**Demo steps (API)**

Open `http://localhost:8000/docs`, select **Authorize** and sign in with the `admin` account (since 30 November every route except `/health` needs a token), then use the Swagger UI to walk through the following cases. The same journey through the screens is under "Screens" below.

1. **Create a rental — 201 success.** `POST /rentals` → Try it out → paste the body below → Execute. Expect `201` with a new rental number.
```json
{
  "customer_id": 1,
  "car_id": 2,
  "pickup_date": "2026-10-20",
  "return_date": "2026-10-23",
  "pickup_time": "09:00"
}
```

2. **Duplicate booking — 409 conflict.** Same endpoint, same body → Execute again. Expect `409` because car 2 is already booked for that period.

3. **Yard queue — 200.** `GET /rentals` → Try it out → set `status` to `requested` → Execute. Expect only rentals with status `requested`, sorted by pickup time — this is Luca's yard queue.

4. **Free cars lookup — 200.** `GET /cars/available` → Try it out → `pickup_date: 2026-10-20`, `return_date: 2026-10-23` → Execute. Expect all cars except car 2, which is booked for that period.

5. **Invalid dates — 422.** Same endpoint → swap the dates (`pickup_date: 2026-10-23`, `return_date: 2026-10-20`) → Execute. Expect `422` because return is before pickup.

6. **Not found — 404.** `GET /rentals/{rental_number}` → Try it out → `rental_number: R-999` → Execute. Expect `404`.

7. **Run tests.** In the terminal: `pytest` — all tests should pass (257 on 11.12).

Checked on 9 November 2026 on a freshly seeded database, by sending the demo requests with `curl` and reading the stored rentals back through the API. All 63 tests passed the same day.

| Case | Request or input | Expected result | Observed result / remaining issue |
|---|---|---|---|
| Success | Demo step 1: `POST /rentals` | `201`, new rental saved as `requested` | `201` with `R-106`; `GET /rentals/R-106` returned the same rental; stored rentals went from 4 to 5 |
| Rejected operation | Demo step 2: the same request again | `409`, nothing saved | `409` "Car 2 is already rented in this period (rental R-106)"; still 5 rentals |
| Invalid input | `POST /rentals` with the return date before the pickup date | `422`, nothing saved | `422` "return_date must be after pickup_date"; still 5 rentals |
| Read | Demo steps 3 and 4: yard queue and free cars | Only requested rentals; car 2 not offered | Queue returned R-105 and R-106; free cars were 1, 3, 4 and 5 |
| Invalid dates | Demo step 5: swapped dates on `GET /cars/available` | `422` | `422` "return_date must be after pickup_date" |
| Not found | Demo step 6: `GET /rentals/R-999` | `404`, nothing changes | `404` "Rental R-999 not found"; rental count unchanged |

#### Screens

Setup as in "Run the current version", on a freshly seeded database, so the next rental number is `R-106`. Since 30 November the staff screens need a sign-in: repeat these checks as `admin` (or `marco` for New rental and Overview, `luca` for the Yard queue); the access checks themselves are listed under [Security and access](#security-and-access). Checked on 9 November 2026 by sending the same requests as the forms with `curl`, not by clicking in a browser. Saved data was read back through the API, so a success below means the rental was stored, not only that a message was shown.

| Case | Action or input | Expected result | Observed result / remaining issue |
|---|---|---|---|
| Success | **New rental:** name `Lena Graf`, licence `CH 9988776`, pickup `2026-11-16`, return `2026-11-18`, category Compact → *Find available cars* → choose VW Golf → *Create rental* | Confirmation page; new customer and a `requested` rental saved | "R-106 created for Lena Graf", status *Requested*; `GET /rentals/R-106` returned it with `customer_id` 5; rentals went from 4 to 5 |
| No duplicate | Refresh the confirmation page | Same page; the form is not sent again | Page loaded again; still 5 rentals |
| Invalid input | Same details with return `2026-11-15` → *Find available cars* | Message next to the dates; values kept; nothing saved | "Return date must be after pickup date."; values kept; still 5 rentals |
| Rejected operation | Open New rental in two tabs, search the same dates in both, then create the rental with the same car in each | Second tab explains the conflict and offers the free cars; nothing saved | "Car 1 is already rented in this period (rental R-106)"; the 2 other compact cars offered; still 5 rentals and 5 customers |
| Rejected operation | **New rental:** existing licence `CH 7654321` (Tom Meier) with the name `Anna Muster` → *Create rental*. Checked on its own freshly seeded database | Booking rejected; stored name not shown; values kept; nothing saved | "Licence CH 7654321 is registered to a different name. Check the name and the licence number."; values kept; rental and customer counts unchanged |
| Rejected operation | **Overview** while R-106 is *Requested*; then a direct `POST /overview/R-106/handover` | No *Hand over* button; the server rejects the direct request | No button; banner "Status cannot change from requested to handed_over"; status stayed `requested` |
| Customer view | `/status`, rental number `R-106`, last name of the customer | Customer-friendly status | "Being prepared", "We are bringing your car to the pickup area." |
| Success | **Yard queue:** open R-106 → *Mark ready* | Note; rental leaves the queue; status saved | "R-106 marked ready"; no longer in the queue; status `ready` |
| Customer view | *Refresh status* on that page | Shows the new status | "Ready", "Your car is waiting at the pickup area. Show your rental number at the desk." |
| Success | **Overview:** *Hand over* on R-106 | Note; status saved | "R-106 handed over"; status `handed_over` |
| Error | `/status`, rental number `R-999`, or `R-106` with another last name | Same message for both; no rental shown | "No rental matches this rental number and last name. Check your confirmation." |
| Persistence | Stop and restart the server, then `GET /rentals/R-106` | Rental still stored | `200`, status `handed_over` |
| Invalid input | A New rental request without the customer name, sent past the browser's check (30.11, [`tests/test_views.py`](tests/test_views.py)) | Message on the form; nothing saved | "Fill in: Customer name."; still 4 rentals. Empty status lookup and empty sign-in also show a message instead of a JSON `422` |

### API contract and architecture

**Architecture.** One FastAPI application serves the pages and the API. Inside it, the code is split into layers; outside it there are two other parts: the SQLite file and Pocket ID. Each arrow is a request; the label says what it carries.

```mermaid
flowchart LR
    nina["Customer phone<br/>Nina · no account"]
    staff["Staff browser<br/>Marco · desk, Luca · yard"]
    client["API client<br/>Swagger /docs, Postman"]

    subgraph app["CityCar app · one FastAPI process · Railway service car-rental-web-app"]
        direction TB
        pages["Pages<br/>routers/views.py + Jinja2 templates"]
        signin["Sign-in<br/>routers/auth.py"]
        api["JSON API<br/>routers/cars, customers, rentals"]
        access["Access checks<br/>auth.py · security.py"]
        services["Services · business rules<br/>services.py · accounts.py"]
        repos["Repositories<br/>repository.py · SQLAlchemy"]
        pages --> access
        api --> access
        access --> services
        signin --> services
        services --> repos
    end

    db[("SQLite file<br/>data/carrental.db<br/>Railway volume /data")]
    pocket["Pocket ID<br/>passkeys · OpenID Connect<br/>Railway service pocket-id"]

    nina -->|"public status page"| pages
    staff -->|"HTML forms, JWT cookie, CSRF token"| pages
    staff -->|"sign in"| signin
    staff -.->|"passkey, after redirect"| pocket
    client -->|"JSON, Bearer JWT"| api
    signin -->|"code + PKCE verifier, ID token"| pocket
    repos --> db
```

| Part | Where it runs | Responsibility |
|---|---|---|
| CityCar app | One process: `uvicorn` locally, the `car-rental-web-app` service on Railway | Pages, sign-in, API, access checks, business rules and data access. Layers divide the code, not the servers (lecture 09, slides 10–11) |
| SQLite file | On disk next to the app: `data/` locally, the `/data` volume on Railway | Cars, customers, rentals and staff accounts; survives restarts and redeploys |
| Pocket ID | A separate service: Docker locally (optional), the `pocket-id` service on Railway | Proves who a staff member is with a passkey. CityCar still decides what that person may do |

The pages and the API are two entry points to the same services and the same database, so a rule is enforced once, whichever way a request arrives. The pages call the services directly in the same process; they do not call the JSON API over HTTP.

**Layers**

| Layer | Module | Responsibility |
|---|---|---|
| Presentation | [`app/routers/`](app/routers/) | HTTP paths, status codes, request and response models; no rules |
| Validation | [`app/models.py`](app/models.py) | Pydantic models: field types, required fields, allowed values, return after pickup |
| Service | [`app/services.py`](app/services.py) | Business rules that need stored data: free car, unique plate and licence, status changes, delete protection |
| Persistence | [`app/repository.py`](app/repository.py), [`app/orm_models.py`](app/orm_models.py), [`app/database.py`](app/database.py) | SQLAlchemy repositories, table mappings and the engine; the only modules that know about the database |
| Wiring | [`app/dependencies.py`](app/dependencies.py) | Builds services and repositories with `Depends`; one session per request, committed on success and rolled back on error; tests swap the session here |
| Access | [`app/auth.py`](app/auth.py), [`app/security.py`](app/security.py), [`app/accounts.py`](app/accounts.py), [`app/oidc.py`](app/oidc.py) | Who is signed in, which role they have and whether it allows the action; checked before the route calls a service |

**Endpoints**

Every route except `/health` and `/auth/token` needs `Authorization: Bearer <token>`; *Permission* names what the role must have ([Security and access](#security-and-access)). Without a valid token the answer is `401`, without the permission `403`.

| Method and path | Purpose | Permission (roles) | Success | Errors |
|---|---|---|---|---|
| `POST /auth/token` | Exchange a staff username and password for a Bearer token | public | 200 | 401 wrong credentials, 422 |
| `GET /auth/me` | Who the token belongs to: username, role and permissions | any signed-in staff member | 200 | 401 |
| `GET /health` | Is the app running (Railway health check) | public | 200 | |
| `GET /cars` | List cars | `rentals:read` (desk, yard, admin) | 200 | |
| `GET /cars/available?pickup_date&return_date&category` | Free cars for a period; other categories when the chosen one is full | `rentals:read` (desk, yard, admin) | 200 | 422 |
| `GET /cars/{car_id}` | One car | `rentals:read` (desk, yard, admin) | 200 | 404 |
| `POST /cars` | Add a car | `admin:write` (admin) | 201 | 409 plate taken, 422 |
| `PUT /cars/{car_id}` | Replace a car | `admin:write` (admin) | 200 | 404, 409, 422 |
| `DELETE /cars/{car_id}` | Remove a car | `admin:write` (admin) | 204 | 404, 409 used by a rental |
| `GET /customers` | List customers | `customers:read` (desk, admin) | 200 | |
| `GET /customers/{customer_id}` | One customer | `customers:read` (desk, admin) | 200 | 404 |
| `POST /customers` | Add a customer | `admin:write` (admin) | 201 | 409 licence taken, 422 |
| `PUT /customers/{customer_id}` | Replace a customer | `admin:write` (admin) | 200 | 404, 409, 422 |
| `DELETE /customers/{customer_id}` | Remove a customer | `admin:write` (admin) | 204 | 404, 409 has rentals |
| `GET /rentals?status=requested` | List rentals, earliest pickup first; the filter gives Luca's yard queue | `rentals:read` (desk, yard, admin) | 200 | 422 |
| `GET /rentals/{rental_number}` | One rental | `rentals:read` (desk, yard, admin) | 200 | 404 |
| `POST /rentals` | Create a rental; always starts as `requested` | `rentals:create` (desk, admin) | 201 | 404 car or customer, 409 car taken, 422 |
| `PUT /rentals/{rental_number}` | Replace a rental, including its status | `admin:write` (admin) | 200 | 404, 409, 422 |
| `POST /rentals/{rental_number}/cancel` | Cancel a rental before handover (rule 10) | `rentals:cancel` (desk, admin) | 200 | 404, 409 handed over or already cancelled |
| `DELETE /rentals/{rental_number}` | Remove a rental; its number is not issued again | `admin:write` (admin) | 204 | 404 |

The full contract with request and response schemas is generated by FastAPI at `/docs` and `/openapi.json`, and committed as [`docs/openapi.json`](docs/openapi.json). [`tests/test_contract.py`](tests/test_contract.py) fails when the code and the committed file differ (operations, parameters, request bodies, status codes, model fields), so an API change is always a visible change to that file: after an intended change run `python scripts/export_openapi.py` and commit the file with it.

**Contract details.** Every operation has a fixed `operationId` (`listCars`, `createRental`, `issueToken`, …), so generated clients and Postman keep stable names. Every `201 Created` answer carries a `Location` header with the new resource's path (`/rentals/R-106`). Every documented 401, 403, 404, 409 and 429 answer has one shape, `ErrorOut` = `{"detail": "…"}`; malformed input (422) keeps FastAPI's field-by-field validation error, including the date check on `/cars/available`.

**Status codes.** 422 means the request itself is malformed (missing licence, unknown category, return before pickup, unknown field). 409 means the request is well formed but breaks a rule that depends on stored data (car already rented, plate or licence already registered, status change not allowed). 404 means an identifier in the path or body does not exist. A car or customer id below 1 in the path is invalid input (422), not "not found".

**Design decisions (Milestone 2)**

| Decision | Reason |
|---|---|
| JSON files behind a repository class | The coach asked for JSON first and an ORM later. Only `app/repository.py` knows about files, so the ORM step replaces one module and the providers in `dependencies.py`; routers, rules and tests stay the same. |
| **SQLAlchemy 2.0 over SQLModel for the ORM migration (Milestone 2 → SQLite)** | SQLModel merges the ORM class and the Pydantic model into one, which would have required rewriting `models.py`—the API contract that must remain stable before Milestone 3. SQLAlchemy 2.0 adds three separate ORM row classes (`CarRow`, `CustomerRow`, `RentalRow` in `app/orm_models.py`) and a session-based `app/database.py`; the existing Pydantic models, service layer, and all 36 tests are unchanged. The only files that changed are `app/repository.py` (swapped for SQLAlchemy sessions), `app/dependencies.py` (injects a `Session` instead of a data directory), and `app/services.py` (import and type-hint update only). Tests override `get_session` with an in-memory SQLite backed by `StaticPool` so every test still gets isolated, fresh data without touching the production database. |
| Rules in a service layer, not in routers | One place to read and test every rule, and the later workflow screens reuse the same checks instead of copying them. |
| Services raise domain errors; `main.py` maps them to 404 and 409 | The service layer does not depend on HTTP, which keeps it testable and reusable. |
| Availability is computed, never stored | Same reasoning as in the data model: a stored `available` flag could disagree with the rentals. |
| A car returned on a day can be picked up the same day | Periods overlap only if `a.pickup < b.return and b.pickup < a.return`. |
| Status changes: `requested -> ready -> handed_over`, plus `ready -> requested`, and `requested` or `ready` `-> cancelled` | Enforces rule 6 and gives Luca a way back when he marks the wrong rental ready (open question in section 3). Handed-over and cancelled rentals are final. |
| Cancelling keeps the rental with status `cancelled` instead of deleting it (Milestone 4) | The customer's status page can still say what happened, the number stays taken, and the history stays complete. Deleting remains an admin correction. |
| `POST /rentals` takes `customer_id`, not name and licence | Admin CRUD works on existing customers. Creating the customer together with the rental is done by `RentalService.book`, which the New rental screen uses. |
| Licence number is unique per customer | Answers the returning-customer question for now: one record per licence, reused across rentals. |
| A missing car or customer in the request body is 404 | The referenced resource does not exist; the request shape itself is valid, so 422 would mislead. |
| Rental numbers continue from the highest one ever issued (`R-105 -> R-106`) | Keeps the human-readable format from the design. A `counters` table remembers the last issued number, so the number of a deleted rental is never issued again and an old confirmation cannot point at someone else's rental (fixed in Milestone 4; before, deleting the newest rental freed its number). They stay guessable, so the status page also asks for the last name (rule 9). |
| Every database transaction starts with `BEGIN IMMEDIATE` ([`app/database.py`](app/database.py)) | Two bookings at the same moment would both read the highest rental number and insert the same one; only the first would be stored and the second would fail. Taking SQLite's write lock at the start of the transaction makes the second booking wait for the first and then get the next number. SQLite allows one writer at a time anyway, so the waiting is short for one rental desk. Verified by [`tests/test_concurrency.py`](tests/test_concurrency.py), which fails without this setting. |
| Unknown request fields are rejected | Catches typos like `pickupdate` as 422 instead of silently dropping them. |
| Each test gets a fresh in-memory database seeded from the example data | Tests never touch `data/carrental.db` and never depend on each other's order. |

### Security and access

**Protected actions and policy.** The role is stored in the `users` table and assigned with `scripts/create_user.py`; the browser never chooses it. **Staff accounts are created on the server with `scripts/create_user.py` (locally, or in the Railway Console), not through the web app, so no web request can create an account or an admin.** CityCar has only a few staff, so a one-minute step on the server is enough, and a stolen admin session cannot be used to add a new admin. The policy is one table in [`app/security.py`](app/security.py) (`ROLE_PERMISSIONS`):

| Role | Who | Permissions | Screens | API |
|---|---|---|---|---|
| Visitor | Nina, anyone | none | `/`, `/status`, `/login` | `/health` |
| `desk` | Marco | `rentals:read`, `rentals:create`, `rentals:handover`, `rentals:cancel`, `customers:read` | New rental, Overview, hand over, cancel | read cars, customers, rentals; `POST /rentals`; `POST /rentals/{n}/cancel` |
| `yard` | Luca | `rentals:read`, `rentals:prepare` | Yard queue, mark ready | read cars and rentals (no customer data) |
| `admin` | branch manager | all of the above and `admin:write` | all screens | everything, including create, change and delete of cars, customers and rentals |

**How a request is checked.** *identity → account and role → permission → service.* A denied request is stopped in a FastAPI dependency before the route body runs, so the service is never called and nothing is saved.

| Step | Pages | API |
|---|---|---|
| Sign in | Passkey through Pocket ID (`/login/passkey`) or password form (`POST /login`) | `POST /auth/token` with username and password (OAuth2 password form; the **Authorize** button in `/docs`) |
| Credential afterwards | The app's own signed JWT (HS256, 60 min) in an `HttpOnly`, `SameSite=Lax` cookie, `Secure` on Railway | The same JWT in `Authorization: Bearer <token>` |
| Token check | Token type `at+jwt`, signature, algorithm, issuer, audience, not-before, expiry ([`decode_access_token`](app/security.py)) | Same |
| Account and role | Read from the database on every request, so a changed role or a deleted account takes effect at once | Same |
| Too many wrong passwords | After 5 failures for one username within 60 s: `429` "Too many attempts" for 60 s, even with the right password ([`app/rate_limit.py`](app/rate_limit.py)) | `429` with `Retry-After: 60` on `/auth/token` (shares the count with the page) |
| No or invalid credential | Redirect to `/login?next=…` | `401` with `WWW-Authenticate: Bearer` |
| Missing permission | `403` page "Not allowed" | `403` |
| Form that changes data | Also needs the CSRF token the page put in the form (HMAC of the token id), otherwise `403` | Not needed: browsers do not attach a Bearer header by themselves |

**Passkeys with Pocket ID.** [Pocket ID](https://pocket-id.org) is a small self-hosted OpenID Connect provider that signs people in only with passkeys. CityCar uses the Authorization Code flow with PKCE (S256) through Authlib ([`app/oidc.py`](app/oidc.py)): Authlib checks the ID token's signature, issuer, audience, expiry and nonce; the app then looks up the local account with the same email ([`AccountService.principal_for_identity`](app/accounts.py)) and issues its own token. A person with a valid passkey but no CityCar account gets no access: Pocket ID decides *who* someone is, CityCar decides *what they may do* (lecture 08, slide 46). Pocket ID's own tokens are not stored.

To try it locally: start Pocket ID with [`docker-compose.pocketid.yml`](docker-compose.pocketid.yml), create an OIDC client with the callback URL `http://localhost:8000/auth/callback`, put its ID and secret into `.env`, and create the staff account with the same email, e.g. `python scripts/create_user.py pia yard --email pia@example.com --passkey-only`. Use `localhost`, not `127.0.0.1`, because passkeys are bound to the host name. Without Pocket ID settings the passkey button is hidden and password sign-in works as before.

**Response headers.** Every response carries ([`app/headers.py`](app/headers.py)): a Content-Security-Policy that allows **no scripts** (the pages use none) and styles and fonts only from this site, Bootstrap's CDN and Google Fonts; `frame-ancestors 'none'` and `X-Frame-Options: DENY` against clickjacking; `X-Content-Type-Options: nosniff`; `Referrer-Policy: no-referrer`; and `Cache-Control: no-store`, so staff pages and the token answer are not kept in a browser or proxy cache. Static CSS may be cached. Swagger UI at `/docs` runs scripts and therefore gets only the frame rule. With `CARRENTAL_COOKIE_SECURE=true` (Railway) browsers are also told to keep using HTTPS (`Strict-Transport-Security`). Checked in Chrome on 30.11: login, status and `/docs` render with no policy errors in the console; signed in as desk, yard and admin, the full workflow (create R-106, mark it ready, hand it over) works with the policy active; after sign-out the Back button shows the login page, not a cached staff page; after 5 wrong passwords the right one is refused with "Too many attempts".

**Passwords and tokens.** Passwords need 15–128 characters (NIST SP 800-63B rev. 4 for password-only sign-in; same bound as the course's Station Bar example). Tokens carry the header `typ: at+jwt` and the claims `sub`, `iss`, `aud`, `iat`, `nbf`, `exp`, `jti`; a token without one of them, of another type, or not yet valid is rejected.

**Secrets.** All secrets come from environment variables ([`.env.example`](.env.example) lists the names, `.env` is git-ignored; on Railway they are service variables). Passwords are hashed with Argon2 (`pwdlib`) and checked with `verify()`. An unknown username takes as long to reject as a wrong password. Sign-in events are logged without passwords or tokens.

**Other controls.** Database access goes through SQLAlchemy expressions with bound parameters; no SQL is built from input. After sign-in the app only redirects to its own paths (`safe_next`), never to another site. There is no CORS configuration because the pages and the API share one origin. Railway deploys every change on `main`, so `main` is protected by a GitHub ruleset (11.12): it cannot be deleted or force-pushed, every change needs a pull request, and the `pytest` check from GitHub Actions must pass before a merge.

**Reproducible checks.** [`tests/test_auth.py`](tests/test_auth.py) and [`tests/test_accounts.py`](tests/test_accounts.py), run with `pytest`. Every rejected case also checks that the stored data is unchanged.

| Case | Request | Expected | Observed |
|---|---|---|---|
| Permitted | Marco hands over R-104 on the Overview | Status `handed_over` | Passes |
| Missing credential | Visitor opens `/queue`; API call without token | Redirect to `/login`; `401` | Passes |
| Denied, page | Luca opens `/new-rental` or posts *Hand over* | `403`, R-104 still `ready` | Passes |
| Denied, API | Marco `POST /cars`; Luca `DELETE /rentals/R-105`; Luca `GET /customers` | `403`, nothing changed | Passes |
| Cancel | Marco cancels R-105 (screen and API); Luca tries the same; anyone cancels the handed-over R-101; forged CSRF token | `cancelled` and car 2 bookable again / `403` / `409` / `403`, nothing changed | Passes ([`tests/test_cancel.py`](tests/test_cancel.py)) |
| Forged form | Marco posts *Hand over* without, with a wrong, or with another user's CSRF token | `403`, nothing changed | Passes |
| Bad token | Malformed, expired, signed with another key, for a deleted account, wrong `typ`, no `nbf` or not yet valid | `401` | Passes |
| Guessing passwords | 5 wrong passwords for `marco`, then the right one on the page and on `/auth/token` | `429`, no cookie, `Retry-After: 60`; other usernames unaffected; count reset after a successful sign-in | Passes ([`tests/test_hardening.py`](tests/test_hardening.py)) |
| Guessing on the status page | 5 wrong last names for `R-104`, or 5 rental numbers tried with `Keller`, then the right pair | `429` "Too many attempts", no rental details, even for the right pair; other rentals unaffected; open again after 15 minutes | Passes ([`tests/test_status_page.py`](tests/test_status_page.py)) |
| Oversized input on the status page | A rental number over 20 or a last name over 80 characters (up to 900 KB) | `400` "one of them is too long", nothing looked up and nothing counted | Passes ([`tests/test_status_page.py`](tests/test_status_page.py)) |
| Passkey | Pocket ID confirms an email with / without a CityCar account, or reports an error | signed in as that role / `403` / message, no cookie | Passes, with Pocket ID replaced by a stand-in in the tests |

Also checked by hand against a running server (30.11): visitor redirect, `401` without token, Luca allowed on `/queue` and denied on `/new-rental`, *Mark ready* rejected without CSRF token and accepted with it, Marco's token reads rentals but `POST /cars` is `403`, no password in the log. The passkey flow against the live Pocket ID was checked on Railway on 30.11 (see [Deployment on Railway](#deployment-on-railway)).

**Security test before submission (11.12).** Because the repository is public, we checked it once more as an outsider would, without changing anything on the live site and without guessing passwords:

| Area | How | Result |
|---|---|---|
| Secrets | All 80 commits searched for keys, tokens, passwords, `.env`, database and key files | None; only the fake key the tests use |
| Dependencies | `pip-audit` on [`requirements-lock.txt`](requirements-lock.txt) and on today's [`requirements.txt`](requirements.txt) ranges | No known vulnerabilities |
| Code | `bandit` on `app/` and `scripts/`; review of sign-in, tokens, CSRF and queries | No issues (one false alarm: the token type name `at+jwt`) |
| Attacks on a local copy | Every route without sign-in; unsigned, wrongly signed and malformed tokens; 9 open-redirect tricks on `?next=`; script payloads in forms and addresses | All refused or escaped |
| Live site | Headers, TLS, HTTP to HTTPS, hidden files (`.env`, `.git`, database), path tricks on `/static/`, HTTP methods, CORS, cookie flags | All as intended; TLS 1.0 and 1.1 refused |
| Pocket ID | Setup page, public configuration | Setup closed, open sign-ups off, self-account editing off |

One finding was fixed: the status page fields had no length limit on the server, and every failed lookup kept the number and name in memory for the attempt count, so about 1000 requests of 900 KB could hold around 450 MB and stop the app. Input over the form's own limits (20 and 80 characters) is now refused before it is counted. In Pocket ID, *Enable Self-Account Editing* was switched off (11.12, Application Configuration), so staff cannot change their own email address there: CityCar matches staff by their verified email, and staff do not need to change it themselves. Its public configuration now shows `allowOwnAccountEdit: false`.

### Search engine optimisation

Added after the coaching on 7.12. The **login page** (`/login`) is the public entry point for staff, so it is set up to be found and to look right when shared; staff screens and personal status pages stay out of search engines (`noindex`).

| What | Where | Why |
|---|---|---|
| Title and heading with brand and purpose: "Staff sign in — CityCar Rental", `<h1>` "CityCar Rental staff sign in" | [`login.html`](app/templates/login.html) | The title is the link text in search results; the heading tells crawlers what the page is about |
| `description` and `keywords` meta tags (CityCar Rental, car rental, staff login, passkey, service desk, yard queue …) | [`login.html`](app/templates/login.html) | The description is the snippet under the result |
| `robots: index, follow` and a canonical link without `?next=` | [`login.html`](app/templates/login.html), `absolute_url` in [`app/templating.py`](app/templating.py) | Every redirect to `/login?next=/queue` etc. counts as the same page, not as many duplicates. Uses `CARRENTAL_PUBLIC_URL` on Railway so the address is `https` |
| Open Graph and Twitter card tags (title, description, address, 512 × 512 PNG logo with size and alt text) | [`login.html`](app/templates/login.html) | A link pasted into a chat app shows a preview card |
| Structured data (schema.org `WebPage` with `Organization` publisher and PNG logo) as JSON-LD | [`login.html`](app/templates/login.html) | Search engines read the page type and the brand directly. It is a data block, not a script, so the no-scripts Content-Security-Policy still holds |
| `/robots.txt` allows `/`, `/login`, `/status` and disallows staff screens, `/status/R-…`, the API and `/docs`; `/sitemap.xml` lists the three public pages | [`app/routers/seo.py`](app/routers/seo.py) | Crawlers find the public pages and skip the private ones |
| Logo as SVG ([`logo.svg`](app/static/img/logo.svg)) on the login page with alt text, in the top bar and as favicon on every page, and at the top of this README; as 512 × 512 PNG ([`logo.png`](app/static/img/logo.png), made with `rsvg-convert -w 512 -h 512 logo.svg -o logo.png`) for preview cards, structured data and the iPhone home-screen icon | [`base.html`](app/templates/base.html), [`base_phone.html`](app/templates/base_phone.html) | Brand recognition in the browser tab, search results and on GitHub |

Checked by [`tests/test_seo.py`](tests/test_seo.py) (23 tests). The PNG is used wherever SVG is not reliably supported (many social networks and schema.org logos need a bitmap); the SVG stays the source, so after changing it the PNG is regenerated with the command above.

### Known limitations

- Signing out deletes the cookie, but a token that was copied stays valid until it expires (60 minutes); there is no server-side revocation list. Changing the role or deleting the account takes effect at once.
- Because the failed-sign-in limit counts per username, someone who knows a staff username can block that person's password sign-in for one minute with five wrong passwords. Passkey sign-in is not affected.
- The failed-sign-in limit is kept in memory in one process: it resets when the app restarts and would need a shared store with several instances. It counts per username, so someone trying one password against many usernames is not slowed down. Railway runs one instance.
- The sign-in form itself carries no CSRF token; a forged sign-in could only sign someone into an account the attacker already knows the password for.
- The passkey sign-in is tested automatically with a stand-in for Pocket ID and was checked by hand against the live Pocket ID on Railway (30.11). The local [`docker-compose.pocketid.yml`](docker-compose.pocketid.yml) has not been run.
- Passkey-only staff cannot get an API token; the API uses password accounts.
- The customer status page needs the rental number and the last name (rule 9). Failed lookups are limited: after 5 within 15 minutes for the same rental number or the same last name, that number or name is refused for the rest of the window ([`app/routers/views.py`](app/routers/views.py)). The count is kept per number and per name, not per visitor, because behind Railway's proxy the visitor's IP address is not reliable. So someone who varies both the number and the name is not slowed down, though each wrong pair is still just a guess; and someone who knows a customer's name or number can block that customer's lookups for 15 minutes (the desk can still tell them the status). Like the sign-in limit, the counts are kept in memory. To bound that memory, the limiter tracks at most 1000 numbers and names and forgets the oldest one when it is full ([`app/rate_limit.py`](app/rate_limit.py)). Each failed lookup adds a number and a name, so about 500 lookups with made-up pairs push a customer's count out, and the guessing can start again. This only slows guessing down rather than stopping it; forgetting counts when their window ends, instead of the oldest one, would close the gap. The same applies to the sign-in limit. The page shows only the car and dates, never the licence.
- Pickup dates in the past are accepted. The example data and the API tests use past dates, so a rule needs a decision on how to keep them.
- A real name change or a different spelling is rejected on the New rental screen until the customer record is corrected with `PUT /customers/{customer_id}` (rule 8). Marco has no screen for that yet.
- A cancelled rental is final and cannot be reopened (rule 10); if the customer changes their mind, Marco books a new rental, which gets a new number.

## 3. Project management

### Decisions, open questions and next steps

| Question / decision | Current position | Next step / person |
|---|---|---|
| How does Marco handle a returning customer? | **Decided:** the licence number is unique, so one customer record is reused across rentals, including on the New rental screen. A booking whose name does not match the stored licence is rejected (rule 8), so a mistyped licence cannot book under another customer. The screen has no customer search | Ask at the Milestone 3 coaching whether rejecting is the right rule and whether a customer lookup is needed |
| Can anyone who guesses a rental number see a stranger's rental? | **Decided at the coaching on 16.11:** the status page also asks for the last name (rule 9) | Done |
| What if Marco picks the wrong car after submitting? | The admin API can correct a rental with `PUT`; Marco's own screen still has no editing in version 1 | Decide whether Marco gets a correction screen |
| What if the car is damaged or not at its spot? | Out of scope for version 1; Luca tells Marco directly | Revisit when the three workflows are implemented |
| May Marco book across categories when one is full? | `GET /cars/available` offers free cars from other categories; the API accepts any free car. Whether a price rule applies is open | Ask the lecturer / treat as a business decision |
| In which order does Luca work the queue? | **Decided:** by pickup time, earliest first | Done |
| Where does Marco see which cars are ready? | **Decided:** the Overview screen, which also carries the hand-over action | Done |
| What does the customer see while the car is being fetched? | **Decided:** "Being prepared" with a Refresh button; the stored status stays `requested` | Done |
| Does a rental ever hold more than one car? | **Decided:** one car and one customer per rental in version 1 | Done |
| Should admins create staff accounts in the web app? | **Decided (30.11):** no; accounts are created on the server with `scripts/create_user.py`. A web screen would add the most dangerous action (creating an admin) to the web app for a handful of accounts | Revisit if there are many staff; then invite by email and let the person sign in with a passkey, so no password is set or shown in the browser |

### Progress and questions for coaching

- **Changed since Milestone 2:** storage moved to SQLite, Jinja2 screens were added for all three workflows, errors are shown on the page, simultaneous bookings get distinct rental numbers, a booking whose name does not match the stored licence is rejected, and 27 tests were added (26 for the screens, 1 for concurrency).
- **Working now:** all three workflows connected end to end, with data kept across a restart; the API can be demonstrated independently of the screens.
- **Open issue (at the time):** anyone who guesses a rental number can read that rental's status, because the numbers are sequential and there is no login yet. *Resolved after the coaching: the status page also asks for the last name (rule 9), and staff screens need a sign-in.*
- **Questions:** (1) We reject a booking when the name does not match the stored licence, so a real name change has to go through the API. Is that the right rule, or should Marco be able to confirm or correct the name? (2) Is the rental number alone enough for the customer status page, or should we also require the last name?
- **Next step:** Fabian and Samson click through the screen checks under "Record what you checked" in a browser before the coaching and record any difference. After the coaching, they record the agreed corrections here and identify the operations that need access protection.

**Outcome of the coaching on 16.11 (Devid Montecchiari)**

- The project is ahead of the timeline.
- Question (2): the status page should ask for the last name as well as the rental number. **Done:** rule 9, [`tests/test_status_page.py`](tests/test_status_page.py).
- The deployment platform was discussed briefly. We deploy on Railway; local setup remains the reference for evaluation.
- Operations that need access protection, identified afterwards: every staff screen and every API route except `POST /auth/token` and `/health`; see the permission column in the endpoint table and [Security and access](#security-and-access).

**Outcome of the coaching on 7.12**

- **Search engine optimisation** of the login page, with a logo on the README, as an extra for a top grade. **Done:** [Search engine optimisation](#search-engine-optimisation).
- **Rework the README.** **Done:** contents list at the top, current stage and milestone status brought up to date, consistent names for the Railway service, complete references, broken section links fixed, and the use of AI tools throughout the project declared ([References and acknowledgements](#4-references-and-acknowledgements)).
- **Presentation video:** not recorded yet; planned for Wednesday 16.12.

**Questions for the coaching on 7.12** — all seven were discussed at the coaching.

- **Team size:** we are two, not the expected four. Is that accepted, and does it change what you expect from the scope?
- **Contributions:** is the responsibilities table detailed enough to judge individual contributions?
- **Recording:** where should it be uploaded, is a link in this README enough, and must both of us speak?
- **Submission:** the exact date and time, and is the `main` branch enough or do you want a tagged release?
- **Past pickup dates:** they are accepted because the example data uses them. Should we add a rule, or is documenting it enough?
- **Cancel instead of delete:** the desk cancels and keeps the rental; only the admin deletes (rule 10). Is that a sensible business rule?
- **Evaluation access:** is the local setup with password accounts enough, or do you want a demo account on the live Railway site?

### Milestone progress

| Milestone | Available evidence | Status / next step |
|---|---|---|
| 1 — Design draft | Three workflows with alternatives ([`docs/exercise1-workflows.docx`](docs/exercise1-workflows.docx)), sketches for all three plus shared navigation, embedded as images in section 2 ([`docs/sketches/`](docs/sketches/)), a 17-page clickable prototype, [published live](https://fab132.github.io/car-rental-web-app/prototype/) ([`docs/prototype/`](docs/prototype/)), consistent example JSON ([`data/examples/`](data/examples/)) and the proposed operations above | Complete. After coaching (05.10, Devid Montecchiari): no design changes required. Agreed implementation roadmap: (1) first admin perspective with CRUD operations, e.g. JSON-based db; (2) then move to in-memory/ORM; (3) then add the other blocks based on class. Milestone 2 implements step 1. |
| 2 — Contract and available implementation | Admin CRUD API for cars, customers and rentals, now backed by SQLite via SQLAlchemy 2.0 ([`app/`](app/)), business rules in a service layer, 36 pytest tests ([`tests/`](tests/)), seed script ([`scripts/seed.py`](scripts/seed.py)), generated OpenAPI at `/docs` | M2 complete (JSON → SQLite, coaching 26.10). API contract and all tests unchanged. Milestone 3 builds on this API and service layer. |
| 3 — Integration (workflow screens) | Jinja2 templates for all three workflows ([`app/templates/`](app/templates/)), HTML routes in [`app/routers/views.py`](app/routers/views.py), CityCar CSS served as static files; customer status page with phone layout; 26 screen tests ([`tests/test_views.py`](tests/test_views.py)) | Complete. Coaching 16.11: ahead of the timeline; status page to ask for the last name as well (done, rule 9); deployment platform discussed briefly. Operations needing access protection identified and protected in Milestone 4. |
| 4 — Submission readiness | Sign-in with passkeys (Pocket ID) or password, app-issued JWT, role permissions on every staff screen and API route, CSRF tokens on forms ([`app/auth.py`](app/auth.py), [`app/security.py`](app/security.py)); 60 access tests; data model, status and architecture diagrams; GitHub Actions test run on every push; `GET /auth/me`; staff screens checked at phone width (390 px: everything fits, the menu wraps to two lines); hardening after comparing with the course's Station Bar example (failed-sign-in limit, security headers, stricter tokens, 15-character passwords); committed OpenAPI contract with a drift test, `Location` headers, operation ids, one error shape; pinned [`requirements-lock.txt`](requirements-lock.txt); Railway configuration ([`railpack.json`](railpack.json)) and [deployment steps](#deployment-on-railway); after review (30.11, PRs #3 to #5): passkey sign-in requires a verified email, attempt limit on the customer status page, cancelling a rental (rule 10) and rental numbers never reused; after the coaching on 7.12: [search engine optimisation](#search-engine-optimisation) of the login page and a logo; screenshots of the running app; security test with one fix; 257 tests | In progress towards submission. Done since: Railway deployment with Pocket ID checked end to end (30.11), coaching outcome of 16.11 recorded in the Milestone 3 row, fresh-clone setup reproduced from this README (01.12), coaching on 7.12 held and its extras done (search engine optimisation, logo). Next: record the presentation video (planned for 16.12) and link it here |

Contributions are described per person in the responsibilities table and in the decisions above; commit counts are not a measure of individual effort.

## 4. References and acknowledgements

- **draw.io / diagrams.net** — screen sketches and navigation map (`docs/sketches/`).
- **Bootstrap Studio** with **Bootstrap 5** — the clickable prototype in `docs/prototype/`, published with **GitHub Pages** from the `docs/` folder. The generated CSS was kept as exported; only content and screen states are ours.
- **Inter** (with a system sans-serif fallback) — typeface used in the sketches and prototype.
- **FastAPI** — the backend framework since Milestone 2, following the HS26 Python/FastAPI teaching path.
- **Uvicorn**, **Jinja2**, **SQLAlchemy 2.0**, **SQLite** and **pytest** — application server, templates, persistence and tests; versions in [`requirements.txt`](requirements.txt).
- **[Pocket ID](https://pocket-id.org)** — self-hosted OpenID Connect provider for passkey sign-in, used unchanged as a separate service.
- **Authlib** (OpenID Connect with PKCE), **PyJWT** (signing the app's tokens) and **pwdlib** with Argon2 (password hashes) — see [Security and access](#security-and-access).
- **[Railway](https://railway.com)** with Railpack — hosting of the app and Pocket ID; **GitHub Actions** — test run on every push.
- **[schema.org](https://schema.org)**, the **[Open Graph protocol](https://ogp.me)** and the **[Sitemaps protocol](https://www.sitemaps.org)** — formats used for [search engine optimisation](#search-engine-optimisation); **rsvg-convert** (librsvg) made the PNG logo from the SVG.
- Course material: exercise 1 (workflow tables), exercise 2 (sketches) and exercise 3 (clickable prototype) from the design sessions. The bar-ordering scenario used in class was replaced with our own car-rental scenario; we kept its structure of a workflow table with numbered alternatives.
- Template lineage: the earlier [Pizzeria Reference Project](https://github.com/FHNW-INT/Pizzeria_Reference_Project) organised documentation around analysis, design, implementation, execution and project management. This README follows the HS26 template that updates that structure; the Pizzeria project's Java/Spring and hosted Budibase instructions do not apply here.

**Use of AI tools.** We used **[Claude Code](https://claude.com/claude-code)** (Anthropic), an AI coding assistant in the terminal, throughout the whole project, from Milestone 1 to submission: for the application code, the tests, the documentation in this README and the supporting files. The most recent example is the work after the coaching on 7.12: the search engine optimisation of the login page ([`app/routers/seo.py`](app/routers/seo.py), [`app/templates/login.html`](app/templates/login.html)), the logo ([`logo.svg`](app/static/img/logo.svg), [`logo.png`](app/static/img/logo.png)), the tests in [`tests/test_seo.py`](tests/test_seo.py) and the rework of this README. We directed the work, reviewed the changes before merging them and ran the full test suite, which also runs on every push. We are responsible for all content in this repository and can explain every part of it.

No credentials or personal data are stored in this repository; all names, licence numbers and plates in the example data are invented.

