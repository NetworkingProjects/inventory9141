from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from sqlalchemy import or_, and_, desc
from datetime import datetime, date
from app import db
from app.models import (Equipment, User, Team, Category, Subcategory, Manufacturer, 
                       Vendor, Location, log_audit_event)
import json
import pytz

def now_ist():
    return datetime.now(pytz.timezone('Asia/Kolkata'))

inventory_bp = Blueprint('inventory', __name__)

@inventory_bp.route('/')
@login_required
def index():
    page = request.args.get('page', 1, type=int)
    per_page = 25
    
    # Build query with filters
    query = Equipment.query
    
    # Search functionality
    search = request.args.get('search', '').strip()
    if search:
        query = query.join(Manufacturer, Equipment.manufacturer_id == Manufacturer.id, isouter=True)\
                    .join(Vendor, Equipment.vendor_id == Vendor.id, isouter=True)\
                    .join(Team, Equipment.team_id == Team.id, isouter=True)\
                    .join(Category, Equipment.category_id == Category.id, isouter=True)\
                    .join(Subcategory, Equipment.subcategory_id == Subcategory.id, isouter=True)\
                    .join(Location, Equipment.location_id == Location.id, isouter=True)\
                    .filter(or_(
                        Equipment.serial_number.contains(search),
                        Equipment.description.contains(search),
                        Equipment.model.contains(search),
                        Equipment.invoice_number.contains(search),
                        Equipment.owner_email.contains(search),
                        Manufacturer.name.contains(search),
                        Vendor.name.contains(search),
                        Team.name.contains(search),
                        Category.name.contains(search),
                        Subcategory.name.contains(search),
                        Location.name.contains(search)
                    ))
    
    # Filter by category
    category_filter = request.args.get('category')
    if category_filter and category_filter != 'all':
        query = query.filter(Equipment.category_id == category_filter)
    
    # Filter by team
    team_filter = request.args.get('team')
    if team_filter and team_filter != 'all':
        query = query.filter(Equipment.team_id == team_filter)
    
    # Filter by capex
    capex_filter = request.args.get('capex')
    if capex_filter and capex_filter != 'all':
        query = query.filter(Equipment.capex == capex_filter)
    
    # Sort options
    sort_by = request.args.get('sort', 'serial_number')
    sort_order = request.args.get('order', 'asc')
    
    if hasattr(Equipment, sort_by):
        column = getattr(Equipment, sort_by)
        if sort_order == 'desc':
            query = query.order_by(desc(column))
        else:
            query = query.order_by(column)
    
    equipment_list = query.paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # Get filter options for dropdowns
    categories = Category.query.all()
    teams = Team.query.all()
    
    if request.headers.get('HX-Request'):
        # For table updates, return the full table
        return render_template('inventory/equipment_table.html',
                             equipment_list=equipment_list,
                             current_user=current_user)
    
    return render_template('inventory/index.html', 
                         equipment_list=equipment_list,
                         categories=categories,
                         teams=teams,
                         current_user=current_user)

