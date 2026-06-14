import psycopg2
from psycopg2 import Error

try:
    connection = psycopg2.connect(
        host="localhost",
        port="5432",
        database="inventario_ventas",
        user="postgres",
        password="60447744"
    )
    
    cursor = connection.cursor()
    cursor.execute("SELECT version();")
    version = cursor.fetchone()
    print(f"Conectado a: {version[0]}")
    
except Error as e:
    print(f"Error: {e}")
finally:
    if connection:
        cursor.close()
        connection.close()