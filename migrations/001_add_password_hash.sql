-- Migration 001: Add password_hash column to users table for phone-based login
ALTER TABLE users ADD COLUMN password_hash VARCHAR(128) NOT NULL DEFAULT '' AFTER phone;
