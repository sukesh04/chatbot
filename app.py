"""
Sundaram AMC Chatbot with User Authentication
"""

from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_cors import CORS
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, EmailField, SubmitField
from wtforms.validators import DataRequired, Email, Length, EqualTo
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import json
import os
from datetime import datetime, date
import re
import random
import logging
from functools import wraps
import jwt
from datetime import datetime, timedelta

# Initialize Flask app
app = Flask(__name__)
app.config.from_object('config.Config')

# Initialize extensions
CORS(app)
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'

# ========== DATABASE MODELS ==========

class User(UserMixin, db.Model):
    """User model for authentication"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    full_name = db.Column(db.String(120))
    phone = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    role = db.Column(db.String(20), default='user')  # user, admin
    
    # Relationships
    conversations = db.relationship('Conversation', backref='user', lazy=True)
    portfolios = db.relationship('Portfolio', backref='user', lazy=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def get_reset_token(self, expires_sec=1800):
        return jwt.encode(
            {'user_id': self.id, 'exp': datetime.utcnow() + timedelta(seconds=expires_sec)},
            app.config['SECRET_KEY'],
            algorithm='HS256'
        )
    
    @staticmethod
    def verify_reset_token(token):
        try:
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
            user_id = data['user_id']
        except:
            return None
        return User.query.get(user_id)

class Conversation(db.Model):
    """Chat conversation model"""
    __tablename__ = 'conversations'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    session_id = db.Column(db.String(100))
    user_query = db.Column(db.Text, nullable=False)
    bot_response = db.Column(db.Text, nullable=False)
    intent = db.Column(db.String(50))
    response_time = db.Column(db.Float)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Indexes
    __table_args__ = (
        db.Index('idx_user_timestamp', 'user_id', 'timestamp'),
    )

class Portfolio(db.Model):
    """User investment portfolio"""
    __tablename__ = 'portfolios'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    fund_name = db.Column(db.String(200), nullable=False)
    investment_type = db.Column(db.String(20))  # sip, lumpsum
    amount = db.Column(db.Float, nullable=False)
    start_date = db.Column(db.Date)
    expected_return = db.Column(db.Float)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Feedback(db.Model):
    """User feedback model"""
    __tablename__ = 'feedbacks'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text)
    query = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

# ========== FORMS ==========

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class RegistrationForm(FlaskForm):
    username = StringField('Username', validators=[
        DataRequired(),
        Length(min=3, max=80)
    ])
    email = EmailField('Email', validators=[
        DataRequired(),
        Email()
    ])
    password = PasswordField('Password', validators=[
        DataRequired(),
        Length(min=6)
    ])
    confirm_password = PasswordField('Confirm Password', validators=[
        DataRequired(),
        EqualTo('password')
    ])
    full_name = StringField('Full Name', validators=[DataRequired()])
    phone = StringField('Phone Number')
    submit = SubmitField('Register')

# ========== AUTHENTICATION ==========

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Admin access required', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# ========== LOAD DATA ==========

def load_faqs():
    """Load FAQ data"""
    try:
        with open('data/faqs.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return get_default_faqs()

def get_default_faqs():
    """Default FAQs"""
    return {
        "What is NAV?": "NAV (Net Asset Value) is the price per unit of a mutual fund...",
        "What is SIP?": "SIP (Systematic Investment Plan) allows regular investment...",
    }

def load_funds_data():
    """Load funds data"""
    try:
        with open('data/funds_data.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return get_sample_funds()

def get_sample_funds():
    """Sample funds data"""
    return [
        {
            "code": "SSCF",
            "name": "Sundaram Small Cap Fund",
            "nav": 42.35,
            "risk": "High",
            "return_1yr": 24.0
        }
    ]

# ========== CHATBOT LOGIC ==========

class SundaramChatbot:
    def __init__(self):
        self.faqs = load_faqs()
        self.funds = load_funds_data()
    
    def process_query(self, query):
        """Process user query"""
        query_lower = query.lower()
        
        # Intent detection
        if any(word in query_lower for word in ['hello', 'hi', 'hey']):
            return {
                'response': f"Hello {current_user.username if current_user.is_authenticated else 'there'}! 👋 Welcome to Sundaram AMC Assistant.",
                'type': 'text'
            }
        
        # Add your existing chatbot logic here...
        # (Keep your existing chatbot code)
        
        return {
            'response': "I can help you with mutual fund queries. Ask about NAV, SIP, or funds.",
            'type': 'text'
        }

chatbot = SundaramChatbot()

# ========== ROUTES ==========

@app.route('/')
def index():
    if current_user.is_authenticated:
        return render_template('index.html')
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        
        if user and user.check_password(form.password.data):
            if not user.is_active:
                flash('Account is deactivated', 'danger')
                return redirect(url_for('login'))
            
            login_user(user, remember=True)
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            flash('Login successful!', 'success')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('index'))
        else:
            flash('Invalid username or password', 'danger')
    
    return render_template('login.html', form=form)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = RegistrationForm()
    if form.validate_on_submit():
        # Check if username exists
        if User.query.filter_by(username=form.username.data).first():
            flash('Username already exists', 'danger')
            return redirect(url_for('register'))
        
        # Check if email exists
        if User.query.filter_by(email=form.email.data).first():
            flash('Email already registered', 'danger')
            return redirect(url_for('register'))
        
        # Create new user
        user = User(
            username=form.username.data,
            email=form.email.data,
            full_name=form.full_name.data,
            phone=form.phone.data
        )
        user.set_password(form.password.data)
        
        db.session.add(user)
        db.session.commit()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out', 'info')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    # Get user statistics
    total_conversations = Conversation.query.filter_by(user_id=current_user.id).count()
    
    # Get recent conversations
    recent_chats = Conversation.query.filter_by(user_id=current_user.id)\
        .order_by(Conversation.timestamp.desc())\
        .limit(10)\
        .all()
    
    # Get portfolio summary
    portfolio_total = db.session.query(db.func.sum(Portfolio.amount))\
        .filter_by(user_id=current_user.id)\
        .scalar() or 0
    
    return render_template('dashboard.html',
                         total_chats=total_conversations,
                         portfolio_total=portfolio_total,
                         recent_chats=recent_chats)

@app.route('/api/chat', methods=['POST'])
@login_required
def chat():
    """Handle chat messages"""
    try:
        data = request.json
        user_message = data.get('message', '').strip()
        
        if not user_message:
            return jsonify({'error': 'No message provided'}), 400
        
        # Get response from chatbot
        start_time = datetime.utcnow()
        response = chatbot.process_query(user_message)
        response_time = (datetime.utcnow() - start_time).total_seconds()
        
        # Log conversation
        conversation = Conversation(
            user_id=current_user.id,
            session_id=session.get('session_id'),
            user_query=user_message,
            bot_response=response['response'],
            intent=data.get('intent', 'general'),
            response_time=response_time
        )
        db.session.add(conversation)
        db.session.commit()
        
        return jsonify(response)
        
    except Exception as e:
        print(f"Error: {e}")
        return jsonify({
            'response': 'Sorry, I encountered an error. Please try again.',
            'type': 'text'
        }), 500

@app.route('/api/profile', methods=['GET', 'PUT'])
@login_required
def profile():
    """Get or update user profile"""
    if request.method == 'GET':
        return jsonify({
            'username': current_user.username,
            'email': current_user.email,
            'full_name': current_user.full_name,
            'phone': current_user.phone,
            'created_at': current_user.created_at.isoformat(),
            'last_login': current_user.last_login.isoformat() if current_user.last_login else None
        })
    
    elif request.method == 'PUT':
        data = request.json
        if 'full_name' in data:
            current_user.full_name = data['full_name']
        if 'phone' in data:
            current_user.phone = data['phone']
        
        db.session.commit()
        return jsonify({'message': 'Profile updated successfully'})

@app.route('/api/portfolio', methods=['GET', 'POST'])
@login_required
def portfolio():
    """Manage user portfolio"""
    if request.method == 'GET':
        portfolios = Portfolio.query.filter_by(user_id=current_user.id).all()
        return jsonify([{
            'id': p.id,
            'fund_name': p.fund_name,
            'investment_type': p.investment_type,
            'amount': p.amount,
            'start_date': p.start_date.isoformat() if p.start_date else None,
            'expected_return': p.expected_return,
            'notes': p.notes
        } for p in portfolios])
    
    elif request.method == 'POST':
        data = request.json
        portfolio = Portfolio(
            user_id=current_user.id,
            fund_name=data['fund_name'],
            investment_type=data.get('investment_type', 'sip'),
            amount=data['amount'],
            start_date=datetime.strptime(data['start_date'], '%Y-%m-%d').date() if data.get('start_date') else None,
            expected_return=data.get('expected_return'),
            notes=data.get('notes')
        )
        db.session.add(portfolio)
        db.session.commit()
        return jsonify({'message': 'Portfolio added successfully'})

# ========== ADMIN ROUTES ==========

@app.route('/admin')
@admin_required
def admin_dashboard():
    """Admin dashboard"""
    total_users = User.query.count()
    total_conversations = Conversation.query.count()
    active_today = Conversation.query.filter(
        Conversation.timestamp >= datetime.utcnow().date()
    ).count()
    
    # Get popular queries
    popular_queries = db.session.query(
        Conversation.user_query,
        db.func.count(Conversation.user_query).label('count')
    ).group_by(Conversation.user_query)\
     .order_by(db.desc('count'))\
     .limit(10)\
     .all()
    
    return render_template('admin_dashboard.html',
                         total_users=total_users,
                         total_conversations=total_conversations,
                         active_today=active_today,
                         popular_queries=popular_queries)

@app.route('/admin/users')
@admin_required
def admin_users():
    """Manage users"""
    users = User.query.all()
    return render_template('admin_users.html', users=users)

@app.route('/admin/export')
@admin_required
def admin_export():
    """Export all data as CSV"""
    # Implementation for data export
    pass

# ========== ERROR HANDLERS ==========

@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('500.html'), 500

# ========== INITIALIZATION ==========

def create_tables():
    """Create database tables"""
    with app.app_context():
        db.create_all()
        
        # Create admin user if not exists
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin',
                email='admin@sundaram.com',
                full_name='Administrator',
                role='admin'
            )
            admin.set_password('admin123')  # Change this in production!
            db.session.add(admin)
            db.session.commit()
            print("✅ Admin user created: admin / admin123")
        
        # Create sample user for testing
        if not User.query.filter_by(username='testuser').first():
            user = User(
                username='testuser',
                email='user@example.com',
                full_name='Test User',
                role='user'
            )
            user.set_password('test123')
            db.session.add(user)
            db.session.commit()
            print("✅ Test user created: testuser / test123")

if __name__ == '__main__':
    # Create directories
    os.makedirs('static/css', exist_ok=True)
    os.makedirs('static/js', exist_ok=True)
    os.makedirs('templates', exist_ok=True)
    os.makedirs('data', exist_ok=True)
    os.makedirs('database', exist_ok=True)
    os.makedirs('uploads', exist_ok=True)
    
    # Initialize database
    create_tables()
    
    print("=" * 60)
    print("SUNDARAM AMC CHATBOT WITH AUTHENTICATION")
    print("=" * 60)
    print("👥 User authentication enabled")
    print("🔐 Admin: admin / admin123")
    print("👤 Test: testuser / test123")
    print("=" * 60)
    print("🌐 Open: http://localhost:5000")
    print("🔑 Login: http://localhost:5000/login")
    print("📊 Admin: http://localhost:5000/admin")
    print("🛑 Press Ctrl+C to stop")
    print("=" * 60)
    
    app.run(debug=True, host='0.0.0.0', port=5000)