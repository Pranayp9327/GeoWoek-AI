import os
import sys

if sys.platform == "win32":
    # Add QGIS DLL directories to the search path for loading DLL dependencies (like _sqlite3)
    qgis_bin = r"C:\Program Files\QGIS 4.0.3\bin"
    qgis_dlls = r"C:\Program Files\QGIS 4.0.3\apps\Python312\DLLs"
    if os.path.exists(qgis_bin):
        os.add_dll_directory(qgis_bin)
    if os.path.exists(qgis_dlls):
        os.add_dll_directory(qgis_dlls)

from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File
from fastapi.security import OAuth2PasswordBearer
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, EmailStr
from sqlalchemy import (
    create_engine,
    Column,
    String,
    Integer,
    Float,
    DateTime,
    Boolean,
    Text,
    ForeignKey
)
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from jose import jwt, JWTError
import bcrypt
from datetime import datetime, timedelta
import uuid
import json
import os
import stripe
import razorpay

# Payment Gateway Configuration
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "")

if STRIPE_SECRET_KEY:
    stripe.api_key = STRIPE_SECRET_KEY

razorpay_client = None
if RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET:
    try:
        razorpay_client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))
    except Exception as e:
        print(f"Failed to initialize Razorpay Client: {e}")

# =====================================================
# CONFIG
# =====================================================

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost/geowork")

SECRET_KEY = "CHANGE_THIS_SECRET"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

# =====================================================
# DATABASE ENGINE (WITH SQLITE FALLBACK)
# =====================================================

try:
    if "postgresql" in DATABASE_URL:
        # Check connection with a 2-second timeout
        engine = create_engine(DATABASE_URL, connect_args={"connect_timeout": 2})
        with engine.connect() as conn:
            pass
    else:
        engine = create_engine(DATABASE_URL)
except Exception as e:
    print(f"PostgreSQL connection failed: {e}. Falling back to SQLite database.")
    DATABASE_URL = "sqlite:///./geowork.db"
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()

# =====================================================
# PASSWORD HASHING
# =====================================================

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/login"
)

# =====================================================
# DATABASE MODELS
# =====================================================

class User(Base):
    __tablename__ = "users"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    full_name = Column(String(255))
    email = Column(String(255), unique=True)
    password_hash = Column(Text)
    role = Column(String(50))
    is_active = Column(
        Boolean,
        default=True
    )
    is_email_verified = Column(
        Boolean,
        default=False
    )
    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

class FreelancerProfile(Base):
    __tablename__ = "freelancer_profiles"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    user_id = Column(String)
    title = Column(String(255))
    bio = Column(Text)
    skills = Column(Text)
    hourly_rate = Column(Float)
    experience_years = Column(Integer)
    is_freelancer_verified = Column(
        Boolean,
        default=False
    )

class ClientProfile(Base):
    __tablename__ = "client_profiles"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    user_id = Column(String)
    company_name = Column(String(255))
    company_description = Column(Text)
    is_company_verified = Column(
        Boolean,
        default=False
    )

class Project(Base):
    __tablename__ = "projects"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    client_id = Column(String)
    title = Column(String(255))
    description = Column(Text)
    category = Column(String(100))
    budget = Column(Float)
    duration_days = Column(Integer)
    status = Column(
        String(50),
        default="open"
    )
    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

class Proposal(Base):
    __tablename__ = "proposals"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    project_id = Column(String)
    freelancer_id = Column(String)
    cover_letter = Column(Text)
    bid_amount = Column(Float)
    estimated_days = Column(Integer)
    status = Column(
        String(50),
        default="pending"
    )

class PortfolioAsset(Base):
    __tablename__ = "portfolio_assets"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    user_id = Column(String)
    title = Column(String(255))
    description = Column(Text)
    service_type = Column(String(100))
    project_url = Column(Text)
    thumbnail_url = Column(Text)
    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

class Contract(Base):
    __tablename__ = "contracts"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    project_id = Column(String)
    client_id = Column(String)
    freelancer_id = Column(String)
    amount = Column(Float)
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    status = Column(
        String(50),
        default="active"
    )

class Milestone(Base):
    __tablename__ = "milestones"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    contract_id = Column(String)
    title = Column(String(255))
    description = Column(Text)
    amount = Column(Float)
    status = Column(
        String(50),
        default="pending"
    )

class Review(Base):
    __tablename__ = "reviews"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    reviewer_id = Column(String)
    reviewed_user_id = Column(String)
    rating = Column(Integer)
    review_text = Column(Text)

class Wallet(Base):
    __tablename__ = "wallets"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    user_id = Column(String)
    balance = Column(
        Float,
        default=0.0
    )

class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    user_id = Column(String)
    amount = Column(Float)
    transaction_type = Column(String(50))
    payment_gateway = Column(String(50))
    status = Column(String(50))
    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

class Escrow(Base):
    __tablename__ = "escrow"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    contract_id = Column(String)
    amount = Column(Float)
    status = Column(
        String(50),
        default="held"
    )

class Subscription(Base):
    __tablename__ = "subscriptions"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    user_id = Column(String)
    plan_name = Column(String)
    monthly_price = Column(Float)
    active = Column(
        Boolean,
        default=True
    )

class Notification(Base):
    __tablename__ = "notifications"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    user_id = Column(String)
    title = Column(String)
    message = Column(Text)
    read = Column(
        Boolean,
        default=False
    )
    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

class Message(Base):
    __tablename__ = "messages"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    sender_id = Column(String)
    recipient_id = Column(String)
    message = Column(Text)
    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

class GISLayer(Base):
    __tablename__ = "gis_layers"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    user_id = Column(String)
    layer_name = Column(String)
    layer_type = Column(String)
    geojson_data = Column(Text)
    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

class LiDARDataset(Base):
    __tablename__ = "lidar_datasets"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    user_id = Column(String)
    title = Column(String)
    point_count = Column(Integer)
    file_url = Column(Text)
    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

class DroneSurvey(Base):
    __tablename__ = "drone_surveys"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    project_name = Column(String)
    survey_area = Column(Float)
    location = Column(String)
    drone_type = Column(String)
    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

class SatelliteImage(Base):
    __tablename__ = "satellite_images"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    title = Column(String)
    satellite_name = Column(String)
    acquisition_date = Column(String)
    resolution = Column(String)
    file_url = Column(Text)

