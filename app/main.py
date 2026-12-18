from datetime import date, timedelta

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Client, Membership, Plan, Visit
from .schemas import ClientCreate, ClientOut, MembershipCreate, MembershipOut, PlanOut, VisitOut

app = FastAPI(title="Pulsea Membership API")
PLANS = [
    {"id": 1, "name": "Разовое", "sessions": 1, "duration_days": 7, "price": 1000},
    {"id": 2, "name": "8 занятий", "sessions": 8, "duration_days": 30, "price": 6000},
    {"id": 3, "name": "Безлимит", "sessions": None, "duration_days": 30, "price": 9000},
]


def active_membership(db: Session, client_id: int, today: date | None = None) -> Membership | None:
    today = today or date.today()
    memberships = db.scalars(
        select(Membership).where(Membership.client_id == client_id).order_by(Membership.id.desc())
    ).all()
    for membership in memberships:
        if membership.start_date <= today <= membership.end_date and (
            membership.remaining_sessions is None or membership.remaining_sessions > 0
        ):
            return membership
    return None


@app.on_event("startup")
def initialize_database() -> None:
    Base.metadata.create_all(bind=engine)
    with Session(engine) as db:
        for plan_data in PLANS:
            if db.get(Plan, plan_data["id"]) is None:
                db.add(Plan(**plan_data))
        db.commit()


@app.get("/plans", response_model=list[PlanOut])
def list_plans(db: Session = Depends(get_db)) -> list[Plan]:
    return list(db.scalars(select(Plan).order_by(Plan.id)).all())


@app.post("/clients", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
def create_client(payload: ClientCreate, db: Session = Depends(get_db)) -> dict:
    client = Client(name=payload.name, phone=payload.phone)
    db.add(client)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Клиент с таким телефоном уже существует")
    db.refresh(client)
    return {"id": client.id, "name": client.name, "phone": client.phone, "active_membership": None}


@app.get("/clients", response_model=list[ClientOut])
def find_clients(phone: str = Query(min_length=5, max_length=20), db: Session = Depends(get_db)) -> list[dict]:
    clients = db.scalars(select(Client).where(Client.phone == phone)).all()
    return [{"id": c.id, "name": c.name, "phone": c.phone,
             "active_membership": active_membership(db, c.id)} for c in clients]


@app.get("/clients/{client_id}", response_model=ClientOut)
def get_client(client_id: int, db: Session = Depends(get_db)) -> dict:
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    return {"id": client.id, "name": client.name, "phone": client.phone,
            "active_membership": active_membership(db, client.id)}


@app.post("/clients/{client_id}/memberships", response_model=MembershipOut, status_code=201)
def buy_membership(client_id: int, payload: MembershipCreate, db: Session = Depends(get_db)) -> Membership:
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    plan = db.get(Plan, payload.plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Тариф не найден")
    if active_membership(db, client_id):
        raise HTTPException(status_code=409, detail="У клиента уже есть активный абонемент")
    today = date.today()
    membership = Membership(client_id=client_id, plan_id=plan.id, start_date=today,
                            end_date=today + timedelta(days=plan.duration_days),
                            remaining_sessions=plan.sessions)
    db.add(membership)
    db.commit()
    db.refresh(membership)
    return membership


@app.post("/clients/{client_id}/visits", response_model=VisitOut, status_code=201)
def create_visit(client_id: int, db: Session = Depends(get_db)) -> VisitOut:
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    membership = active_membership(db, client_id)
    if membership is None:
        raise HTTPException(status_code=400, detail="Нет активного абонемента")
    if membership.remaining_sessions is not None:
        membership.remaining_sessions -= 1
    visit = Visit(client_id=client_id, membership_id=membership.id, visit_date=date.today(),
                  remaining_sessions=membership.remaining_sessions)
    db.add(visit)
    db.commit()
    db.refresh(visit)
    return VisitOut(id=visit.id, visit_date=visit.visit_date, remaining_sessions=membership.remaining_sessions)


@app.get("/clients/{client_id}/visits", response_model=list[VisitOut])
def list_visits(client_id: int, db: Session = Depends(get_db)) -> list[VisitOut]:
    if db.get(Client, client_id) is None:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    visits = db.scalars(select(Visit).where(Visit.client_id == client_id)
                        .order_by(Visit.visit_date.desc(), Visit.id.desc())).all()
    return [VisitOut(id=v.id, visit_date=v.visit_date, remaining_sessions=v.remaining_sessions) for v in visits]
