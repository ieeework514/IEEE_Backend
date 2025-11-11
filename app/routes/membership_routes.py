# app/routes/membership_routes.py - Admin endpoints for managing membership codes
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.middleware.auth_middleware import get_current_active_user, require_admin_role
from app.models.user_models import User, MembershipCode
from app.schemas.auth_schemas import MembershipCodeCreate, MembershipCodeResponse
from datetime import datetime
from typing import List
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/admin/membership-codes", tags=["admin"])

@router.post("/", response_model=MembershipCodeResponse, status_code=status.HTTP_201_CREATED)
async def create_membership_code(
    code_data: MembershipCodeCreate,
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """Create a new membership code (Admin only)"""
    # Check if code already exists
    existing_code = db.query(MembershipCode).filter(
        MembershipCode.code == code_data.code
    ).first()
    
    if existing_code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Membership code already exists"
        )
    
    membership_code = MembershipCode(
        code=code_data.code,
        max_uses=code_data.max_uses,
        expires_at=code_data.expires_at,
        created_by=current_user.id
    )
    
    db.add(membership_code)
    db.commit()
    db.refresh(membership_code)
    
    return MembershipCodeResponse.model_validate(membership_code)

@router.get("/", response_model=List[MembershipCodeResponse])
async def list_membership_codes(
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """List all membership codes (Admin only)"""
    codes = db.query(MembershipCode).order_by(MembershipCode.created_at.desc()).all()
    return [MembershipCodeResponse.model_validate(code) for code in codes]

@router.get("/{code_id}", response_model=MembershipCodeResponse)
async def get_membership_code(
    code_id: int,
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """Get a specific membership code (Admin only)"""
    code = db.query(MembershipCode).filter(MembershipCode.id == code_id).first()
    if not code:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership code not found"
        )
    return MembershipCodeResponse.model_validate(code)

@router.patch("/{code_id}/deactivate")
async def deactivate_membership_code(
    code_id: int,
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """Deactivate a membership code (Admin only)"""
    code = db.query(MembershipCode).filter(MembershipCode.id == code_id).first()
    if not code:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership code not found"
        )
    
    code.is_active = False
    db.commit()
    
    return {"message": "Membership code deactivated successfully"}

@router.delete("/{code_id}")
async def delete_membership_code(
    code_id: int,
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """Delete a membership code (Admin only)"""
    code = db.query(MembershipCode).filter(MembershipCode.id == code_id).first()
    if not code:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership code not found"
        )
    
    db.delete(code)
    db.commit()
    
    return {"message": "Membership code deleted successfully"}

