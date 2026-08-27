# HouseHelp Connect
A full-stack web platform connecting working women with verified domestic service providers, featuring dual-role authentication, advanced search, automated applications, booking management, and real-time activity tracking with role-specific dashboards.

## 🛠️ Tech Stack

Backend : 	Python, Flask Framework

Frontend : 	HTML5, CSS3, JavaScript

Database :	MySQL

Authentication	Flask-Login

## ✨ Features
Dual-Role Authentication - Service Provider & Help Seeker

Advanced Search - Filter by service, location, price

Automated Applications - Apply & track status in real-time

Booking Management - Schedule & manage services

Dashboard Analytics - Role-specific insights

Favorites System - Save preferred providers

Activity Tracking - Complete audit trail

Responsive Design - Mobile-friendly interface

## 🚀 Installation

Prerequisites

Python 3.8+

XAMPP (MySQL)

## Steps

1. Clone repository
   
git clone https://github.com/your-username/househelp-connect.git

cd househelp-connect

2. Create virtual environment
   
python -m venv venv

venv\Scripts\activate  # Windows

source venv/bin/activate  # Mac/Linux

3. Install dependencies
   
pip install -r requirements.txt

5. Setup database
   
- Start XAMPP MySQL
  
- Create database: househelp_connect_db
  
- Import database/schema.sql

5. Run application
   
python app.py

7. Access: http://localhost:5000

### 📁 Database Schema

Normalization: 1NF, 2NF, 3NF compliant

Triggers: Automated timestamps, booking creation

Relationships: One-to-Many, Many-to-Many

Tables: users, service_providers, employee_help, applications, bookings, favorites, activity_history, reviews


