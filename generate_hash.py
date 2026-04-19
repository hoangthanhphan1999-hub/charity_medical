from werkzeug.security import generate_password_hash

password_hash = generate_password_hash('admin123')
print("Generated hash for 'admin123':")
print(password_hash)
print()
print("Run this SQL in pgAdmin4 to fix the admin password:")
print(f"UPDATE users SET password_hash = '{password_hash}' WHERE username = 'admin';")
