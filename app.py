from flask import Flask, render_template, request, redirect, url_for, flash, send_file
import config
import io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from datetime import datetime

app = Flask(__name__, template_folder='templates')
app.secret_key = 'tu_clave_secreta_aqui'

# ========== RUTAS DE PRODUCTOS ==========
@app.route('/productos')
def productos():
    """Muestra TODOS los productos (activos e inactivos)"""
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    cursor.execute("""
        SELECT id_producto, nombre, precio, stock, fecha_creacion, active, 
               fecha_borrado, borrado_por 
        FROM productos 
        ORDER BY active DESC, id_producto
    """)
    datos = cursor.fetchall()
    cursor.close()
    conexion.close()
    
    return render_template('productos.html', productos=datos)

@app.route('/insertar_producto', methods=['POST'])
def insertar_producto():
    """Inserta un nuevo producto con active = TRUE por defecto"""
    nombre = request.form['nombre']
    precio = request.form['precio']
    stock = request.form['stock']
    
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    sql = """
    INSERT INTO productos (nombre, precio, stock, active)
    VALUES (%s, %s, %s, TRUE)
    """
    cursor.execute(sql, (nombre, precio, stock))
    conexion.commit()
    
    cursor.close()
    conexion.close()
    
    flash('Producto agregado exitosamente', 'success')
    return redirect(url_for('productos'))

@app.route('/actualizar_producto', methods=['POST'])
def actualizar_producto():
    """Actualiza solo productos activos"""
    id_producto = request.form['id_producto']
    nombre = request.form['nombre']
    precio = request.form['precio']
    stock = request.form['stock']
    
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    sql = """
    UPDATE productos
    SET nombre=%s, precio=%s, stock=%s
    WHERE id_producto=%s AND active = TRUE
    """
    cursor.execute(sql, (nombre, precio, stock, id_producto))
    conexion.commit()
    
    cursor.close()
    conexion.close()
    
    flash('Producto actualizado exitosamente', 'success')
    return redirect(url_for('productos'))

@app.route('/eliminar_producto/<int:id>')
def eliminar_producto(id):
    """Realiza borrado lógico (cambia active a FALSE)"""
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    sql = """
        UPDATE productos 
        SET active = FALSE, 
            borrado_por = CURRENT_USER,
            fecha_borrado = CURRENT_TIMESTAMP
        WHERE id_producto = %s AND active = TRUE
    """
    cursor.execute(sql, (id,))
    conexion.commit()
    
    cursor.close()
    conexion.close()
    
    flash('Producto desactivado exitosamente', 'warning')
    return redirect(url_for('productos'))

@app.route('/reactivar_producto/<int:id>')
def reactivar_producto(id):
    """Reactivar un producto desactivado"""
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    sql = """
        UPDATE productos 
        SET active = TRUE, 
            borrado_por = NULL,
            fecha_borrado = NULL
        WHERE id_producto = %s AND active = FALSE
    """
    cursor.execute(sql, (id,))
    conexion.commit()
    
    cursor.close()
    conexion.close()
    
    flash('Producto reactivado exitosamente', 'success')
    return redirect(url_for('productos'))

# ========== RUTAS DE VENTAS ==========
@app.route('/ventas')
def ventas():
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    # Obtener SOLO productos activos para los selects
    cursor.execute("SELECT id_producto, nombre, precio, stock FROM productos WHERE active = TRUE")
    productos = cursor.fetchall()
    
    cursor.execute("SELECT id_usuario, nombre, correo FROM usuarios")
    usuarios = cursor.fetchall()
    
    # Obtener ventas con información de usuario y total
    cursor.execute("""
        SELECT v.id_venta, v.fecha, v.id_usuario, u.nombre, 
               COALESCE(SUM(dv.subtotal), 0) as total
        FROM ventas v
        LEFT JOIN usuarios u ON v.id_usuario = u.id_usuario
        LEFT JOIN detalle_venta dv ON v.id_venta = dv.id_venta
        GROUP BY v.id_venta, v.fecha, v.id_usuario, u.nombre
        ORDER BY v.id_venta DESC
    """)
    ventas_data = cursor.fetchall()
    
    # Obtener detalles de cada venta
    detalles_venta = {}
    for venta in ventas_data:
        cursor.execute("""
            SELECT dv.id_detalle, p.nombre, dv.cantidad, dv.subtotal, p.precio
            FROM detalle_venta dv
            JOIN productos p ON dv.id_producto = p.id_producto
            WHERE dv.id_venta = %s
        """, (venta[0],))
        detalles_venta[venta[0]] = cursor.fetchall()
    
    cursor.close()
    conexion.close()
    
    return render_template('ventas.html', 
                         productos=productos, 
                         usuarios=usuarios, 
                         ventas=ventas_data,
                         detalles_venta=detalles_venta)

