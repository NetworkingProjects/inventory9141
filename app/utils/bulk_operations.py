import csv
import io
from datetime import datetime
from flask import current_app
from werkzeug.datastructures import FileStorage
from app import db
from app.models import (Equipment, User, Team, Category, Subcategory, 
                       Manufacturer, Vendor, Location, log_audit_event)
import pandas as pd
import numpy as np

class BulkImportError(Exception):
    """Custom exception for bulk import errors"""
    pass

class BulkOperations:
    """Handle bulk import/export operations for equipment"""

    REQUIRED_FIELDS = ['serial_number']
    OPTIONAL_FIELDS = [
        'invoice_number', 'invoice_date', 'purchase_order_number', 'received_date',
        'owner_email', 'description', 'manufacturer', 'model', 'vendor', 'location',
        'hsn_code', 'is_bonded', 'last_calibrated_date', 'next_calibration_date',
        'notes', 'entry_number', 'returnable', 'capex', 'amortization_period',
        'team', 'recipient_name', 'recipient_email', 'category', 'subcategory'
    ]
    
    # Export column order
    EXPORT_COLUMNS = [
        'invoice_number', 'invoice_date', 'serial_number', 'purchase_order_number',
        'received_date', 'owner_email', 'description', 'manufacturer', 'model',
        'vendor', 'location', 'hsn_code', 'is_bonded', 'last_calibrated_date',
        'next_calibration_date', 'notes', 'entry_number', 'returnable', 'capex',
        'amortization_period', 'team', 'recipient_name', 'recipient_email',
        'category', 'subcategory'
    ]

    @staticmethod
    def validate_headers(headers):
        """Validate headers contain required fields"""
        missing = [f for f in BulkOperations.REQUIRED_FIELDS if f not in headers]
        if missing:
            raise BulkImportError(f"Missing required fields: {', '.join(missing)}")
        return True

    @staticmethod
    def parse_date(date_str):
        """Parse date string in various formats"""
        if pd.isna(date_str) or not date_str or str(date_str).strip() == '':
            return None
        if isinstance(date_str, (datetime, pd.Timestamp)):
            return date_str.date() if hasattr(date_str, "date") else date_str
        date_str = str(date_str).strip()
        date_formats = ['%Y-%m-%d', '%m/%d/%Y', '%d/%m/%Y', '%Y-%m-%d %H:%M:%S']
        for fmt in date_formats:
            try:
                return datetime.strptime(date_str, fmt).date()
            except Exception:
                continue
        raise BulkImportError(f"Invalid date format: {date_str}")

    @staticmethod
    def get_or_create_master(model_class, name):
        """Get or create a master record by name (case-insensitive)"""
        if not name or str(name).strip() == '':
            return None
        
        name = str(name).strip()
        master = model_class.query.filter(model_class.name.ilike(name)).first()
        if not master:
            master = model_class(name=name)
            db.session.add(master)
            db.session.flush()  # Get the ID
        return master

    @staticmethod
    def get_or_create_subcategory(category_name, subcategory_name):
        """Get or create subcategory under the specified category"""
        if not category_name or not subcategory_name:
            return None
        
        category = BulkOperations.get_or_create_master(Category, category_name)
        if not category:
            return None
        
        subcategory_name = str(subcategory_name).strip()
        subcategory = Subcategory.query.filter(
            Subcategory.category_id == category.id,
            Subcategory.name.ilike(subcategory_name)
        ).first()
        
        if not subcategory:
            subcategory = Subcategory(category_id=category.id, name=subcategory_name)
            db.session.add(subcategory)
            db.session.flush()
        
        return subcategory

    @staticmethod
    def import_from_dataframe(df: pd.DataFrame, user_id: int, dry_run: bool = False):
        """Import equipment from a pandas DataFrame"""
        results = {'success': 0, 'errors': [], 'warnings': [], 'total': 0}
        equipment_list = []

        # Ensure required fields exist
        for field in BulkOperations.REQUIRED_FIELDS:
            if field not in df.columns:
                results['errors'].append(f"Missing required field in file: {field}")
        if results['errors']:
            return results

        # Replace NA/NaN/None with None for all values
        df = df.replace({np.nan: None, pd.NA: None, "NA": None, "": None})

        for row_num, row in enumerate(df.itertuples(index=False), start=2):
            results['total'] += 1
            try:
                serial_number = getattr(row, 'serial_number', None)
                if serial_number is None or str(serial_number).strip() == '':
                    results['errors'].append(f"Row {row_num}: serial_number is required.")
                    continue
                
                serial_number = str(serial_number).strip()
                
                # Check for existing equipment
                existing = Equipment.query.filter_by(serial_number=serial_number).first()
                if existing:
                    results['warnings'].append(f"Row {row_num}: Serial number '{serial_number}' already exists, skipping")
                    continue

                equipment = Equipment()
                equipment.serial_number = serial_number
                
                # Basic fields
                equipment.invoice_number = str(getattr(row, 'invoice_number', '') or '').strip() or None
                equipment.purchase_order_number = str(getattr(row, 'purchase_order_number', '') or '').strip() or None
                equipment.owner_email = str(getattr(row, 'owner_email', '') or '').strip() or None
                equipment.description = str(getattr(row, 'description', '') or '').strip() or None
                equipment.model = str(getattr(row, 'model', '') or '').strip() or None
                equipment.hsn_code = str(getattr(row, 'hsn_code', '') or '').strip() or None
                equipment.notes = str(getattr(row, 'notes', '') or '').strip() or None
                equipment.entry_number = str(getattr(row, 'entry_number', '') or '').strip() or None
                equipment.recipient_name = str(getattr(row, 'recipient_name', '') or '').strip() or None
                equipment.recipient_email = str(getattr(row, 'recipient_email', '') or '').strip() or None
                
                # Date fields
                for date_field in ['invoice_date', 'received_date', 'last_calibrated_date', 'next_calibration_date']:
                    date_value = getattr(row, date_field, None)
                    if date_value:
                        try:
                            setattr(equipment, date_field, BulkOperations.parse_date(date_value))
                        except Exception as e:
                            results['errors'].append(f"Row {row_num}: Invalid {date_field}: {date_value}")
                            continue
                
                # Tri-state enums
                equipment.is_bonded = str(getattr(row, 'is_bonded', 'na')).lower()
                if equipment.is_bonded not in ['y', 'n', 'na']:
                    equipment.is_bonded = 'na'
                
                equipment.returnable = str(getattr(row, 'returnable', 'na')).lower()
                if equipment.returnable not in ['y', 'n', 'na']:
                    equipment.returnable = 'na'
                
                equipment.capex = str(getattr(row, 'capex', 'n')).lower()
                if equipment.capex not in ['y', 'n', 'na']:
                    equipment.capex = 'n'
                
                equipment.amortization_period = str(getattr(row, 'amortization_period', '') or '').strip() or None
                
                # Validate CAPEX rule
                if equipment.capex == 'y' and not equipment.amortization_period:
                    results['errors'].append(f"Row {row_num}: Amortization period is required when CAPEX is 'y'")
                    continue
                
                # Master data - create if not exists
                manufacturer_name = getattr(row, 'manufacturer', None)
                if manufacturer_name:
                    manufacturer = BulkOperations.get_or_create_master(Manufacturer, manufacturer_name)
                    equipment.manufacturer_id = manufacturer.id if manufacturer else None
                
                vendor_name = getattr(row, 'vendor', None)
                if vendor_name:
                    vendor = BulkOperations.get_or_create_master(Vendor, vendor_name)
                    equipment.vendor_id = vendor.id if vendor else None
                
                location_name = getattr(row, 'location', None)
                if location_name:
                    location = BulkOperations.get_or_create_master(Location, location_name)
                    equipment.location_id = location.id if location else None
                
                team_name = getattr(row, 'team', None)
                if team_name:
                    team = BulkOperations.get_or_create_master(Team, team_name)
                    equipment.team_id = team.id if team else None
                
                # Category and subcategory
                category_name = getattr(row, 'category', None)
                subcategory_name = getattr(row, 'subcategory', None)
                
                if category_name:
                    category = BulkOperations.get_or_create_master(Category, category_name)
                    equipment.category_id = category.id if category else None
                    
                    if subcategory_name and category:
                        subcategory = BulkOperations.get_or_create_subcategory(category_name, subcategory_name)
                        equipment.subcategory_id = subcategory.id if subcategory else None

                equipment_list.append(equipment)
                results['success'] += 1

            except Exception as e:
                results['errors'].append(f"Row {row_num}: {str(e)}")

        # Save to DB if not dry run
        if not dry_run and equipment_list:
            try:
                for equipment in equipment_list:
                    db.session.add(equipment)
                db.session.commit()
                log_audit_event(
                    user_id,
                    'bulk_import',
                    'equipment',
                    None,
                    None,
                    {'count': len(equipment_list)}
                )
            except Exception as e:
                db.session.rollback()
                results['errors'].append(f"Database error: {str(e)}")

        return results

    @staticmethod
    def export_to_csv():
        """Export all equipment to CSV format"""
        equipment_list = Equipment.query.all()
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write headers
        writer.writerow(BulkOperations.EXPORT_COLUMNS)
        
        # Write data
        for equipment in equipment_list:
            row = []
            for col in BulkOperations.EXPORT_COLUMNS:
                if col in ['invoice_date', 'received_date', 'last_calibrated_date', 'next_calibration_date']:
                    date_val = getattr(equipment, col, None)
                    row.append(date_val.strftime('%Y-%m-%d') if date_val else '')
                elif col == 'manufacturer':
                    row.append(equipment.manufacturer.name if equipment.manufacturer else '')
                elif col == 'vendor':
                    row.append(equipment.vendor.name if equipment.vendor else '')
                elif col == 'location':
                    row.append(equipment.location.name if equipment.location else '')
                elif col == 'team':
                    row.append(equipment.team.name if equipment.team else '')
                elif col == 'category':
                    row.append(equipment.category.name if equipment.category else '')
                elif col == 'subcategory':
                    row.append(equipment.subcategory.name if equipment.subcategory else '')
                else:
                    row.append(getattr(equipment, col, '') or '')
            writer.writerow(row)
        
        output.seek(0)
        return output.getvalue()

    @staticmethod
    def export_to_excel():
        """Export all equipment to Excel format"""
        equipment_list = Equipment.query.all()
        data = []
        
        for equipment in equipment_list:
            row = {}
            for col in BulkOperations.EXPORT_COLUMNS:
                if col in ['invoice_date', 'received_date', 'last_calibrated_date', 'next_calibration_date']:
                    date_val = getattr(equipment, col, None)
                    row[col] = date_val.strftime('%Y-%m-%d') if date_val else ''
                elif col == 'manufacturer':
                    row[col] = equipment.manufacturer.name if equipment.manufacturer else ''
                elif col == 'vendor':
                    row[col] = equipment.vendor.name if equipment.vendor else ''
                elif col == 'location':
                    row[col] = equipment.location.name if equipment.location else ''
                elif col == 'team':
                    row[col] = equipment.team.name if equipment.team else ''
                elif col == 'category':
                    row[col] = equipment.category.name if equipment.category else ''
                elif col == 'subcategory':
                    row[col] = equipment.subcategory.name if equipment.subcategory else ''
                else:
                    row[col] = getattr(equipment, col, '') or ''
            data.append(row)
        
        df = pd.DataFrame(data, columns=BulkOperations.EXPORT_COLUMNS)
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df.to_excel(writer, index=False)
        output.seek(0)
        return output.getvalue()

    @staticmethod
    def get_template_csv():
        """Generate a template CSV file for import"""
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write headers
        writer.writerow(BulkOperations.EXPORT_COLUMNS)
        
        # Write sample row
        sample_row = [
            'INV-2024-001',  # invoice_number
            '2024-01-15',    # invoice_date
            'SN123456789',   # serial_number
            'PO-2024-001',   # purchase_order_number
            '2024-01-20',    # received_date
            'owner@company.com',  # owner_email
            'Sample equipment description',  # description
            'Sample Manufacturer',  # manufacturer
            'MODEL-123',     # model
            'Sample Vendor', # vendor
            'USA',           # location
            '8517',          # hsn_code
            'n',             # is_bonded
            '2024-01-25',    # last_calibrated_date
            '2025-01-25',    # next_calibration_date
            'Sample notes',  # notes
            'ENTRY-001',     # entry_number
            'n',             # returnable
            'y',             # capex
            '5 years',       # amortization_period
            'Engineering',   # team
            'John Doe',      # recipient_name
            'john@company.com',  # recipient_email
            'Test Equipment',    # category
            'Oscilloscopes'      # subcategory
        ]
        writer.writerow(sample_row)
        
        output.seek(0)
        return output.getvalue()

    @staticmethod
    def get_template_excel():
        """Generate a template Excel file for import"""
        sample_data = {
            'invoice_number': 'INV-2024-001',
            'invoice_date': '2024-01-15',
            'serial_number': 'SN123456789',
            'purchase_order_number': 'PO-2024-001',
            'received_date': '2024-01-20',
            'owner_email': 'owner@company.com',
            'description': 'Sample equipment description',
            'manufacturer': 'Sample Manufacturer',
            'model': 'MODEL-123',
            'vendor': 'Sample Vendor',
            'location': 'USA',
            'hsn_code': '8517',
            'is_bonded': 'n',
            'last_calibrated_date': '2024-01-25',
            'next_calibration_date': '2025-01-25',
            'notes': 'Sample notes',
            'entry_number': 'ENTRY-001',
            'returnable': 'n',
            'capex': 'y',
            'amortization_period': '5 years',
            'team': 'Engineering',
            'recipient_name': 'John Doe',
            'recipient_email': 'john@company.com',
            'category': 'Test Equipment',
            'subcategory': 'Oscilloscopes'
        }
        
        df = pd.DataFrame([sample_data], columns=BulkOperations.EXPORT_COLUMNS)
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df.to_excel(writer, index=False)
        output.seek(0)
        return output.getvalue()