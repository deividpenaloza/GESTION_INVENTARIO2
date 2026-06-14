from flask import Blueprint, render_template, request, redirect, url_for, flash
import config

venta_bp = Blueprint('venta_bp', __name__)


@venta_bp.route('/ventas')
def ventas():
    conexion = config.get_connection()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT id_producto, nombre, precio, stock
        FROM productos
        WHERE active = TRUE
    """)
    productos = cursor.fetchall()

    cursor.execute("""
        SELECT id_usuario, nombre, correo
        FROM usuarios
    """)
    usuarios = cursor.fetchall()

    cursor.execute("""
        SELECT
            v.id_venta,
            v.fecha,
            v.id_usuario,
            u.nombre,
            COALESCE(SUM(dv.subtotal), 0) as total
        FROM ventas v
        LEFT JOIN usuarios u
            ON v.id_usuario = u.id_usuario
        LEFT JOIN detalle_venta dv
            ON v.id_venta = dv.id_venta
        GROUP BY
            v.id_venta,
            v.fecha,
            v.id_usuario,
            u.nombre
        ORDER BY v.id_venta DESC
    """)

    ventas_data = cursor.fetchall()

    detalles_venta = {}

    for venta in ventas_data:
        cursor.execute("""
            SELECT
                dv.id_detalle,
                p.nombre,
                dv.cantidad,
                dv.subtotal,
                p.precio
            FROM detalle_venta dv
            JOIN productos p
                ON dv.id_producto = p.id_producto
            WHERE dv.id_venta = %s
        """, (venta[0],))

        detalles_venta[venta[0]] = cursor.fetchall()

    cursor.close()
    conexion.close()

    return render_template(
        'ventas.html',
        productos=productos,
        usuarios=usuarios,
        ventas=ventas_data,
        detalles_venta=detalles_venta
    )


@venta_bp.route('/registrar_venta', methods=['POST'])
def registrar_venta():
    id_producto = request.form['id_producto']
    cantidad = request.form['cantidad']
    id_usuario = request.form['id_usuario']

    conexion = config.get_connection()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT precio, stock
        FROM productos
        WHERE id_producto = %s
          AND active = TRUE
    """, (id_producto,))

    producto = cursor.fetchone()

    if not producto:
        cursor.close()
        conexion.close()
        return "Producto no encontrado o está desactivado", 404

    precio = float(producto[0])
    stock_actual = int(producto[1])
    cantidad_int = int(cantidad)

    if cantidad_int > stock_actual:
        cursor.close()
        conexion.close()
        return f"Stock insuficiente. Solo hay {stock_actual} unidades disponibles.", 400

    subtotal = precio * cantidad_int

    cursor.execute("""
        INSERT INTO ventas (id_usuario)
        VALUES (%s)
        RETURNING id_venta
    """, (id_usuario,))

    id_venta = cursor.fetchone()[0]

    cursor.execute("""
        INSERT INTO detalle_venta
        (id_venta, id_producto, cantidad, subtotal)
        VALUES (%s, %s, %s, %s)
    """, (id_venta, id_producto, cantidad_int, subtotal))

    cursor.execute("""
        UPDATE productos
        SET stock = stock - %s
        WHERE id_producto = %s
          AND active = TRUE
    """, (cantidad_int, id_producto))

    cursor.execute("""
        INSERT INTO movimientos_inventario
        (id_producto, tipo_movimiento, cantidad)
        VALUES (%s, 'SALIDA', %s)
    """, (id_producto, cantidad_int))

    conexion.commit()

    cursor.close()
    conexion.close()

    flash('Venta registrada exitosamente', 'success')
    return redirect(url_for('venta_bp.ventas'))


@venta_bp.route('/detalle_venta/<int:id_venta>')
def detalle_venta(id_venta):
    conexion = config.get_connection()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT
            v.id_venta,
            v.fecha,
            v.id_usuario,
            u.nombre
        FROM ventas v
        LEFT JOIN usuarios u
            ON v.id_usuario = u.id_usuario
        WHERE v.id_venta = %s
    """, (id_venta,))

    venta = cursor.fetchone()

    if not venta:
        cursor.close()
        conexion.close()
        return "Venta no encontrada", 404

    cursor.execute("""
        SELECT
            dv.id_detalle,
            p.nombre,
            dv.cantidad,
            dv.subtotal,
            p.precio
        FROM detalle_venta dv
        JOIN productos p
            ON dv.id_producto = p.id_producto
        WHERE dv.id_venta = %s
    """, (id_venta,))

    detalles = cursor.fetchall()

    total = sum(detalle[3] for detalle in detalles)

    cursor.close()
    conexion.close()

    return render_template(
        'detalle_venta.html',
        venta=venta,
        detalles=detalles,
        total=total
    )