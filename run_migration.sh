#!/bin/bash
# Script to run Alembic migration

echo "Running Alembic migration to add time slot fields..."

# Check if running in Docker or locally
if command -v docker-compose &> /dev/null && docker-compose ps api &> /dev/null; then
    echo "Running migration in Docker container..."
    docker-compose exec api alembic upgrade head
else
    echo "Running migration locally..."
    # Check if virtual environment is activated
    if [ -z "$VIRTUAL_ENV" ]; then
        echo "⚠️  Warning: Virtual environment not activated."
        echo "   Activate it with: source venv/bin/activate"
        echo ""
        echo "Attempting to run anyway..."
    fi
    alembic upgrade head
fi

echo ""
echo "✓ Migration complete!"
