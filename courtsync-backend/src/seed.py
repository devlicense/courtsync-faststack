"""Populate the database with demo data.

Matches `merstack/courtsync-backend/src/seed.js` — same user/venue/court
counts, same credentials, same test data shape. Run with:

    python -m src.seed
"""

import asyncio
import random
from datetime import date, datetime, timedelta

from src.config.db import init_db, close_db
from src.models import (
    Booking,
    Court,
    Holiday,
    MockEmail,
    Notification,
    Payment,
    Review,
    Slot,
    SplitPayment,
    User,
    Venue,
)
from src.models.split_payment import SplitPaymentParticipant
from src.models.venue import VenueAddress, VenueLocation, VenueOperatingHours


# ─── Reference data ─────────────────────────────────────────

CITIES = [
    {"city": "Mumbai", "state": "Maharashtra", "coords": [72.8777, 19.0760]},
    {"city": "Bangalore", "state": "Karnataka", "coords": [77.5946, 12.9716]},
    {"city": "Delhi", "state": "Delhi", "coords": [77.1025, 28.7041]},
]

VENUE_NAMES = [
    "Shuttle Zone", "SmashPoint Arena", "NetPlay Sports", "CourtKings Hub",
    "Feather & Racket Club", "Ace Badminton Center", "Rally Point",
    "DriveShuttle Sports", "TopSpin Arena", "BirdieNest Courts",
]

AMENITIES = [
    "parking", "washroom", "cafeteria", "wifi", "water", "first_aid",
    "coaching", "equipment_rental", "changing_room", "locker", "lighting",
    "air_conditioning",
]

FIRST_NAMES = [
    "Arjun", "Priya", "Rahul", "Sneha", "Vikram", "Anjali", "Rohan", "Meera",
    "Karan", "Divya", "Aditya", "Neha", "Siddharth", "Pooja", "Varun",
    "Shreya", "Nikhil", "Riya", "Akash", "Ishita", "Gaurav", "Kavya",
    "Mohit", "Tanvi", "Harsh", "Ananya", "Jay", "Simran", "Dev", "Nisha",
    "Raj", "Komal", "Aman", "Sakshi", "Kunal", "Megha", "Sahil", "Tanya",
    "Vivek", "Bhavna", "Omar", "Fatima", "Kabir", "Zara", "Rishi", "Aisha",
    "Manav", "Kiara", "Yash", "Diya",
]

LAST_NAMES = [
    "Sharma", "Patel", "Kumar", "Singh", "Reddy", "Gupta", "Nair", "Joshi",
    "Verma", "Iyer", "Das", "Bhat", "Rao", "Mehta", "Chatterjee", "Pillai",
    "Malhotra", "Banerjee", "Desai", "Mukherjee",
]

REVIEW_COMMENTS = [
    "Great courts and facilities! Will definitely come back.",
    "Clean and well-maintained. Staff was friendly.",
    "Good lighting for evening games. Parking could be better.",
    "Excellent synthetic courts. Perfect for serious players.",
    "Affordable prices for the quality offered.",
    "The cafeteria has great snacks. Courts are top-notch.",
    "Been playing here for months. Consistently good experience.",
    "Air conditioning makes a huge difference. Love it!",
    "Could use better equipment rental options.",
    "Best badminton venue in the city. Highly recommend!",
    "Washrooms need improvement but courts are fantastic.",
    "Coaching facility is a great addition.",
    "Weekday mornings are the best time to play here.",
    "Surface quality is excellent. No complaints.",
    "Friendly community of players. Good vibes overall.",
    "Location is convenient. Easy to reach by metro.",
    "Booking process was smooth. No hiccups at all.",
    "Courts were a bit crowded on weekends but manageable.",
    "Love the new equipment rental service they added!",
    "Would give 6 stars if I could. Absolutely brilliant.",
]

VENUE_DESCRIPTIONS = [
    "Premium badminton facility with state-of-the-art courts and "
    "professional-grade surfaces. Perfect for both casual rallies and "
    "competitive matches. Our expert coaching staff helps players of all "
    "levels improve their game.",
    "Modern indoor courts with excellent lighting and climate control. We "
    "pride ourselves on maintaining the highest quality playing surfaces. "
    "Walk-ins welcome, but booking ahead guarantees your preferred time slot.",
    "A haven for badminton enthusiasts. Our facility features multiple "
    "court types, a well-stocked pro shop, and a cozy cafeteria. Regular "
    "tournaments and social events keep our community vibrant and growing.",
    "Where passion meets play. Our courts are designed to international "
    "standards with shock-absorbing surfaces that are easy on joints.",
    "The city's premier badminton destination. Three different court "
    "surfaces let you train for any condition.",
]