@app.route('/registrar_venta', methods=['POST'])
def registrar_venta():
    id_producto = request.form['id_producto']
    cantidad = request.form['cantidad']
    id_usuario = request.form['id_usuario']
    
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    # Obtener precio del producto (solo activos)
    cursor.execute("SELECT precio, stock FROM productos WHERE id_producto = %s AND active = TRUE", (id_producto,))
    producto = cursor.fetchone()
    
    if not producto:
        cursor.close()
        conexion.close()
        return "Producto no encontrado o está desactivado", 404
    
    precio = float(producto[0])
    stock_actual = int(producto[1])
    cantidad_int = int(cantidad)
    
    # Verificar stock suficiente
    if cantidad_int > stock_actual:
        cursor.close()
        conexion.close()
        return f"Stock insuficiente. Solo hay {stock_actual} unidades disponibles.", 400
    
    subtotal = precio * cantidad_int
    
    # Registrar venta
    cursor.execute(
        "INSERT INTO ventas (id_usuario) VALUES (%s) RETURNING id_venta",
        (id_usuario,)
    )
    id_venta = cursor.fetchone()[0]
    
    # Registrar detalle
    cursor.execute(
        "INSERT INTO detalle_venta (id_venta, id_producto, cantidad, subtotal) VALUES (%s, %s, %s, %s)",
        (id_venta, id_producto, cantidad_int, subtotal)
    )
    
    # Actualizar stock (solo productos activos)
    cursor.execute("UPDATE productos SET stock = stock - %s WHERE id_producto = %s AND active = TRUE", (cantidad_int, id_producto))
    
    # Registrar movimiento
    cursor.execute(
        "INSERT INTO movimientos_inventario (id_producto, tipo_movimiento, cantidad) VALUES (%s, 'SALIDA', %s)",
        (id_producto, cantidad_int)
    )
    
    conexion.commit()
    cursor.close()
    conexion.close()
    
    flash('Venta registrada exitosamente', 'success')
    return redirect(url_for('ventas'))

@app.route('/detalle_venta/<int:id_venta>')
def detalle_venta(id_venta):
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    cursor.execute("""
        SELECT v.id_venta, v.fecha, v.id_usuario, u.nombre
        FROM ventas v
        LEFT JOIN usuarios u ON v.id_usuario = u.id_usuario
        WHERE v.id_venta = %s
    """, (id_venta,))
    venta = cursor.fetchone()
    
    if not venta:
        cursor.close()
        conexion.close()
        return "Venta no encontrada", 404
    
    cursor.execute("""
        SELECT dv.id_detalle, p.nombre, dv.cantidad, dv.subtotal, p.precio
        FROM detalle_venta dv
        JOIN productos p ON dv.id_producto = p.id_producto
        WHERE dv.id_venta = %s
    """, (id_venta,))
    detalles = cursor.fetchall()
    
    # Calcular total
    total = sum(detalle[3] for detalle in detalles)
    
    cursor.close()
    conexion.close()
    
    return render_template('detalle_venta.html', venta=venta, detalles=detalles, total=total)

