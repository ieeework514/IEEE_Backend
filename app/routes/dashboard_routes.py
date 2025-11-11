# app/routes/dashboard_routes.py - Dashboard endpoints for members and non-members
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.middleware.auth_middleware import get_current_active_user
from app.models.user_models import User, UserRole
from app.models.event_models import Event, EventRegistration
from app.schemas.auth_schemas import DashboardResponse, DashboardStats, UserResponse, UserUpdate
from datetime import datetime, timedelta
from typing import List
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/dashboard", tags=["dashboard"])

def create_dummy_events_if_needed(db: Session, admin_user_id: int = None):
    """Create dummy events if no events exist"""
    event_count = db.query(Event).count()
    
    if event_count == 0:
        logger.info("No events found. Creating dummy events...")
        
        dummy_events = [
            {
                "title": "IEEE Tech Talk: AI & Machine Learning",
                "slug": "ieee-tech-talk-ai-ml",
                "description": "Join us for an exciting tech talk on AI and Machine Learning fundamentals.",
                "location": "Main Auditorium, RGIPT",
                "start_time": datetime.utcnow() + timedelta(days=7),
                "end_time": datetime.utcnow() + timedelta(days=7, hours=2),
                "is_registration_open": True,
                "is_public": True
            },
            {
                "title": "IEEE Workshop: Web Development",
                "slug": "ieee-workshop-web-dev",
                "description": "Hands-on workshop on modern web development technologies.",
                "location": "Computer Lab, RGIPT",
                "start_time": datetime.utcnow() + timedelta(days=14),
                "end_time": datetime.utcnow() + timedelta(days=14, hours=4),
                "is_registration_open": True,
                "is_public": True
            },
            {
                "title": "IEEE Member Exclusive: Networking Event",
                "slug": "ieee-member-networking",
                "description": "Exclusive networking event for IEEE members only.",
                "location": "Conference Hall, RGIPT",
                "start_time": datetime.utcnow() + timedelta(days=21),
                "end_time": datetime.utcnow() + timedelta(days=21, hours=3),
                "is_registration_open": True,
                "is_public": False  # Exclusive to IEEE members
            },
            {
                "title": "IEEE Hackathon 2024",
                "slug": "ieee-hackathon-2024",
                "description": "Annual IEEE hackathon - Build innovative solutions in 24 hours.",
                "location": "Innovation Lab, RGIPT",
                "start_time": datetime.utcnow() + timedelta(days=30),
                "end_time": datetime.utcnow() + timedelta(days=31),
                "is_registration_open": True,
                "is_public": True
            },
            {
                "title": "IEEE Seminar: Cloud Computing",
                "slug": "ieee-seminar-cloud-computing",
                "description": "Learn about cloud computing platforms and services.",
                "location": "Seminar Hall, RGIPT",
                "start_time": datetime.utcnow() + timedelta(days=10),
                "end_time": datetime.utcnow() + timedelta(days=10, hours=2),
                "is_registration_open": True,
                "is_public": True
            }
        ]
        
        for event_data in dummy_events:
            event = Event(
                **event_data,
                created_by_id=admin_user_id
            )
            db.add(event)
        
        try:
            db.commit()
            logger.info(f"Created {len(dummy_events)} dummy events")
        except Exception as e:
            logger.error(f"Error creating dummy events: {e}")
            db.rollback()

def user_to_response(user: User) -> UserResponse:
    """Convert User model to UserResponse schema"""
    from app.schemas.auth_schemas import UserRole as UR, UserStatus as US, MembershipType
    try:
        return UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            role=UR(user.role) if isinstance(user.role, str) else UR(str(user.role)),  # user.role is a string
            status=US(user.status) if isinstance(user.status, str) else US(str(user.status)),  # user.status is a string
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
            instagram_url=user.instagram_url,  # Added for team page
            membership_type=MembershipType(user.membership_type) if user.membership_type else None,
            ieee_membership_id=user.ieee_membership_id,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )
    except Exception as e:
        logger.error(f"Error converting user to response: {e}")
        raise

