"""
Seed Vietnamese user accounts - one per role.
Run with: python seed_users.py
"""
from models.database import execute_query
from werkzeug.security import generate_password_hash

users = [
    {
        'username': 'bs_minh',
        'password': 'BacSi@2026!',
        'full_name': 'Bác sĩ Nguyễn Văn Minh',
        'role': 'doctor',
    },
    {
        'username': 'ds_hoa',
        'password': 'Duoc@2026!',
        'full_name': 'Dược sĩ Trần Thị Hoa',
        'role': 'pharmacist',
    },
    {
        'username': 'letan_mai',
        'password': 'LeTan@2026!',
        'full_name': 'Lê Thị Mai',
        'role': 'receptionist',
    },
    {
        'username': 'sieuam_duc',
        'password': 'SieuAm@2026!',
        'full_name': 'Phạm Văn Đức',
        'role': 'ultrasound_tech',
    },
    {
        'username': 'xetnghiem_lan',
        'password': 'XetNghiem@2026!',
        'full_name': 'Hoàng Thị Lan',
        'role': 'blood_test_tech',
    },
]

print("Creating users...\n")
for u in users:
    password_hash = generate_password_hash(u['password'])
    try:
        execute_query(
            """INSERT INTO users (username, password_hash, full_name, role, is_active, must_change_password)
               VALUES (%s, %s, %s, %s, TRUE, FALSE)
               ON CONFLICT (username) DO NOTHING""",
            (u['username'], password_hash, u['full_name'], u['role']),
            fetch=False
        )
        print(f"  Created : {u['full_name']}")
        print(f"  Username: {u['username']}")
        print(f"  Password: {u['password']}")
        print(f"  Role    : {u['role']}")
        print()
    except Exception as e:
        print(f"  ERROR creating {u['username']}: {e}\n")

print("Done.")