VENUE_PHOTOS = [
    [
        "https://images.unsplash.com/photo-1626224583764-f87db24ac4ea?w=800&h=500&fit=crop",
        "https://images.unsplash.com/photo-1613918431703-aa50889e3be6?w=800&h=500&fit=crop",
        "https://images.unsplash.com/photo-1554068865-24cecd4e34b8?w=800&h=500&fit=crop",
        "https://images.unsplash.com/photo-1521537634581-0dced2fee2ef?w=800&h=500&fit=crop",
    ],
    [
        "https://images.unsplash.com/photo-1599474924187-334a4ae5bd3c?w=800&h=500&fit=crop",
        "https://images.unsplash.com/photo-1626224583764-f87db24ac4ea?w=800&h=500&fit=crop",
    ],
    [
        "https://images.unsplash.com/photo-1613918431703-aa50889e3be6?w=800&h=500&fit=crop",
        "https://images.unsplash.com/photo-1554068865-24cecd4e34b8?w=800&h=500&fit=crop",
    ],
]

STREET_NAMES = [
    "MG Road", "Park Street", "Brigade Road", "Linking Road", "FC Road",
    "Station Road", "Ring Road", "Lake View Road", "Sector 15",
    "Koramangala 4th Block",
]

BASE_PRICES = [300, 400, 500, 600, 500, 350, 450, 700, 550, 800]

COURT_CONFIGS = [
    {"name": "Court A", "type": "doubles", "surface": "synthetic"},
    {"name": "Court B", "type": "singles", "surface": "wooden"},
    {"name": "Court C", "type": "multi", "surface": "mat"},
]


def pick(arr):
    return random.choice(arr)


def rand(lo: int, hi: int) -> int:
    return random.randint(lo, hi)


def date_str(offset_days: int) -> str:
    return (date.today() + timedelta(days=offset_days)).isoformat()


def random_amenities() -> list[str]:
    n = rand(5, 9)
    return random.sample(AMENITIES, n)


async def wipe() -> None:
    for m in (
        User, Venue, Court, Slot, Booking, Payment, SplitPayment, Review,
        Notification, MockEmail, Holiday,
    ):
        await m.delete_all()


