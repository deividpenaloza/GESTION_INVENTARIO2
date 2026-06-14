import psycopg2
from psycopg2 import Error

def get_connection():
    """Función que retorna la conexión a la base de datos"""
    try:
        conexion = psycopg2.connect(
            host="localhost",
            port="5432",
            database="inventario_ventas",
            user="postgres",
            password="60447744"
        )
        return conexion
        
    except Error as e:
        print(f"✗ Error de conexión: {e}")
        return None



