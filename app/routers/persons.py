# app/routers/persons.py
from fastapi import APIRouter, Depends, Request, Form, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Person
from app.models.person import Gender
from app.schemas import PersonCreate, PersonUpdate, PersonOut
from app.services.relative_service import get_relatives_by_category

router = APIRouter(prefix="", tags=["persons"])


@router.get("/", response_class=HTMLResponse)
def index(request: Request):
    return RedirectResponse(request.url_for("person_list"), status_code=302)


@router.get("/persons", response_class=HTMLResponse)
def person_list(
    request: Request,
    db: Session = Depends(get_db),
    q: str | None = Query(None, description="按姓名搜索"),
):
    query = db.query(Person).order_by(Person.id)
    if q and q.strip():
        query = query.filter(Person.name.contains(q.strip()))
    persons = query.all()
    return request.app.state.templates.TemplateResponse(
        "persons/list.html", {"request": request, "persons": persons, "q": q or ""}
    )


@router.get("/persons/add", response_class=HTMLResponse)
def person_add_form(request: Request):
    return request.app.state.templates.TemplateResponse(
        "persons/form.html", {"request": request, "person": None, "is_edit": False}
    )


@router.post("/persons/add")
def person_add_post(
    request: Request,
    db: Session = Depends(get_db),
    name: str = Form(...),
    gender: str = Form("UNKNOWN"),
    birth_date: str = Form(""),
    death_date: str = Form(""),
):
    try:
        g = Gender(gender) if gender else Gender.UNKNOWN
    except ValueError:
        g = Gender.UNKNOWN
    bd = birth_date.strip() or None
    dd = death_date.strip() or None
    from datetime import date as date_type
    if bd:
        try:
            bd = date_type.fromisoformat(bd)
        except ValueError:
            bd = None
    if dd:
        try:
            dd = date_type.fromisoformat(dd)
        except ValueError:
            dd = None
    person = Person(name=name.strip(), gender=g, birth_date=bd, death_date=dd)
    db.add(person)
    db.commit()
    db.refresh(person)
    return RedirectResponse(request.url_for("person_detail", person_id=person.id), status_code=302)


@router.get("/persons/{person_id}", response_class=HTMLResponse)
def person_detail(
    request: Request,
    person_id: int,
    db: Session = Depends(get_db),
):
    person = db.query(Person).filter(Person.id == person_id).first()
    if not person:
        return RedirectResponse(request.url_for("person_list"), status_code=302)
    relatives_by_category = get_relatives_by_category(db, person_id)
    return request.app.state.templates.TemplateResponse(
        "persons/detail.html",
        {"request": request, "person": person, "relatives_by_category": relatives_by_category},
    )


@router.get("/persons/{person_id}/edit", response_class=HTMLResponse)
def person_edit_form(request: Request, person_id: int, db: Session = Depends(get_db)):
    person = db.query(Person).filter(Person.id == person_id).first()
    if not person:
        return RedirectResponse(request.url_for("person_list"), status_code=302)
    return request.app.state.templates.TemplateResponse(
        "persons/form.html", {"request": request, "person": person, "is_edit": True}
    )


@router.post("/persons/{person_id}/edit")
def person_edit_post(
    request: Request,
    person_id: int,
    db: Session = Depends(get_db),
    name: str = Form(...),
    gender: str = Form("UNKNOWN"),
    birth_date: str = Form(""),
    death_date: str = Form(""),
):
    person = db.query(Person).filter(Person.id == person_id).first()
    if not person:
        return RedirectResponse(request.url_for("person_list"), status_code=302)
    try:
        person.gender = Gender(gender) if gender else Gender.UNKNOWN
    except ValueError:
        pass
    person.name = name.strip()
    from datetime import date as date_type
    person.birth_date = date_type.fromisoformat(birth_date) if birth_date.strip() else None
    person.death_date = date_type.fromisoformat(death_date) if death_date.strip() else None
    db.commit()
    return RedirectResponse(request.url_for("person_detail", person_id=person_id), status_code=302)


# ----- 可选 JSON API -----
@router.get("/api/persons", response_model=list[PersonOut])
def api_list_persons(db: Session = Depends(get_db), q: str | None = None):
    query = db.query(Person).order_by(Person.id)
    if q and q.strip():
        query = query.filter(Person.name.contains(q.strip()))
    persons = query.all()
    return [PersonOut.model_validate(p) for p in persons]


@router.post("/api/persons", response_model=PersonOut)
def api_create_person(data: PersonCreate, db: Session = Depends(get_db)):
    person = Person(
        name=data.name,
        gender=data.gender,
        birth_date=data.birth_date,
        death_date=data.death_date,
    )
    db.add(person)
    db.commit()
    db.refresh(person)
    return PersonOut.model_validate(person)
