# app/schemas/auth_schemas.py - Updated with OTP support and IEEE roles
from pydantic import BaseModel, EmailStr, field_validator
from typing import Optional, List
from datetime import datetime
from enum import Enum

class UserRole(str, Enum):
    ADMIN = "admin"
    EXECUTIVE = "executive"
    IEEE_MEMBER = "ieee_member"
    NON_MEMBER = "non_member"
    USER = "user"  # Legacy role

class UserStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    PENDING_VERIFICATION = "pending_verification"

class OTPType(str, Enum):
    REGISTRATION = "registration"
    PASSWORD_RESET = "password_reset"
    EMAIL_VERIFICATION = "email_verification"
    LOGIN_VERIFICATION = "login_verification"

# Base User Schemas
class MembershipType(str, Enum):
    IEEE_MEMBER = "ieee_member"
    NON_MEMBER = "non_member"

class UserBase(BaseModel):
    username: str
    email: EmailStr
    full_name: str
    role: UserRole = UserRole.USER
    phone_number: Optional[str] = None
    membership_type: Optional[MembershipType] = None
    ieee_membership_id: Optional[str] = None

class UserCreate(UserBase):
    password: str
    membership_code: Optional[str] = None  # Required if membership_type is IEEE_MEMBER
    
    @field_validator('membership_code')
    @classmethod
    def validate_membership_code(cls, v, info):
        membership_type = info.data.get('membership_type')
        if membership_type == MembershipType.IEEE_MEMBER and not v:
            raise ValueError('Membership code is required for IEEE members')
        if membership_type == MembershipType.NON_MEMBER and v:
            raise ValueError('Membership code should not be provided for non-members')
        return v
    
    @field_validator('password')
    @classmethod
    def validate_password(cls, v):
        if len(v) < 6:
            raise ValueError('Password must be at least 6 characters long')
        if not any(c.isupper() for c in v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not any(c.isdigit() for c in v):
            raise ValueError('Password must contain at least one number')
        if not any(c in '!@#$%^&*()_+-=[]{}|;:,.<>?' for c in v):
            raise ValueError('Password must contain at least one special character')
        return v
    
    @field_validator('username')
    @classmethod
    def validate_username(cls, v):
        if len(v) < 3:
            raise ValueError('Username must be at least 3 characters long')
        if len(v) > 30:
            raise ValueError('Username must not exceed 30 characters')
        if not v.replace('_', '').isalnum():
            raise ValueError('Username can only contain letters, numbers, and underscores')
        return v

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    phone_number: Optional[str] = None
    profile_picture: Optional[str] = None
    designation: Optional[str] = None  # POR (Position of Responsibility)
    headline: Optional[str] = None
    bio: Optional[str] = None  # About section
    branch: Optional[str] = None
    achievements: Optional[str] = None
    profile_image_url: Optional[str] = None  # Photo URL for team page
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    instagram_url: Optional[str] = None  # Added for team page

class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    role: UserRole
    status: UserStatus
    is_active: bool
    is_verified: bool
    is_mfa_enabled: bool
    phone_number: Optional[str]
    profile_picture: Optional[str]
    last_login: Optional[datetime]
    email_verified_at: Optional[datetime]
    designation: Optional[str] = None
    headline: Optional[str] = None
    bio: Optional[str] = None
    branch: Optional[str] = None
    achievements: Optional[str] = None
    profile_image_url: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    instagram_url: Optional[str] = None  # Added for team page
    membership_type: Optional[MembershipType] = None
    ieee_membership_id: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True

# OTP Related Schemas
class OTPRequest(BaseModel):
    email: EmailStr
    otp_type: OTPType = OTPType.REGISTRATION

class OTPVerification(BaseModel):
    email: EmailStr
    otp_code: str
    otp_type: OTPType = OTPType.REGISTRATION

class OTPResponse(BaseModel):
    message: str
    expires_in: int  # seconds
    can_resend_in: Optional[int] = None  # seconds

# Registration with OTP Schemas
class RegistrationInitiate(UserCreate):
    """Schema for initiating registration - creates user and sends OTP"""
    pass

class RegistrationComplete(BaseModel):
    """Schema for completing registration with OTP verification"""
    email: EmailStr
    otp_code: str

class RegistrationResponse(BaseModel):
    message: str
    user_id: Optional[int] = None
    requires_verification: bool = True
    expires_in: int  # OTP expiry in seconds

# Token Schemas
class TokenResponse(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    expires_in: int
    user: Optional[UserResponse] = None
    mfa_required: Optional[bool] = False

class RefreshTokenRequest(BaseModel):
    refresh_token: str

# Password Related Schemas
class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str
    
    @field_validator('new_password')
    @classmethod
    def validate_new_password(cls, v):
        if len(v) < 6:
            raise ValueError('Password must be at least 6 characters long')
        if not any(c.isupper() for c in v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not any(c.isdigit() for c in v):
            raise ValueError('Password must contain at least one number')
        if not any(c in '!@#$%^&*()_+-=[]{}|;:,.<>?' for c in v):
            raise ValueError('Password must contain at least one special character')
        return v

class PasswordResetRequest(BaseModel):
    email: EmailStr

class PasswordResetVerify(BaseModel):
    email: EmailStr
    otp_code: str
    new_password: str

# MFA Schemas
class MFASetupResponse(BaseModel):
    secret: str
    qr_code: str
    backup_codes: List[str]

class MFAVerifyRequest(BaseModel):
    otp_code: str

# Status Check Schemas
# Membership Code Schemas
class MembershipCodeCreate(BaseModel):
    code: str
    max_uses: Optional[int] = None  # None means unlimited
    expires_at: Optional[datetime] = None

class MembershipCodeResponse(BaseModel):
    id: int
    code: str
    is_active: bool
    max_uses: Optional[int]
    current_uses: int
    expires_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True

# Dashboard Schemas
class DashboardStats(BaseModel):
    total_events: int
    upcoming_events: int
    registered_events: int
    announcements: int

class DashboardResponse(BaseModel):
    user: UserResponse
    stats: DashboardStats
    upcoming_events: List[dict] = []
    announcements: List[dict] = []
    learning_resources: List[dict] = []  # For IEEE members only
    projects: List[dict] = []  # For IEEE members only
    team_members: List[dict] = []  # For IEEE members only

