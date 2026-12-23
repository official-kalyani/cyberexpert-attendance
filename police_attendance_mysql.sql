-- Police Attendance Management System
-- MySQL 8.0+ database bootstrap.
-- Django migrations create the application tables and constraints.
-- Run this file first, then configure .env and run `python manage.py migrate`.

CREATE DATABASE IF NOT EXISTS police_attendance
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE police_attendance;

-- Optional least-privilege application account (change password before use):
-- CREATE USER 'attendance_app'@'localhost' IDENTIFIED BY 'CHANGE_THIS_STRONG_PASSWORD';
-- GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES
-- ON police_attendance.* TO 'attendance_app'@'localhost';
-- FLUSH PRIVILEGES;

-- Do not manually create Django auth/application tables here.
-- The custom User model and related tables must be created by Django migrations
-- so that the migration history and schema stay consistent.
