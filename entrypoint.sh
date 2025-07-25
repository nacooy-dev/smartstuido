#!/bin/bash
set -e

# --- 1. MySQL Server Setup ---
echo "🚀 Starting MySQL Server..."

# Ensure mysql daemon can write to its log and pid files
chown -R mysql:mysql /var/lib/mysql /var/run/mysqld
/etc/init.d/mysql start

# --- 2. Wait for MySQL to be ready ---
echo "⏳ Waiting for MySQL to become available..."
max_attempts=30
attempt=0
while ! mysqladmin ping -h"localhost" --silent; do
    if [ $attempt -ge $max_attempts ]; then
        echo "❌ MySQL did not start within the expected time. Aborting."
        exit 1
    fi
    echo -n "."
    sleep 1
    attempt=$((attempt+1))
done
echo -e "\n✅ MySQL is up and running."

# --- 3. Database Initialization ---
DB_NAME=${DB_NAME:-intelligent_agent_db}
DB_USER=${DB_USER:-root}
# For Docker's mysql-server, the root user has no password by default for localhost connections.

echo "🔧 Checking if database '$DB_NAME' needs initialization..."

# Check if the 'users' table exists as a proxy for whether the DB is initialized
TABLE_EXISTS=$(mysql -u"$DB_USER" -e "SHOW TABLES FROM \`$DB_NAME\` LIKE 'users';" | grep users || true)

if [ -z "$TABLE_EXISTS" ]; then
    echo "🌱 Database not initialized. Setting up database and importing data..."
    mysql -u"$DB_USER" -e "CREATE DATABASE IF NOT EXISTS \`$DB_NAME\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
    echo "   - Importing database schema from database_schema.sql..."
    mysql -u"$DB_USER" "$DB_NAME" < /app/database_schema.sql
    echo "   - Importing sample data from sample_data.sql..."
    mysql -u"$DB_USER" "$DB_NAME" < /app/sample_data.sql
    echo "✅ Database initialization complete."
else
    echo "👍 Database already initialized. Skipping setup."
fi

# --- 4. Start FastAPI Application ---
echo "🚀 Starting FastAPI application..."
exec "$@"