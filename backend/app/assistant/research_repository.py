from __future__ import annotations

import json
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.assistant.schemas import (
    ResearchReportCreate,
    ResearchReportOut,
    ResearchSourceOut,
    SavedProductCreate,
    SavedProductOut,
    SavedSupplierCreate,
    SavedSupplierOut,
    StructuredAssistantData,
)
from app.models.assistant import ResearchReport, ResearchSource, SavedProduct, SavedSupplier
from app.models.business import User


def list_saved_products(db: Session, user: User) -> List[SavedProductOut]:
    rows = (
        db.query(SavedProduct)
        .filter(SavedProduct.user_id == user.id)
        .order_by(SavedProduct.created_at.desc(), SavedProduct.id.desc())
        .all()
    )
    return [
        SavedProductOut(
            id=r.id,
            conversation_id=r.conversation_id,
            name=r.name,
            category=r.category,
            opportunity_score=r.opportunity_score,
            confidence=r.confidence,
            wholesale_price_range=r.wholesale_price_range,
            selling_price_range=r.selling_price_range,
            margin_potential=r.margin_potential,
            investment_required=r.investment_required,
            estimated_demand=r.estimated_demand,
            risk_level=r.risk_level,
            notes=r.notes,
            created_at=r.created_at,
        )
        for r in rows
    ]


def save_product_for_user(db: Session, user: User, payload: SavedProductCreate) -> SavedProductOut:
    existing = (
        db.query(SavedProduct)
        .filter(SavedProduct.user_id == user.id, SavedProduct.name == payload.name.strip())
        .first()
    )
    if existing:
        existing.opportunity_score = payload.opportunity_score
        existing.confidence = payload.confidence
        existing.wholesale_price_range = payload.wholesale_price_range
        existing.selling_price_range = payload.selling_price_range
        existing.margin_potential = payload.margin_potential
        existing.investment_required = payload.investment_required
        existing.estimated_demand = payload.estimated_demand
        existing.risk_level = payload.risk_level
        if payload.notes is not None:
            existing.notes = payload.notes
        db.commit()
        db.refresh(existing)
        row = existing
    else:
        row = SavedProduct(
            user_id=user.id,
            conversation_id=payload.conversation_id,
            name=payload.name.strip()[:200],
            category=payload.category.strip()[:120],
            opportunity_score=payload.opportunity_score,
            confidence=payload.confidence[:24],
            wholesale_price_range=payload.wholesale_price_range,
            selling_price_range=payload.selling_price_range,
            margin_potential=payload.margin_potential,
            investment_required=payload.investment_required,
            estimated_demand=payload.estimated_demand,
            risk_level=payload.risk_level,
            notes=payload.notes,
        )
        db.add(row)
        db.commit()
        db.refresh(row)

    return SavedProductOut(
        id=row.id,
        conversation_id=row.conversation_id,
        name=row.name,
        category=row.category,
        opportunity_score=row.opportunity_score,
        confidence=row.confidence,
        wholesale_price_range=row.wholesale_price_range,
        selling_price_range=row.selling_price_range,
        margin_potential=row.margin_potential,
        investment_required=row.investment_required,
        estimated_demand=row.estimated_demand,
        risk_level=row.risk_level,
        notes=row.notes,
        created_at=row.created_at,
    )


