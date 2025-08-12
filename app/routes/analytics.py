from flask import Blueprint, render_template, jsonify, request
from flask_login import login_required, current_user
from app import db
from app.models import Equipment, Team, Category, Vendor, Location
from sqlalchemy import func, and_
from datetime import datetime, timedelta

analytics_bp = Blueprint('analytics', __name__)

@analytics_bp.route('/dashboard')
@login_required
def analytics_dashboard():
    """Main analytics dashboard"""
    return render_template('analytics/dashboard.html')

@analytics_bp.route('/api/stats')
@login_required
def get_stats():
    """Get basic inventory statistics"""
    total_equipment = Equipment.query.count()
    
    # CAPEX distribution
    capex_stats = db.session.query(
        Equipment.capex,
        func.count(Equipment.id).label('count')
    ).group_by(Equipment.capex).all()
    
    capex_data = {stat.capex: stat.count for stat in capex_stats}
    
    # Returnable distribution
    returnable_stats = db.session.query(
        Equipment.returnable,
        func.count(Equipment.id).label('count')
    ).group_by(Equipment.returnable).all()
    
    returnable_data = {stat.returnable: stat.count for stat in returnable_stats}
    
    # Bonded distribution
    bonded_stats = db.session.query(
        Equipment.is_bonded,
        func.count(Equipment.id).label('count')
    ).group_by(Equipment.is_bonded).all()
    
    bonded_data = {stat.is_bonded: stat.count for stat in bonded_stats}
    
    return jsonify({
        'total_equipment': total_equipment,
        'capex_distribution': capex_data,
        'returnable_distribution': returnable_data,
        'bonded_distribution': bonded_data
    })

@analytics_bp.route('/api/category-distribution')
@login_required
def category_distribution():
    """Get equipment count by category"""
    stats = db.session.query(
        Category.name,
        func.count(Equipment.id).label('count')
    ).join(Equipment, Equipment.category_id == Category.id, isouter=True)\
     .group_by(Category.id, Category.name)\
     .order_by(func.count(Equipment.id).desc()).all()
    
    return jsonify([
        {'category': stat.name, 'count': stat.count}
        for stat in stats
    ])

@analytics_bp.route('/api/vendor-distribution')
@login_required
def vendor_distribution():
    """Get equipment count by vendor"""
    stats = db.session.query(
        Vendor.name,
        func.count(Equipment.id).label('count')
    ).join(Equipment, Equipment.vendor_id == Vendor.id, isouter=True)\
     .group_by(Vendor.id, Vendor.name)\
     .order_by(func.count(Equipment.id).desc()).limit(10).all()
    
    return jsonify([
        {'vendor': stat.name, 'count': stat.count}
        for stat in stats
    ])

@analytics_bp.route('/api/location-distribution')
@login_required
def location_distribution():
    """Get equipment count by location"""
    stats = db.session.query(
        Location.name,
        func.count(Equipment.id).label('count')
    ).join(Equipment, Equipment.location_id == Location.id, isouter=True)\
     .group_by(Location.id, Location.name)\
     .order_by(func.count(Equipment.id).desc()).limit(10).all()
    
    return jsonify([
        {'location': stat.name, 'count': stat.count}
        for stat in stats
    ])

@analytics_bp.route('/api/calibration-due')
@login_required
def calibration_due():
    """Get calibration due statistics"""
    today = datetime.now().date()
    
    # Due in next 30 days
    due_30 = Equipment.query.filter(
        and_(
            Equipment.next_calibration_date.isnot(None),
            Equipment.next_calibration_date <= today + timedelta(days=30),
            Equipment.next_calibration_date >= today
        )
    ).count()
    
    # Due in next 60 days
    due_60 = Equipment.query.filter(
        and_(
            Equipment.next_calibration_date.isnot(None),
            Equipment.next_calibration_date <= today + timedelta(days=60),
            Equipment.next_calibration_date >= today
        )
    ).count()
    
    # Due in next 90 days
    due_90 = Equipment.query.filter(
        and_(
            Equipment.next_calibration_date.isnot(None),
            Equipment.next_calibration_date <= today + timedelta(days=90),
            Equipment.next_calibration_date >= today
        )
    ).count()
    
    # Overdue
    overdue = Equipment.query.filter(
        and_(
            Equipment.next_calibration_date.isnot(None),
            Equipment.next_calibration_date < today
        )
    ).count()
    
    return jsonify({
        'due_30_days': due_30,
        'due_60_days': due_60,
        'due_90_days': due_90,
        'overdue': overdue
    })

@analytics_bp.route('/api/team-distribution')
@login_required
def team_distribution():
    """Get equipment count by team"""
    stats = db.session.query(
        Team.name,
        func.count(Equipment.id).label('count')
    ).join(Equipment, Equipment.team_id == Team.id, isouter=True)\
     .group_by(Team.id, Team.name)\
     .order_by(func.count(Equipment.id).desc()).all()
    
    return jsonify([
        {'team': stat.name, 'count': stat.count}
        for stat in stats
    ])