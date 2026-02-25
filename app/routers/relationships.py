# app/routers/relationships.py
import json
from fastapi import APIRouter, Depends, Request, Form, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Person, Relationship
from app.models.person import Gender
from app.models.relationship import RelationType
from app.schemas import RelationshipCreate, RelationshipOut

router = APIRouter(prefix="", tags=["relationships"])


def _bio_parent_unique_error(db: Session, from_person_id: int, to_person_id: int, exclude_relationship_id: int | None = None) -> str | None:
    """亲生父母关系中，每个子女只能有一个父亲、一个母亲。若违反返回错误文案，否则返回 None。"""
    parent = db.query(Person).filter(Person.id == from_person_id).first()
    if not parent or parent.gender not in (Gender.MALE, Gender.FEMALE):
        return None
    q = db.query(Relationship).filter(
        Relationship.to_person_id == to_person_id,
        Relationship.relation_type == RelationType.BIO_PARENT,
    )
    if exclude_relationship_id is not None:
        q = q.filter(Relationship.id != exclude_relationship_id)
    for r in q.all():
        other = db.query(Person).filter(Person.id == r.from_person_id).first()
        if other and other.gender == parent.gender:
            return "该人员已有父亲" if parent.gender == Gender.MALE else "该人员已有母亲"
    return None


@router.get("/relationships")
def relationship_list(
    request: Request,
    db: Session = Depends(get_db),
    from_id: int | None = Query(None),
    to_id: int | None = Query(None),
    from_name: str | None = Query(None),
):
    query = db.query(Relationship).order_by(Relationship.id)
    if from_id is not None:
        query = query.filter(Relationship.from_person_id == from_id)
    if to_id is not None:
        query = query.filter(Relationship.to_person_id == to_id)
    if from_name and from_name.strip():
        name_part = from_name.strip()
        from_person_ids = [p.id for p in db.query(Person).filter(Person.name.ilike(f"%{name_part}%")).all()]
        if from_person_ids:
            query = query.filter(Relationship.from_person_id.in_(from_person_ids))
        else:
            query = query.filter(Relationship.from_person_id == -1)
    rels = query.all()
    # SPOUSE 双向只展示一条：保留 from_person_id < to_person_id，避免同一对配偶显示两行
    rels = [
        r
        for r in rels
        if r.relation_type != RelationType.SPOUSE or r.from_person_id < r.to_person_id
    ]
    persons = {p.id: p for p in db.query(Person).all()}
    return request.app.state.templates.TemplateResponse(
        "relationships/list.html",
        {"request": request, "relationships": rels, "persons": persons, "from_name": from_name or ""},
    )


@router.get("/relationships/add")
def relationship_add_form(
    request: Request,
    db: Session = Depends(get_db),
    error: str | None = Query(None),
):
    persons = db.query(Person).order_by(Person.name).all()
    persons_json = json.dumps([{"id": p.id, "name": p.name} for p in persons], ensure_ascii=False)
    return request.app.state.templates.TemplateResponse(
        "relationships/form.html",
        {"request": request, "persons": persons, "persons_json": persons_json, "error": error, "form": None},
    )


@router.post("/relationships/add")
def relationship_add_post(
    request: Request,
    db: Session = Depends(get_db),
    from_person_id: int = Form(...),
    to_person_id: int = Form(...),
    relation_type: str = Form(...),
    start_date: str = Form(""),
    end_date: str = Form(""),
):
    from datetime import date as date_type

    rt = RelationType(relation_type) if relation_type else RelationType.SPOUSE
    # 亲生父母：每个子女只能有一个父亲、一个母亲
    if rt == RelationType.BIO_PARENT:
        err = _bio_parent_unique_error(db, from_person_id, to_person_id, exclude_relationship_id=None)
        if err:
            persons = db.query(Person).order_by(Person.name).all()
            form = {
                "from_person_id": from_person_id,
                "to_person_id": to_person_id,
                "relation_type": relation_type,
                "start_date": start_date or "",
                "end_date": end_date or "",
            }
            persons_json = json.dumps([{"id": p.id, "name": p.name} for p in persons], ensure_ascii=False)
            return request.app.state.templates.TemplateResponse(
                "relationships/form.html",
                {"request": request, "persons": persons, "persons_json": persons_json, "error": err, "form": form},
                status_code=400,
            )

    sd = date_type.fromisoformat(start_date) if start_date.strip() else None
    ed = date_type.fromisoformat(end_date) if end_date.strip() else None
    rel = Relationship(
        from_person_id=from_person_id,
        to_person_id=to_person_id,
        relation_type=rt,
        start_date=sd,
        end_date=ed,
    )
    db.add(rel)
    # SPOUSE 关系双向存储：同时写入 B→A，查询时两人都能看到对方为配偶
    if rt == RelationType.SPOUSE and from_person_id != to_person_id:
        exists = (
            db.query(Relationship)
            .filter(
                Relationship.relation_type == RelationType.SPOUSE,
                Relationship.from_person_id == to_person_id,
                Relationship.to_person_id == from_person_id,
            )
            .first()
        )
        if not exists:
            rev = Relationship(
                from_person_id=to_person_id,
                to_person_id=from_person_id,
                relation_type=RelationType.SPOUSE,
                start_date=sd,
                end_date=ed,
            )
            db.add(rev)
    db.commit()
    return RedirectResponse(request.url_for("relationship_list"), status_code=302)


