# app/routes/auth_routes.py - IEEE Backend Auth Routes
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.services.auth_service import AuthService
from app.schemas.auth_schemas import *
from app.middleware.auth_middleware import get_current_active_user, get_client_ip
from app.models.user_models import User, OTPType
from app.core.security import ACCESS_TOKEN_EXPIRE_MINUTES, SecurityManager
from pydantic import BaseModel
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)
router = APIRouter()

def user_to_response(user: User) -> UserResponse:
    """Convert User model to UserResponse schema"""
    try:
        # Try direct validation first (Pydantic v2 should handle SQLAlchemy models)
        return UserResponse.model_validate(user)
    except Exception:
        # Fallback: manual conversion for enum handling
        return UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            role=UserRole(user.role) if isinstance(user.role, str) else UserRole(str(user.role)),  # user.role is a string
            status=UserStatus(user.status) if isinstance(user.status, str) else UserStatus(str(user.status)),  # user.status is a string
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
            created_at=user.created_at,
            updated_at=user.updated_at,
        )

# Registration endpoints with OTP
@router.post("/register/initiate", response_model=RegistrationResponse, status_code=status.HTTP_201_CREATED)
async def initiate_registration(
    user_data: RegistrationInitiate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Initiate registration process - creates user and sends OTP"""
    auth_service = AuthService(db)
    ip_address = get_client_ip(request)
    
    try:
        result = auth_service.initiate_registration(user_data, ip_address)
        return RegistrationResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Registration initiation failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed. Please try again."
        )

@router.post("/register/complete", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def complete_registration(
    registration_data: RegistrationComplete,
    db: Session = Depends(get_db)
):
    """Complete registration by verifying OTP"""
    auth_service = AuthService(db)
    
    try:
        user = auth_service.complete_registration(registration_data)
        return user_to_response(user)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Registration completion failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration completion failed. Please try again."
        )

@router.post("/register", response_model=RegistrationResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Legacy registration endpoint - redirects to initiate registration"""
    return await initiate_registration(RegistrationInitiate(**user_data.model_dump()), request, db)

# OTP management endpoints
@router.post("/otp/resend", response_model=OTPResponse)
async def resend_otp(
    otp_request: OTPRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    """Resend OTP code"""
    auth_service = AuthService(db)
    ip_address = get_client_ip(request)
    
    try:
        result = auth_service.resend_otp(
            email=otp_request.email,
            otp_type=otp_request.otp_type,
            ip_address=ip_address
        )
        return OTPResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"OTP resend failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to resend OTP. Please try again."
        )

# Login endpoints
class LoginRequest(BaseModel):
    email: str
    password: str
    remember_me: bool = False

@router.post("/login", response_model=TokenResponse)
async def login(
    request: Request,
    login_request: LoginRequest,
    db: Session = Depends(get_db)
):
    """User login endpoint"""
    auth_service = AuthService(db)
    logger.info(f"Login attempt for email: {login_request.email}")
    
    try:
        login_data = UserLogin(email=login_request.email, password=login_request.password)
        ip_address = get_client_ip(request)
        user_agent = request.headers.get("User-Agent", "")
        
        user = auth_service.authenticate_user(login_data, ip_address, user_agent)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        access_token, refresh_token = auth_service.create_tokens(user)
        
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=user_to_response(user)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login failed: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Login failed: {str(e)}"
        )

@router.post("/refresh", response_model=dict)
async def refresh_token(
    token_data: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    """Refresh access token using refresh token"""
    auth_service = AuthService(db)
    
    try:
        access_token = auth_service.refresh_access_token(token_data.refresh_token)
        
        if not access_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Token refresh failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Token refresh failed. Please try again."
        )

@router.post("/logout")
async def logout(
    token_data: RefreshTokenRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """User logout endpoint"""
    auth_service = AuthService(db)
    
    try:
        auth_service.revoke_refresh_token(token_data.refresh_token)
        return {"message": "Successfully logged out"}
    except Exception as e:
        logger.error(f"Logout failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Logout failed. Please try again."
        )

# User management endpoints
@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_active_user)):
    """Get current user information"""
    return user_to_response(current_user)

@router.put("/me", response_model=UserResponse)
async def update_current_user(
    user_data: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Update current user information"""
    auth_service = AuthService(db)
    
    try:
        updated_user = auth_service.update_user(current_user.id, user_data)
        return user_to_response(updated_user)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"User update failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update user information."
        )

@router.post("/change-password")
async def change_password(
    password_data: PasswordChangeRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Change user password"""
    auth_service = AuthService(db)
    
    try:
        success = auth_service.change_password(
            current_user.id, 
            password_data.current_password, 
            password_data.new_password
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid current password"
            )
        
        return {"message": "Password changed successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Password change failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Password change failed. Please try again."
        )

