from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.models import User, UserRole
from backend.schemas import UserCreate, UserResponse, TokenResponse
from backend.auth import hash_password, verify_password, create_access_token
from backend.audit import log_audit

router = APIRouter()

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(user_in: UserCreate, db: AsyncSession = Depends(get_db)):
    """
    Register a new user.
    Checks for email uniqueness, hashes the password, records register audit log, and returns user details.
    """
    # Check if user already exists
    stmt = select(User).where(User.email == user_in.email)
    result = await db.execute(stmt)
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    # First user registered in the system becomes Admin to ease testing/initial setup
    stmt_count = select(User)
    result_count = await db.execute(stmt_count)
    first_user = len(result_count.scalars().all()) == 0
    role = UserRole.ADMIN if first_user else UserRole.MEMBER

    # Hash and save
    hashed = hash_password(user_in.password)
    new_user = User(
        email=user_in.email,
        hashed_password=hashed,
        full_name=user_in.full_name,
        role=role
    )
    db.add(new_user)
    await db.flush()

    # Log register action
    await log_audit(
        db=db,
        action="register",
        entity_type="user",
        entity_id=new_user.id,
        user_id=new_user.id,
        new_value=f"User {new_user.email} registered with role {role.value}"
    )

    await db.commit()
    await db.refresh(new_user)
    return new_user

@router.post("/login", response_model=TokenResponse)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db)
):
    """
    Authenticate user and issue JWT token.
    Uses OAuth2 standard form fields (username -> email, password -> password).
    """
    stmt = select(User).where(User.email == form_data.username)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Create access token using subject (sub) as email
    access_token = create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}