# ========== RUTAS DE REPORTES HTML ==========
@app.route('/reportes')
def reportes():
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    # Total productos activos
    cursor.execute("SELECT COUNT(*) FROM productos WHERE active = TRUE")
    total_productos = cursor.fetchone()[0]
    
    # Total productos desactivados
    cursor.execute("SELECT COUNT(*) FROM productos WHERE active = FALSE")
    total_productos_desactivados = cursor.fetchone()[0]
    
    # Total ventas
    cursor.execute("SELECT COUNT(*) FROM ventas")
    total_ventas = cursor.fetchone()[0]
    
    # Total ingresos
    cursor.execute("SELECT COALESCE(SUM(subtotal), 0) FROM detalle_venta")
    total_ingresos = cursor.fetchone()[0]
    
    # Productos bajo stock (<10) - solo activos
    cursor.execute("SELECT COUNT(*) FROM productos WHERE stock < 10 AND active = TRUE")
    productos_bajo_stock = cursor.fetchone()[0]
    
    # Top 5 productos más vendidos
    cursor.execute("""
        SELECT p.id_producto, p.nombre, SUM(dv.cantidad) as total_vendido, SUM(dv.subtotal) as total_ingresos
        FROM productos p
        JOIN detalle_venta dv ON p.id_producto = dv.id_producto
        WHERE p.active = TRUE
        GROUP BY p.id_producto, p.nombre
        ORDER BY total_vendido DESC
        LIMIT 5
    """)
    top_productos = cursor.fetchall()
    
    # Productos con stock bajo para mostrar - solo activos
    cursor.execute("SELECT id_producto, nombre, stock FROM productos WHERE stock < 10 AND active = TRUE ORDER BY stock ASC")
    productos_stock_bajo = cursor.fetchall()
    
    # Datos para gráfico (ventas por fecha)
    cursor.execute("""
        SELECT DATE(v.fecha) as fecha, COUNT(dv.id_detalle) as num_ventas, SUM(dv.subtotal) as total
        FROM ventas v
        JOIN detalle_venta dv ON v.id_venta = dv.id_venta
        GROUP BY DATE(v.fecha)
        ORDER BY fecha DESC
        LIMIT 7
    """)
    ventas_por_fecha = cursor.fetchall()
    
    fechas_ventas = [str(row[0]) for row in ventas_por_fecha][::-1]
    montos_ventas = [float(row[2]) for row in ventas_por_fecha][::-1]
    
    cursor.close()
    conexion.close()
    
    return render_template('reportes.html', 
                         total_productos=total_productos,
                         total_productos_desactivados=total_productos_desactivados,
                         total_ventas=total_ventas,
                         total_ingresos=total_ingresos,
                         productos_bajo_stock=productos_bajo_stock,
                         top_productos=top_productos,
                         productos_stock_bajo=productos_stock_bajo,
                         fechas_ventas=fechas_ventas,
                         montos_ventas=montos_ventas)

# ========== REPORTES PDF ==========

# Reporte PDF simple de prueba
@app.route('/pdf')
def generar_pdf_prueba():
    """Reporte PDF simple para probar"""
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(100, 750, "Sistema Inventario y Ventas")
    pdf.save()
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name='reporte.pdf',
        mimetype='application/pdf'
    )

# Reporte de Productos
@app.route('/reporte_productos')
def reporte_productos():
    """Genera reporte PDF de todos los productos activos"""
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    cursor.execute("""
        SELECT nombre, precio, stock 
        FROM productos 
        WHERE active = TRUE
        ORDER BY nombre
    """)
    productos = cursor.fetchall()
    cursor.close()
    conexion.close()
    
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    
    # Título
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(180, 800, "REPORTE DE PRODUCTOS")
    
    # Fecha
    pdf.setFont("Helvetica", 10)
    fecha = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    pdf.drawString(50, 780, f"Fecha: {fecha}")
    
    # Encabezados
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(50, 750, "PRODUCTO")
    pdf.drawString(250, 750, "PRECIO")
    pdf.drawString(400, 750, "STOCK")
    
    # Datos
    pdf.setFont("Helvetica", 10)
    y = 720
    for producto in productos:
        pdf.drawString(50, y, producto[0][:30])
        pdf.drawString(250, y, f"${producto[1]:,.2f}")
        pdf.drawString(400, y, str(producto[2]))
        y -= 20
        
        if y < 50:
            pdf.showPage()
            pdf.setFont("Helvetica-Bold", 12)
            pdf.drawString(50, 750, "PRODUCTO")
            pdf.drawString(250, 750, "PRECIO")
            pdf.drawString(400, 750, "STOCK")
            y = 720
    
    pdf.save()
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name='productos.pdf',
        mimetype='application/pdf'
    )

