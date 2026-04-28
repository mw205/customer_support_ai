from collections.abc import Generator

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from config import get_settings
from db.models import Base, ChatLog, Order, Ticket, User

settings = get_settings()
engine = create_engine(settings.mysql_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        seed_demo_data(db)


def get_or_create_user(db: Session, user_id: str, email: str | None = None) -> User:
    user = db.get(User, user_id)
    if user:
        return user

    user = User(id=user_id, email=email or f"{user_id}@example.com")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def create_ticket(
    db: Session, user_id: str, message: str, status: str = "open"
) -> Ticket:
    ticket = Ticket(user_id=user_id, message=message, status=status)
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


def create_order(
    db: Session,
    order_id: str,
    user_id: str,
    status: str,
    estimated_delivery: str,
) -> Order:
    order = Order(
        order_id=order_id.upper(),
        user_id=user_id,
        status=status,
        estimated_delivery=estimated_delivery,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def get_order_by_order_id(db: Session, order_id: str) -> Order | None:
    stmt = select(Order).where(Order.order_id == order_id.upper())
    return db.scalar(stmt)


def log_chat_interaction(
    db: Session,
    user_id: str,
    message: str,
    response: str,
    escalated: bool,
) -> ChatLog:
    chat_log = ChatLog(
        user_id=user_id,
        message=message,
        response=response,
        escalated=escalated,
    )
    db.add(chat_log)
    db.commit()
    db.refresh(chat_log)
    return chat_log


def seed_demo_data(db: Session) -> None:
    demo_users = [
        ("demo-user-1", "demo-user-1@example.com"),
        ("demo-user-2", "demo-user-2@example.com"),
        ("demo-user-3", "demo-user-3@example.com"),
    ]
    for user_id, email in demo_users:
        get_or_create_user(db, user_id=user_id, email=email)

    demo_orders = [
        ("ORD-1001", "demo-user-1", "Processing at the warehouse.", "2026-05-01"),
        (
            "ORD-1002",
            "demo-user-2",
            "Shipped and expected within 2 business days.",
            "2026-04-30",
        ),
        ("ORD-1003", "demo-user-3", "Delivered successfully.", "Delivered"),
    ]
    for order_id, user_id, status, estimated_delivery in demo_orders:
        if not get_order_by_order_id(db, order_id):
            create_order(
                db,
                order_id=order_id,
                user_id=user_id,
                status=status,
                estimated_delivery=estimated_delivery,
            )


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
