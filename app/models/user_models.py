# Updated user_models.py with OTP support and IEEE roles
# Using String columns instead of Enum for better compatibility
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database.connection import Base
import enum
from datetime import datetime

class UserRole(enum.Enum):
    ADMIN = "admin"
    EXECUTIVE = "executive"
    IEEE_MEMBER = "ieee_member"
    NON_MEMBER = "non_member"
    USER = "user"  # Legacy role, kept for backward compatibility

class UserStatus(enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    PENDING_VERIFICATION = "pending_verification"  # Added for OTP verification

class OTPType(enum.Enum):
    REGISTRATION = "registration"
    PASSWORD_RESET = "password_reset"
    EMAIL_VERIFICATION = "email_verification"
    LOGIN_VERIFICATION = "login_verification"

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    full_name = Column(String(100), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    # Using String instead of Enum - store enum values as strings
    role = Column(String(20), nullable=False, default="user")
    status = Column(String(30), nullable=False, default="pending_verification")
    is_active = Column(Boolean, default=False)  # Set to False until OTP verification
    is_verified = Column(Boolean, default=False)
    is_mfa_enabled = Column(Boolean, default=False)
    totp_secret = Column(String(32), nullable=True)
    phone_number = Column(String(15), nullable=True)
    profile_picture = Column(String(255), nullable=True)
    last_login = Column(DateTime(timezone=True), nullable=True)
    email_verified_at = Column(DateTime(timezone=True), nullable=True)
    
    # Executive profile fields
    designation = Column(String(255), nullable=True)
    headline = Column(String(255), nullable=True)
    bio = Column(Text, nullable=True)
    branch = Column(String(255), nullable=True)
    achievements = Column(Text, nullable=True)
    profile_image_url = Column(String(1024), nullable=True)
    linkedin_url = Column(String(512), nullable=True)
    github_url = Column(String(512), nullable=True)
    portfolio_url = Column(String(512), nullable=True)
    instagram_url = Column(String(512), nullable=True)  # Added for team page
    # Membership fields
    membership_type = Column(String(20), nullable=True)  # "ieee_member" or "non_member"
    ieee_membership_id = Column(String(50), nullable=True)  # IEEE membership ID if applicable
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    refresh_tokens = relationship("RefreshToken", back_populates="user", cascade="all, delete-orphan")
    password_resets = relationship("PasswordReset", back_populates="user", cascade="all, delete-orphan")
    login_attempts = relationship("LoginAttempt", back_populates="user", cascade="all, delete-orphan")
    otp_codes = relationship("OTPCode", back_populates="user", cascade="all, delete-orphan")
    executive_profile = relationship("ExecutiveProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    events_created = relationship("Event", back_populates="created_by")
    event_registrations = relationship("EventRegistration", back_populates="user")
    
    # Property to get role as enum
    @property
    def role_enum(self):
        """Get role as UserRole enum"""
        try:
            return UserRole(self.role)
        except ValueError:
            return UserRole.USER
    
    # Property to get status as enum
    @property
    def status_enum(self):
        """Get status as UserStatus enum"""
        try:
            return UserStatus(self.status)
        except ValueError:
            return UserStatus.PENDING_VERIFICATION

class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    token = Column(String(255), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    is_revoked = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="refresh_tokens")

class PasswordReset(Base):
    __tablename__ = "password_resets"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    token = Column(String(255), unique=True, index=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    is_used = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="password_resets")

class LoginAttempt(Base):
    __tablename__ = "login_attempts"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    email = Column(String(100), nullable=False)
    ip_address = Column(String(45), nullable=False)
    user_agent = Column(Text, nullable=True)
    is_successful = Column(Boolean, nullable=False)
    failure_reason = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="login_attempts")

class OTPCode(Base):
    __tablename__ = "otp_codes"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    email = Column(String(100), nullable=False)  # For cases where user might not exist yet
    code = Column(String(6), nullable=False)  # 6-digit OTP
    # Using String instead of Enum - store enum values as strings
    otp_type = Column(String(30), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    is_used = Column(Boolean, default=False)
    attempts_count = Column(Integer, default=0)
    max_attempts = Column(Integer, default=3)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    used_at = Column(DateTime(timezone=True), nullable=True)
    ip_address = Column(String(45), nullable=True)

    user = relationship("User", back_populates="otp_codes")
    
    # Property to get otp_type as enum
    @property
    def otp_type_enum(self):
        """Get otp_type as OTPType enum"""
        try:
            return OTPType(self.otp_type)
        except ValueError:
            return OTPType.REGISTRATION

class ExecutiveProfile(Base):
    __tablename__ = "executive_profiles"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    responsibilities = Column(Text, nullable=True)
    expertise = Column(Text, nullable=True)
    projects = Column(Text, nullable=True)
    contact_email = Column(String(255), nullable=True)
    contact_phone = Column(String(32), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=False)

    user = relationship("User", back_populates="executive_profile")

class MembershipCode(Base):
    __tablename__ = "membership_codes"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    code = Column(String(100), unique=True, index=True, nullable=False)
    is_active = Column(Boolean, default=True)
    max_uses = Column(Integer, nullable=True)  # None means unlimited uses
    current_uses = Column(Integer, default=0)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    creator = relationship("User", foreign_keys=[created_by])

