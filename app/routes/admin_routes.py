# app/routes/admin_routes.py - Comprehensive admin endpoints
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from app.database.connection import get_db
from app.middleware.auth_middleware import require_admin_role
from app.models.user_models import User, UserRole, UserStatus, MembershipCode
from app.models.event_models import Event, EventRegistration
from app.schemas.auth_schemas import UserResponse, MembershipCodeCreate, MembershipCodeResponse
from pydantic import BaseModel
from datetime import datetime
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/admin", tags=["admin"])

# Schemas for admin operations
class EventCreate(BaseModel):
    title: str
    slug: str
    description: Optional[str] = None
    location: Optional[str] = None
    cover_image_url: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    is_registration_open: bool = True
    event_date: Optional[datetime] = None  # Alias for start_time
    is_public: bool = True

class EventUpdate(BaseModel):
    title: Optional[str] = None
    slug: Optional[str] = None
    description: Optional[str] = None
    location: Optional[str] = None
    cover_image_url: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    is_registration_open: Optional[bool] = None
    event_date: Optional[datetime] = None
    is_public: Optional[bool] = None

class EventResponse(BaseModel):
    id: int
    title: str
    slug: str
    description: Optional[str]
    location: Optional[str]
    cover_image_url: Optional[str]
    start_time: Optional[datetime]
    end_time: Optional[datetime]
    event_date: Optional[datetime]
    is_registration_open: bool
    is_public: bool
    created_by_id: Optional[int]
    created_at: datetime
    updated_at: Optional[datetime]
    registration_count: int = 0

    class Config:
        from_attributes = True

class UserUpdateAdmin(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None
    status: Optional[str] = None
    is_active: Optional[bool] = None
    membership_type: Optional[str] = None
    ieee_membership_id: Optional[str] = None

class RegistrationResponse(BaseModel):
    id: int
    event_id: int
    event_title: str
    user_id: Optional[int]
    participant_name: str
    participant_email: str
    participant_phone: Optional[str]
    additional_details: Optional[str]
    registered_at: datetime

    class Config:
        from_attributes = True

class AdminStats(BaseModel):
    total_users: int
    active_users: int
    ieee_members: int
    non_members: int
    total_events: int
    upcoming_events: int
    total_registrations: int
    pending_registrations: int
    active_membership_codes: int

def user_to_response(user: User) -> UserResponse:
    """Convert User model to UserResponse schema"""
    from app.schemas.auth_schemas import UserRole as UR, UserStatus as US, MembershipType
    try:
        return UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            role=UR(user.role.value) if hasattr(user.role, 'value') else UR(str(user.role)),
            status=US(user.status.value) if hasattr(user.status, 'value') else US(str(user.status)),
            is_active=user.is_active,
            is_verified=user.is_verified,
            is_mfa_enabled=user.is_mfa_enabled,
            phone_number=user.phone_number,
            profile_picture=user.profile_picture,
            last_login=user.last_login,
            email_verified_at=user.email_verified_at,
            designation=user.designation,
            headline=user.headline,
            bio=user.bio,
            branch=user.branch,
            achievements=user.achievements,
            profile_image_url=user.profile_image_url,
            linkedin_url=user.linkedin_url,
            github_url=user.github_url,
            portfolio_url=user.portfolio_url,
            membership_type=MembershipType(user.membership_type) if user.membership_type else None,
            ieee_membership_id=user.ieee_membership_id,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )
    except Exception as e:
        logger.error(f"Error converting user to response: {e}")
        raise