def delete_saved_product(db: Session, user: User, item_id: int) -> None:
    row = (
        db.query(SavedProduct)
        .filter(SavedProduct.id == item_id, SavedProduct.user_id == user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved product not found.")
    db.delete(row)
    db.commit()


def _to_report_out(r: ResearchReport) -> ResearchReportOut:
    structured = None
    if r.structured_data_json:
        try:
            structured = StructuredAssistantData(**json.loads(r.structured_data_json))
        except Exception:
            structured = None

    return ResearchReportOut(
        id=r.id,
        conversation_id=r.conversation_id,
        title=r.title,
        summary=r.summary,
        report_markdown=r.report_markdown,
        structured_data=structured,
        sources=[
            ResearchSourceOut(
                id=s.id,
                title=s.title,
                source_name=s.source_name,
                url=s.url,
                findings=s.findings,
                published_at=s.published_at,
                retrieved_at=s.retrieved_at,
            )
            for s in r.sources
        ],
        created_at=r.created_at,
    )


def list_research_reports(db: Session, user: User) -> List[ResearchReportOut]:
    rows = (
        db.query(ResearchReport)
        .filter(ResearchReport.user_id == user.id)
        .order_by(ResearchReport.created_at.desc(), ResearchReport.id.desc())
        .all()
    )
    return [_to_report_out(r) for r in rows]


def save_research_report(db: Session, user: User, payload: ResearchReportCreate) -> ResearchReportOut:
    summary_text = (payload.summary or payload.report_markdown.strip().splitlines()[0])[:400]
    structured_json = payload.structured_data.model_dump_json() if payload.structured_data else None

    report = ResearchReport(
        user_id=user.id,
        conversation_id=payload.conversation_id,
        title=payload.title.strip()[:220],
        summary=summary_text,
        report_markdown=payload.report_markdown,
        structured_data_json=structured_json,
    )
    db.add(report)
    db.flush()

    if payload.structured_data and payload.structured_data.citations:
        for cit in payload.structured_data.citations:
            db.add(
                ResearchSource(
                    report_id=report.id,
                    title=cit.title[:300],
                    source_name=cit.source_name[:120],
                    url=cit.url[:500],
                    findings=cit.findings,
                    published_at=cit.published_at,
                    retrieved_at=cit.retrieved_at,
                )
            )

    db.commit()
    db.refresh(report)
    return _to_report_out(report)


def delete_research_report(db: Session, user: User, report_id: int) -> None:
    row = (
        db.query(ResearchReport)
        .filter(ResearchReport.id == report_id, ResearchReport.user_id == user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research report not found.")
    db.delete(row)
    db.commit()


def list_saved_suppliers(db: Session, user: User) -> List[SavedSupplierOut]:
    rows = (
        db.query(SavedSupplier)
        .filter(SavedSupplier.user_id == user.id)
        .order_by(SavedSupplier.created_at.desc(), SavedSupplier.id.desc())
        .all()
    )
    return [
        SavedSupplierOut(
            id=r.id,
            conversation_id=r.conversation_id,
            supplier_name=r.supplier_name,
            product=r.product,
            location=r.location,
            listed_price=r.listed_price,
            moq=r.moq,
            website=r.website,
            contact_info=r.contact_info,
            source_url=r.source_url,
            source_name=r.source_name,
            verification_status=r.verification_status,
            notes=r.notes,
            created_at=r.created_at,
        )
        for r in rows
    ]


def save_supplier_for_user(db: Session, user: User, payload: SavedSupplierCreate) -> SavedSupplierOut:
    existing = (
        db.query(SavedSupplier)
        .filter(
            SavedSupplier.user_id == user.id,
            SavedSupplier.supplier_name == payload.supplier_name.strip(),
        )
        .first()
    )
    if existing:
        existing.product = payload.product.strip()[:220]
        existing.location = payload.location
        existing.listed_price = payload.listed_price
        existing.moq = payload.moq
        existing.website = payload.website
        existing.contact_info = payload.contact_info
        existing.source_url = payload.source_url
        existing.source_name = payload.source_name[:120]
        existing.verification_status = payload.verification_status
        if payload.notes is not None:
            existing.notes = payload.notes
        db.commit()
        db.refresh(existing)
        r = existing
    else:
        r = SavedSupplier(
            user_id=user.id,
            conversation_id=payload.conversation_id,
            supplier_name=payload.supplier_name.strip()[:200],
            product=payload.product.strip()[:220],
            location=payload.location,
            listed_price=payload.listed_price,
            moq=payload.moq,
            website=payload.website,
            contact_info=payload.contact_info,
            source_url=payload.source_url,
            source_name=payload.source_name[:120],
            verification_status=payload.verification_status,
            notes=payload.notes,
        )
        db.add(r)
        db.commit()
        db.refresh(r)

    return SavedSupplierOut(
        id=r.id,
        conversation_id=r.conversation_id,
        supplier_name=r.supplier_name,
        product=r.product,
        location=r.location,
        listed_price=r.listed_price,
        moq=r.moq,
        website=r.website,
        contact_info=r.contact_info,
        source_url=r.source_url,
        source_name=r.source_name,
        verification_status=r.verification_status,
        notes=r.notes,
        created_at=r.created_at,
    )


def delete_saved_supplier(db: Session, user: User, item_id: int) -> None:
    row = (
        db.query(SavedSupplier)
        .filter(SavedSupplier.id == item_id, SavedSupplier.user_id == user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved supplier not found.")
    db.delete(row)
    db.commit()
