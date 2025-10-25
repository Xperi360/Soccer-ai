from __future__ import annotations
from datetime import datetime
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from app.db import get_session
from app.models import Lease, Notice, NoticeType, Evidence, ImmutableDocument
from app.schemas import NoticeRequest, NoticeOut
from app.services import (
    ensure_notice_required_fields,
    compute_notice_schedule,
    generate_notice_pdf_content,
    write_immutable_pdf,
)
import os

router = APIRouter()


@router.post("/generate", response_model=NoticeOut)
def generate_notice(payload: NoticeRequest):
    with get_session() as db:
        lease = db.query(Lease).get(payload.lease_id)
        if not lease:
            raise HTTPException(status_code=404, detail="Lease not found")
        ensure_notice_required_fields(
            payload.landlord_name,
            payload.landlord_address,
            payload.tenant_name,
            payload.tenant_address,
            payload.grounds,
        )
        quit_end, tl4_date = compute_notice_schedule(lease.tenancy_type, payload.issue_date)
        # Generate PDF
        pdf_payload = {
            "notice_type": payload.notice_type,
            "lease_id": lease.id,
            "issue_date": payload.issue_date,
            "landlord_name": payload.landlord_name,
            "landlord_address": payload.landlord_address,
            "tenant_name": payload.tenant_name,
            "tenant_address": payload.tenant_address,
            "grounds": payload.grounds,
            "quit_notice_end": quit_end,
            "tl4_intention_date": tl4_date,
        }
        content = generate_notice_pdf_content(pdf_payload)
        storage_dir = "/workspace/app/storage/notices"
        pdf_path = write_immutable_pdf(content, storage_dir, f"notice-{payload.notice_type.lower()}-lease{lease.id}")

        notice = Notice(
            lease_id=lease.id,
            notice_type=NoticeType(payload.notice_type),
            issue_date=datetime.combine(payload.issue_date, datetime.min.time()),
            required_fields_valid=True,
            generated_pdf_path=pdf_path,
        )
        db.add(notice)
        db.flush()
        # Track immutable document with hash
        with open(pdf_path, "rb") as f:
            import hashlib
            digest = hashlib.sha256(f.read()).hexdigest()
        imm = ImmutableDocument(notice_id=notice.id, path=pdf_path, sha256=digest)
        db.add(imm)
        db.flush()
        db.refresh(notice)
        return notice


@router.post("/{notice_id}/supersede", response_model=NoticeOut)
def supersede_notice(notice_id: int, payload: NoticeRequest):
    # Create a new notice that supersedes a prior one; keep original immutable
    with get_session() as db:
        prior = db.query(Notice).get(notice_id)
        if not prior:
            raise HTTPException(status_code=404, detail="Notice not found")
        lease = db.query(Lease).get(payload.lease_id)
        if not lease or lease.id != prior.lease_id:
            raise HTTPException(status_code=400, detail="Lease mismatch for superseding notice")
        ensure_notice_required_fields(
            payload.landlord_name,
            payload.landlord_address,
            payload.tenant_name,
            payload.tenant_address,
            payload.grounds,
        )
        quit_end, tl4_date = compute_notice_schedule(lease.tenancy_type, payload.issue_date)
        pdf_payload = {
            "notice_type": payload.notice_type,
            "lease_id": lease.id,
            "issue_date": payload.issue_date,
            "landlord_name": payload.landlord_name,
            "landlord_address": payload.landlord_address,
            "tenant_name": payload.tenant_name,
            "tenant_address": payload.tenant_address,
            "grounds": payload.grounds,
            "quit_notice_end": quit_end,
            "tl4_intention_date": tl4_date,
            "supersedes_notice_id": prior.id,
        }
        content = generate_notice_pdf_content(pdf_payload)
        storage_dir = "/workspace/app/storage/notices"
        pdf_path = write_immutable_pdf(content, storage_dir, f"notice-{payload.notice_type.lower()}-lease{lease.id}")
        new_notice = Notice(
            lease_id=lease.id,
            notice_type=NoticeType(payload.notice_type),
            issue_date=datetime.combine(payload.issue_date, datetime.min.time()),
            required_fields_valid=True,
            generated_pdf_path=pdf_path,
            supersedes_notice_id=prior.id,
        )
        db.add(new_notice)
        db.flush()
        # Log immutable doc with link to prior
        with open(pdf_path, "rb") as f:
            import hashlib
            digest = hashlib.sha256(f.read()).hexdigest()
        imm = ImmutableDocument(notice_id=new_notice.id, path=pdf_path, sha256=digest)
        db.add(imm)
        db.flush()
        db.refresh(new_notice)
        return new_notice


@router.post("/{notice_id}/evidence")
def upload_evidence(notice_id: int, file: UploadFile = File(...)):
    with get_session() as db:
        notice = db.query(Notice).get(notice_id)
        if not notice:
            raise HTTPException(status_code=404, detail="Notice not found")
        storage_dir = "/workspace/app/storage/evidence"
        os.makedirs(storage_dir, exist_ok=True)
        dest_path = os.path.join(storage_dir, f"notice{notice_id}-{file.filename}")
        # Save file
        with open(dest_path, "wb") as f:
            f.write(file.file.read())
        os.chmod(dest_path, 0o444)
        ev = Evidence(notice_id=notice.id, file_path=dest_path)
        db.add(ev)
        db.flush()
        return {"ok": True, "path": dest_path}
