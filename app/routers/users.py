import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from app.limiter import limiter
from app.schemas.user import (
    UserCreate,
    UserResponse,
    UserCreateResponse,
    UserUpdate,
    UserLogin,
    Token,
    RefreshTokenRequest,
    PasswordChange,
    ForgotPasswordRequest,
    ResetPasswordRequest
)
from sqlalchemy.orm import Session

from app.database.connection import get_db

from datetime import datetime, timezone

from app.models.user import User
from app.models.refresh_token import RefreshToken
from app.models.password_reset_token import PasswordResetToken

from app.services.password import hash_password, verify_password
from app.services.auth import (
    create_access_token,
    create_refresh_token,
    create_password_reset_token,
    get_current_user,
    require_role,
    SECRET_KEY,
    ALGORITHM
)
from app.services.email import send_password_reset_email
from sqlalchemy.exc import SQLAlchemyError


router = APIRouter()


"""
@router.get("/users")
def get_users():
    return {
        "users" : ["Celia", "Alice", "Bob"]
    }
"""

@router.post("/users", response_model=UserCreateResponse, status_code=201)
def create_user(user: UserCreate, db: Session = Depends(get_db)):

    existingUser = db.query(User).filter(User.email == user.email).first()
    if existingUser:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )
    hashed_password = hash_password(user.password)
    db_user = User(
        name=user.name,
        email=user.email,
        age=user.age,
        password=hashed_password
    )

    db.add(db_user)

    try:
        db.commit()
    

    except SQLAlchemyError:
        db.rollback()
        raise

    db.refresh(db_user)

    return {
        "message" : "User created successfully",
        "user" : db_user
    }

@router.post("/login", response_model=Token)
@limiter.limit("5/minute")
def login(request: Request, user_data: UserLogin, db: Session = Depends(get_db)):   
    user = db.query(User).filter(User.email == user_data.email).first()
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Unauthorized"
        )

    if not verify_password(user_data.password, user.password):
        raise HTTPException(
            status_code=401,
            detail="Unathorized"
        )
    
    access_token = create_access_token({
        "sub" : user.email,
        "ver" : user.token_version
    })

    refresh_token, jti, expires_at = create_refresh_token({
        "sub" : user.email,
        "ver" : user.token_version
    })

    db_refresh_token = RefreshToken(
        jti=jti,
        user_id=user.id,
        expires_at=expires_at
    )
    db.add(db_refresh_token)
    try:
        db.commit()

    except SQLAlchemyError:
        db.rollback()
        raise
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }

@router.post("/refresh", response_model=Token)
def refresh_access_token(
    token_data: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    try:
        payload = jwt.decode(
            token_data.refresh_token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="Refresh token has expired",
            headers={"WWW-Authenticate" : "Bearer"}
        )

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid refresh token",
            headers={"WWW-Authenticate" : "Bearer"}
        )
    
    email = payload.get("sub")
    token_type = payload.get("type")
    jti = payload.get("jti")

    if not email or token_type != "refresh" or not jti:
        raise HTTPException(
            status_code=401,
            detail="Invalid refresh token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user = db.query(User).filter(User.email == email).first()

    if user is None:
        raise HTTPException(
            status_code = 401,
            detail="User not found",
            headers={"WWW-Authenticate" : "Bearer"}
        )

    stored_token = db.query(RefreshToken).filter(
        RefreshToken.jti == jti
    ).first()

    if (
        stored_token is None
        or stored_token.user_id != user.id
        or stored_token.revoked
        or stored_token.expires_at <= int(
            datetime.now(timezone.utc).timestamp()
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Refresh token is invalid or has been revoked",
            headers={"WWW-Authenticate": "Bearer"}
        )

    stored_token.revoked = True   

    new_access_token = create_access_token({
        "sub": user.email,
        "ver" : user.token_version
    })

    new_refresh_token, new_jti, new_expires_at = create_refresh_token({
        "sub": user.email
    })

    db_new_token = RefreshToken(
        jti=new_jti,
        user_id=user.id,
        expires_at=new_expires_at
    )

    db.add(db_new_token)

    try: 
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise

    return {
        "access_token": new_access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer"
    }

@router.post("/forgot-password")
@limiter.limit("3/hour")
def forgot_password(
    request: Request,
    reset_request: ForgotPasswordRequest,
    db: Session = Depends(get_db)
):

    user = db.query(User).filter(
        User.email == reset_request.email
    ).first()

    generic_response = {
        "message" : (
            "If the account exists, a password reset"
            "request has been created."
        )
    }

    if not user:
        return generic_response

    previous_tokens = db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.used == False
    ).all()

    for previous_token in previous_tokens:
        previous_token.used = True

    token, jti, expires_at = create_password_reset_token({
        "sub": user.email
    })

    reset_record = PasswordResetToken(
        jti=jti,
        user_id=user.id,
        expires_at=expires_at
    )

    db.add(reset_record)

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    try:
        send_password_reset_email(
            recipient_email=user.email,
            reset_token=token
        )
    except Exception:
        try:
            reset_record.used = True
            db.commit()
        except Exception:
            db.rollback()
            raise

        raise HTTPException(
            status_code=503,
            detail="Password reset email could not be sent. Please try again."
        )

    return generic_response

@router.post("/reset-password")
@limiter.limit("5/hour")
def reset_password(
    request: Request,
    reset_request: ResetPasswordRequest,
    db: Session = Depends(get_db)
):
    try:
        payload = jwt.decode(
            reset_request.token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="Password reset token has expired"
        )

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid password reset token"
        )

    email = payload.get("sub")
    token_type = payload.get("type")
    jti = payload.get("jti")

    if not email or token_type != "password_reset" or not jti:
        raise HTTPException(
            status_code=401,
            detail="Invalid password reset token"
        )

    user = db.query(User).filter(
        User.email == email
    ).first()

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid password reset token"
        )

    stored_token = db.query(PasswordResetToken).filter(
        PasswordResetToken.jti == jti
    ).first()

    if (
        stored_token is None
        or stored_token.user_id != user.id
        or stored_token.used
        or stored_token.expires_at <= int(
            datetime.now(timezone.utc).timestamp()
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Password reset token is invalid or has already been used"
        )

    if verify_password(
        reset_request.new_password,
        user.password
    ):

        raise HTTPException(
            status_code=400,
            detail="New password must be different"
        )

    user.password = hash_password(reset_request.new_password)
    stored_token.used = True
    user.token_version += 1

    active_tokens = db.query(RefreshToken).filter(
        RefreshToken.user_id == user.id,
        RefreshToken.revoked == False
    ).all()

    for token in active_tokens:
        token.revoked = True

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        "message": "Password reset successfully. Please log in again."
    }

