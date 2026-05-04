import os
from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String,
    Text, DateTime, BigInteger, text
)
from sqlalchemy.orm import declarative_base, sessionmaker
from langchain_core.messages import HumanMessage, AIMessage
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

# SQLAlchemy setup
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


# ── Table Definitions ──────────────────────────────────────────
class ChatHistory(Base):
    __tablename__ = "chat_history"

    id         = Column(Integer, primary_key=True, index=True)
    chat_id    = Column(BigInteger, nullable=False, index=True)
    role       = Column(String(20), nullable=False)   # "human" or "ai"
    content    = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class UserDocument(Base):
    __tablename__ = "user_documents"

    id          = Column(Integer, primary_key=True, index=True)
    chat_id     = Column(BigInteger, nullable=False, index=True)
    file_name   = Column(String(255), nullable=False)
    file_path   = Column(String(500), nullable=False)
    uploaded_at = Column(DateTime, default=datetime.utcnow)


def init_db():
    """Create all tables if they don't exist."""
    Base.metadata.create_all(bind=engine)
    print("✅ Database tables ready.")


# ── Chat History Functions ────────────────────────────────────
def save_message(chat_id: int, role: str, content: str):
    """Save a single message to the database."""
    db = SessionLocal()
    try:
        msg = ChatHistory(chat_id=chat_id, role=role, content=content)
        db.add(msg)
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"DB save error: {e}")
    finally:
        db.close()


def load_history(chat_id: int, limit: int = 10) -> list:
    """Load last N messages for a user as LangChain message objects."""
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
            elif row.role == "ai":
                messages.append(AIMessage(content=row.content))
        return messages
    except Exception as e:
        print(f"DB load error: {e}")
        return []
    finally:
        db.close()


def clear_history(chat_id: int):
    """Delete all messages for a user."""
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
    """Get total message count for a user."""
    db = SessionLocal()
    try:
        count = db.query(ChatHistory).filter(ChatHistory.chat_id == chat_id).count()
        return count
    except Exception as e:
        print(f"DB count error: {e}")
        return 0
    finally:
        db.close()


# ── Document Management Functions (The Missing Pieces) ────────
def save_document_record(chat_id: int, file_name: str, file_path: str):
    """Record a file upload in the database."""
    db = SessionLocal()
    try:
        doc = UserDocument(chat_id=chat_id, file_name=file_name, file_path=file_path)
        db.add(doc)
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"DB doc save error: {e}")
    finally:
        db.close()


def clear_document_record(chat_id: int):
    """Remove document records for a user from the database."""
    db = SessionLocal()
    try:
        db.query(UserDocument).filter(UserDocument.chat_id == chat_id).delete()
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"DB doc clear error: {e}")
    finally:
        db.close()