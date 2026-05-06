import os
from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String,
    Text, DateTime, BigInteger, Boolean
)
from sqlalchemy.orm import declarative_base, sessionmaker
from langchain_core.messages import HumanMessage, AIMessage
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

engine       = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
Base         = declarative_base()


# ── Tables ────────────────────────────────────────────────────

class ChatHistory(Base):
    __tablename__ = "chat_history"
    id         = Column(Integer, primary_key=True, index=True)
    chat_id    = Column(BigInteger, nullable=False, index=True)
    role       = Column(String(20), nullable=False)
    content    = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class UserDocument(Base):
    __tablename__ = "user_documents"
    id          = Column(Integer, primary_key=True, index=True)
    chat_id     = Column(BigInteger, nullable=False, index=True)
    file_name   = Column(String(255), nullable=False)
    file_path   = Column(String(500), nullable=False)
    uploaded_at = Column(DateTime, default=datetime.utcnow)


class UserProfile(Base):                          # ✅ L3 — new table
    __tablename__ = "user_profiles"
    chat_id    = Column(BigInteger, primary_key=True)
    name       = Column(String(100), nullable=True)
    username   = Column(String(100), nullable=True)
    language   = Column(String(10),  default="en")
    timezone   = Column(String(50),  default="Asia/Colombo")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


def init_db():
    Base.metadata.create_all(bind=engine)
    print("✅ Database tables ready.")


# ── Chat History ──────────────────────────────────────────────

def save_message(chat_id: int, role: str, content: str):
    db = SessionLocal()
    try:
        db.add(ChatHistory(chat_id=chat_id, role=role, content=content))
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"DB save error: {e}")
    finally:
        db.close()


def load_history(chat_id: int, limit: int = 4) -> list:
    db = SessionLocal()
    try:
        rows = (
            db.query(ChatHistory)
            .filter(ChatHistory.chat_id == chat_id)
            .order_by(ChatHistory.created_at.desc())
            .limit(limit)
            .all()
        )
        rows = list(reversed(rows))
        messages = []
        for row in rows:
            if row.role == "human":
                messages.append(HumanMessage(content=row.content))
            else:
                messages.append(AIMessage(content=row.content))
        return messages
    except Exception as e:
        print(f"DB load error: {e}")
        return []
    finally:
        db.close()


def clear_history(chat_id: int):
    db = SessionLocal()
    try:
        db.query(ChatHistory).filter(ChatHistory.chat_id == chat_id).delete()
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"DB clear error: {e}")
    finally:
        db.close()


def get_message_count(chat_id: int) -> int:
    db = SessionLocal()
    try:
        return db.query(ChatHistory).filter(ChatHistory.chat_id == chat_id).count()
    except Exception as e:
        print(f"DB count error: {e}")
        return 0
    finally:
        db.close()


# ── Documents ─────────────────────────────────────────────────

def save_document_record(chat_id: int, file_name: str, file_path: str):
    db = SessionLocal()
    try:
        db.add(UserDocument(chat_id=chat_id, file_name=file_name, file_path=file_path))
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"DB doc save error: {e}")
    finally:
        db.close()


def clear_document_record(chat_id: int):
    db = SessionLocal()
    try:
        db.query(UserDocument).filter(UserDocument.chat_id == chat_id).delete()
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"DB doc clear error: {e}")
    finally:
        db.close()


# ── User Profile ──────────────────────────────────────────────

def get_or_create_profile(chat_id: int, name: str = None, username: str = None):
    """Get existing profile or create one."""
    db = SessionLocal()
    try:
        profile = db.query(UserProfile).filter(UserProfile.chat_id == chat_id).first()
        if not profile:
            profile = UserProfile(
                chat_id=chat_id,
                name=name,
                username=username,
            )
            db.add(profile)
            db.commit()
            db.refresh(profile)
        return {
            "chat_id":  profile.chat_id,
            "name":     profile.name,
            "username": profile.username,
            "language": profile.language,
            "timezone": profile.timezone,
        }
    except Exception as e:
        db.rollback()
        print(f"Profile error: {e}")
        return {}
    finally:
        db.close()


def update_profile(chat_id: int, **kwargs):
    """Update profile fields: language, timezone, name."""
    db = SessionLocal()
    try:
        profile = db.query(UserProfile).filter(UserProfile.chat_id == chat_id).first()
        if profile:
            for key, value in kwargs.items():
                if hasattr(profile, key):
                    setattr(profile, key, value)
            db.commit()
    except Exception as e:
        db.rollback()
        print(f"Profile update error: {e}")
    finally:
        db.close()


def get_profile(chat_id: int) -> dict:
    """Get user profile as dict."""
    db = SessionLocal()
    try:
        profile = db.query(UserProfile).filter(UserProfile.chat_id == chat_id).first()
        if not profile:
            return {}
        return {
            "chat_id":  profile.chat_id,
            "name":     profile.name,
            "username": profile.username,
            "language": profile.language,
            "timezone": profile.timezone,
        }
    except Exception as e:
        print(f"Profile get error: {e}")
        return {}
    finally:
        db.close()