# Reporte de Ventas
@app.route('/reporte_ventas')
def reporte_ventas():
    """Genera reporte PDF de todas las ventas"""
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    cursor.execute("""
        SELECT v.id_venta, v.fecha, u.nombre, 
               COALESCE(SUM(dv.subtotal), 0) as total
        FROM ventas v
        LEFT JOIN usuarios u ON v.id_usuario = u.id_usuario
        LEFT JOIN detalle_venta dv ON v.id_venta = dv.id_venta
        GROUP BY v.id_venta, v.fecha, u.nombre
        ORDER BY v.fecha DESC
    """)
    ventas = cursor.fetchall()
    cursor.close()
    conexion.close()
    
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    
    # Título
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(180, 800, "REPORTE DE VENTAS")
    
    # Fecha
    pdf.setFont("Helvetica", 10)
    fecha = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    pdf.drawString(50, 780, f"Fecha: {fecha}")
    
    # Encabezados
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(50, 750, "ID VENTA")
    pdf.drawString(150, 750, "FECHA")
    pdf.drawString(300, 750, "USUARIO")
    pdf.drawString(450, 750, "TOTAL")
    
    # Datos
    pdf.setFont("Helvetica", 10)
    y = 720
    for venta in ventas:
        pdf.drawString(50, y, str(venta[0]))
        pdf.drawString(150, y, venta[1].strftime("%d/%m/%Y %H:%M"))
        pdf.drawString(300, y, venta[2][:20] if venta[2] else "N/A")
        pdf.drawString(450, y, f"${venta[3]:,.2f}")
        y -= 20
        
        if y < 50:
            pdf.showPage()
            pdf.setFont("Helvetica-Bold", 12)
            pdf.drawString(50, 750, "ID VENTA")
            pdf.drawString(150, 750, "FECHA")
            pdf.drawString(300, 750, "USUARIO")
            pdf.drawString(450, 750, "TOTAL")
            y = 720
    
    pdf.save()
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name='ventas.pdf',
        mimetype='application/pdf'
    )

# Reporte General usando vista
@app.route('/reporte_general')
def reporte_general():
    """Genera reporte PDF usando la vista vw_reporte_general"""
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    try:
        cursor.execute("SELECT * FROM vw_reporte_general")
        datos = cursor.fetchall()
        columnas = [desc[0] for desc in cursor.description]
    except Exception as e:
        cursor.close()
        conexion.close()
        return f"Error: La vista vw_reporte_general no existe. {str(e)}", 500
    
    cursor.close()
    conexion.close()
    
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    
    # Título
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(150, 800, "REPORTE GENERAL DEL SISTEMA")
    
    # Fecha
    pdf.setFont("Helvetica", 10)
    fecha = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    pdf.drawString(50, 780, f"Generado: {fecha}")
    
    # Encabezados
    pdf.setFont("Helvetica-Bold", 8)
    x_positions = [50, 150, 250, 350, 450]
    for i, col in enumerate(columnas[:5]):
        pdf.drawString(x_positions[i], 750, col.upper())
    
    # Datos
    pdf.setFont("Helvetica", 8)
    y = 720
    for fila in datos:
        for i, valor in enumerate(fila[:5]):
            pdf.drawString(x_positions[i], y, str(valor)[:15])
        y -= 15
        
        if y < 50:
            pdf.showPage()
            y = 750
    
    pdf.save()
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name='reporte_general.pdf',
        mimetype='application/pdf'
    )

