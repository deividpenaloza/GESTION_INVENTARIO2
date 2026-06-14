from flask import Blueprint, render_template, request, redirect, url_for, flash
import config

producto_bp = Blueprint('producto_bp', __name__)


@producto_bp.route('/productos')
def productos():
    conexion = config.get_connection()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT id_producto, nombre, precio, stock,
               fecha_creacion, active,
               fecha_borrado, borrado_por
        FROM productos
        ORDER BY active DESC, id_producto
    """)

    datos = cursor.fetchall()

    cursor.close()
    conexion.close()

    return render_template('productos.html', productos=datos)


@producto_bp.route('/insertar_producto', methods=['POST'])
def insertar_producto():
    nombre = request.form['nombre']
    precio = request.form['precio']
    stock = request.form['stock']

    conexion = config.get_connection()
    cursor = conexion.cursor()

    cursor.execute("""
        INSERT INTO productos (nombre, precio, stock, active)
        VALUES (%s, %s, %s, TRUE)
    """, (nombre, precio, stock))

    conexion.commit()

    cursor.close()
    conexion.close()

    flash('Producto agregado exitosamente', 'success')
    return redirect(url_for('producto_bp.productos'))


@producto_bp.route('/actualizar_producto', methods=['POST'])
def actualizar_producto():
    id_producto = request.form['id_producto']
    nombre = request.form['nombre']
    precio = request.form['precio']
    stock = request.form['stock']

    conexion = config.get_connection()
    cursor = conexion.cursor()

    cursor.execute("""
        UPDATE productos
        SET nombre = %s,
            precio = %s,
            stock = %s
        WHERE id_producto = %s
          AND active = TRUE
    """, (nombre, precio, stock, id_producto))

    conexion.commit()

    cursor.close()
    conexion.close()

    flash('Producto actualizado exitosamente', 'success')
    return redirect(url_for('producto_bp.productos'))


@producto_bp.route('/eliminar_producto/<int:id>')
def eliminar_producto(id):
    conexion = config.get_connection()
    cursor = conexion.cursor()

    cursor.execute("""
        UPDATE productos
        SET active = FALSE,
            borrado_por = CURRENT_USER,
            fecha_borrado = CURRENT_TIMESTAMP
        WHERE id_producto = %s
          AND active = TRUE
    """, (id,))

    conexion.commit()

    cursor.close()
    conexion.close()

    flash('Producto desactivado exitosamente', 'warning')
    return redirect(url_for('producto_bp.productos'))


@producto_bp.route('/reactivar_producto/<int:id>')
def reactivar_producto(id):
    conexion = config.get_connection()
    cursor = conexion.cursor()

    cursor.execute("""
        UPDATE productos
        SET active = TRUE,
            borrado_por = NULL,
            fecha_borrado = NULL
        WHERE id_producto = %s
          AND active = FALSE
    """, (id,))

    conexion.commit()

    cursor.close()
    conexion.close()

    flash('Producto reactivado exitosamente', 'success')
    return redirect(url_for('producto_bp.productos'))