# ========== STATISTICS ==========
@router.get("/stats", response_model=AdminStats)
async def get_admin_stats(
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """Get admin dashboard statistics"""
    total_users = db.query(User).count()
    active_users = db.query(User).filter(User.is_active == True).count()
    ieee_members = db.query(User).filter(User.role == UserRole.IEEE_MEMBER.value).count()
    non_members = db.query(User).filter(User.role == UserRole.NON_MEMBER.value).count()
    
    total_events = db.query(Event).count()
    upcoming_events = db.query(Event).filter(Event.start_time >= datetime.utcnow()).count()
    
    total_registrations = db.query(EventRegistration).count()
    pending_registrations = db.query(EventRegistration).count()  # Can add status field later
    
    active_membership_codes = db.query(MembershipCode).filter(MembershipCode.is_active == True).count()
    
    return AdminStats(
        total_users=total_users,
        active_users=active_users,
        ieee_members=ieee_members,
        non_members=non_members,
        total_events=total_events,
        upcoming_events=upcoming_events,
        total_registrations=total_registrations,
        pending_registrations=pending_registrations,
        active_membership_codes=active_membership_codes
    )

# ========== USER MANAGEMENT ==========
@router.get("/users", response_model=List[UserResponse])
async def list_users(
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    role: Optional[str] = None,
    status_filter: Optional[str] = None
):
    """List all users with pagination and filters"""
    query = db.query(User)
    
    if role:
        try:
            role_enum = UserRole[role.upper()]
            query = query.filter(User.role == role_enum.value)  # Compare with string value
        except KeyError:
            pass
    
    if status_filter:
        try:
            status_enum = UserStatus[status_filter.upper()]
            query = query.filter(User.status == status_enum.value)  # Compare with string value
        except KeyError:
            pass
    
    users = query.order_by(desc(User.created_at)).offset(skip).limit(limit).all()
    return [user_to_response(user) for user in users]

@router.get("/users/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """Get a specific user"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user_to_response(user)

@router.patch("/users/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    user_data: UserUpdateAdmin,
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """Update a user (Admin only)"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Prevent admin from modifying themselves
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot modify your own account from admin panel")
    
    if user_data.full_name:
        user.full_name = user_data.full_name
    if user_data.email:
        # Check if email already exists
        existing = db.query(User).filter(User.email == user_data.email, User.id != user_id).first()
        if existing:
            raise HTTPException(status_code=400, detail="Email already in use")
        user.email = user_data.email
    if user_data.role:
        try:
            role_enum = UserRole[user_data.role.upper()]
            user.role = role_enum.value  # Store as string
        except KeyError:
            raise HTTPException(status_code=400, detail="Invalid role")
    if user_data.status:
        try:
            status_enum = UserStatus[user_data.status.upper()]
            user.status = status_enum.value  # Store as string
        except KeyError:
            raise HTTPException(status_code=400, detail="Invalid status")
    if user_data.is_active is not None:
        user.is_active = user_data.is_active
    if user_data.membership_type:
        user.membership_type = user_data.membership_type
    if user_data.ieee_membership_id is not None:
        user.ieee_membership_id = user_data.ieee_membership_id
    
    db.commit()
    db.refresh(user)
    return user_to_response(user)

@router.delete("/users/{user_id}")
async def delete_user(
    user_id: int,
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """Delete a user (Admin only)"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot delete your own account")
    
    db.delete(user)
    db.commit()
    return {"message": "User deleted successfully"}

# ========== EVENT MANAGEMENT ==========
@router.post("/events", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
async def create_event(
    event_data: EventCreate,
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """Create a new event"""
    # Check if slug already exists
    existing = db.query(Event).filter(Event.slug == event_data.slug).first()
    if existing:
        raise HTTPException(status_code=400, detail="Event slug already exists")
    
    event = Event(
        title=event_data.title,
        slug=event_data.slug,
        description=event_data.description,
        location=event_data.location,
        cover_image_url=event_data.cover_image_url,
        start_time=event_data.start_time or event_data.event_date,
        end_time=event_data.end_time,
        is_registration_open=event_data.is_registration_open,
        created_by_id=current_user.id
    )
    
    # Add is_public if it exists in the model
    if hasattr(Event, 'is_public'):
        event.is_public = event_data.is_public
    
    db.add(event)
    db.commit()
    db.refresh(event)
    
    # Get registration count
    reg_count = db.query(EventRegistration).filter(EventRegistration.event_id == event.id).count()
    
    result = EventResponse.model_validate(event)
    result.registration_count = reg_count
    result.event_date = event.start_time
    return result

@router.get("/events", response_model=List[EventResponse])
async def list_events(
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000)
):
    """List all events"""
    events = db.query(Event).order_by(desc(Event.created_at)).offset(skip).limit(limit).all()
    
    result = []
    for event in events:
        reg_count = db.query(EventRegistration).filter(EventRegistration.event_id == event.id).count()
        event_response = EventResponse.model_validate(event)
        event_response.registration_count = reg_count
        event_response.event_date = event.start_time
        result.append(event_response)
    
    return result

@router.get("/events/{event_id}", response_model=EventResponse)
async def get_event(
    event_id: int,
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """Get a specific event"""
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    reg_count = db.query(EventRegistration).filter(EventRegistration.event_id == event.id).count()
    result = EventResponse.model_validate(event)
    result.registration_count = reg_count
    result.event_date = event.start_time
    return result

@router.patch("/events/{event_id}", response_model=EventResponse)
async def update_event(
    event_id: int,
    event_data: EventUpdate,
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """Update an event"""
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    if event_data.title:
        event.title = event_data.title
    if event_data.slug:
        existing = db.query(Event).filter(Event.slug == event_data.slug, Event.id != event_id).first()
        if existing:
            raise HTTPException(status_code=400, detail="Event slug already exists")
        event.slug = event_data.slug
    if event_data.description is not None:
        event.description = event_data.description
    if event_data.location is not None:
        event.location = event_data.location
    if event_data.cover_image_url is not None:
        event.cover_image_url = event_data.cover_image_url
    if event_data.start_time or event_data.event_date:
        event.start_time = event_data.start_time or event_data.event_date
    if event_data.end_time is not None:
        event.end_time = event_data.end_time
    if event_data.is_registration_open is not None:
        event.is_registration_open = event_data.is_registration_open
    if event_data.is_public is not None and hasattr(Event, 'is_public'):
        event.is_public = event_data.is_public
    
    db.commit()
    db.refresh(event)
    
    reg_count = db.query(EventRegistration).filter(EventRegistration.event_id == event.id).count()
    result = EventResponse.model_validate(event)
    result.registration_count = reg_count
    result.event_date = event.start_time
    return result

@router.delete("/events/{event_id}")
async def delete_event(
    event_id: int,
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """Delete an event"""
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    db.delete(event)
    db.commit()
    return {"message": "Event deleted successfully"}

# ========== REGISTRATION MANAGEMENT ==========
@router.get("/registrations", response_model=List[RegistrationResponse])
async def list_registrations(
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db),
    event_id: Optional[int] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000)
):
    """List all event registrations"""
    query = db.query(EventRegistration)
    
    if event_id:
        query = query.filter(EventRegistration.event_id == event_id)
    
    registrations = query.order_by(desc(EventRegistration.registered_at)).offset(skip).limit(limit).all()
    
    result = []
    for reg in registrations:
        event = db.query(Event).filter(Event.id == reg.event_id).first()
        reg_response = RegistrationResponse.model_validate(reg)
        reg_response.event_title = event.title if event else "Unknown Event"
        result.append(reg_response)
    
    return result

@router.get("/registrations/{registration_id}", response_model=RegistrationResponse)
async def get_registration(
    registration_id: int,
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """Get a specific registration"""
    registration = db.query(EventRegistration).filter(EventRegistration.id == registration_id).first()
    if not registration:
        raise HTTPException(status_code=404, detail="Registration not found")
    
    event = db.query(Event).filter(Event.id == registration.event_id).first()
    result = RegistrationResponse.model_validate(registration)
    result.event_title = event.title if event else "Unknown Event"
    return result

@router.delete("/registrations/{registration_id}")
async def delete_registration(
    registration_id: int,
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """Delete a registration"""
    registration = db.query(EventRegistration).filter(EventRegistration.id == registration_id).first()
    if not registration:
        raise HTTPException(status_code=404, detail="Registration not found")
    
    db.delete(registration)
    db.commit()
    return {"message": "Registration deleted successfully"}

# ========== EXPORT REGISTRATIONS ==========
@router.get("/events/{event_id}/export")
async def export_event_registrations(
    event_id: int,
    current_user: User = Depends(require_admin_role),
    db: Session = Depends(get_db)
):
    """Export event registrations as JSON"""
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    registrations = db.query(EventRegistration).filter(EventRegistration.event_id == event_id).all()
    
    return {
        "event": {
            "id": event.id,
            "title": event.title,
            "slug": event.slug
        },
        "registrations": [
            {
                "id": reg.id,
                "participant_name": reg.participant_name,
                "participant_email": reg.participant_email,
                "participant_phone": reg.participant_phone,
                "additional_details": reg.additional_details,
                "registered_at": reg.registered_at.isoformat() if reg.registered_at else None
            }
            for reg in registrations
        ],
        "total": len(registrations)
    }

