# LunchLine — product definition

**What it is.** LunchLine lets students and staff pre-order lunch from the university
canteen and collect it at a pickup time they choose, instead of queueing during the
short break between classes. The canteen sees how many meals each pickup slot needs
and cooks to that number.

**Who uses it.**
- *Students and staff* — look at today's menu, order a meal for a pickup slot, check the order.
- *Canteen staff* — use the orders per slot to plan portions (read from the same table;
  a staff screen is out of scope for this project).

**Core entities.**

| Entity | What it holds | Where it lives |
|---|---|---|
| Menu item | Name of a dish on today's menu | Configuration (`MENU_ITEMS`) |
| Pickup slot | A 15-minute collection time, with a kitchen capacity | Configuration (`PICKUP_SLOTS`, `SLOT_CAPACITY`) |
| Student | Student ID that places the order | Field on the order |
| Order | Student, dish, slot, status, time placed | PostgreSQL table `orders` |

**What breaks if it is down for an hour.** Almost every order is placed between 11:30
and 13:30, so an hour-long outage is not "an hour out of 24" — it is most of the
day's business. Students who planned to collect at 12:30 go back to a 20-minute queue
and many skip lunch because the break is only 15–20 minutes. The kitchen loses its
portion forecast, so it either over-cooks (food waste) or runs out. Orders already
taken cannot be looked up at the counter, so staff cannot tell who has paid for what.
This is why the service runs as several instances behind a load balancer in two
availability zones: losing one server must not stop lunch.

**What is implemented (deliberately small).**
1. `GET /api/menu` — today's menu and pickup slots.
2. `POST /api/orders` — place an order; rejected with 409 if the slot is full,
   422 if the dish or slot does not exist.
3. `GET /api/orders/{id}` — look an order up (what the counter does at pickup).

Plus `GET /healthz` (process alive) and `GET /readyz` (database reachable) for the
load balancer and Kubernetes probes. Payments, login and a staff UI are out of scope.

**Origin.** Written from scratch for this course; no code is reused from another course.