@router.post("/logout")
def logout(
    token_data: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    try:
        payload = jwt.decode(
            token_data.refresh_token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="Refresh token has expired"
        )

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid refresh token"
        )

    email = payload.get("sub")
    token_type = payload.get("type")
    jti = payload.get("jti")

    if not email or token_type != "refresh" or not jti:
        raise HTTPException(
            status_code=401,
            detail="Invalid refresh token"
        )

    user = db.query(User).filter(
        User.email == email
    ).first()

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="User not found"
        )

    stored_token = db.query(RefreshToken).filter(
        RefreshToken.jti == jti
    ).first()

    if (
        stored_token is None
        or stored_token.user_id != user.id
        or stored_token.revoked
        or stored_token.expires_at <= int(
            datetime.now(timezone.utc).timestamp()
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Refresh token is invalid or has been revoked"
        )

    stored_token.revoked = True
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise

    return {
        "message": "Successfully logged out"
    }

@router.post("/change-password")
def change_password(
    password_data: PasswordChange,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    if not verify_password(
        password_data.current_password,
        current_user.password
    ):
        raise HTTPException(
            status_code=400,
            detail="Current password is incorrect"
        )

    if verify_password(
        password_data.new_password,
        current_user.password
    ):
        raise HTTPException(
            status_code=400,
            detail="New password must be different"
        )

    current_user.password = hash_password(
        password_data.new_password
    )
    current_user.token_version += 1

    active_tokens = db.query(RefreshToken).filter(
        RefreshToken.user_id == current_user.id,
        RefreshToken.revoked == False
    ).all()

    for token in active_tokens:
        token.revoked = True

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        "message" : "Password changed successfully. Please log in again."
    }

@router.get("/users", response_model=list[UserResponse])
def get_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin"))
):
    print("Authenticated user:", current_user.email)
    print("User role:", current_user.role)
    users = db.query(User).all()
    return users

@router.get("/admin/dashboard")
def admin_dashboard(
    current_user: User = Depends(require_role("admin"))
):
    return {
        "message": f"Welcome, {current_user.name}!",
        "role": current_user.role
    }

@router.get("/users/{id}", response_model=UserResponse)
def get_user_by_id(
    id: int, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
    ):
    user = db.query(User).filter(User.id == id).first()
    if user is None:
        raise HTTPException(
            status_code = 404,
            detail = "User not found"
        )

    if current_user.id != user.id and current_user.role != "admin":
        raise HTTPException(
            status_code = 403,
            detail = "Insufficient permissions"
        )
    return user

@router.patch("/users/{id}", response_model=UserResponse)
def update_user (
    id: int,
    user_data: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    user = db.query(User).filter(User.id == id).first()

    if user is None:
        raise HTTPException(
            status_code = 404,
            detail = "User not found"
        )

    if current_user.id != user.id and current_user.role != "admin":
        raise HTTPException (
            status_code = 403,
            detail = "Insufficient permissions"
        )

    update_data = user_data.model_dump(exclude_unset = True)

    if "email" in update_data and update_data["email"] is not None:
        existing_user = (
            db.query(User)
            .filter(
                User.email == update_data["email"],
                User.id != user.id
            )
            .first()
        )

        if existing_user:
            raise HTTPException(
                status_code = 409,
                detail = "Email already registered"
            )

    for key, value in update_data.items():
        setattr(user, key, value)

    try:
        db.commit()      
    except SQLAlchemyError:
        db.rollback()
        raise

    db.refresh(user)
    return user

@router.delete("/users/{id}")
def delete_user(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin"))
    ):
    user = db.query(User).filter(User.id == id).first()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    db.delete(user)

    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise

    return {
        "message": "User deleted successfully"
    }