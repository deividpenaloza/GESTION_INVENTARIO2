from flask import Blueprint, render_template
import config

reporte_bp = Blueprint('reporte_bp', __name__)


@reporte_bp.route('/reportes')
def reportes():
    conexion = config.get_connection()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM productos
        WHERE active = TRUE
    """)
    total_productos = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM productos
        WHERE active = FALSE
    """)
    total_productos_desactivados = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM ventas
    """)
    total_ventas = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COALESCE(SUM(subtotal), 0)
        FROM detalle_venta
    """)
    total_ingresos = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM productos
        WHERE stock < 10
          AND active = TRUE
    """)
    productos_bajo_stock = cursor.fetchone()[0]

    cursor.execute("""
        SELECT
            p.id_producto,
            p.nombre,
            SUM(dv.cantidad) as total_vendido,
            SUM(dv.subtotal) as total_ingresos
        FROM productos p
        JOIN detalle_venta dv
            ON p.id_producto = dv.id_producto
        WHERE p.active = TRUE
        GROUP BY p.id_producto, p.nombre
        ORDER BY total_vendido DESC
        LIMIT 5
    """)
    top_productos = cursor.fetchall()

    cursor.execute("""
        SELECT
            id_producto,
            nombre,
            stock
        FROM productos
        WHERE stock < 10
          AND active = TRUE
        ORDER BY stock ASC
    """)
    productos_stock_bajo = cursor.fetchall()

    cursor.execute("""
        SELECT
            DATE(v.fecha) as fecha,
            COUNT(dv.id_detalle) as num_ventas,
            SUM(dv.subtotal) as total
        FROM ventas v
        JOIN detalle_venta dv
            ON v.id_venta = dv.id_venta
        GROUP BY DATE(v.fecha)
        ORDER BY fecha DESC
        LIMIT 7
    """)
    ventas_por_fecha = cursor.fetchall()

    fechas_ventas = [str(row[0]) for row in ventas_por_fecha][::-1]
    montos_ventas = [float(row[2]) for row in ventas_por_fecha][::-1]

    cursor.close()
    conexion.close()

    return render_template(
        'reportes.html',
        total_productos=total_productos,
        total_productos_desactivados=total_productos_desactivados,
        total_ventas=total_ventas,
        total_ingresos=total_ingresos,
        productos_bajo_stock=productos_bajo_stock,
        top_productos=top_productos,
        productos_stock_bajo=productos_stock_bajo,
        fechas_ventas=fechas_ventas,
        montos_ventas=montos_ventas
    )