@inventory_bp.route('/new', methods=['GET', 'POST'])
@login_required
def add_equipment():
    if not current_user.has_permission('create'):
        flash('You do not have permission to add equipment', 'error')
        return redirect(url_for('inventory.index'))
    
    if request.method == 'POST':
        try:
            # Create new equipment from form data
            equipment = Equipment()
            
            # Invoice and purchase details
            equipment.invoice_number = request.form.get('invoice_number', '').strip() or None
            equipment.purchase_order_number = request.form.get('purchase_order_number', '').strip() or None
            equipment.owner_email = request.form.get('owner_email', '').strip() or None
            
            # Required field
            equipment.serial_number = request.form.get('serial_number', '').strip()
            if not equipment.serial_number:
                flash('Serial number is required', 'error')
                return render_template('inventory/add.html', **get_form_data())
            
            # Check for duplicate serial number
            existing = Equipment.query.filter_by(serial_number=equipment.serial_number).first()
            if existing:
                flash(f'Serial number {equipment.serial_number} already exists', 'error')
                return render_template('inventory/add.html', **get_form_data())
            
            # Dates
            invoice_date = request.form.get('invoice_date')
            if invoice_date:
                equipment.invoice_date = datetime.strptime(invoice_date, '%Y-%m-%d').date()
            
            received_date = request.form.get('received_date')
            if received_date:
                equipment.received_date = datetime.strptime(received_date, '%Y-%m-%d').date()
            
            last_calibrated_date = request.form.get('last_calibrated_date')
            if last_calibrated_date:
                equipment.last_calibrated_date = datetime.strptime(last_calibrated_date, '%Y-%m-%d').date()
            
            next_calibration_date = request.form.get('next_calibration_date')
            if next_calibration_date:
                equipment.next_calibration_date = datetime.strptime(next_calibration_date, '%Y-%m-%d').date()
            
            # Equipment details
            equipment.description = request.form.get('description', '').strip() or None
            equipment.model = request.form.get('model', '').strip() or None
            equipment.hsn_code = request.form.get('hsn_code', '').strip() or None
            equipment.notes = request.form.get('notes', '').strip() or None
            equipment.entry_number = request.form.get('entry_number', '').strip() or None
            
            # Foreign keys
            manufacturer_id = request.form.get('manufacturer_id')
            equipment.manufacturer_id = int(manufacturer_id) if manufacturer_id else None
            
            vendor_id = request.form.get('vendor_id')
            equipment.vendor_id = int(vendor_id) if vendor_id else None
            
            location_id = request.form.get('location_id')
            equipment.location_id = int(location_id) if location_id else None
            
            team_id = request.form.get('team_id')
            equipment.team_id = int(team_id) if team_id else None
            
            category_id = request.form.get('category_id')
            equipment.category_id = int(category_id) if category_id else None
            
            subcategory_id = request.form.get('subcategory_id')
            equipment.subcategory_id = int(subcategory_id) if subcategory_id else None
            
            # Tri-state enums
            equipment.is_bonded = request.form.get('is_bonded', 'na')
            equipment.returnable = request.form.get('returnable', 'na')
            equipment.capex = request.form.get('capex', 'n')
            equipment.amortization_period = request.form.get('amortization_period', '').strip() or None
            
            # Recipient details
            equipment.recipient_name = request.form.get('recipient_name', '').strip() or None
            equipment.recipient_email = request.form.get('recipient_email', '').strip() or None
            
            # Validation
            if equipment.capex == 'y' and not equipment.amortization_period:
                flash('Amortization period is required when CAPEX is Yes', 'error')
                return render_template('inventory/add.html', **get_form_data())
            
            if not equipment.validate_subcategory():
                flash('Selected subcategory does not belong to the selected category', 'error')
                return render_template('inventory/add.html', **get_form_data())
            
            # Validate enum values
            valid_tristate = ['y', 'n', 'na']
            if equipment.is_bonded not in valid_tristate:
                equipment.is_bonded = 'na'
            if equipment.returnable not in valid_tristate:
                equipment.returnable = 'na'
            if equipment.capex not in valid_tristate:
                equipment.capex = 'n'
            
            db.session.add(equipment)
            db.session.commit()
            
            # Log the creation
            log_audit_event(
                current_user.id, 
                'create_equipment', 
                'equipment', 
                equipment.id,
                None,
                {
                    'serial_number': equipment.serial_number,
                    'description': equipment.description
                },
                equipment.id
            )
            
            flash(f'Equipment {equipment.serial_number} added successfully', 'success')
            
            if request.headers.get('HX-Request'):
                return '', 200, {'HX-Redirect': url_for('inventory.view', id=equipment.id)}
            return redirect(url_for('inventory.view', id=equipment.id))
            
        except ValueError as e:
            flash(f'Invalid input: {str(e)}', 'error')
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding equipment: {str(e)}', 'error')
    
    return render_template('inventory/add.html', **get_form_data())

def get_form_data():
    """Get all master data for form dropdowns"""
    return {
        'teams': Team.query.order_by(Team.name).all(),
        'categories': Category.query.order_by(Category.name).all(),
        'subcategories': Subcategory.query.order_by(Subcategory.name).all(),
        'manufacturers': Manufacturer.query.order_by(Manufacturer.name).all(),
        'vendors': Vendor.query.order_by(Vendor.name).all(),
        'locations': Location.query.order_by(Location.name).all(),
        'current_user': current_user
    }

@inventory_bp.route('/view/<int:id>')
@login_required
def view(id):
    equipment = Equipment.query.get_or_404(id)
    return render_template('inventory/view.html', equipment=equipment)

