from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app import db
import pytz

def now_ist():
    return datetime.now(pytz.timezone('Asia/Kolkata'))

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(128), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='User')  # SuperAdmin, Admin, User
    created_at = db.Column(db.DateTime, default=now_ist)
    is_active = db.Column(db.Boolean, default=True)
    
    # Relationships
    audit_logs = db.relationship('AuditLog', backref='user', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def has_permission(self, action):
        permissions = {
            'SuperAdmin': ['create', 'read', 'update', 'delete', 'bulk_import', 'user_management', 'master_add'],
            'Admin': ['create', 'read', 'update', 'bulk_import'],
            'User': ['read']
        }
        return action in permissions.get(self.role, [])
    
    def __repr__(self):
        return f'<User {self.email}>'

# Master tables for dropdowns
class Team(db.Model):
    __tablename__ = 'teams'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=now_ist)
    
    # Relationships
    equipment = db.relationship('Equipment', backref='team', lazy='dynamic')
    
    def __repr__(self):
        return f'<Team {self.name}>'

class Category(db.Model):
    __tablename__ = 'categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=now_ist)
    
    # Relationships
    subcategories = db.relationship('Subcategory', backref='category', lazy='dynamic', cascade='all, delete-orphan')
    equipment = db.relationship('Equipment', backref='category', lazy='dynamic')
    
    def __repr__(self):
        return f'<Category {self.name}>'

class Subcategory(db.Model):
    __tablename__ = 'subcategories'
    
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, default=now_ist)
    
    # Unique constraint on category_id + name
    __table_args__ = (db.UniqueConstraint('category_id', 'name', name='_category_subcategory_uc'),)
    
    # Relationships
    equipment = db.relationship('Equipment', backref='subcategory', lazy='dynamic')
    
    def __repr__(self):
        return f'<Subcategory {self.name} ({self.category.name})>'

class Manufacturer(db.Model):
    __tablename__ = 'manufacturers'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=now_ist)
    
    # Relationships
    equipment = db.relationship('Equipment', backref='manufacturer', lazy='dynamic')
    
    def __repr__(self):
        return f'<Manufacturer {self.name}>'

class Vendor(db.Model):
    __tablename__ = 'vendors'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=now_ist)
    
    # Relationships
    equipment = db.relationship('Equipment', backref='vendor', lazy='dynamic')
    
    def __repr__(self):
        return f'<Vendor {self.name}>'

class Location(db.Model):
    __tablename__ = 'locations'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=now_ist)
    
    # Relationships
    equipment = db.relationship('Equipment', backref='location', lazy='dynamic')
    
    def __repr__(self):
        return f'<Location {self.name}>'

class Equipment(db.Model):
    __tablename__ = 'equipment'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Invoice and purchase details
    invoice_number = db.Column(db.String(100))
    invoice_date = db.Column(db.Date)
    serial_number = db.Column(db.String(100), unique=True, nullable=False, index=True)
    purchase_order_number = db.Column(db.String(100))
    received_date = db.Column(db.Date)
    owner_email = db.Column(db.String(120))
    
    # Equipment details
    description = db.Column(db.Text)
    manufacturer_id = db.Column(db.Integer, db.ForeignKey('manufacturers.id'))
    model = db.Column(db.String(100))
    vendor_id = db.Column(db.Integer, db.ForeignKey('vendors.id'))
    location_id = db.Column(db.Integer, db.ForeignKey('locations.id'))  # Mfg Country/Location
    hsn_code = db.Column(db.String(50))
    
    # Status fields (tri-state enums as strings)
    is_bonded = db.Column(db.String(2), default='na')  # 'y', 'n', 'na'
    returnable = db.Column(db.String(2), default='na')  # 'y', 'n', 'na'
    capex = db.Column(db.String(2), default='n')  # 'y', 'n', 'na'
    amortization_period = db.Column(db.String(100))  # Required if capex = 'y'
    
    # Calibration
    last_calibrated_date = db.Column(db.Date)
    next_calibration_date = db.Column(db.Date)
    
    # Additional info
    notes = db.Column(db.Text)
    entry_number = db.Column(db.String(100))
    
    # Team and recipient
    team_id = db.Column(db.Integer, db.ForeignKey('teams.id'))
    recipient_name = db.Column(db.String(100))
    recipient_email = db.Column(db.String(120))
    
    # Category
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'))
    subcategory_id = db.Column(db.Integer, db.ForeignKey('subcategories.id'))
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=now_ist)
    updated_at = db.Column(db.DateTime, default=now_ist, onupdate=now_ist)
    
    # Relationships
    audit_logs = db.relationship('AuditLog', backref='equipment', lazy='dynamic', cascade='all, delete-orphan')
    
    def validate_subcategory(self):
        """Validate that subcategory belongs to the selected category"""
        if self.subcategory_id and self.category_id:
            subcategory = Subcategory.query.get(self.subcategory_id)
            if subcategory and subcategory.category_id != self.category_id:
                return False
        return True
    
    def validate_capex_amortization(self):
        """Validate that amortization_period is provided when capex = 'y'"""
        if self.capex == 'y':
            return bool(self.amortization_period and self.amortization_period.strip())
        return True
    
    def __repr__(self):
        return f'<Equipment {self.serial_number}: {self.description}>'

class AuditLog(db.Model):
    __tablename__ = 'audit_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    equipment_id = db.Column(db.Integer, db.ForeignKey('equipment.id'), nullable=True)
    
    action = db.Column(db.String(100), nullable=False)  # create, update, delete, login, logout, etc.
    table_name = db.Column(db.String(50))
    record_id = db.Column(db.Integer)
    
    old_values = db.Column(db.Text)  # JSON string of old values
    new_values = db.Column(db.Text)  # JSON string of new values
    
    timestamp = db.Column(db.DateTime, default=now_ist, index=True)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.Text)
    
    def __repr__(self):
        return f'<AuditLog {self.action} by User {self.user_id}>'

# Utility function to log audit events
def log_audit_event(user_id, action, table_name=None, record_id=None, old_values=None, new_values=None, equipment_id=None):
    import json
    from flask import request
    
    audit_log = AuditLog(
        user_id=user_id,
        equipment_id=equipment_id,
        action=action,
        table_name=table_name,
        record_id=record_id,
        old_values=json.dumps(old_values) if old_values else None,
        new_values=json.dumps(new_values) if new_values else None,
        ip_address=request.remote_addr if request else None,
        user_agent=request.headers.get('User-Agent') if request else None
    )
    
    db.session.add(audit_log)
    db.session.commit()