@router.get("/", response_model=DashboardResponse)
async def get_dashboard(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get dashboard data based on user role"""
    
    # Create dummy events if none exist
    create_dummy_events_if_needed(db, admin_user_id=current_user.id if current_user.role == UserRole.ADMIN.value else None)
    
    # Get user's registered events
    registered_events = db.query(EventRegistration).filter(
        EventRegistration.user_id == current_user.id
    ).all()
    
    registered_event_ids = [reg.event_id for reg in registered_events]
    
    # Get all events
    all_events = db.query(Event).all()
    
    # Get upcoming events (using start_time instead of event_date)
    upcoming_events = db.query(Event).filter(
        Event.start_time >= datetime.utcnow()
    ).order_by(Event.start_time.asc()).limit(10).all()
    
    # Calculate stats
    stats = DashboardStats(
        total_events=len(all_events),
        upcoming_events=len(upcoming_events),
        registered_events=len(registered_events),
        announcements=0  # Placeholder for future announcements feature
    )
    
    # Prepare events data
    upcoming_events_data = []
    for event in upcoming_events:
        upcoming_events_data.append({
            "id": event.id,
            "title": event.title,
            "description": event.description,
            "event_date": event.start_time.isoformat() if event.start_time else None,  # Use start_time
            "location": event.location,
            "is_registered": event.id in registered_event_ids
        })
    
    # Role-specific data
    learning_resources = []
    projects = []
    team_members = []
    announcements = []
    
    if current_user.role == UserRole.IEEE_MEMBER.value:  # Compare with string value
        # IEEE Member specific data
        learning_resources = [
            {"id": 1, "title": "IEEE Learning Resources", "type": "document", "url": "#"},
            {"id": 2, "title": "Technical Workshops Archive", "type": "video", "url": "#"},
        ]
        
        projects = [
            {"id": 1, "title": "Current Projects", "status": "active", "members": 5},
        ]
        
        # Get other IEEE members
        ieee_members = db.query(User).filter(
            User.role == UserRole.IEEE_MEMBER.value,  # Compare with string value
            User.id != current_user.id,
            User.is_active == True
        ).limit(10).all()
        
        team_members = [
            {
                "id": member.id,
                "name": member.full_name,
                "email": member.email,
                "designation": member.designation
            }
            for member in ieee_members
        ]
        
        announcements = [
            {"id": 1, "title": "IEEE Member Exclusive Event", "date": datetime.utcnow().isoformat()},
        ]
    elif current_user.role == UserRole.NON_MEMBER.value:  # Compare with string value
        # Non-Member specific data
        announcements = [
            {"id": 1, "title": "Join IEEE Today!", "date": datetime.utcnow().isoformat()},
        ]
    
    return DashboardResponse(
        user=user_to_response(current_user),
        stats=stats,
        upcoming_events=upcoming_events_data,
        announcements=announcements,
        learning_resources=learning_resources,
        projects=projects,
        team_members=team_members
    )

@router.get("/events", response_model=List[dict])
async def get_dashboard_events(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get events for dashboard"""
    # Create dummy events if none exist
    create_dummy_events_if_needed(db, admin_user_id=current_user.id if current_user.role == UserRole.ADMIN.value else None)
    
    if current_user.role == UserRole.IEEE_MEMBER.value:  # Compare with string value
        # IEEE members can see all events
        events = db.query(Event).filter(
            Event.start_time >= datetime.utcnow()  # Use start_time instead of event_date
        ).order_by(Event.start_time.asc()).all()
    else:
        # Non-members see public events only
        events = db.query(Event).filter(
            Event.start_time >= datetime.utcnow(),  # Use start_time instead of event_date
            Event.is_public == True  # Assuming there's an is_public field
        ).order_by(Event.start_time.asc()).all()
    
    registered_events = db.query(EventRegistration).filter(
        EventRegistration.user_id == current_user.id
    ).all()
    registered_event_ids = [reg.event_id for reg in registered_events]
    
    return [
        {
            "id": event.id,
            "title": event.title,
            "description": event.description,
            "event_date": event.start_time.isoformat() if event.start_time else None,  # Use start_time
            "location": event.location,
            "is_registered": event.id in registered_event_ids,
            "is_exclusive": current_user.role != UserRole.IEEE_MEMBER.value and not getattr(event, 'is_public', True)  # Compare with string value
        }
        for event in events
    ]

@router.put("/profile", response_model=UserResponse)
async def update_profile(
    profile_data: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Update user profile (IEEE members only)"""
    # Only IEEE members can update their profile
    if current_user.role != UserRole.IEEE_MEMBER.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only IEEE members can update their profile"
        )
    
    # Update user fields
    update_data = profile_data.model_dump(exclude_unset=True)
    
    for field, value in update_data.items():
        if hasattr(current_user, field):
            setattr(current_user, field, value)
    
    db.commit()
    db.refresh(current_user)
    
    return user_to_response(current_user)