# Reporte de Inventario Actual
@app.route('/reporte_inventario')
def reporte_inventario():
    """Genera reporte PDF del inventario actual"""
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    try:
        cursor.execute("SELECT * FROM vw_inventario_actual ORDER BY nombre")
        productos = cursor.fetchall()
    except Exception as e:
        cursor.close()
        conexion.close()
        return f"Error: La vista vw_inventario_actual no existe. {str(e)}", 500
    
    cursor.close()
    conexion.close()
    
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    
    # Título
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(150, 800, "INVENTARIO DISPONIBLE")
    
    # Fecha
    pdf.setFont("Helvetica", 10)
    fecha = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    pdf.drawString(50, 780, f"Fecha: {fecha}")
    
    # Encabezados
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(50, 750, "PRODUCTO")
    pdf.drawString(300, 750, "STOCK")
    pdf.drawString(400, 750, "PRECIO")
    
    # Datos
    pdf.setFont("Helvetica", 10)
    y = 720
    for producto in productos:
        pdf.drawString(50, y, producto[1][:30])
        pdf.drawString(300, y, str(producto[3]))
        pdf.drawString(400, y, f"${producto[2]:,.2f}")
        y -= 20
        
        if y < 50:
            pdf.showPage()
            y = 750
    
    pdf.save()
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name='inventario_actual.pdf',
        mimetype='application/pdf'
    )

# Reporte de Productos Agotados
@app.route('/reporte_productos_agotados')
def reporte_productos_agotados():
    """Genera reporte PDF de productos sin stock"""
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    try:
        # Primero intentamos con la vista
        cursor.execute("SELECT * FROM vw_productos_agotados ORDER BY nombre")
        productos = cursor.fetchall()
        
        # Si la vista no tiene las columnas esperadas, usamos consulta directa
        if not productos or len(productos[0]) < 3:
            cursor.execute("""
                SELECT id_producto, nombre, precio, stock 
                FROM productos 
                WHERE stock = 0 AND active = TRUE
                ORDER BY nombre
            """)
            productos = cursor.fetchall()
    except Exception as e:
        # Si hay error, usamos consulta directa
        cursor.execute("""
            SELECT id_producto, nombre, precio, stock 
            FROM productos 
            WHERE stock = 0 AND active = TRUE
            ORDER BY nombre
        """)
        productos = cursor.fetchall()
    
    cursor.close()
    conexion.close()
    
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    
    # Título
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(150, 800, "PRODUCTOS AGOTADOS (STOCK = 0)")
    
    # Fecha
    pdf.setFont("Helvetica", 10)
    fecha = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    pdf.drawString(50, 780, f"Fecha: {fecha}")
    
    # Encabezados
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(50, 750, "ID")
    pdf.drawString(100, 750, "PRODUCTO")
    pdf.drawString(350, 750, "PRECIO")
    pdf.drawString(450, 750, "STOCK")
    
    # Datos
    pdf.setFont("Helvetica", 10)
    y = 720
    
    if len(productos) == 0:
        pdf.drawString(150, 700, "No hay productos agotados")
    else:
        for producto in productos:
            # Manejar diferentes estructuras de datos
            if len(producto) >= 4:
                id_prod = producto[0]
                nombre = producto[1]
                precio = producto[2] if len(producto) > 2 else 0
                stock = producto[3] if len(producto) > 3 else 0
            else:
                id_prod = producto[0]
                nombre = producto[1]
                precio = producto[2] if len(producto) > 2 else 0
                stock = 0
            
            pdf.drawString(50, y, str(id_prod))
            pdf.drawString(100, y, str(nombre)[:35])
            pdf.drawString(350, y, f"${float(precio):,.2f}")
            pdf.drawString(450, y, str(stock))
            y -= 20
            
            if y < 50:
                pdf.showPage()
                pdf.setFont("Helvetica-Bold", 12)
                pdf.drawString(50, 750, "ID")
                pdf.drawString(100, 750, "PRODUCTO")
                pdf.drawString(350, 750, "PRECIO")
                pdf.drawString(450, 750, "STOCK")
                y = 720
    
    pdf.save()
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name='productos_agotados.pdf',
        mimetype='application/pdf'
    )

