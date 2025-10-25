from __future__ import annotations
from fastapi import APIRouter, HTTPException
from sqlalchemy.orm import Session
from app.db import get_session, Base, engine
from app.models import ComplianceRule, LawRegime
from app.schemas import ComplianceRuleOut

router = APIRouter()


@router.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)


@router.get("/", response_model=list[ComplianceRuleOut])
def list_rules():
    with get_session() as db:
        rules = db.query(ComplianceRule).order_by(ComplianceRule.id).all()
        return rules


@router.post("/seed", response_model=list[ComplianceRuleOut])
def seed_rules():
    with get_session() as db:
        if db.query(ComplianceRule).count() == 0:
            db.add_all(
                [
                    ComplianceRule(regime=LawRegime.R2011_EXEMPT, enacted=True, lock_ui_boolean=False),
                    ComplianceRule(regime=LawRegime.R2025_GLOBAL, enacted=False, lock_ui_boolean=False),
                ]
            )
            db.commit()
        rules = db.query(ComplianceRule).order_by(ComplianceRule.id).all()
        return rules


@router.post("/set-2025", response_model=ComplianceRuleOut)
def set_2025(enacted: bool, lock_ui: bool):
    with get_session() as db:
        rule = (
            db.query(ComplianceRule)
            .filter(ComplianceRule.regime == LawRegime.R2025_GLOBAL)
            .one_or_none()
        )
        if not rule:
            rule = ComplianceRule(regime=LawRegime.R2025_GLOBAL, enacted=enacted, lock_ui_boolean=lock_ui)
            db.add(rule)
        else:
            rule.enacted = enacted
            rule.lock_ui_boolean = lock_ui
        db.commit()
        db.refresh(rule)
        return rule
