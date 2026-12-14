import jwt
import uuid
import os
from dotenv import load_dotenv
from fastapi import HTTPException, Depends
from fastapi.security import OAuth2PasswordBearer
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.models.user import User


load_dotenv()
SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")

if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is missing from environment variables")

if not ALGORITHM: 
    raise RuntimeError("Algorithm is missing from environment variables.")

if ALGORITHM != "HS256":
    raise RuntimeError("Unsupported JWT algorithm")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")
PASSWORD_RESET_TOKEN_EXPIRE_MINUTES = 15
ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )
    to_encode.update({
        "exp": expire,
        "type" : "access"
    })

    token = jwt.encode(
        to_encode,
        SECRET_KEY,
        algorithm=ALGORITHM
    )
    return token

def create_refresh_token(data:dict):
    to_encode = data.copy()
    jti = str(uuid.uuid4())
    expire = datetime.now(timezone.utc) + timedelta(
        days=REFRESH_TOKEN_EXPIRE_DAYS
    )
    to_encode.update({
        "exp": expire,
        "type" : "refresh",
        "jti": jti
    })

    encoded_token = jwt.encode(
        to_encode,
        SECRET_KEY,
        algorithm=ALGORITHM
    )
    return encoded_token, jti, int(expire.timestamp())

def create_password_reset_token(data:dict):
    to_encode = data.copy()

    jti = str(uuid.uuid4())

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=PASSWORD_RESET_TOKEN_EXPIRE_MINUTES
    )

    to_encode.update({
        "exp" : expire,
        "type": "password_reset",
        "jti": jti
    })

    encoded_token = jwt.encode(
        to_encode,
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    return encoded_token, jti, int(expire.timestamp())

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={
                "require" : ["exp", "sub", "type", "ver"]
            }
        )
        email = payload.get("sub")
        token_type = payload.get("type")
        token_version = payload.get("ver")

        if token_type != "access":
            raise HTTPException(
                status_code=401,
                detail="Invalid token type",
                headers={"WWW-Authenticate" : "Bearer"}
            )

        
        if not isinstance(email, str) or not email.strip():
            raise HTTPException(
                status_code=401,
                detail="Invalid token",
                headers={"WWW-Authenticate" : "Bearer"}
            )

        if type(token_version) is not int:
            raise HTTPException(
                status_code=401,
                detail="Invalid token version",
                headers={"WWW-Authenticate" : "Bearer"}
            )
    
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"}
        )

    except jwt.InvalidTokenError: 
        raise HTTPException(
            status_code=401,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"}
        )
    user = db.query(User).filter(
        User.email == email
    ).first()

    if user is None:
        raise HTTPException(
            status_code = 401,
            detail = "User not found",
            headers={"WWW-Authenticate": "Bearer"}
        )   

    if token_version != user.token_version:
        raise HTTPException(
            status_code = 401,
            detail = "Token has been invalidated. Please login in again",
            headers={"WWW-Authenticate" : "Bearer"}
        )

    return user

def require_role(required_role: str):
    def role_checker(
        current_user: User = Depends(get_current_user)
    ):
        if current_user.role != required_role:
            raise HTTPException(
                status_code = 403,
                detail="Insufficient permissions"
            )
        return current_user
    return role_checker