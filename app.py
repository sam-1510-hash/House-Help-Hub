from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import MySQLdb
import MySQLdb.cursors
from flask_mysqldb import MySQL
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date
import re
import os

app = Flask(__name__)

# Configuration for XAMPP MySQL
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = ''
app.config['MYSQL_DB'] = 'househelp_connect_db'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

app.secret_key = 'househelp-connect-secret-key-2024'
mysql = MySQL(app)


# Helper Functions
def log_activity(user_id, activity_type, description):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cursor.execute(
            "INSERT INTO activity_history (user_id, activity_type, description, ip_address) VALUES (%s, %s, %s, %s)",
            (user_id, activity_type, description, request.remote_addr)
        )
        mysql.connection.commit()
    except Exception as e:
        print(f"Error logging activity: {e}")
    finally:
        cursor.close()


def validate_phone(phone):
    if not phone:
        return True
    pattern = r'^\+?1?\d{9,15}$'
    return re.match(pattern, phone) is not None


def validate_email(email):
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


# Routes
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user_type = request.form['user_type']

        if not validate_email(email):
            flash('Please enter a valid email address', 'error')
            return render_template('login.html')

        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute(
            "SELECT * FROM users WHERE email = %s AND user_type = %s AND is_active = TRUE",
            (email, user_type)
        )
        user = cursor.fetchone()
        cursor.close()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['email'] = user['email']
            session['user_type'] = user['user_type']
            session['full_name'] = user['full_name']

            log_activity(user['id'], 'login', 'User logged into the system')

            if user_type == 'service_provider':
                return redirect(url_for('service_provider_dashboard'))
            else:
                return redirect(url_for('employee_help_dashboard'))
        else:
            flash('Invalid email, password, or user type', 'error')

    return render_template('login.html')


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user_type = request.form['user_type']
        full_name = request.form['full_name']
        phone = request.form.get('phone', '')
        city = request.form.get('city', '')

        # Validation
        if len(password) < 6:
            flash('Password must be at least 6 characters long', 'error')
            return render_template('signup.html')

        if not validate_email(email):
            flash('Please enter a valid email address', 'error')
            return render_template('signup.html')

        if not validate_phone(phone):
            flash('Please enter a valid phone number', 'error')
            return render_template('signup.html')

        hashed_password = generate_password_hash(password)
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

        # Check if email exists
        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        if cursor.fetchone():
            flash('Email already registered', 'error')
            cursor.close()
            return render_template('signup.html')

        try:
            # Create user
            cursor.execute(
                "INSERT INTO users (email, password, user_type, full_name, phone, city) VALUES (%s, %s, %s, %s, %s, %s)",
                (email, hashed_password, user_type, full_name, phone, city)
            )
            user_id = cursor.lastrowid

            # Create role-specific profile
            if user_type == 'service_provider':
                service_type = request.form.get('service_type', '')
                experience = request.form.get('experience', '')
                skills = request.form.get('skills', '')
                hourly_rate = request.form.get('hourly_rate', 200)

                cursor.execute(
                    "INSERT INTO service_providers (user_id, service_type, experience, skills, hourly_rate) VALUES (%s, %s, %s, %s, %s)",
                    (user_id, service_type, experience, skills, hourly_rate)
                )

                # Create default listing
                cursor.execute(
                    "INSERT INTO service_provider_listings (service_provider_id, title, description, service_type, hourly_rate, availability) VALUES (%s, %s, %s, %s, %s, %s)",
                    (user_id, f"{service_type} Services", f"Professional {service_type} services by {full_name}",
                     service_type, hourly_rate, 'Flexible')
                )

            else:
                help_type = request.form.get('help_type', '')
                requirements = request.form.get('requirements', '')
                schedule = request.form.get('schedule_preference', 'Flexible')
                budget_range = request.form.get('budget_range', '200-300')

                cursor.execute(
                    "INSERT INTO employee_help (user_id, help_type, requirements, schedule_preference, budget_range) VALUES (%s, %s, %s, %s, %s)",
                    (user_id, help_type, requirements, schedule, budget_range)
                )

            mysql.connection.commit()
            log_activity(user_id, 'registration', 'New user registered in the system')
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))

        except Exception as e:
            mysql.connection.rollback()
            flash('Registration failed. Please try again.', 'error')
            print(f"Registration error: {e}")
        finally:
            cursor.close()

    return render_template('signup.html')