# Reporte Top Productos Más Vendidos
@app.route('/reporte_top_productos')
def reporte_top_productos():
    """Genera reporte PDF de los productos más vendidos"""
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    try:
        # Primero intentamos con la vista
        cursor.execute("SELECT * FROM vw_top_productos LIMIT 10")
        productos = cursor.fetchall()
        
        # Si la vista no tiene datos, usamos consulta directa
        if not productos:
            cursor.execute("""
                SELECT p.id_producto, p.nombre, 
                       COALESCE(SUM(dv.cantidad), 0) as total_vendido, 
                       COALESCE(SUM(dv.subtotal), 0) as total_ingresos
                FROM productos p
                LEFT JOIN detalle_venta dv ON p.id_producto = dv.id_producto
                WHERE p.active = TRUE
                GROUP BY p.id_producto, p.nombre
                HAVING COALESCE(SUM(dv.cantidad), 0) > 0
                ORDER BY total_vendido DESC
                LIMIT 10
            """)
            productos = cursor.fetchall()
    except Exception as e:
        # Si hay error, usamos consulta directa
        cursor.execute("""
            SELECT p.id_producto, p.nombre, 
                   COALESCE(SUM(dv.cantidad), 0) as total_vendido, 
                   COALESCE(SUM(dv.subtotal), 0) as total_ingresos
            FROM productos p
            LEFT JOIN detalle_venta dv ON p.id_producto = dv.id_producto
            WHERE p.active = TRUE
            GROUP BY p.id_producto, p.nombre
            HAVING COALESCE(SUM(dv.cantidad), 0) > 0
            ORDER BY total_vendido DESC
            LIMIT 10
        """)
        productos = cursor.fetchall()
    
    cursor.close()
    conexion.close()
    
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    
    # Título
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(130, 800, "TOP 10 PRODUCTOS MÁS VENDIDOS")
    
    # Fecha
    pdf.setFont("Helvetica", 10)
    fecha = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    pdf.drawString(50, 780, f"Fecha: {fecha}")
    
    # Encabezados
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(50, 750, "ID")
    pdf.drawString(100, 750, "PRODUCTO")
    pdf.drawString(350, 750, "CANTIDAD")
    pdf.drawString(450, 750, "INGRESOS")
    
    # Datos
    pdf.setFont("Helvetica", 10)
    y = 720
    
    if len(productos) == 0:
        pdf.drawString(150, 700, "No hay ventas registradas aún")
    else:
        for producto in productos:
            # Manejar diferentes estructuras de datos
            if len(producto) >= 4:
                id_prod = producto[0]
                nombre = producto[1]
                cantidad = producto[2]
                ingresos = producto[3]
            else:
                id_prod = producto[0]
                nombre = producto[1]
                cantidad = producto[2] if len(producto) > 2 else 0
                ingresos = 0
            
            pdf.drawString(50, y, str(id_prod))
            pdf.drawString(100, y, str(nombre)[:35])
            pdf.drawString(350, y, str(cantidad))
            pdf.drawString(450, y, f"${float(ingresos):,.2f}")
            y -= 20
            
            if y < 50:
                pdf.showPage()
                pdf.setFont("Helvetica-Bold", 12)
                pdf.drawString(50, 750, "ID")
                pdf.drawString(100, 750, "PRODUCTO")
                pdf.drawString(350, 750, "CANTIDAD")
                pdf.drawString(450, 750, "INGRESOS")
                y = 720
    
    pdf.save()
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name='top_productos.pdf',
        mimetype='application/pdf'
    )

# ========== INICIO ==========
@app.route('/')
def inicio():
    return render_template('inicio.html')

# ========== API ESTADÍSTICAS ==========
@app.route('/api/estadisticas')
def api_estadisticas():
    conexion = config.get_connection()
    cursor = conexion.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM productos WHERE active = TRUE")
    total_productos = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM ventas")
    total_ventas = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM usuarios")
    total_usuarios = cursor.fetchone()[0]
    
    cursor.close()
    conexion.close()
    
    return {
        'total_productos': total_productos,
        'total_ventas': total_ventas,
        'total_usuarios': total_usuarios
    }

# ========== EJECUTAR ==========
if __name__ == '__main__':
    app.run(debug=True)