async def seed() -> None:
    await init_db()
    print("Connected to MongoDB for seeding...\n")
    await wipe()
    print("✓ Cleared all collections")

    # ── Users: 50 total (1 admin, 5 owners, 44 players) ──────────
    users: list[User] = []

    admin = User(
        name="Admin User",
        email="admin@courtsync.com",
        password="admin123",
        role="admin",
        isVerified=True,
        phone="+91-9000000001",
        avatar="https://api.dicebear.com/7.x/initials/svg?seed=AU&backgroundColor=6366f1",
    )
    await admin.insert()
    users.append(admin)

    owners: list[User] = []
    for i in range(5):
        name = f"{FIRST_NAMES[i]} {LAST_NAMES[i]}"
        u = User(
            name=name,
            email=f"owner{i + 1}@courtsync.com",
            password="owner123",
            role="owner",
            isVerified=True,
            onboardingComplete=True,
            phone=f"+91-90000000{10 + i}",
            avatar=f"https://api.dicebear.com/7.x/initials/svg?seed={name}&backgroundColor=8b5cf6",
        )
        await u.insert()
        owners.append(u)
        users.append(u)

    players: list[User] = []
    for i in range(5, 49):
        name = f"{FIRST_NAMES[i % len(FIRST_NAMES)]} {pick(LAST_NAMES)}"
        u = User(
            name=name,
            email=f"player{i - 4}@courtsync.com",
            password="player123",
            role="player",
            isVerified=i < 42,
            phone=f"+91-9{rand(100000000, 999999999)}",
            avatar=f"https://api.dicebear.com/7.x/initials/svg?seed={name}&backgroundColor=3b82f6",
        )
        await u.insert()
        players.append(u)
        users.append(u)
    print(f"✓ Created {len(users)} users (1 admin, 5 owners, 44 players)")

    player1, player2, player3 = players[0], players[1], players[2]

    # ── Venues: 10 ───────────────────────────────────────────────
    venues: list[Venue] = []
    for i in range(10):
        city_info = CITIES[i % len(CITIES)]
        owner = owners[i % 5]
        v = Venue(
            name=VENUE_NAMES[i],
            description=VENUE_DESCRIPTIONS[i % len(VENUE_DESCRIPTIONS)],
            owner=owner.id,
            address=VenueAddress(
                street=f"{rand(1, 500)} {STREET_NAMES[i]}",
                city=city_info["city"],
                state=city_info["state"],
                zipCode=f"{rand(100000, 999999)}",
            ),
            location=VenueLocation(
                type="Point",
                coordinates=[
                    city_info["coords"][0] + (random.random() - 0.5) * 0.08,
                    city_info["coords"][1] + (random.random() - 0.5) * 0.08,
                ],
            ),
            phone=f"+91-{rand(7000000000, 9999999999)}",
            email=f"info@{''.join(c for c in VENUE_NAMES[i].lower() if c.isalpha())}.com",
            photos=VENUE_PHOTOS[i % len(VENUE_PHOTOS)],
            amenities=random_amenities(),
            operatingHours=VenueOperatingHours(open="06:00", close="22:00"),
            basePrice=BASE_PRICES[i],
            isActive=True,
            avgRating=round(3.5 + random.random() * 1.4, 1),
            totalReviews=rand(10, 40),
            totalBookings=rand(50, 300),
        )
        await v.insert()
        venues.append(v)
    print(f"✓ Created {len(venues)} venues")

    # ── Courts: 30 (3 per venue) ─────────────────────────────────
    courts: list[Court] = []
    for v in venues:
        for cfg in COURT_CONFIGS:
            c = Court(
                venue=v.id,
                name=cfg["name"],
                type=cfg["type"],
                surface=cfg["surface"],
                isActive=True,
            )
            await c.insert()
            courts.append(c)
    print(f"✓ Created {len(courts)} courts")

    # ── Slots: past-7 to future-7 ────────────────────────────────
    venue_by_id = {str(v.id): v for v in venues}
    all_slot_docs: list[Slot] = []
    for court in courts:
        venue = venue_by_id[str(court.venue)]
        for day in range(-7, 8):
            d = date_str(day)
            for hour in range(6, 22):
                start_time = f"{hour:02d}:00"
                end_time = f"{hour + 1:02d}:00"

                if day < 0:
                    status = "booked" if random.random() < 0.4 else "available"
                elif day == 0:
                    status = "booked" if random.random() < 0.3 else "available"
                else:
                    status = "booked" if random.random() < 0.25 else "available"

                all_slot_docs.append(
                    Slot(
                        court=court.id,
                        venue=venue.id,
                        date=d,
                        startTime=start_time,
                        endTime=end_time,
                        price=venue.basePrice,
                        basePrice=venue.basePrice,
                        status=status,
                    )
                )
    await Slot.insert_many(all_slot_docs)
    created_slots = await Slot.find_all().to_list()
    print(f"✓ Created {len(created_slots)} slots (past + future)")

    # ── Bookings ─────────────────────────────────────────────────
    booked_slots = [s for s in created_slots if s.status == "booked"]
    bookings: list[Booking] = []

    async def make_booking(user: User, slot: Slot, status: str | None = None) -> Booking:
        is_past = datetime.fromisoformat(slot.date).date() < date.today()
        final = status or (
            pick(["completed", "completed", "cancelled"])
            if is_past
            else pick(["confirmed", "confirmed", "pending"])
        )
        b = Booking(
            user=user.id,
            venue=slot.venue,
            court=slot.court,
            slot=slot.id,
            status=final,
            totalAmount=slot.price,
            paymentStatus="refunded" if final == "cancelled" else "paid",
            bookingDate=slot.date,
            startTime=slot.startTime,
            endTime=slot.endTime,
            refundAmount=slot.price if final == "cancelled" else 0,
            refundPercentage=100 if final == "cancelled" else 0,
        )
        await b.insert()
        bookings.append(b)
        return b

    slot_idx = 0
    statuses = ["confirmed", "confirmed", "completed", "completed", "completed", "pending", "cancelled"]
    for i in range(15):
        if slot_idx >= len(booked_slots):
            break
        await make_booking(player1, booked_slots[slot_idx], statuses[i % len(statuses)])
        slot_idx += 1
    for _ in range(10):
        if slot_idx >= len(booked_slots):
            break
        await make_booking(player2, booked_slots[slot_idx])
        slot_idx += 1
    for _ in range(8):
        if slot_idx >= len(booked_slots):
            break
        await make_booking(player3, booked_slots[slot_idx])
        slot_idx += 1
    while slot_idx < min(len(booked_slots), 300):
        await make_booking(pick(players), booked_slots[slot_idx])
        slot_idx += 1
    print(f"✓ Created {len(bookings)} bookings (player1=15, player2=10, player3=8)")

    # ── Payments ─────────────────────────────────────────────────
    payments: list[Payment] = []
    methods = ["card", "upi", "wallet", "net_banking"]
    for b in bookings:
        import secrets as _sec
        p = Payment(
            booking=b.id,
            user=b.user,
            amount=b.totalAmount,
            status="refunded" if b.paymentStatus == "refunded" else "completed",
            method=pick(methods),
            gatewayOrderId=f"order_{_sec.token_hex(8)}",
            gatewayPaymentId=f"pay_{_sec.token_hex(8)}",
            gatewaySignature=f"sig_{_sec.token_hex(8)}",
        )
        await p.insert()
        payments.append(p)
    print(f"✓ Created {len(payments)} payments")

    # ── Split payments ───────────────────────────────────────────
    confirmed_bookings = [b for b in bookings if b.status == "confirmed"]
    split_payments: list[SplitPayment] = []
    for i in range(min(5, len(confirmed_bookings))):
        booking = confirmed_bookings[i]
        friends = [player2, player3][: rand(1, 2)]
        split_count = len(friends) + 1
        per_person = -(-booking.totalAmount // split_count)

        sp = SplitPayment(
            booking=booking.id,
            initiator=booking.user,
            totalAmount=booking.totalAmount,
            splitCount=split_count,
            perPersonAmount=per_person,
            participants=[
                SplitPaymentParticipant(
                    user=f.id,
                    email=f.email,
                    status="paid" if idx == 0 else pick(["pending", "paid"]),
                    paidAt=datetime.utcnow() if idx == 0 else None,
                )
                for idx, f in enumerate(friends)
            ],
            status="partially_paid",
            expiresAt=datetime.utcnow() + timedelta(minutes=30),
        )
        await sp.insert()
        split_payments.append(sp)
    print(f"✓ Created {len(split_payments)} split payments")

    # ── Reviews ──────────────────────────────────────────────────
    reviews: list[Review] = []

    # player1 reviews first 5 venues
    for i in range(5):
        v = venues[i]
        pb = next(
            (b for b in bookings if str(b.user) == str(player1.id) and str(b.venue) == str(v.id)),
            None,
        )
        r = Review(
            user=player1.id,
            venue=v.id,
            booking=pb.id if pb else None,
            rating=rand(3, 5),
            comment=REVIEW_COMMENTS[i],
            isVisible=True,
            isFlagged=False,
        )
        await r.insert()
        reviews.append(r)

    # 95 more random reviews across all venues
    for i in range(95):
        v = venues[i % len(venues)]
        pl = pick(players)
        flagged = random.random() > 0.92
        r = Review(
            user=pl.id,
            venue=v.id,
            rating=rand(2, 5),
            comment=pick(REVIEW_COMMENTS),
            isVisible=random.random() > 0.05,
            isFlagged=flagged,
            flaggedBy=pick(players).id if flagged else None,
            flagReason="Inappropriate language" if flagged else "",
        )
        await r.insert()
        reviews.append(r)
    print(f"✓ Created {len(reviews)} reviews (player1 has 5)")

    # ── Notifications ────────────────────────────────────────────
    notifs: list[Notification] = []

    player1_notifs = [
        ("booking_confirmed", "Booking Confirmed", f"Your booking at {venues[0].name} for {date_str(1)} at 18:00 has been confirmed.", False),
        ("payment_success", "Payment Successful", f"Payment of INR {venues[0].basePrice} completed successfully via UPI.", False),
        ("reminder", "Upcoming Booking Tomorrow", f"Reminder: booking at {venues[1].name} tomorrow at 10:00.", False),
        ("booking_cancelled", "Booking Cancelled", f"Your booking at {venues[2].name} has been cancelled.", True),
        ("split_payment_request", "Split Payment Invite", f"{player2.name} invited you to split at {venues[3].name}.", False),
        ("review_response", "Review Appreciated", f"Owner of {venues[0].name} thanked you for your review.", True),
        ("system", "New Venues Added", "Check out 3 new venues added in your city this week.", True),
        ("booking_confirmed", "Recurring Booking Set", f"Weekly booking at {venues[4].name} confirmed for 4 weeks.", True),
        ("payment_success", "Wallet Topped Up", "Your wallet has been topped up with INR 1000.", False),
        ("slot_available", "Slot Now Available!", f"Slot at {venues[0].name} on {date_str(2)} at 19:00 is available.", False),
        ("reminder", "Rate Your Experience", f"How was your session at {venues[1].name}?", True),
        ("system", "Welcome to CourtSync!", "Thanks for joining CourtSync!", True),
    ]
    for type_, title, msg, is_read in player1_notifs:
        n = Notification(user=player1.id, type=type_, title=title, message=msg, isRead=is_read)
        await n.insert()
        notifs.append(n)

    owner1 = owners[0]
    owner1_notifs = [
        ("booking_confirmed", "New Booking!", f"{player1.name} booked Court A at {venues[0].name}.", False),
        ("booking_confirmed", "New Booking!", f"{player2.name} booked Court B at {venues[0].name}.", False),
        ("payment_success", "Payment Received", f"INR {venues[0].basePrice} received.", True),
        ("review_response", "New Review", f"{player1.name} left a 5-star review.", False),
        ("booking_cancelled", "Booking Cancelled", f"{player3.name} cancelled their booking.", True),
        ("system", "Weekly Report", f"{venues[0].name} had 23 bookings this week.", True),
        ("system", "Payout Processed", "INR 15,400 transferred.", True),
        ("reminder", "Maintenance Due", f"Court C at {venues[0].name} is due for maintenance.", False),
    ]
    for type_, title, msg, is_read in owner1_notifs:
        n = Notification(user=owner1.id, type=type_, title=title, message=msg, isRead=is_read)
        await n.insert()
        notifs.append(n)

    admin_notifs = [
        ("system", "Daily Report", "Yesterday: 47 bookings, 3 cancellations.", False),
        ("system", "Flagged Review", f"A review on {venues[3].name} was flagged.", False),
        ("system", "New Venue Registered", f"{owners[2].name} registered a new venue.", True),
        ("system", "High Traffic Alert", "Weekend volume is 40% above normal.", True),
        ("system", "User Complaint", f"Player {player3.name} reported a payment issue.", False),
        ("system", "Platform Update", "CourtSync v1.2.0 deployed.", True),
    ]
    for type_, title, msg, is_read in admin_notifs:
        n = Notification(user=admin.id, type=type_, title=title, message=msg, isRead=is_read)
        await n.insert()
        notifs.append(n)

    for i in range(40):
        pl = pick(players[3:])
        type_ = pick(["booking_confirmed", "payment_success", "reminder", "system"])
        title_map = {
            "booking_confirmed": "Booking Confirmed",
            "payment_success": "Payment Successful",
            "reminder": "Upcoming Booking",
            "system": "Welcome!",
        }
        n = Notification(
            user=pl.id,
            type=type_,
            title=title_map[type_],
            message=f"Hi {pl.name}, {type_.replace('_', ' ')} notification.",
            isRead=random.random() > 0.4,
        )
        await n.insert()
        notifs.append(n)
    print(f"✓ Created {len(notifs)} notifications (player1=12, owner1=8, admin=6)")

    # ── Mock emails ──────────────────────────────────────────────
    emails: list[MockEmail] = []

    for u in [admin, *owners, player1, player2, player3]:
        e = MockEmail(
            to=u.email,
            subject="Welcome to CourtSync!",
            body=f"Hi {u.name}, welcome to CourtSync!",
            type="welcome",
        )
        await e.insert()
        emails.append(e)

    for i in range(5):
        if i >= len(bookings):
            break
        b = bookings[i]
        v = next((x for x in venues if str(x.id) == str(b.venue)), None)
        e = MockEmail(
            to=player1.email,
            subject=f"Booking Confirmed - {v.name if v else 'Venue'}",
            body=(
                f"Hi {player1.name},\n\nYour booking is confirmed.\n"
                f"Venue: {v.name if v else 'N/A'}\nDate: {b.bookingDate}\n"
                f"Time: {b.startTime}-{b.endTime}\nAmount: INR {b.totalAmount}"
            ),
            type="booking_confirmation",
            metadata={"bookingId": str(b.id)},
        )
        await e.insert()
        emails.append(e)

    for i in range(3):
        if i >= len(payments):
            break
        p = payments[i]
        e = MockEmail(
            to=player1.email,
            subject=f"Payment Receipt - INR {p.amount}",
            body=f"Amount: INR {p.amount}\nOrder: {p.gatewayOrderId}\nStatus: Completed",
            type="payment_receipt",
            metadata={"paymentId": str(p.id)},
        )
        await e.insert()
        emails.append(e)

    cancelled = next(
        (b for b in bookings if b.status == "cancelled" and str(b.user) == str(player1.id)),
        None,
    )
    if cancelled is not None:
        cv = next((x for x in venues if str(x.id) == str(cancelled.venue)), None)
        e = MockEmail(
            to=player1.email,
            subject=f"Booking Cancelled - {cv.name if cv else 'Venue'}",
            body=f"Cancelled. Refund: INR {cancelled.totalAmount} (100%).",
            type="booking_cancellation",
            metadata={"bookingId": str(cancelled.id)},
        )
        await e.insert()
        emails.append(e)

    if split_payments:
        e = MockEmail(
            to=player2.email,
            subject="Split Payment Invite - CourtSync",
            body=f"Your share: INR {split_payments[0].perPersonAmount}. Pay within 30 minutes.",
            type="split_payment_invite",
            metadata={"splitPaymentId": str(split_payments[0].id)},
        )
        await e.insert()
        emails.append(e)

    upcoming = next(
        (b for b in bookings if b.status == "confirmed" and str(b.user) == str(player1.id)),
        None,
    )
    if upcoming is not None:
        e = MockEmail(
            to=player1.email,
            subject="Reminder: Upcoming Booking Tomorrow",
            body=f"You have a booking tomorrow at {upcoming.startTime}.",
            type="reminder",
        )
        await e.insert()
        emails.append(e)

    for _ in range(30):
        u = pick(players)
        type_ = pick(["welcome", "booking_confirmation", "payment_receipt", "reminder"])
        subject_map = {
            "welcome": "Welcome to CourtSync!",
            "booking_confirmation": "Booking Confirmed",
            "payment_receipt": "Payment Receipt",
            "reminder": "Booking Reminder",
        }
        e = MockEmail(
            to=u.email,
            subject=subject_map[type_],
            body=f"Hi {u.name}, this is a {type_.replace('_', ' ')} email.",
            type=type_,
        )
        await e.insert()
        emails.append(e)
    print(f"✓ Created {len(emails)} mock emails")

    # ── Holidays (current year) ──────────────────────────────────
    year = date.today().year
    holiday_specs = [
        ("Republic Day", f"{year}-01-26", 2.5),
        ("Holi", f"{year}-03-14", 2.5),
        ("Good Friday", f"{year}-04-18", 2.0),
        ("Independence Day", f"{year}-08-15", 2.5),
        ("Gandhi Jayanti", f"{year}-10-02", 2.0),
        ("Dussehra", f"{year}-10-12", 2.5),
        ("Diwali", f"{year}-10-31", 2.5),
        ("Christmas", f"{year}-12-25", 2.5),
    ]
    for name, d_str, mult in holiday_specs:
        await Holiday(name=name, date=d_str, multiplier=mult).insert()
    print(f"✓ Created {len(holiday_specs)} holidays ({year})")

    print("\n" + "=" * 48)
    print("  SEED COMPLETE — ALL COLLECTIONS POPULATED")
    print("=" * 48)
    print(f"  Users:          {len(users)}")
    print(f"  Venues:         {len(venues)}")
    print(f"  Courts:         {len(courts)}")
    print(f"  Slots:          {len(created_slots)}")
    print(f"  Bookings:       {len(bookings)}")
    print(f"  Payments:       {len(payments)}")
    print(f"  Split Payments: {len(split_payments)}")
    print(f"  Reviews:        {len(reviews)}")
    print(f"  Notifications:  {len(notifs)}")
    print(f"  Mock Emails:    {len(emails)}")
    print(f"  Holidays:       {len(holiday_specs)}")
    print()
    print("  Login credentials:")
    print("    Admin:  admin@courtsync.com   / admin123")
    print("    Owner:  owner1@courtsync.com  / owner123")
    print("    Player: player1@courtsync.com / player123")
    print("=" * 48)

    await close_db()


if __name__ == "__main__":
    asyncio.run(seed())
