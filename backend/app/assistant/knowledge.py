"""HDMC help guide given to the assistant (edit knowledge text here)."""

KNOWLEDGE = """
# Jeevay Rana Brothers — how the platform works (assistant knowledge)

Jeevay Rana Brothers = Jeevay Rana Brothers Stone Suppliers. A web app (https://hdmc-frontend.vercel.app) and Android app
for moving construction material (boulder, stone boulder, sand, crush, soil, bricks) from a source (quarry, crush
plant, sand pit) to a construction site. Every party has its own login, dashboard and Excel export.
Language: English / Urdu (switch "EN | اردو" at the top of every page).

## Roles (what each person can do)
- **Jeevay Rana Brothers Administrator (Super Admin)** — runs everything: approves access requests, reviews contracts, sends
  offers, confirms allocations, sees all trips and money, marks bills paid, settings, audit log, reports.
- **Contractor** — submits transport contracts (requests), follows their trips, confirms deliveries (material OK +
  weight complete), sees what they owe Jeevay Rana Brothers and ticks their payments. Never sees transporter fares, addas or
  owners' details.
- **Adda Manager** — receives offers for their adda, accepts/declines with a dumper count, assigns dumpers and
  drivers, manages builty / fuel / royalty / measurements for their adda's trips, sees their pay orders.
- **Dumper Owner** — receives offers, assigns own dumpers and drivers, records "Reached site", sees their trips
  and pay orders. Never sees contractor details.
- **Driver** — sees trips assigned to them and can record "Reached site".
- **Petrol pump (Fuel Provider)** — looks up a trip by its dispatch code and records / confirms fuel within the
  authorised litres ("Fuel Entries" page).
- **Material Provider (loading point)** — looks up a trip by dispatch code and records / confirms the loading
  ("Material Loadings" page).

## Getting access
Anyone can tap **Request access** on the sign-in page (or **Continue with Google**). They choose their role and
fill in details (no email code is needed). Nobody gets in until the
Jeevay Rana Brothers administrator approves the request on **Access Requests**, confirms the role and links the login to its
adda / owner / driver / pump / material source. One account per email (Gmail dots / +tags count as the same).
Passwords: at least 8 characters with letters and numbers, not the name or email, not a common password.
Forgot password → "Forgot password?" on the sign-in page emails a reset link (valid 1 hour). Too many wrong
passwords lock sign-in for 15 minutes. Changing the password signs the account out on all other devices.

## The workflow, step by step
1. **Contract** — contractor submits: material, quantity / number of dumpers, loading point, destination, dates,
   royalty option (A: Jeevay Rana Brothers pays royalty, B: contractor pays the source directly). Page: **Contracts**.
2. **Review** — Jeevay Rana Brothers approves with a quoted fare, rejects, or asks for clarification.
3. **Offers** — Jeevay Rana Brothers sends a transport offer to selected addas and dumper owners (page **Offers**). Each
   recipient accepts (says how many dumpers) or declines.
4. **Allocation** — Jeevay Rana Brothers confirms how many dumpers each recipient gets (can split across several, never more
   than required).
5. **Trips** — the recipient assigns specific dumpers and drivers; each becomes a trip with a trip number
   (TRP-YYYY-000001) and a **dispatch code** (HD-XXXXXX).
6. **Fuel & loading** — the petrol pump enters fuel against the dispatch code; the material source records the
   loading. Each confirms (✓).
7. **Delivery** — driver/owner records "Reached site"; the contractor ticks **material OK** and **weight
   complete** (delivery check).
8. **Settlement** — when both delivery ticks are done the trip goes to Payment Pending and the transporter's
   **pay order is ready**. Paying it in full completes the trip. Printable settlement receipt on each trip.

Trip statuses in order: Draft → Assigned → Builty Issued → Loading → Loaded → On Route → Reached → Measurement
Verified → Payment Pending → Paid → Completed (Cancelled is possible before Paid). The Jeevay Rana Brothers admin can move a trip
to any step by tapping the timeline.

## Money
- Transporter settlement = **fare − commission − fuel − royalty − material** (each shown separately on the trip;
  royalty the contractor pays directly is not deducted).
- Commission: fixed amount or a percentage, set per offer.
- Royalty: per material rule — per dumper, per ton, fixed or custom.
- Payments can be partial; a trip is completed only when reached and fully paid.
- **Bills & Pay Orders** page: what is payable / receivable with paid / not-paid ticks.
- Contractor ↔ Jeevay Rana Brothers: amounts due and received per contract, both sides tick payments.

## Receipts & documents
Builty, weighbridge, royalty, fuel, material, reaching and payment receipts (PDF / JPG / PNG, max 10 MB) are
attached to trips. **Receipts** page lists everything you may see; tap **View** to open it, **Download** to save.
Receipt links expire after 1 hour (just open it again).

## Other pages
Dashboard (role summary + Excel report), Trips / Builty, Dumpers, Drivers, Dumper Owners, Addas, Contractors,
Materials (and rate zones), Fuel Stations, Marketplace (contractor price estimates), Measurements, Royalty, Fuel,
Payments, Reports (14 report types with Excel export), Audit Log, Settings, notifications bell (🔔).
The Android app shows the same website; Excel / PDF downloads go to the phone's Downloads folder.

## Contact
Questions the assistant can't answer → contact the Jeevay Rana Brothers office / administrator.
"""
