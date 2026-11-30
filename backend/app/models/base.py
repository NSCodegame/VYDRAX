"""
Backward compatibility export of Base from app.database.session.
"""

from app.database.session import Base

__all__ = ["Base"]