# =====================================================
# CREATE TABLES
# =====================================================

Base.metadata.create_all(bind=engine)

# =====================================================
# PYDANTIC SCHEMAS
# =====================================================

class UserRegister(BaseModel):
    full_name: str
    email: EmailStr
    password: str
    role: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class FreelancerCreate(BaseModel):
    title: str
    bio: str
    skills: str
    hourly_rate: float
    experience_years: int

class ClientCreate(BaseModel):
    company_name: str
    company_description: str

class ProjectCreate(BaseModel):
    title: str
    description: str
    category: str
    budget: float
    duration_days: int

class ProposalCreate(BaseModel):
    project_id: str
    cover_letter: str
    bid_amount: float
    estimated_days: int

class PortfolioCreate(BaseModel):
    title: str
    description: str
    service_type: str
    project_url: str
    thumbnail_url: str

class ContractCreate(BaseModel):
    project_id: str
    freelancer_id: str
    amount: float

class MilestoneCreate(BaseModel):
    contract_id: str
    title: str
    description: str
    amount: float

class ReviewCreate(BaseModel):
    reviewed_user_id: str
    rating: int
    review_text: str

class MessageCreate(BaseModel):
    recipient_id: str
    message: str

# =====================================================
# DATABASE DEPENDENCY
# =====================================================

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# =====================================================
# AUTH FUNCTIONS
# =====================================================

def hash_password(password):
    pwd_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(pwd_bytes, salt)
    return hashed.decode('utf-8')

def verify_password(plain_password, hashed_password):
    pwd_bytes = plain_password.encode('utf-8')
    hashed_bytes = hashed_password.encode('utf-8')
    return bcrypt.checkpw(pwd_bytes, hashed_bytes)

def create_access_token(data):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    credentials_exception = HTTPException(
        status_code=401,
        detail="Invalid token"
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise credentials_exception
    return user

# =====================================================
# FASTAPI APP
# =====================================================

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="GeoWork AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =====================================================
# AUTHENTICATION ROUTES
# =====================================================

@app.post("/register")
def register(
    user: UserRegister,
    db: Session = Depends(get_db)
):
    existing = db.query(User).filter(User.email == user.email).first()
    if existing:
        raise HTTPException(
            status_code=400,
            detail="Email already exists"
        )

    db_user = User(
        full_name=user.full_name,
        email=user.email,
        password_hash=hash_password(user.password),
        role=user.role
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    # Automatically initialize a wallet for the registered user
    wallet = Wallet(user_id=db_user.id, balance=1000.0)  # Seed with $1000 for demonstration
    db.add(wallet)
    db.commit()

    return {
        "message": "User created",
        "user_id": db_user.id
    }

@app.post("/login")
def login(
    user: UserLogin,
    db: Session = Depends(get_db)
):
    db_user = db.query(User).filter(User.email == user.email).first()
    if not db_user or not verify_password(user.password, db_user.password_hash):
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials"
        )

    token = create_access_token({"sub": db_user.id})
    return {
        "access_token": token,
        "token_type": "bearer"
    }

@app.get("/me")
def me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    is_freelancer_verified = False
    is_company_verified = False
    
    if current_user.role == "freelancer":
        f_prof = db.query(FreelancerProfile).filter(FreelancerProfile.user_id == current_user.id).first()
        if f_prof:
            is_freelancer_verified = f_prof.is_freelancer_verified
    elif current_user.role == "client":
        c_prof = db.query(ClientProfile).filter(ClientProfile.user_id == current_user.id).first()
        if c_prof:
            is_company_verified = c_prof.is_company_verified

    return {
        "id": current_user.id,
        "name": current_user.full_name,
        "email": current_user.email,
        "role": current_user.role,
        "is_email_verified": current_user.is_email_verified,
        "is_freelancer_verified": is_freelancer_verified,
        "is_company_verified": is_company_verified
    }

# =====================================================
# PROFILE ROUTES
# =====================================================

@app.post("/freelancer/profile")
def create_freelancer_profile(
    profile: FreelancerCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Check if profile already exists
    existing = db.query(FreelancerProfile).filter(FreelancerProfile.user_id == current_user.id).first()
    if existing:
        existing.title = profile.title
        existing.bio = profile.bio
        existing.skills = profile.skills
        existing.hourly_rate = profile.hourly_rate
        existing.experience_years = profile.experience_years
        db.commit()
        return {"message": "Freelancer profile updated"}

    freelancer = FreelancerProfile(
        user_id=current_user.id,
        title=profile.title,
        bio=profile.bio,
        skills=profile.skills,
        hourly_rate=profile.hourly_rate,
        experience_years=profile.experience_years
    )
    db.add(freelancer)
    db.commit()
    return {"message": "Freelancer profile created"}

@app.post("/client/profile")
def create_client_profile(
    profile: ClientCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    existing = db.query(ClientProfile).filter(ClientProfile.user_id == current_user.id).first()
    if existing:
        existing.company_name = profile.company_name
        existing.company_description = profile.company_description
        db.commit()
        return {"message": "Client profile updated"}

    client = ClientProfile(
        user_id=current_user.id,
        company_name=profile.company_name,
        company_description=profile.company_description
    )
    db.add(client)
    db.commit()
    return {"message": "Client profile created"}

@app.get("/freelancers")
def freelancers(db: Session = Depends(get_db)):
    data = db.query(FreelancerProfile).all()
    results = []
    for f in data:
        # Join user info
        user_info = db.query(User).filter(User.id == f.user_id).first()
        results.append({
            "id": f.id,
            "user_id": f.user_id,
            "full_name": user_info.full_name if user_info else "Unknown User",
            "email": user_info.email if user_info else "",
            "title": f.title,
            "bio": f.bio,
            "skills": f.skills,
            "hourly_rate": f.hourly_rate,
            "experience_years": f.experience_years,
            "is_freelancer_verified": f.is_freelancer_verified,
            "is_email_verified": user_info.is_email_verified if user_info else False
        })
    return results

@app.get("/clients")
def clients(db: Session = Depends(get_db)):
    data = db.query(ClientProfile).all()
    results = []
    for c in data:
        user_info = db.query(User).filter(User.id == c.user_id).first()
        results.append({
            "id": c.id,
            "user_id": c.user_id,
            "full_name": user_info.full_name if user_info else "Unknown User",
            "email": user_info.email if user_info else "",
            "company_name": c.company_name,
            "company_description": c.company_description,
            "is_company_verified": c.is_company_verified,
            "is_email_verified": user_info.is_email_verified if user_info else False
        })
    return results

@app.get("/admin/users")
def admin_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Access denied"
        )
    users = db.query(User).all()
    return users

# =====================================================
# PROJECT & PROPOSAL ROUTES
# =====================================================

GIS_CATEGORIES = [
    "GIS Mapping",
    "Remote Sensing",
    "Drone Survey",
    "LiDAR Processing",
    "DEM/DSM Creation",
    "Satellite Analysis",
    "Land Use Mapping",
    "Urban Planning",
    "Web GIS",
    "ArcGIS Pro",
    "QGIS",
    "Google Earth Engine",
    "CAD Drafting",
    "BIM Modeling",
    "Surveying"
]

@app.get("/categories")
def categories():
    return GIS_CATEGORIES

@app.post("/projects")
def create_project(
    project: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    new_project = Project(
        client_id=current_user.id,
        title=project.title,
        description=project.description,
        category=project.category,
        budget=project.budget,
        duration_days=project.duration_days
    )
    db.add(new_project)
    db.commit()
    db.refresh(new_project)
    return {
        "message": "Project Created",
        "project_id": new_project.id
    }

@app.get("/projects")
def get_projects(db: Session = Depends(get_db)):
    projects = db.query(Project).all()
    results = []
    for p in projects:
        client_user = db.query(User).filter(User.id == p.client_id).first()
        results.append({
            "id": p.id,
            "client_id": p.client_id,
            "client_name": client_user.full_name if client_user else "Unknown Client",
            "title": p.title,
            "description": p.description,
            "category": p.category,
            "budget": p.budget,
            "duration_days": p.duration_days,
            "status": p.status,
            "created_at": p.created_at
        })
    return results

@app.get("/projects/{project_id}")
def project_details(
    project_id: str,
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )
    return project

@app.delete("/projects/{project_id}")
def delete_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )
    if project.client_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Not owner"
        )
    db.delete(project)
    db.commit()
    return {"message": "Project deleted"}

@app.post("/proposals")
def create_proposal(
    proposal: ProposalCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == proposal.project_id).first()
    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )
    bid = Proposal(
        project_id=proposal.project_id,
        freelancer_id=current_user.id,
        cover_letter=proposal.cover_letter,
        bid_amount=proposal.bid_amount,
        estimated_days=proposal.estimated_days
    )
    db.add(bid)
    db.commit()
    db.refresh(bid)
    return {
        "message": "Proposal submitted",
        "proposal_id": bid.id
    }