@router.get("/relationships/{relationship_id}/edit")
def relationship_edit_form(
    request: Request,
    relationship_id: int,
    db: Session = Depends(get_db),
):
    rel = db.query(Relationship).filter(Relationship.id == relationship_id).first()
    if not rel:
        return RedirectResponse(request.url_for("relationship_list"), status_code=302)
    persons = db.query(Person).order_by(Person.name).all()
    return request.app.state.templates.TemplateResponse(
        "relationships/edit.html",
        {"request": request, "relationship": rel, "persons": persons},
    )


@router.post("/relationships/{relationship_id}/edit")
def relationship_edit_post(
    request: Request,
    relationship_id: int,
    db: Session = Depends(get_db),
    from_person_id: int = Form(...),
    to_person_id: int = Form(...),
    relation_type: str = Form(...),
    start_date: str = Form(""),
    end_date: str = Form(""),
):
    from datetime import date as date_type

    rel = db.query(Relationship).filter(Relationship.id == relationship_id).first()
    if not rel:
        return RedirectResponse(request.url_for("relationship_list"), status_code=302)

    rt = RelationType(relation_type) if relation_type else RelationType.SPOUSE
    # 亲生父母：每个子女只能有一个父亲、一个母亲（编辑时排除本条）
    if rt == RelationType.BIO_PARENT:
        err = _bio_parent_unique_error(db, from_person_id, to_person_id, exclude_relationship_id=relationship_id)
        if err:
            persons = db.query(Person).order_by(Person.name).all()
            # 用当前提交的值回填，便于用户修改
            rel.from_person_id = from_person_id
            rel.to_person_id = to_person_id
            rel.relation_type = rt
            rel.start_date = date_type.fromisoformat(start_date) if start_date.strip() else None
            rel.end_date = date_type.fromisoformat(end_date) if end_date.strip() else None
            return request.app.state.templates.TemplateResponse(
                "relationships/edit.html",
                {"request": request, "relationship": rel, "persons": persons, "error": err},
                status_code=400,
            )

    sd = date_type.fromisoformat(start_date) if start_date.strip() else None
    ed = date_type.fromisoformat(end_date) if end_date.strip() else None
    old_from, old_to, old_rt = rel.from_person_id, rel.to_person_id, rel.relation_type

    # SPOUSE 双向：先删掉旧的反向关系，再更新本条，最后按需补反向
    if old_rt == RelationType.SPOUSE and old_from != old_to:
        rev = (
            db.query(Relationship)
            .filter(
                Relationship.relation_type == RelationType.SPOUSE,
                Relationship.from_person_id == old_to,
                Relationship.to_person_id == old_from,
            )
            .first()
        )
        if rev:
            db.delete(rev)

    rel.from_person_id = from_person_id
    rel.to_person_id = to_person_id
    rel.relation_type = rt
    rel.start_date = sd
    rel.end_date = ed

    if rt == RelationType.SPOUSE and from_person_id != to_person_id:
        exists = (
            db.query(Relationship)
            .filter(
                Relationship.relation_type == RelationType.SPOUSE,
                Relationship.from_person_id == to_person_id,
                Relationship.to_person_id == from_person_id,
            )
            .first()
        )
        if not exists:
            rev = Relationship(
                from_person_id=to_person_id,
                to_person_id=from_person_id,
                relation_type=RelationType.SPOUSE,
                start_date=sd,
                end_date=ed,
            )
            db.add(rev)
    db.commit()
    return RedirectResponse(request.url_for("relationship_list"), status_code=302)


@router.post("/relationships/{relationship_id}/delete")
def relationship_delete(
    request: Request,
    relationship_id: int,
    db: Session = Depends(get_db),
):
    rel = db.query(Relationship).filter(Relationship.id == relationship_id).first()
    if not rel:
        return RedirectResponse(request.url_for("relationship_list"), status_code=302)
    from_id, to_id, rt = rel.from_person_id, rel.to_person_id, rel.relation_type
    db.delete(rel)
    # SPOUSE 双向存储了两条，删除时同时删掉另一条
    if rt == RelationType.SPOUSE:
        rev = (
            db.query(Relationship)
            .filter(
                Relationship.relation_type == RelationType.SPOUSE,
                Relationship.from_person_id == to_id,
                Relationship.to_person_id == from_id,
            )
            .first()
        )
        if rev:
            db.delete(rev)
    db.commit()
    return RedirectResponse(request.url_for("relationship_list"), status_code=302)


@router.get("/api/relationships", response_model=list[RelationshipOut])
def api_list_relationships(
    db: Session = Depends(get_db),
    from_person_id: int | None = None,
    to_person_id: int | None = None,
):
    query = db.query(Relationship).order_by(Relationship.id)
    if from_person_id is not None:
        query = query.filter(Relationship.from_person_id == from_person_id)
    if to_person_id is not None:
        query = query.filter(Relationship.to_person_id == to_person_id)
    rels = query.all()
    # SPOUSE 双向只返回一条（from_person_id < to_person_id）
    rels = [
        r
        for r in rels
        if r.relation_type != RelationType.SPOUSE or r.from_person_id < r.to_person_id
    ]
    return [RelationshipOut.model_validate(r) for r in rels]
