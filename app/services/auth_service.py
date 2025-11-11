# app/services/auth_service.py - IEEE Backend with OTP support
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from app.models.user_models import User, RefreshToken, PasswordReset, LoginAttempt, UserRole, UserStatus, OTPCode, OTPType, MembershipCode
from app.schemas.auth_schemas import UserCreate, UserLogin, UserUpdate, RegistrationComplete
from app.core.security import SecurityManager
from app.services.email_service import EmailService
from datetime import datetime, timedelta
from typing import Optional, Tuple
import random
import logging

logger = logging.getLogger(__name__)

class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.security = SecurityManager()
        self.email_service = EmailService()

    def _generate_otp(self) -> str:
        """Generate a 6-digit OTP code"""
        return ''.join([str(random.randint(0, 9)) for _ in range(6)])

    def _create_otp_record(self, email: str, user_id: Optional[int], otp_type: OTPType, ip_address: Optional[str] = None) -> Tuple[str, datetime]:
        """Create OTP record in database"""
        existing_otps = self.db.query(OTPCode).filter(
            OTPCode.email == email,
            OTPCode.otp_type == otp_type,
            OTPCode.is_used == False,
            OTPCode.expires_at > datetime.utcnow()
        ).all()
        
        for otp in existing_otps:
            otp.is_used = True
        
        otp_code = self._generate_otp()
        expires_at = datetime.utcnow() + timedelta(minutes=10)
        
        otp_record = OTPCode(
            user_id=user_id,
            email=email,
            code=otp_code,
            otp_type=otp_type.value,  # Store as string
            expires_at=expires_at,
            ip_address=ip_address
        )
        
        self.db.add(otp_record)
        self.db.commit()
        
        return otp_code, expires_at

    def _verify_otp_code(self, email: str, otp_code: str, otp_type: OTPType) -> bool:
        """Verify OTP code"""
        otp_type_value = otp_type.value if hasattr(otp_type, 'value') else str(otp_type)
        otp_record = self.db.query(OTPCode).filter(
            OTPCode.email == email,
            OTPCode.code == otp_code,
            OTPCode.otp_type == otp_type_value,  # Compare as string
            OTPCode.is_used == False,
            OTPCode.expires_at > datetime.utcnow()
        ).first()
        
        if not otp_record:
            return False
        
        otp_record.attempts_count += 1
        
        if otp_record.attempts_count > otp_record.max_attempts:
            otp_record.is_used = True
            self.db.commit()
            return False
        
        otp_record.is_used = True
        otp_record.used_at = datetime.utcnow()
        self.db.commit()
        
        return True

    def _cleanup_unverified_user(self, email: str, username: str):
        """Remove unverified users that might block new registrations"""
        unverified_users = self.db.query(User).filter(
            User.is_verified == False,
            (User.email == email) | (User.username == username)
        ).all()
        
        for user in unverified_users:
            self.db.query(OTPCode).filter(OTPCode.user_id == user.id).delete()
            self.db.query(RefreshToken).filter(RefreshToken.user_id == user.id).delete()
            self.db.query(LoginAttempt).filter(LoginAttempt.user_id == user.id).delete()
            self.db.delete(user)
        
        self.db.commit()
        logger.info(f"Cleaned up unverified users for email: {email}, username: {username}")

    def _validate_membership_code(self, code: str) -> bool:
        """Validate membership code"""
        membership_code = self.db.query(MembershipCode).filter(
            MembershipCode.code == code,
            MembershipCode.is_active == True
        ).first()
        
        if not membership_code:
            return False
        
        # Check if code has expired
        if membership_code.expires_at and membership_code.expires_at < datetime.utcnow():
            return False
        
        # Check if code has reached max uses
        if membership_code.max_uses and membership_code.current_uses >= membership_code.max_uses:
            return False
        
        return True
    
    def _use_membership_code(self, code: str):
        """Mark membership code as used"""
        membership_code = self.db.query(MembershipCode).filter(
            MembershipCode.code == code
        ).first()
        
        if membership_code:
            membership_code.current_uses += 1
            self.db.commit()

    def initiate_registration(self, user_data: UserCreate, ip_address: Optional[str] = None) -> dict:
        """Initiate user registration by creating user and sending OTP"""
        existing_verified_email = self.db.query(User).filter(
            User.email == user_data.email,
            User.is_verified == True
        ).first()
        
        if existing_verified_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered and verified"
            )
        
        existing_verified_username = self.db.query(User).filter(
            User.username == user_data.username,
            User.is_verified == True
        ).first()
        
        if existing_verified_username:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already taken by verified user"
            )

        self._cleanup_unverified_user(user_data.email, user_data.username)

        # Validate membership code if IEEE member
        if user_data.membership_type and user_data.membership_type.value == "ieee_member":
            if not user_data.membership_code:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Membership code is required for IEEE members"
                )
            if not self._validate_membership_code(user_data.membership_code):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid or expired membership code"
                )

        # Determine role based on membership type
        if user_data.membership_type:
            if user_data.membership_type.value == "ieee_member":
                user_role = UserRole.IEEE_MEMBER
            elif user_data.membership_type.value == "non_member":
                user_role = UserRole.NON_MEMBER
            else:
                user_role = UserRole.USER
        else:
            user_role = user_data.role if user_data.role != UserRole.USER else UserRole.NON_MEMBER

        hashed_password = self.security.get_password_hash(user_data.password)
        
        # Convert enum to string value for storage
        role_value = user_role.value if hasattr(user_role, 'value') else str(user_role)
        status_value = UserStatus.PENDING_VERIFICATION.value
        
        user = User(
            username=user_data.username,
            email=user_data.email,
            full_name=user_data.full_name,
            hashed_password=hashed_password,
            role=role_value,  # Store as string
            status=status_value,  # Store as string
            is_active=False,
            is_verified=False,
            phone_number=user_data.phone_number,
            membership_type=user_data.membership_type.value if user_data.membership_type else None,
            ieee_membership_id=user_data.ieee_membership_id
        )
        
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        
        # Use membership code if IEEE member
        if user_data.membership_type and user_data.membership_type.value == "ieee_member" and user_data.membership_code:
            self._use_membership_code(user_data.membership_code)
        
        otp_code, expires_at = self._create_otp_record(
            email=user.email,
            user_id=user.id,
            otp_type=OTPType.REGISTRATION,
            ip_address=ip_address
        )
        
        email_sent = self.email_service.send_otp_email(
            to_email=user.email,
            otp_code=otp_code,
            user_name=user.full_name,
            otp_type="registration"
        )
        
        if not email_sent:
            logger.warning(f"Failed to send OTP email to {user.email}")
        
        expires_in = int((expires_at - datetime.utcnow()).total_seconds())
        
        return {
            "message": "Registration initiated. Please check your email for verification code.",
            "user_id": user.id,
            "requires_verification": True,
            "expires_in": expires_in
        }

    def complete_registration(self, registration_data: RegistrationComplete) -> User:
        """Complete registration by verifying OTP"""
        if not self._verify_otp_code(registration_data.email, registration_data.otp_code, OTPType.REGISTRATION):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired OTP code"
            )
        
        user = self.get_user_by_email(registration_data.email)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        user.is_active = True
        user.is_verified = True
        user.status = UserStatus.ACTIVE.value  # Store as string
        user.email_verified_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(user)
        
        try:
            self.email_service.send_welcome_email(user.email, user.full_name)
        except Exception as e:
            logger.warning(f"Failed to send welcome email to {user.email}: {str(e)}")
        
        return user

    def resend_otp(self, email: str, otp_type: OTPType = OTPType.REGISTRATION, ip_address: Optional[str] = None) -> dict:
        """Resend OTP code"""
        user = self.get_user_by_email(email)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        if user.is_verified and otp_type == OTPType.REGISTRATION:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User already verified"
            )
        
        recent_otps = self.db.query(OTPCode).filter(
            OTPCode.email == email,
            OTPCode.otp_type == otp_type,
            OTPCode.created_at > datetime.utcnow() - timedelta(minutes=2)
        ).count()
        
        if recent_otps >= 3:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many OTP requests. Please wait before requesting again."
            )
        
        otp_code, expires_at = self._create_otp_record(
            email=email,
            user_id=user.id,
            otp_type=otp_type,
            ip_address=ip_address
        )
        
        email_sent = self.email_service.send_otp_email(
            to_email=email,
            otp_code=otp_code,
            user_name=user.full_name,
            otp_type=otp_type.value
        )
        
        if not email_sent:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to send OTP email"
            )
        
        expires_in = int((expires_at - datetime.utcnow()).total_seconds())
        
        return {
            "message": "OTP resent successfully",
            "expires_in": expires_in,
            "can_resend_in": 120
        }

    def authenticate_user(self, login_data: UserLogin, ip_address: str, user_agent: str) -> Optional[User]:
        """Authenticate user login"""
        user = self.get_user_by_email(login_data.email)
        
        login_attempt = LoginAttempt(
            user_id=user.id if user else None,
            email=login_data.email,
            ip_address=ip_address,
            user_agent=user_agent,
            is_successful=False
        )

        if not user:
            login_attempt.failure_reason = "User not found"
            self.db.add(login_attempt)
            self.db.commit()
            return None

        if not self.security.verify_password(login_data.password, user.hashed_password):
            login_attempt.failure_reason = "Invalid password"
            self.db.add(login_attempt)
            self.db.commit()
            return None

        if not user.is_verified:
            login_attempt.failure_reason = "Email not verified"
            self.db.add(login_attempt)
            self.db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Please verify your email before logging in"
            )

        if not user.is_active or user.status != UserStatus.ACTIVE.value:
            login_attempt.failure_reason = "Account inactive"
            self.db.add(login_attempt)
            self.db.commit()
            return None

        login_attempt.is_successful = True
        login_attempt.user_id = user.id
        user.last_login = datetime.utcnow()
        
        self.db.add(login_attempt)
        self.db.commit()
        return user

    def create_tokens(self, user: User) -> Tuple[str, str]:
        """Create access and refresh tokens"""
        access_token = self.security.create_access_token(
            data={"sub": user.email, "user_id": user.id, "role": user.role}  # user.role is already a string
        )
        
        refresh_token_data = {"sub": user.email, "user_id": user.id}
        refresh_token = self.security.create_refresh_token(refresh_token_data)
        REFRESH_TOKEN_EXPIRE_DAYS = 7
        
        db_refresh_token = RefreshToken(
            token=refresh_token,
            user_id=user.id,
            expires_at=datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
        )
        self.db.add(db_refresh_token)
        self.db.commit()
        
        return access_token, refresh_token

    def refresh_access_token(self, refresh_token: str) -> Optional[str]:
        """Refresh access token using refresh token"""
        payload = self.security.verify_token(refresh_token, "refresh")
        if not payload:
            return None

        db_token = self.db.query(RefreshToken).filter(
            RefreshToken.token == refresh_token,
            RefreshToken.is_revoked == False,
            RefreshToken.expires_at > datetime.utcnow()
        ).first()

        if not db_token:
            return None

        user = self.get_user_by_id(db_token.user_id)
        if not user or not user.is_active:
            return None

        access_token = self.security.create_access_token(
            data={"sub": user.email, "user_id": user.id, "role": user.role}  # user.role is already a string
        )
        
        return access_token

    def revoke_refresh_token(self, refresh_token: str) -> bool:
        """Revoke refresh token"""
        db_token = self.db.query(RefreshToken).filter(
            RefreshToken.token == refresh_token
        ).first()
        
        if db_token:
            db_token.is_revoked = True
            self.db.commit()
            return True
        return False

    def get_user_by_email(self, email: str) -> Optional[User]:
        """Get user by email"""
        return self.db.query(User).filter(User.email == email).first()

    def get_user_by_username(self, username: str) -> Optional[User]:
        """Get user by username"""
        return self.db.query(User).filter(User.username == username).first()

    def get_user_by_id(self, user_id: int) -> Optional[User]:
        """Get user by ID"""
        return self.db.query(User).filter(User.id == user_id).first()

    def update_user(self, user_id: int, user_data: UserUpdate) -> User:
        """Update user information"""
        user = self.get_user_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )

        for field, value in user_data.model_dump(exclude_unset=True).items():
            setattr(user, field, value)

        self.db.commit()
        self.db.refresh(user)
        return user

    def change_password(self, user_id: int, current_password: str, new_password: str) -> bool:
        """Change user password"""
        user = self.get_user_by_id(user_id)
        if not user:
            return False

        if not self.security.verify_password(current_password, user.hashed_password):
            return False

        user.hashed_password = self.security.get_password_hash(new_password)
        self.db.commit()
        return True