@app.get("/projects/{project_id}/proposals")
def project_proposals(
    project_id: str,
    db: Session = Depends(get_db)
):
    proposals = db.query(Proposal).filter(Proposal.project_id == project_id).all()
    results = []
    for p in proposals:
        freelancer_user = db.query(User).filter(User.id == p.freelancer_id).first()
        results.append({
            "id": p.id,
            "project_id": p.project_id,
            "freelancer_id": p.freelancer_id,
            "freelancer_name": freelancer_user.full_name if freelancer_user else "Unknown Freelancer",
            "cover_letter": p.cover_letter,
            "bid_amount": p.bid_amount,
            "estimated_days": p.estimated_days,
            "status": p.status
        })
    return results

# =====================================================
# GIS PORTFOLIO ROUTES
# =====================================================

@app.post("/portfolio")
def create_portfolio(
    portfolio: PortfolioCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    asset = PortfolioAsset(
        user_id=current_user.id,
        title=portfolio.title,
        description=portfolio.description,
        service_type=portfolio.service_type,
        project_url=portfolio.project_url,
        thumbnail_url=portfolio.thumbnail_url
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return {
        "message": "Portfolio Added",
        "portfolio_id": asset.id
    }

@app.get("/portfolio/me")
def my_portfolio(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    assets = db.query(PortfolioAsset).filter(PortfolioAsset.user_id == current_user.id).all()
    return assets

@app.get("/portfolio/{user_id}")
def user_portfolio(
    user_id: str,
    db: Session = Depends(get_db)
):
    assets = db.query(PortfolioAsset).filter(PortfolioAsset.user_id == user_id).all()
    return assets

@app.get("/projects/search/{keyword}")
def search_projects(
    keyword: str,
    db: Session = Depends(get_db)
):
    projects = db.query(Project).filter(
        Project.title.ilike(f"%{keyword}%") | Project.description.ilike(f"%{keyword}%")
    ).all()
    return projects

@app.get("/projects/category/{category}")
def filter_projects(
    category: str,
    db: Session = Depends(get_db)
):
    projects = db.query(Project).filter(Project.category == category).all()
    return projects

# =====================================================
# CONTRACTS & MILESTONES & REVIEWS
# =====================================================

@app.post("/contracts")
def create_contract(
    contract: ContractCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    new_contract = Contract(
        project_id=contract.project_id,
        client_id=current_user.id,
        freelancer_id=contract.freelancer_id,
        amount=contract.amount,
        start_date=datetime.utcnow(),
        status="active"
    )
    db.add(new_contract)
    db.commit()
    db.refresh(new_contract)

    # Deduct contract amount from client wallet and create escrow record
    client_wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    if client_wallet and client_wallet.balance >= contract.amount:
        client_wallet.balance -= contract.amount
        # Deposit into Escrow
        escrow = Escrow(contract_id=new_contract.id, amount=contract.amount, status="held")
        db.add(escrow)
        
        # Log Transaction
        tx = Transaction(
            user_id=current_user.id,
            amount=-contract.amount,
            transaction_type="escrow_hold",
            payment_gateway="internal",
            status="completed"
        )
        db.add(tx)
        
        # Update Project Status
        project = db.query(Project).filter(Project.id == contract.project_id).first()
        if project:
            project.status = "in_progress"

        db.commit()

    return {
        "contract_id": new_contract.id
    }

@app.post("/milestones")
def create_milestone(
    milestone: MilestoneCreate,
    db: Session = Depends(get_db)
):
    item = Milestone(
        contract_id=milestone.contract_id,
        title=milestone.title,
        description=milestone.description,
        amount=milestone.amount
    )
    db.add(item)
    db.commit()
    return {"message": "Milestone created"}

@app.get("/contracts/{contract_id}/milestones")
def contract_milestones(
    contract_id: str,
    db: Session = Depends(get_db)
):
    return db.query(Milestone).filter(Milestone.contract_id == contract_id).all()

@app.post("/reviews")
def create_review(
    review: ReviewCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    item = Review(
        reviewer_id=current_user.id,
        reviewed_user_id=review.reviewed_user_id,
        rating=review.rating,
        review_text=review.review_text
    )
    db.add(item)
    db.commit()
    return {"message": "Review submitted"}

@app.get("/reviews/{user_id}")
def user_reviews(
    user_id: str,
    db: Session = Depends(get_db)
):
    return db.query(Review).filter(Review.reviewed_user_id == user_id).all()

# =====================================================
# AI MATCH ENGINE
# =====================================================

def calculate_match_score(project_category, freelancer_skills):
    if not freelancer_skills:
        return 0
    skills = freelancer_skills.lower()
    if project_category.lower() in skills:
        return 95

    keywords = project_category.lower().split()
    score = 0
    for word in keywords:
        if word in skills:
            score += 20
    return min(score, 100)

def freelancer_rating(user_id, db):
    reviews = db.query(Review).filter(Review.reviewed_user_id == user_id).all()
    if len(reviews) == 0:
        return 0
    total = sum(r.rating for r in reviews)
    return round(total / len(reviews), 2)

@app.get("/ai/match/{project_id}")
def ai_match(
    project_id: str,
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )
    freelancers = db.query(FreelancerProfile).all()
    results = []
    for f in freelancers:
        score = calculate_match_score(project.category, f.skills)
        results.append({
            "freelancer_id": f.user_id,
            "title": f.title,
            "match_score": score
        })
    results.sort(key=lambda x: x["match_score"], reverse=True)
    return results[:20]

@app.get("/recommend/freelancers/{project_id}")
def recommend_freelancers(
    project_id: str,
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )
    freelancers = db.query(FreelancerProfile).all()
    recommendations = []
    for f in freelancers:
        match_score = calculate_match_score(project.category, f.skills)
        rating = freelancer_rating(f.user_id, db)
        # Avoid zero division or penalizing completely new freelancers
        final_score = match_score * 0.7 + (rating if rating > 0 else 3.5) * 6
        
        # Fetch freelancer user info
        user_info = db.query(User).filter(User.id == f.user_id).first()
        
        recommendations.append({
            "freelancer_id": f.user_id,
            "name": user_info.full_name if user_info else "GeoWork Specialist",
            "title": f.title,
            "skills": f.skills,
            "rating": rating,
            "match_score": match_score,
            "final_score": round(final_score, 2),
            "is_freelancer_verified": f.is_freelancer_verified,
            "is_email_verified": user_info.is_email_verified if user_info else False
        })
    recommendations.sort(key=lambda x: x["final_score"], reverse=True)
    return recommendations[:10]

@app.get("/ai/cost-estimator/{project_id}")
def estimate_cost(
    project_id: str,
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )
    avg_rate = 25
    estimated_cost = (project.duration_days * 8) * avg_rate
    return {
        "project": project.title,
        "estimated_cost_usd": estimated_cost,
        "calculation_basis": "8 hours/day at average rate of $25/hr"
    }

@app.get("/ai/proposal/{project_id}")
def generate_proposal(
    project_id: str,
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )
    proposal = f"""Dear Client,

I am highly interested in your project: "{project.title}".

With my extensive background in GIS Mapping and Remote Sensing, I am fully equipped to handle your requirements in the "{project.category}" domain. 

My technical stack includes:
- GIS Mapping & Web GIS applications
- Remote Sensing & Satellite Image Analysis
- LiDAR datasets & DEM/DSM generation
- Drone Mapping data processing
- Advanced analytics in ArcGIS Pro, QGIS, and Google Earth Engine

I can deliver high-quality GIS deliverables matching your exact specifications within the estimated {project.duration_days} days.

I look forward to discussing the project further.

Best Regards,
GeoWork AI Freelancer"""
    return {"proposal": proposal}

@app.get("/leaderboard")
def leaderboard(db: Session = Depends(get_db)):
    freelancers = db.query(FreelancerProfile).all()
    results = []
    for f in freelancers:
        rating = freelancer_rating(f.user_id, db)
        user_info = db.query(User).filter(User.id == f.user_id).first()
        results.append({
            "user_id": f.user_id,
            "name": user_info.full_name if user_info else "GeoWork Expert",
            "title": f.title,
            "rating": rating,
            "is_freelancer_verified": f.is_freelancer_verified
        })
    results.sort(key=lambda x: x["rating"], reverse=True)
    return results[:50]

# =====================================================
# WALLET & MONETIZATION ENGINE
# =====================================================

# All prices in INR (Indian Rupees)
PLANS = {
    # Freelancer Plans
    "PROFESSIONAL":  999.00,
    "ELITE":        2999.00,
    # Client Plans
    "STARTUP":      4999.00,
    "BUSINESS":    14999.00,
    # GIS Studio Plans
    "GIS_PRO":      7999.00,
    "GIS_ENTERPRISE": 24999.00,
}

PLAN_LABELS = {
    "PROFESSIONAL":   "⭐ Professional Freelancer",
    "ELITE":          "👑 Elite Freelancer",
    "STARTUP":        "🚀 Startup (Client)",
    "BUSINESS":       "📈 Business (Client)",
    "GIS_PRO":        "🌐 GIS Studio Pro",
    "GIS_ENTERPRISE": "🏢 GIS Studio Enterprise",
}

@app.post("/wallet/create")
def create_wallet(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    existing = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    if existing:
        return {"message": "Wallet already exists", "balance": existing.balance}
    wallet = Wallet(user_id=current_user.id, balance=0.0)
    db.add(wallet)
    db.commit()
    return {"message": "Wallet created"}

@app.get("/wallet")
def wallet_balance(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    if not wallet:
        # Create wallet if it doesn't exist
        wallet = Wallet(user_id=current_user.id, balance=0.0)
        db.add(wallet)
        db.commit()
    return {"balance": wallet.balance}

from fastapi.responses import RedirectResponse

class RazorpayOrderCreate(BaseModel):
    amount: float

class RazorpayPaymentVerify(BaseModel):
    razorpay_payment_id: str
    razorpay_order_id: str
    razorpay_signature: str
    tx_id: str

@app.post("/payments/stripe/create-session")
def stripe_create_session(
    amount: float,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be greater than zero")

    tx_id = str(uuid.uuid4())

    if STRIPE_SECRET_KEY:
        try:
            session = stripe.checkout.Session.create(
                payment_method_types=['card'],
                line_items=[{
                    'price_data': {
                        'currency': 'inr',
                        'product_data': {
                            'name': 'GeoWork Wallet Deposit',
                            'description': f'Deposit to wallet for {current_user.email}',
                        },
                        'unit_amount': int(amount * 100),
                    },
                    'quantity': 1,
                }],
                mode='payment',
                success_url=f"http://127.0.0.1:8000/payments/stripe/success?session_id={{CHECKOUT_SESSION_ID}}&tx_id={tx_id}",
                cancel_url="http://127.0.0.1:8000/payments/stripe/cancel",
                client_reference_id=current_user.id
            )
            tx = Transaction(
                id=tx_id,
                user_id=current_user.id,
                amount=amount,
                transaction_type="deposit",
                payment_gateway="stripe",
                status="pending"
            )
            db.add(tx)
            db.commit()
            return {"checkout_url": session.url, "sandbox": False, "tx_id": tx_id}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Stripe session creation failed: {str(e)}")
    else:
        # Sandbox mode fallback
        checkout_url = f"/static/mock_stripe.html?amount={amount}&tx_id={tx_id}&email={current_user.email}"
        tx = Transaction(
            id=tx_id,
            user_id=current_user.id,
            amount=amount,
            transaction_type="deposit",
            payment_gateway="stripe",
            status="pending"
        )
        db.add(tx)
        db.commit()
        return {"checkout_url": checkout_url, "sandbox": True, "tx_id": tx_id}

@app.get("/payments/stripe/success")
def stripe_success(
    session_id: str,
    tx_id: str,
    db: Session = Depends(get_db)
):
    tx = db.query(Transaction).filter(Transaction.id == tx_id, Transaction.status == "pending").first()
    if not tx:
        return RedirectResponse(url="/static/index.html#wallet?status=error&message=Transaction+not+found")

    if STRIPE_SECRET_KEY:
        try:
            session = stripe.checkout.Session.retrieve(session_id)
            if session.payment_status == "paid":
                amount_deposited = session.amount_total / 100.0
                wallet = db.query(Wallet).filter(Wallet.user_id == tx.user_id).first()
                if not wallet:
                    wallet = Wallet(user_id=tx.user_id, balance=0.0)
                    db.add(wallet)
                wallet.balance += amount_deposited
                tx.status = "completed"
                db.commit()
                return RedirectResponse(url=f"/static/index.html#wallet?status=success&amount={amount_deposited}")
            else:
                tx.status = "failed"
                db.commit()
                return RedirectResponse(url="/static/index.html#wallet?status=failed&message=Payment+not+completed")
        except Exception as e:
            return RedirectResponse(url=f"/static/index.html#wallet?status=error&message={str(e)}")
    else:
        # Sandbox mode
        if session_id.startswith("mock_cs_"):
            wallet = db.query(Wallet).filter(Wallet.user_id == tx.user_id).first()
            if not wallet:
                wallet = Wallet(user_id=tx.user_id, balance=0.0)
                db.add(wallet)
            wallet.balance += tx.amount
            tx.status = "completed"
            db.commit()
            return RedirectResponse(url=f"/static/index.html#wallet?status=success&amount={tx.amount}")
        else:
            tx.status = "failed"
            db.commit()
            return RedirectResponse(url="/static/index.html#wallet?status=failed&message=Invalid+sandbox+session")

@app.get("/payments/stripe/cancel")
def stripe_cancel():
    return RedirectResponse(url="/static/index.html#wallet?status=cancel")

@app.post("/payments/razorpay/create-order")
def razorpay_create_order(
    payload: RazorpayOrderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if payload.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be greater than zero")

    tx_id = str(uuid.uuid4())
    amount_paise = int(payload.amount * 100)

    if razorpay_client:
        try:
            order_data = {
                "amount": amount_paise,
                "currency": "INR",
                "receipt": tx_id,
                "payment_capture": 1
            }
            order = razorpay_client.order.create(data=order_data)
            tx = Transaction(
                id=tx_id,
                user_id=current_user.id,
                amount=payload.amount,
                transaction_type="deposit",
                payment_gateway="razorpay",
                status="pending"
            )
            db.add(tx)
            db.commit()
            return {
                "order_id": order["id"],
                "amount": amount_paise,
                "currency": "INR",
                "key_id": RAZORPAY_KEY_ID,
                "tx_id": tx_id,
                "sandbox": False
            }
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Razorpay order creation failed: {str(e)}")
    else:
        mock_order_id = f"order_mock_{uuid.uuid4().hex[:12]}"
        tx = Transaction(
            id=tx_id,
            user_id=current_user.id,
            amount=payload.amount,
            transaction_type="deposit",
            payment_gateway="razorpay",
            status="pending"
        )
        db.add(tx)
        db.commit()
        return {
            "order_id": mock_order_id,
            "amount": amount_paise,
            "currency": "INR",
            "key_id": "rzp_test_mockkey123",
            "tx_id": tx_id,
            "sandbox": True
        }

@app.post("/payments/razorpay/verify-payment")
def razorpay_verify_payment(
    payload: RazorpayPaymentVerify,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    tx = db.query(Transaction).filter(
        Transaction.id == payload.tx_id,
        Transaction.user_id == current_user.id,
        Transaction.status == "pending"
    ).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found or already processed")

    if razorpay_client:
        try:
            params_dict = {
                'razorpay_order_id': payload.razorpay_order_id,
                'razorpay_payment_id': payload.razorpay_payment_id,
                'razorpay_signature': payload.razorpay_signature
            }
            razorpay_client.utility.verify_payment_signature(params_dict)

            wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
            if not wallet:
                wallet = Wallet(user_id=current_user.id, balance=0.0)
                db.add(wallet)
            wallet.balance += tx.amount
            tx.status = "completed"
            db.commit()
            return {"status": "success", "message": f"Successfully deposited INR {tx.amount}", "balance": wallet.balance}
        except Exception as e:
            tx.status = "failed"
            db.commit()
            raise HTTPException(status_code=400, detail=f"Razorpay payment verification failed: {str(e)}")
    else:
        if payload.razorpay_signature == f"mock_sig_{payload.razorpay_payment_id}":
            wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
            if not wallet:
                wallet = Wallet(user_id=current_user.id, balance=0.0)
                db.add(wallet)
            wallet.balance += tx.amount
            tx.status = "completed"
            db.commit()
            return {"status": "success", "message": f"Successfully deposited INR {tx.amount} (Sandbox)", "balance": wallet.balance}
        else:
            tx.status = "failed"
            db.commit()
            raise HTTPException(status_code=400, detail="Invalid signature in sandbox mode")

@app.post("/escrow/create")
def create_escrow(
    contract_id: str,
    amount: float,
    db: Session = Depends(get_db)
):
    escrow = Escrow(contract_id=contract_id, amount=amount, status="held")
    db.add(escrow)
    db.commit()
    return {"message": "Escrow funded"}

@app.post("/escrow/release/{escrow_id}")
def release_escrow(
    escrow_id: str,
    db: Session = Depends(get_db)
):
    escrow = db.query(Escrow).filter(Escrow.id == escrow_id).first()
    if not escrow:
        raise HTTPException(status_code=404, detail="Escrow not found")

    escrow.status = "released"
    
    # Fund the freelancer wallet
    contract = db.query(Contract).filter(Contract.id == escrow.contract_id).first()
    if contract:
        contract.status = "completed"
        # Release funds minus 10% commission
        net_amount = contract.amount * 0.90
        
        freelancer_wallet = db.query(Wallet).filter(Wallet.user_id == contract.freelancer_id).first()
        if not freelancer_wallet:
            freelancer_wallet = Wallet(user_id=contract.freelancer_id, balance=0.0)
            db.add(freelancer_wallet)
            
        freelancer_wallet.balance += net_amount
        
        # Log Transaction for Freelancer
        tx = Transaction(
            user_id=contract.freelancer_id,
            amount=net_amount,
            transaction_type="payout",
            payment_gateway="internal",
            status="completed"
        )
        db.add(tx)

        # Notify Freelancer
        notif = Notification(
            user_id=contract.freelancer_id,
            title="Escrow Released",
            message=f"Your contract funds of ${net_amount} (after commission) have been released to your wallet."
        )
        db.add(notif)
        
    db.commit()
    return {"message": "Funds released and project marked completed"}

def platform_commission(amount):
    return round(amount * 0.10, 2)

@app.get("/commission/{amount}")
def commission(amount: float):
    comm = platform_commission(amount)
    return {
        "project_amount": amount,
        "commission": comm,
        "freelancer_receives": round(amount - comm, 2)
    }

@app.get("/subscriptions/me")
def get_my_subscription(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    sub = db.query(Subscription).filter(
        Subscription.user_id == current_user.id,
        Subscription.active == True
    ).first()
    if not sub:
        return {"plan_name": "NONE", "active": False}
    return {
        "plan_name": sub.plan_name,
        "monthly_price": sub.monthly_price,
        "active": sub.active
    }

@app.post("/subscriptions/{plan}")
def subscribe(
    plan: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    plan_upper = plan.upper()
    if plan_upper not in PLANS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid plan '{plan}'. Valid plans: {', '.join(PLANS.keys())}"
        )

    price = PLANS[plan_upper]
    label = PLAN_LABELS.get(plan_upper, plan_upper)

    # Check wallet balance
    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    if not wallet:
        # Auto-create wallet
        wallet = Wallet(user_id=current_user.id, balance=0.0)
        db.add(wallet)
        db.commit()
        db.refresh(wallet)

    if wallet.balance < price:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient wallet balance. Required: ₹{price:,.2f}, Available: ₹{wallet.balance:,.2f}"
        )

    # Deduct from wallet
    wallet.balance -= price

    tx = Transaction(
        user_id=current_user.id,
        amount=-price,
        transaction_type="subscription",
        payment_gateway="internal",
        status="completed"
    )
    db.add(tx)

    # Deactivate previous active subscriptions
    db.query(Subscription).filter(
        Subscription.user_id == current_user.id,
        Subscription.active == True
    ).update({"active": False})

    # Create new subscription
    sub = Subscription(
        user_id=current_user.id,
        plan_name=plan_upper,
        monthly_price=price,
        active=True
    )
    db.add(sub)
    db.commit()

    return {
        "message": f"✅ Successfully subscribed to {label} for ₹{price:,.0f}/month!",
        "plan_name": plan_upper,
        "monthly_price": price,
        "wallet_balance": wallet.balance
    }

@app.post("/notify")
def create_notification(
    user_id: str,
    title: str,
    message: str,
    db: Session = Depends(get_db)
):
    n = Notification(user_id=user_id, title=title, message=message)
    db.add(n)
    db.commit()
    return {"message": "Notification sent"}

@app.get("/notifications")
def notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return db.query(Notification).filter(Notification.user_id == current_user.id).all()

# =====================================================
# ADMIN ANALYTICS & DASHBOARD
# =====================================================

@app.get("/admin/analytics")
def analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin only")

    users = db.query(User).count()
    projects = db.query(Project).count()
    contracts = db.query(Contract).count()

    revenue = 0
    # Add subscription revenue
    subs = db.query(Subscription).all()
    revenue += sum(s.monthly_price for s in subs)

    # Add transaction commissions
    txs = db.query(Transaction).filter(Transaction.transaction_type == "payout").all()
    for t in txs:
        # Commission is 10% on top of payment
        original_amount = t.amount / 0.9
        revenue += platform_commission(original_amount)

    return {
        "users": users,
        "projects": projects,
        "contracts": contracts,
        "estimated_revenue": round(revenue, 2)
    }

@app.get("/admin/dashboard")
def dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin only")

    return {
        "users": db.query(User).count(),
        "freelancers": db.query(FreelancerProfile).count(),
        "clients": db.query(ClientProfile).count(),
        "projects": db.query(Project).count(),
        "contracts": db.query(Contract).count(),
        "subscriptions": db.query(Subscription).count()
    }

# =====================================================
# GIS WORKSPACE ROUTES
# =====================================================

@app.post("/gis/layer")
def create_layer(
    layer_name: str,
    layer_type: str,
    geojson: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    layer = GISLayer(
        user_id=current_user.id,
        layer_name=layer_name,
        layer_type=layer_type,
        geojson_data=geojson
    )
    db.add(layer)
    db.commit()
    return {"message": "Layer created"}

@app.get("/gis/layers")
def layers(db: Session = Depends(get_db)):
    return db.query(GISLayer).all()

@app.get("/gis/layer/{layer_id}")
def layer_geojson(
    layer_id: str,
    db: Session = Depends(get_db)
):
    layer = db.query(GISLayer).filter(GISLayer.id == layer_id).first()
    if not layer:
        raise HTTPException(status_code=404, detail="Layer not found")
    try:
        return json.loads(layer.geojson_data)
    except Exception:
        return {"type": "FeatureCollection", "features": []}

@app.post("/gis/upload/geojson")
async def upload_geojson(
    file: UploadFile = File(...)
):
    content = await file.read()
    geojson_text = content.decode()
    # Mock return, in frontend we will process and save using API
    return {
        "filename": file.filename,
        "size": len(content),
        "status": "uploaded",
        "geojson": geojson_text
    }

@app.post("/gis/upload/shapefile")
async def upload_shapefile(
    file: UploadFile = File(...)
):
    return {
        "filename": file.filename,
        "status": "uploaded",
        "message": "Process with GDAL/GeoPandas (Simulation Mock Active)"
    }

@app.post("/lidar")
def create_lidar(
    title: str,
    point_count: int,
    file_url: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    dataset = LiDARDataset(
        user_id=current_user.id,
        title=title,
        point_count=point_count,
        file_url=file_url
    )
    db.add(dataset)
    db.commit()
    return {"message": "LiDAR dataset added"}

@app.get("/lidar")
def lidar_list(db: Session = Depends(get_db)):
    return db.query(LiDARDataset).all()

@app.post("/drone")
def create_drone_survey(
    project_name: str,
    survey_area: float,
    location: str,
    drone_type: str,
    db: Session = Depends(get_db)
):
    survey = DroneSurvey(
        project_name=project_name,
        survey_area=survey_area,
        location=location,
        drone_type=drone_type
    )
    db.add(survey)
    db.commit()
    return {"message": "Drone survey created"}

@app.get("/drone")
def drone_surveys(db: Session = Depends(get_db)):
    return db.query(DroneSurvey).all()

@app.post("/satellite")
def create_satellite_record(
    title: str,
    satellite_name: str,
    acquisition_date: str,
    resolution: str,
    file_url: str,
    db: Session = Depends(get_db)
):
    image = SatelliteImage(
        title=title,
        satellite_name=satellite_name,
        acquisition_date=acquisition_date,
        resolution=resolution,
        file_url=file_url
    )
    db.add(image)
    db.commit()
    return {"message": "Satellite image added"}

@app.get("/satellite")
def satellite_catalog(db: Session = Depends(get_db)):
    return db.query(SatelliteImage).all()

MAPBOX_TOKEN = "YOUR_MAPBOX_TOKEN"

@app.get("/gis/mapbox-config")
def mapbox_config():
    return {
        "mapbox_token": MAPBOX_TOKEN
    }

GEOSERVER_URL = "http://localhost:8080/geoserver"

@app.get("/gis/geoserver")
def geoserver_info():
    return {
        "url": GEOSERVER_URL
    }

@app.get("/gis/search")
def spatial_search(
    keyword: str,
    db: Session = Depends(get_db)
):
    results = db.query(GISLayer).filter(GISLayer.layer_name.ilike(f"%{keyword}%")).all()
    return results

# =====================================================
# COMPLETED WEB GIS DASHBOARD ROUTE
# =====================================================

@app.get("/gis/dashboard")
def gis_dashboard(db: Session = Depends(get_db)):
    layers_count = db.query(GISLayer).count()
    lidar_count = db.query(LiDARDataset).count()
    drone_count = db.query(DroneSurvey).count()
    satellite_count = db.query(SatelliteImage).count()

    return {
        "status": "active",
        "layers_count": layers_count,
        "lidar_count": lidar_count,
        "drone_count": drone_count,
        "satellite_count": satellite_count
    }

# =====================================================
# TRUST & VERIFICATION ROUTES
# =====================================================

@app.post("/verify/email")
def verify_email(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    current_user.is_email_verified = True
    db.commit()
    return {"message": "Email verified successfully", "is_email_verified": True}

@app.post("/verify/company")
def verify_company(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "client":
        raise HTTPException(status_code=400, detail="Only client accounts can verify a company")
    profile = db.query(ClientProfile).filter(ClientProfile.user_id == current_user.id).first()
    if not profile:
        profile = ClientProfile(user_id=current_user.id, company_name="Not Specified", company_description="")
        db.add(profile)
    profile.is_company_verified = True
    db.commit()
    return {"message": "Company verified successfully", "is_company_verified": True}

@app.post("/verify/freelancer")
def verify_freelancer(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "freelancer":
        raise HTTPException(status_code=400, detail="Only freelancer accounts can verify their profile")
    profile = db.query(FreelancerProfile).filter(FreelancerProfile.user_id == current_user.id).first()
    if not profile:
        profile = FreelancerProfile(user_id=current_user.id, title="GIS Developer", bio="", skills="", hourly_rate=0.0, experience_years=0)
        db.add(profile)
    profile.is_freelancer_verified = True
    db.commit()
    return {"message": "Freelancer profile verified successfully", "is_freelancer_verified": True}

# =====================================================
# MESSAGING & CHAT ROUTES
# =====================================================

@app.post("/messages")
def send_message(
    payload: MessageCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Verify recipient exists
    recipient = db.query(User).filter(User.id == payload.recipient_id).first()
    if not recipient:
        raise HTTPException(status_code=404, detail="Recipient not found")
        
    msg = Message(
        sender_id=current_user.id,
        recipient_id=payload.recipient_id,
        message=payload.message
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return {
        "id": msg.id,
        "sender_id": msg.sender_id,
        "recipient_id": msg.recipient_id,
        "message": msg.message,
        "created_at": msg.created_at
    }

@app.get("/messages/{other_user_id}")
def get_chat_history(
    other_user_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    messages = db.query(Message).filter(
        ((Message.sender_id == current_user.id) & (Message.recipient_id == other_user_id)) |
        ((Message.sender_id == other_user_id) & (Message.recipient_id == current_user.id))
    ).order_by(Message.created_at.asc()).all()
    
    return [
        {
            "id": m.id,
            "sender_id": m.sender_id,
            "recipient_id": m.recipient_id,
            "message": m.message,
            "created_at": m.created_at
        }
        for m in messages
    ]

@app.get("/messages/conversations/me")
def get_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Find all unique users with whom the current user has exchanged messages
    sent_to = db.query(Message.recipient_id).filter(Message.sender_id == current_user.id).distinct().all()
    received_from = db.query(Message.sender_id).filter(Message.recipient_id == current_user.id).distinct().all()
    
    user_ids = set([uid[0] for uid in sent_to] + [uid[0] for uid in received_from])
    
    conversations = []
    for uid in user_ids:
        user_info = db.query(User).filter(User.id == uid).first()
        if not user_info:
            continue
            
        # Get last message
        last_msg = db.query(Message).filter(
            ((Message.sender_id == current_user.id) & (Message.recipient_id == uid)) |
            ((Message.sender_id == uid) & (Message.recipient_id == current_user.id))
        ).order_by(Message.created_at.desc()).first()
        
        is_verified = False
        if user_info.role == "freelancer":
            f_prof = db.query(FreelancerProfile).filter(FreelancerProfile.user_id == user_info.id).first()
            if f_prof:
                is_verified = f_prof.is_freelancer_verified
        elif user_info.role == "client":
            c_prof = db.query(ClientProfile).filter(ClientProfile.user_id == user_info.id).first()
            if c_prof:
                is_verified = c_prof.is_company_verified

        conversations.append({
            "user_id": user_info.id,
            "full_name": user_info.full_name,
            "role": user_info.role,
            "last_message": last_msg.message if last_msg else "",
            "last_message_time": last_msg.created_at if last_msg else None,
            "is_verified": is_verified
        })
        
    # Sort by last message time
    conversations.sort(key=lambda x: x["last_message_time"] or datetime.min, reverse=True)
    return conversations

# =====================================================
# LEGAL DOCUMENTS ROUTE
# =====================================================

@app.get("/legal/{doc_type}")
def get_legal_document(doc_type: str):
    doc_type = doc_type.lower()
    
    legal_docs = {
        "terms": {
            "title": "Terms & Conditions",
            "content": """
<h3>1. Acceptance of Terms</h3>
<p>Welcome to GeoWork AI. By accessing or using our platform, you agree to be bound by these Terms & Conditions. If you do not agree, please do not use our services.</p>

<h3>2. Platform Services</h3>
<p>GeoWork AI is a marketplace and interactive GIS workspace connecting geospatial freelancers with clients. We provide escrow payment holding, AI recommendation, and map cataloging tools.</p>

<h3>3. User Accounts</h3>
<p>You must register an account and maintain accurate information. You are responsible for all activity on your account. We reserve the right to suspend accounts violating our policies.</p>

<h3>4. Payments & Fees</h3>
<p>Payment transactions are conducted securely. Client payments are held in Escrow and released upon project milestone approval. Freelancers are subject to platform commission fee tiers based on work value.</p>
            """
        },
        "privacy": {
            "title": "Privacy Policy",
            "content": """
<h3>1. Data Collection</h3>
<p>We collect information you provide (name, email, profile details) and spatial data you upload or draw (coordinates, GIS layers, survey metadata) to facilitate project collaboration.</p>

<h3>2. How We Use Data</h3>
<p>Data is used to operate the platform, recommend candidates via AI matching, process secure payments, and provide map cataloging. We do not sell your personal data.</p>

<h3>3. Security & Storage</h3>
<p>All passwords are encrypted with bcrypt. We enforce standard JWT token authentication to protect user endpoints and secure data transfers.</p>
            """
        },
        "refund": {
            "title": "Refund Policy",
            "content": """
<h3>1. Escrow Refunds</h3>
<p>Clients can request refunds for held escrow funds if a freelancer fails to deliver a milestone or if a mutual contract cancellation is agreed upon. Once milestones are approved and funds are released, they are non-refundable.</p>

<h3>2. Subscription Billing Refunds</h3>
<p>Subscription plans (Pro, Agency, GIS Studio) are billed monthly and are non-refundable. You can cancel your subscription at any time, and you will maintain access until the end of the billing cycle.</p>

<h3>3. Dispute Resolution</h3>
<p>In case of disagreements, users can contact GeoWork AI Support to initiate a formal arbitration review of the escrow contract deliverables.</p>
            """
        },
        "freelancer-agreement": {
            "title": "Freelancer Agreement",
            "content": """
<h3>1. Independent Contractor Status</h3>
<p>Freelancers on GeoWork AI operate as independent contractors. This Agreement does not create an employer-employee relationship, partnership, or joint venture.</p>

<h3>2. Deliverables & Intellectual Property</h3>
<p>Upon milestone completion and escrow release, ownership of all GIS layers, spatial data analysis, and other deliverables transfers fully to the client, unless otherwise agreed in writing.</p>

<h3>3. Fee Structure</h3>
<p>Freelancers agree to the platform commission fees automatically deducted on project payouts: 8% for basic tier, 5% for intermediate tier, and 3% for expert/high-volume tier work.</p>
            """
        }
    }
    
    if doc_type not in legal_docs:
        raise HTTPException(status_code=404, detail="Document type not found. Choose terms, privacy, refund, or freelancer-agreement")
        
    return legal_docs[doc_type]

# =====================================================
# SERVE WEB FRONTEND
# =====================================================

if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def home():
    if os.path.exists("static/index.html"):
        return FileResponse("static/index.html")
    return {
        "platform": "GeoWork AI",
        "status": "running",
        "message": "Frontend files not yet present. Static mount initialized."
    }

# Health Check Route
@app.get("/health")
def health():
    return {"status": "healthy"}