# Service Provider Routes
@app.route('/service-provider-dashboard')
def service_provider_dashboard():
    if 'user_id' not in session or session['user_type'] != 'service_provider':
        return redirect(url_for('login'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    try:
        # Get user data
        cursor.execute("""
            SELECT u.*, sp.service_type, sp.experience, sp.skills, 
                   COALESCE(sp.hourly_rate, 0) as hourly_rate, sp.availability
            FROM users u 
            LEFT JOIN service_providers sp ON u.id = sp.user_id 
            WHERE u.id = %s
        """, (session['user_id'],))
        user_data = cursor.fetchone()

        # Get statistics
        stats_queries = {
            'pending_count': "SELECT COUNT(*) as count FROM applications WHERE service_provider_id = %s AND status = 'pending'",
            'total_count': "SELECT COUNT(*) as count FROM applications WHERE service_provider_id = %s",
            'accepted_count': "SELECT COUNT(*) as count FROM applications WHERE service_provider_id = %s AND status = 'accepted'",
            'bookings_count': """SELECT COUNT(*) as count FROM bookings b 
                               JOIN applications a ON b.application_id = a.id 
                               WHERE a.service_provider_id = %s AND b.status IN ('scheduled', 'in_progress')""",
            'listings_count': "SELECT COUNT(*) as count FROM service_provider_listings WHERE service_provider_id = %s AND is_active = TRUE"
        }

        stats = {}
        for key, query in stats_queries.items():
            cursor.execute(query, (session['user_id'],))
            result = cursor.fetchone()
            stats[key] = result['count'] if result else 0

        # Get recent activity
        cursor.execute("""
            SELECT * FROM activity_history 
            WHERE user_id = %s 
            ORDER BY created_at DESC 
            LIMIT 5
        """, (session['user_id'],))
        recent_activity = cursor.fetchall()

    except Exception as e:
        print(f"Error fetching dashboard data: {e}")
        user_data = None
        stats = {key: 0 for key in stats_queries.keys()}
        recent_activity = []
    finally:
        cursor.close()

    return render_template('service_provider_dashboard.html',
                           user_data=user_data,
                           pending_count=stats['pending_count'],
                           total_count=stats['total_count'],
                           accepted_count=stats['accepted_count'],
                           bookings_count=stats['bookings_count'],
                           listings_count=stats['listings_count'],
                           recent_activity=recent_activity)


@app.route('/service-provider-applications')
def service_provider_applications():
    if 'user_id' not in session or session['user_type'] != 'service_provider':
        return redirect(url_for('login'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cursor.execute("""
            SELECT a.*, u.full_name, u.email, u.phone, u.city,
                   eh.requirements, eh.help_type, eh.schedule_preference, eh.budget_range
            FROM applications a
            JOIN users u ON a.employee_id = u.id
            LEFT JOIN employee_help eh ON u.id = eh.user_id
            WHERE a.service_provider_id = %s
            ORDER BY a.applied_at DESC
        """, (session['user_id'],))
        applications = cursor.fetchall()
    except Exception as e:
        applications = []
        print(f"Error fetching applications: {e}")
    finally:
        cursor.close()

    log_activity(session['user_id'], 'view_applications', 'Viewed job applications')
    return render_template('service_provider_applications.html', applications=applications)


@app.route('/update-application-status/<int:application_id>', methods=['POST'])
def update_application_status(application_id):
    if 'user_id' not in session or session['user_type'] != 'service_provider':
        return redirect(url_for('login'))

    status = request.form['status']
    reason = request.form.get('reason', '')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    try:
        # Update status
        cursor.execute(
            "UPDATE applications SET status = %s, responded_at = NOW() WHERE id = %s AND service_provider_id = %s",
            (status, application_id, session['user_id'])
        )

        # Create booking if accepted
        if status == 'accepted':
            create_booking_from_application(application_id)

        mysql.connection.commit()

        # Log status change
        log_activity(session['user_id'], 'application_update', f'Updated application #{application_id} to {status}')
        flash(f'Application {status} successfully!', 'success')

    except Exception as e:
        mysql.connection.rollback()
        flash('Error updating application status', 'error')
        print(f"Error updating application status: {e}")
    finally:
        cursor.close()

    return redirect(url_for('service_provider_applications'))


def create_booking_from_application(application_id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Get application details
        cursor.execute("""
            SELECT a.*, sp.hourly_rate, emp.full_name as employee_name, 
                   emp.phone as employee_phone, emp.city as employee_city
            FROM applications a
            JOIN service_providers sp ON a.service_provider_id = sp.user_id
            JOIN users emp ON a.employee_id = emp.id
            WHERE a.id = %s
        """, (application_id,))
        app_details = cursor.fetchone()

        if app_details:
            # Calculate booking details
            booking_date = datetime.now().date()
            start_time = '09:00:00'
            end_time = '13:00:00'
            duration_hours = 4.0
            total_amount = float(app_details['hourly_rate']) * duration_hours

            cursor.execute("""
                INSERT INTO bookings (application_id, booking_date, start_time, end_time, 
                                    duration_hours, total_amount, address, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'scheduled')
            """, (application_id, booking_date, start_time, end_time,
                  duration_hours, total_amount, f"Service at {app_details['employee_city']}"))

            mysql.connection.commit()
            log_activity(session['user_id'], 'booking_created', f'Created booking for application #{application_id}')

    except Exception as e:
        print(f"Error creating booking: {e}")
    finally:
        cursor.close()


@app.route('/create-listing', methods=['GET', 'POST'])
def create_listing():
    if 'user_id' not in session or session['user_type'] != 'service_provider':
        return redirect(url_for('login'))

    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        service_type = request.form['service_type']
        hourly_rate = request.form['hourly_rate']
        availability = request.form['availability']

        if not title or not description:
            flash('Please fill in all required fields', 'error')
            return render_template('create_listing.html')

        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        try:
            cursor.execute(
                """INSERT INTO service_provider_listings 
                (service_provider_id, title, description, service_type, hourly_rate, availability) 
                VALUES (%s, %s, %s, %s, %s, %s)""",
                (session['user_id'], title, description, service_type, hourly_rate, availability)
            )
            mysql.connection.commit()
            log_activity(session['user_id'], 'create_listing', 'Created new service listing')
            flash('Listing created successfully!', 'success')
            return redirect(url_for('service_provider_dashboard'))

        except Exception as e:
            mysql.connection.rollback()
            flash('Error creating listing. Please try again.', 'error')
            print(f"Error creating listing: {e}")
        finally:
            cursor.close()

    return render_template('create_listing.html')


# Employee Help Routes
@app.route('/employee-help-dashboard')
def employee_help_dashboard():
    if 'user_id' not in session or session['user_type'] != 'employee_help':
        return redirect(url_for('login'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    try:
        # Get user data
        cursor.execute("""
            SELECT u.*, eh.help_type, eh.requirements, eh.schedule_preference, eh.budget_range
            FROM users u 
            LEFT JOIN employee_help eh ON u.id = eh.user_id 
            WHERE u.id = %s
        """, (session['user_id'],))
        user_data = cursor.fetchone()

        # Get statistics
        stats_queries = {
            'total_applications': "SELECT COUNT(*) as count FROM applications WHERE employee_id = %s",
            'pending_applications': "SELECT COUNT(*) as count FROM applications WHERE employee_id = %s AND status = 'pending'",
            'accepted_applications': "SELECT COUNT(*) as count FROM applications WHERE employee_id = %s AND status = 'accepted'",
            'bookings_count': """SELECT COUNT(*) as count FROM bookings b 
                               JOIN applications a ON b.application_id = a.id 
                               WHERE a.employee_id = %s AND b.status IN ('scheduled', 'in_progress')""",
            'favorites_count': "SELECT COUNT(*) as count FROM favorites WHERE user_id = %s"
        }

        stats = {}
        for key, query in stats_queries.items():
            cursor.execute(query, (session['user_id'],))
            result = cursor.fetchone()
            stats[key] = result['count'] if result else 0

        # Get providers count
        cursor.execute("SELECT COUNT(*) as count FROM users WHERE user_type = 'service_provider' AND is_active = TRUE")
        providers_result = cursor.fetchone()
        stats['providers_count'] = providers_result['count'] if providers_result else 0

        # Get recent activity
        cursor.execute("SELECT * FROM activity_history WHERE user_id = %s ORDER BY created_at DESC LIMIT 5",
                       (session['user_id'],))
        recent_activity = cursor.fetchall()

    except Exception as e:
        print(f"Error fetching dashboard data: {e}")
        user_data = None
        stats = {key: 0 for key in stats_queries.keys()}
        stats['providers_count'] = 0
        recent_activity = []
    finally:
        cursor.close()

    return render_template('employee_help_dashboard.html',
                           user_data=user_data,
                           total_applications=stats['total_applications'],
                           pending_applications=stats['pending_applications'],
                           accepted_applications=stats['accepted_applications'],
                           providers_count=stats['providers_count'],
                           bookings_count=stats['bookings_count'],
                           favorites_count=stats['favorites_count'],
                           recent_activity=recent_activity)


@app.route('/browse-service-providers')
def browse_service_providers():
    if 'user_id' not in session or session['user_type'] != 'employee_help':
        return redirect(url_for('login'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    try:
        # Get filter parameters
        service_type = request.args.get('service_type', '')
        city = request.args.get('city', '')
        max_rate = request.args.get('max_rate', '')

        # Build query
        query = """
            SELECT 
                u.id, u.full_name, u.email, u.phone, u.city,
                sp.service_type, sp.experience, sp.skills, 
                COALESCE(sp.hourly_rate, 0) as hourly_rate, 
                sp.availability,
                spl.title as listing_title, 
                spl.description as listing_description,
                COALESCE(AVG(r.rating), 0) as average_rating,
                COUNT(DISTINCT r.id) as review_count
            FROM users u
            JOIN service_providers sp ON u.id = sp.user_id
            LEFT JOIN service_provider_listings spl ON u.id = spl.service_provider_id
            LEFT JOIN reviews r ON u.id = r.reviewed_user_id
            WHERE u.user_type = 'service_provider' AND u.is_active = TRUE
        """

        params = []

        if service_type:
            query += " AND sp.service_type = %s"
            params.append(service_type)

        if city:
            query += " AND LOWER(u.city) LIKE LOWER(%s)"
            params.append(f"%{city}%")

        if max_rate and max_rate.isdigit():
            query += " AND sp.hourly_rate <= %s"
            params.append(float(max_rate))

        query += " GROUP BY u.id, sp.id ORDER BY average_rating DESC, review_count DESC"

        cursor.execute(query, params)
        service_providers = cursor.fetchall()

    except Exception as e:
        print(f"Error fetching service providers: {e}")
        service_providers = []
    finally:
        cursor.close()

    log_activity(session['user_id'], 'browse_providers', 'Browsed service providers')
    return render_template('browse_service_providers.html', service_providers=service_providers)


@app.route('/apply-to-service-provider/<int:provider_id>', methods=['GET', 'POST'])
def apply_to_service_provider(provider_id):
    if 'user_id' not in session or session['user_type'] != 'employee_help':
        return redirect(url_for('login'))

    if request.method == 'POST':
        application_text = request.form['application_text']
        preferred_date = request.form.get('preferred_date')
        preferred_time = request.form.get('preferred_time')

        if not application_text.strip():
            flash('Please enter your application message', 'error')
            return redirect(url_for('apply_to_service_provider', provider_id=provider_id))

        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

        try:
            # Check for existing application
            cursor.execute(
                "SELECT id FROM applications WHERE employee_id = %s AND service_provider_id = %s",
                (session['user_id'], provider_id)
            )

            if cursor.fetchone():
                flash('You have already applied to this service provider!', 'error')
            else:
                # Build application text
                full_application_text = application_text
                if preferred_date:
                    full_application_text += f"\n\nPreferred Date: {preferred_date}"
                if preferred_time:
                    full_application_text += f"\nPreferred Time: {preferred_time}"

                # Create application
                cursor.execute(
                    "INSERT INTO applications (employee_id, service_provider_id, application_text) VALUES (%s, %s, %s)",
                    (session['user_id'], provider_id, full_application_text)
                )
                application_id = cursor.lastrowid

                mysql.connection.commit()

                # Log activities
                log_activity(session['user_id'], 'application_submit',
                             f'Submitted application to provider #{provider_id}')
                flash('Application submitted successfully!', 'success')

        except Exception as e:
            mysql.connection.rollback()
            flash('Error submitting application. Please try again.', 'error')
            print(f"Error submitting application: {e}")
        finally:
            cursor.close()

        return redirect(url_for('browse_service_providers'))

    # GET request - show form
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT u.full_name, u.city, sp.service_type, sp.hourly_rate 
        FROM users u 
        JOIN service_providers sp ON u.id = sp.user_id 
        WHERE u.id = %s
    """, (provider_id,))
    provider = cursor.fetchone()
    cursor.close()

    if not provider:
        flash('Service provider not found', 'error')
        return redirect(url_for('browse_service_providers'))

    return render_template('apply_to_provider.html', provider=provider, provider_id=provider_id)


@app.route('/my-applications')
def my_applications():
    if 'user_id' not in session or session['user_type'] != 'employee_help':
        return redirect(url_for('login'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT a.*, u.full_name, u.email, u.phone, sp.service_type, 
               COALESCE(sp.hourly_rate, 0) as hourly_rate
        FROM applications a
        JOIN users u ON a.service_provider_id = u.id
        LEFT JOIN service_providers sp ON u.id = sp.user_id
        WHERE a.employee_id = %s
        ORDER BY a.applied_at DESC
    """, (session['user_id'],))
    applications = cursor.fetchall()
    cursor.close()

    log_activity(session['user_id'], 'view_my_applications', 'Viewed own applications')
    return render_template('my_applications.html', applications=applications)


# Shared Routes
@app.route('/bookings')
def bookings():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    try:
        if session['user_type'] == 'service_provider':
            cursor.execute("""
                SELECT b.*, a.application_text, emp.full_name as customer_name, 
                       emp.phone as customer_phone, emp.city as customer_city
                FROM bookings b
                JOIN applications a ON b.application_id = a.id
                JOIN users emp ON a.employee_id = emp.id
                WHERE a.service_provider_id = %s
                ORDER BY b.booking_date DESC, b.start_time DESC
            """, (session['user_id'],))
        else:
            cursor.execute("""
                SELECT b.*, a.application_text, prov.full_name as provider_name, 
                       prov.phone as provider_phone, sp.service_type
                FROM bookings b
                JOIN applications a ON b.application_id = a.id
                JOIN users prov ON a.service_provider_id = prov.id
                JOIN service_providers sp ON prov.id = sp.user_id
                WHERE a.employee_id = %s
                ORDER BY b.booking_date DESC, b.start_time DESC
            """, (session['user_id'],))

        bookings_list = cursor.fetchall()
    except Exception as e:
        print(f"Error fetching bookings: {e}")
        bookings_list = []
    finally:
        cursor.close()

    return render_template('bookings.html', bookings=bookings_list)


@app.route('/update-booking-status/<int:booking_id>', methods=['POST'])
def update_booking_status(booking_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    status = request.form['status']

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cursor.execute("UPDATE bookings SET status = %s WHERE id = %s", (status, booking_id))
        mysql.connection.commit()
        log_activity(session['user_id'], 'update_booking', f'Updated booking #{booking_id} status to {status}')
        flash(f'Booking status updated to {status.replace("_", " ").title()}!', 'success')
    except Exception as e:
        mysql.connection.rollback()
        flash('Error updating booking status', 'error')
        print(f"Error updating booking status: {e}")
    finally:
        cursor.close()

    return redirect(url_for('bookings'))


@app.route('/activity-history')
def activity_history():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT * FROM activity_history 
        WHERE user_id = %s 
        ORDER BY created_at DESC 
        LIMIT 50
    """, (session['user_id'],))
    activities = cursor.fetchall()
    cursor.close()

    return render_template('activity_history.html', activities=activities)


# Favorites System
@app.route('/add-to-favorites/<int:provider_id>')
def add_to_favorites(provider_id):
    if 'user_id' not in session or session['user_type'] != 'employee_help':
        return redirect(url_for('login'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cursor.execute(
            "INSERT IGNORE INTO favorites (user_id, provider_id) VALUES (%s, %s)",
            (session['user_id'], provider_id)
        )
        mysql.connection.commit()
        log_activity(session['user_id'], 'add_favorite', f'Added provider #{provider_id} to favorites')
        flash('Added to favorites!', 'success')
    except Exception as e:
        flash('Error adding to favorites', 'error')
        print(f"Error adding to favorites: {e}")
    finally:
        cursor.close()

    return redirect(url_for('browse_service_providers'))


@app.route('/favorites')
def favorites():
    if 'user_id' not in session or session['user_type'] != 'employee_help':
        return redirect(url_for('login'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT u.id, u.full_name, u.email, u.phone, u.city,
               sp.service_type, sp.experience, 
               COALESCE(sp.hourly_rate, 0) as hourly_rate,
               COALESCE(AVG(r.rating), 0) as average_rating
        FROM favorites f
        JOIN users u ON f.provider_id = u.id
        JOIN service_providers sp ON u.id = sp.user_id
        LEFT JOIN reviews r ON u.id = r.reviewed_user_id
        WHERE f.user_id = %s
        GROUP BY u.id, sp.id
        ORDER BY f.created_at DESC
    """, (session['user_id'],))
    favorite_providers = cursor.fetchall()
    cursor.close()

    return render_template('favorites.html', favorites=favorite_providers)


@app.route('/remove-favorite/<int:provider_id>')
def remove_favorite(provider_id):
    if 'user_id' not in session or session['user_type'] != 'employee_help':
        return redirect(url_for('login'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cursor.execute(
            "DELETE FROM favorites WHERE user_id = %s AND provider_id = %s",
            (session['user_id'], provider_id)
        )
        mysql.connection.commit()
        log_activity(session['user_id'], 'remove_favorite', f'Removed provider #{provider_id} from favorites')
        flash('Removed from favorites!', 'success')
    except Exception as e:
        flash('Error removing from favorites', 'error')
        print(f"Error removing from favorites: {e}")
    finally:
        cursor.close()

    return redirect(url_for('favorites'))


# Profile Management
@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    if request.method == 'POST':
        full_name = request.form['full_name']
        phone = request.form['phone']
        city = request.form['city']

        try:
            # Update user profile
            cursor.execute(
                "UPDATE users SET full_name = %s, phone = %s, city = %s WHERE id = %s",
                (full_name, phone, city, session['user_id'])
            )

            # Update role-specific profile
            if session['user_type'] == 'service_provider':
                service_type = request.form.get('service_type', '')
                experience = request.form.get('experience', '')
                skills = request.form.get('skills', '')
                hourly_rate = request.form.get('hourly_rate', 200)

                cursor.execute("""
                    INSERT INTO service_providers (user_id, service_type, experience, skills, hourly_rate) 
                    VALUES (%s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE 
                    service_type = VALUES(service_type), 
                    experience = VALUES(experience), 
                    skills = VALUES(skills), 
                    hourly_rate = VALUES(hourly_rate)
                """, (session['user_id'], service_type, experience, skills, hourly_rate))

            else:
                help_type = request.form.get('help_type', '')
                requirements = request.form.get('requirements', '')
                schedule = request.form.get('schedule_preference', 'Flexible')
                budget_range = request.form.get('budget_range', '200-300')

                cursor.execute("""
                    INSERT INTO employee_help (user_id, help_type, requirements, schedule_preference, budget_range) 
                    VALUES (%s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE 
                    help_type = VALUES(help_type), 
                    requirements = VALUES(requirements), 
                    schedule_preference = VALUES(schedule_preference), 
                    budget_range = VALUES(budget_range)
                """, (session['user_id'], help_type, requirements, schedule, budget_range))

            mysql.connection.commit()
            session['full_name'] = full_name
            log_activity(session['user_id'], 'profile_update', 'Updated profile information')
            flash('Profile updated successfully!', 'success')

        except Exception as e:
            mysql.connection.rollback()
            flash('Error updating profile. Please try again.', 'error')
            print(f"Error updating profile: {e}")
        finally:
            cursor.close()

        return redirect(url_for('profile'))

    # GET request - load profile data
    try:
        cursor.execute("SELECT * FROM users WHERE id = %s", (session['user_id'],))
        user_data = cursor.fetchone()

        if session['user_type'] == 'service_provider':
            cursor.execute("SELECT * FROM service_providers WHERE user_id = %s", (session['user_id'],))
            role_data = cursor.fetchone()
        else:
            cursor.execute("SELECT * FROM employee_help WHERE user_id = %s", (session['user_id'],))
            role_data = cursor.fetchone()

    except Exception as e:
        print(f"Error fetching profile data: {e}")
        user_data = None
        role_data = None
    finally:
        cursor.close()

    return render_template('profile.html', user_data=user_data, role_data=role_data)


@app.route('/logout')
def logout():
    if 'user_id' in session:
        log_activity(session['user_id'], 'logout', 'User logged out of the system')

    session.clear()
    flash('You have been logged out successfully', 'success')
    return redirect(url_for('index'))


# Error Handlers
@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404


@app.errorhandler(500)
def internal_error(error):
    return render_template('500.html'), 500


if __name__ == '__main__':
    app.run(debug=True, host='localhost', port=5000)