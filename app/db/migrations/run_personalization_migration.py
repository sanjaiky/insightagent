"""Run migration to add personalization tables."""
import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from app.config import settings


async def run_migration():
    """Run the personalization tables migration."""
    # Build database URL
    database_url = (
        f"postgresql+asyncpg://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}"
        f"@{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
    )
    
    engine = create_async_engine(database_url, echo=True)
    
    # Read migration SQL
    migration_file = Path(__file__).parent / "add_personalization_tables.sql"
    with open(migration_file, "r") as f:
        migration_sql = f.read()
    
    async with engine.begin() as conn:
        # Split SQL into individual statements
        statements = [s.strip() for s in migration_sql.split(";") if s.strip() and not s.strip().startswith("--")]
        
        for statement in statements:
            if statement:
                await conn.execute(statement)
                print(f"Executed: {statement[:100]}...")
    
    print("Migration completed successfully!")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(run_migration())
