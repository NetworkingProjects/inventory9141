#!/usr/bin/env python3
"""
Migration script to convert old equipment data to new format
"""

from app import create_app, db
from app.models import Equipment, Team, Category, Subcategory, Manufacturer, Vendor, Location, User
import json

def migrate_data():
    app = create_app('development')
    
    with app.app_context():
        print("Starting data migration...")
        
        # Create new tables
        db.create_all()
        
        # Check if we have old equipment data to migrate
        try:
            # Try to query old equipment table structure
            old_equipment = db.session.execute("SELECT * FROM equipment LIMIT 1").fetchone()
            if old_equipment is None:
                print("No existing equipment data found. Creating fresh database.")
                create_sample_masters()
                return
        except Exception as e:
            print(f"Old equipment table not found or different structure: {e}")
            print("Creating fresh database with sample masters.")
            create_sample_masters()
            return
        
        # If we reach here, we have old data to migrate
        print("Migrating existing equipment data...")
        
        # Create master data from existing equipment
        migrate_masters()
        
        # Migrate equipment records
        migrate_equipment_records()
        
        print("Migration completed successfully!")

def create_sample_masters():
    """Create sample master data for fresh installation"""
    
    # Sample Teams
    teams = ['Engineering', 'Research', 'Quality Assurance', 'Production', 'IT']
    for team_name in teams:
        if not Team.query.filter_by(name=team_name).first():
            team = Team(name=team_name)
            db.session.add(team)
    
    # Sample Categories and Subcategories
    categories_data = {
        'Test Equipment': ['Oscilloscopes', 'Logic Analyzers', 'Function Generators', 'Power Supplies'],
        'Development Boards': ['FPGA Boards', 'Microcontroller Boards', 'Single Board Computers'],
        'Components': ['Processors', 'Memory', 'Sensors', 'Connectors'],
        'Tools': ['Software Licenses', 'Hardware Tools', 'Measurement Tools']
    }
    
    for cat_name, subcats in categories_data.items():
        category = Category.query.filter_by(name=cat_name).first()
        if not category:
            category = Category(name=cat_name)
            db.session.add(category)
            db.session.flush()  # Get the ID
        
        for subcat_name in subcats:
            if not Subcategory.query.filter_by(category_id=category.id, name=subcat_name).first():
                subcategory = Subcategory(category_id=category.id, name=subcat_name)
                db.session.add(subcategory)
    
    # Sample Manufacturers
    manufacturers = ['Xilinx', 'Intel', 'Keysight', 'STMicroelectronics', 'Texas Instruments', 
                    'Analog Devices', 'Microchip', 'Arduino', 'Raspberry Pi Foundation']
    for mfg_name in manufacturers:
        if not Manufacturer.query.filter_by(name=mfg_name).first():
            manufacturer = Manufacturer(name=mfg_name)
            db.session.add(manufacturer)
    
    # Sample Vendors
    vendors = ['Digi-Key', 'Mouser', 'Arrow Electronics', 'Avnet', 'RS Components', 'Farnell']
    for vendor_name in vendors:
        if not Vendor.query.filter_by(name=vendor_name).first():
            vendor = Vendor(name=vendor_name)
            db.session.add(vendor)
    
    # Sample Locations
    locations = ['USA', 'China', 'Germany', 'Japan', 'South Korea', 'Taiwan', 'India']
    for loc_name in locations:
        if not Location.query.filter_by(name=loc_name).first():
            location = Location(name=loc_name)
            db.session.add(location)
    
    db.session.commit()
    print("Sample master data created.")

def migrate_masters():
    """Extract and create master data from existing equipment"""
    
    # Get all unique values from old equipment
    old_equipment = db.session.execute("SELECT * FROM equipment").fetchall()
    
    # Extract unique manufacturers
    manufacturers = set()
    categories = set()
    
    for eq in old_equipment:
        if hasattr(eq, 'manufacturer') and eq.manufacturer:
            manufacturers.add(eq.manufacturer.strip())
        if hasattr(eq, 'category') and eq.category:
            categories.add(eq.category.strip())
    
    # Create manufacturers
    for mfg_name in manufacturers:
        if not Manufacturer.query.filter_by(name=mfg_name).first():
            manufacturer = Manufacturer(name=mfg_name)
            db.session.add(manufacturer)
    
    # Create categories
    for cat_name in categories:
        if not Category.query.filter_by(name=cat_name).first():
            category = Category(name=cat_name)
            db.session.add(category)
    
    # Create default masters if none exist
    if not Team.query.first():
        default_team = Team(name='General')
        db.session.add(default_team)
    
    if not Vendor.query.first():
        default_vendor = Vendor(name='Unknown')
        db.session.add(default_vendor)
    
    if not Location.query.first():
        default_location = Location(name='Unknown')
        db.session.add(default_location)
    
    db.session.commit()

def migrate_equipment_records():
    """Migrate old equipment records to new format"""
    
    # This is a simplified migration - you may need to adjust based on your old schema
    print("Note: Equipment migration requires manual adjustment based on your old schema.")
    print("Please review and update the migrate_equipment_records() function.")
    
    # Example migration logic (adjust as needed):
    # old_equipment = db.session.execute("SELECT * FROM equipment").fetchall()
    # 
    # for old_eq in old_equipment:
    #     # Map old fields to new fields
    #     new_equipment = Equipment(
    #         serial_number=old_eq.asset_tag or f"MIGRATED-{old_eq.id}",
    #         description=old_eq.name or old_eq.description,
    #         # Map other fields...
    #     )
    #     db.session.add(new_equipment)
    # 
    # db.session.commit()

if __name__ == '__main__':
    confirm = input("WARNING: This will modify your database. Type 'yes' to continue: ")
    if confirm.lower() == 'yes':
        migrate_data()
    else:
        print("Migration cancelled.")