@inventory_bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    equipment = Equipment.query.get_or_404(id)
    
    if not current_user.has_permission('update'):
        flash('You do not have permission to edit equipment', 'error')
        return redirect(url_for('inventory.view', id=id))
    
    if request.method == 'POST':
        try:
            # Store old values for audit log
            old_values = {
                'serial_number': equipment.serial_number,
                'description': equipment.description,
                'capex': equipment.capex
            }
            
            # Update equipment from form data (similar to add_equipment)
            # ... (implement similar to add_equipment but updating existing record)
            
            db.session.commit()
            
            # Log the update
            new_values = {
                'serial_number': equipment.serial_number,
                'description': equipment.description,
                'capex': equipment.capex
            }
            
            log_audit_event(
                current_user.id, 
                'update_equipment', 
                'equipment', 
                equipment.id,
                old_values,
                new_values,
                equipment.id
            )
            
            flash(f'Equipment {equipment.serial_number} updated successfully', 'success')
            return redirect(url_for('inventory.view', id=equipment.id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error updating equipment: {str(e)}', 'error')
    
    form_data = get_form_data()
    form_data['equipment'] = equipment
    return render_template('inventory/edit.html', **form_data)

@inventory_bp.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    if not current_user.has_permission('delete'):
        flash('You do not have permission to delete equipment', 'error')
        return redirect(url_for('inventory.view', id=id))
    
    equipment = Equipment.query.get_or_404(id)
    
    try:
        # Store values for audit log
        old_values = {
            'serial_number': equipment.serial_number,
            'description': equipment.description
        }
        
        # Delete the equipment
        db.session.delete(equipment)
        db.session.commit()
        
        # Log the deletion
        log_audit_event(
            current_user.id, 
            'delete_equipment', 
            'equipment', 
            id,
            old_values,
            None,
            id
        )
        
        flash(f'Equipment {old_values["serial_number"]} deleted successfully', 'success')
        
        if request.headers.get('HX-Request'):
            return '', 200, {'HX-Redirect': url_for('inventory.index')}
        return redirect(url_for('inventory.index'))
        
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting equipment: {str(e)}', 'error')
        return redirect(url_for('inventory.view', id=id))

# Master management endpoints
@inventory_bp.route('/masters/<kind>/add', methods=['POST'])
@login_required
def add_master(kind):
    if not current_user.has_permission('master_add'):
        return jsonify({'error': 'Permission denied'}), 403
    
    name = request.form.get('name', '').strip()
    if not name:
        return jsonify({'error': 'Name is required'}), 400
    
    try:
        if kind == 'team':
            master = Team.query.filter(Team.name.ilike(name)).first()
            if not master:
                master = Team(name=name)
                db.session.add(master)
                db.session.commit()
            return render_template('inventory/partials/_select_team.html', 
                                 teams=Team.query.order_by(Team.name).all(),
                                 selected_id=master.id)
        
        elif kind == 'category':
            master = Category.query.filter(Category.name.ilike(name)).first()
            if not master:
                master = Category(name=name)
                db.session.add(master)
                db.session.commit()
            return render_template('inventory/partials/_select_category.html', 
                                 categories=Category.query.order_by(Category.name).all(),
                                 selected_id=master.id)
        
        elif kind == 'subcategory':
            category_id = request.form.get('category_id')
            if not category_id:
                return jsonify({'error': 'Category is required'}), 400
            
            master = Subcategory.query.filter(
                Subcategory.category_id == category_id,
                Subcategory.name.ilike(name)
            ).first()
            if not master:
                master = Subcategory(category_id=category_id, name=name)
                db.session.add(master)
                db.session.commit()
            return render_template('inventory/partials/_select_subcategory.html', 
                                 subcategories=Subcategory.query.filter_by(category_id=category_id).order_by(Subcategory.name).all(),
                                 selected_id=master.id)
        
        elif kind == 'manufacturer':
            master = Manufacturer.query.filter(Manufacturer.name.ilike(name)).first()
            if not master:
                master = Manufacturer(name=name)
                db.session.add(master)
                db.session.commit()
            return render_template('inventory/partials/_select_manufacturer.html', 
                                 manufacturers=Manufacturer.query.order_by(Manufacturer.name).all(),
                                 selected_id=master.id)
        
        elif kind == 'vendor':
            master = Vendor.query.filter(Vendor.name.ilike(name)).first()
            if not master:
                master = Vendor(name=name)
                db.session.add(master)
                db.session.commit()
            return render_template('inventory/partials/_select_vendor.html', 
                                 vendors=Vendor.query.order_by(Vendor.name).all(),
                                 selected_id=master.id)
        
        elif kind == 'location':
            master = Location.query.filter(Location.name.ilike(name)).first()
            if not master:
                master = Location(name=name)
                db.session.add(master)
                db.session.commit()
            return render_template('inventory/partials/_select_location.html', 
                                 locations=Location.query.order_by(Location.name).all(),
                                 selected_id=master.id)
        
        else:
            return jsonify({'error': 'Invalid master type'}), 400
            
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@inventory_bp.route('/masters/subcategory/list')
@login_required
def list_subcategories():
    category_id = request.args.get('category_id')
    if not category_id:
        subcategories = []
    else:
        subcategories = Subcategory.query.filter_by(category_id=category_id).order_by(Subcategory.name).all()
    
    return render_template('inventory/partials/_select_subcategory.html', 
                         subcategories=subcategories)