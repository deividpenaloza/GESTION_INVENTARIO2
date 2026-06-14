CREATE DATABASE inventario_ventas;
CREATE TABLE usuarios(
id_usuario SERIAL PRIMARY KEY,
nombre VARCHAR(100) NOT NULL,
correo VARCHAR(100) NOT NULL UNIQUE,
password VARCHAR(255) NOT NULL,
fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE productos(

id_producto SERIAL PRIMARY KEY,
nombre VARCHAR(100) NOT NULL,
precio DECIMAL(10,2) NOT NULL
CHECK(precio > 0),
stock INTEGER NOT NULL
CHECK(stock >= 0),
fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE ventas(
id_venta SERIAL PRIMARY KEY,
fecha DATE NOT NULL DEFAULT CURRENT_DATE,
id_usuario INTEGER NOT NULL,
CONSTRAINT fk_venta_usuario
FOREIGN KEY(id_usuario)
REFERENCES usuarios(id_usuario)
);

CREATE TABLE detalle_venta(
id_detalle SERIAL PRIMARY KEY,
id_venta INTEGER NOT NULL,
id_producto INTEGER NOT NULL,
cantidad INTEGER NOT NULL
CHECK(cantidad > 0),
subtotal DECIMAL(10,2) NOT NULL
CHECK(subtotal > 0),
CONSTRAINT fk_detalle_venta
FOREIGN KEY(id_venta)
REFERENCES ventas(id_venta),
CONSTRAINT fk_detalle_producto
FOREIGN KEY(id_producto)
REFERENCES productos(id_producto)
);


CREATE TABLE movimientos_inventario(
id_movimiento SERIAL PRIMARY KEY,

id_producto INTEGER NOT NULL,
tipo_movimiento VARCHAR(20) NOT NULL
CHECK(tipo_movimiento IN ('ENTRADA','SALIDA')),
cantidad INTEGER NOT NULL
CHECK(cantidad > 0),
fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
CONSTRAINT fk_movimiento_producto
FOREIGN KEY(id_producto)
REFERENCES productos(id_producto)
);




ALTER TABLE productos ADD COLUMN active boolean default true;
ALTER TABLE productos ADD COLUMN borrado_por VARCHAR(50) ;
ALTER TABLE productos ADD COLUMN fecha_borrado timestamp ;



CREATE VIEW vw_productos AS
SELECT

id_producto,
nombre,
precio,
stock
FROM productos;

CREATE VIEW vw_inventario_actual AS
SELECT
id_producto,
nombre,
stock
FROM productos
WHERE stock > 0;

CREATE VIEW vw_productos_agotados AS
SELECT
id_producto,
nombre,
stock
FROM productos
WHERE stock = 0;

CREATE VIEW vw_ventas AS
SELECT
v.id_venta,
v.fecha,
u.nombre AS usuario
FROM ventas v
INNER JOIN usuarios u
ON v.id_usuario = u.id_usuario;


CREATE VIEW vw_detalle_ventas AS
SELECT
d.id_detalle,
v.id_venta,
p.nombre,
d.cantidad,
d.subtotal
FROM detalle_venta d
INNER JOIN ventas v
ON d.id_venta = v.id_venta
INNER JOIN productos p
ON d.id_producto = p.id_producto;

CREATE VIEW vw_movimientos AS
SELECT
m.id_movimiento,
p.nombre,
m.tipo_movimiento,
m.cantidad,
m.fecha
FROM movimientos_inventario m
INNER JOIN productos p
ON m.id_producto = p.id_producto;

CREATE VIEW vw_productos_vendidos AS
SELECT
p.nombre,
SUM(d.cantidad) AS total_vendido
FROM detalle_venta d
INNER JOIN productos p
ON d.id_producto = p.id_producto
GROUP BY p.nombre;


CREATE VIEW vw_top_productos AS
SELECT
p.nombre,
SUM(d.cantidad) AS total_vendido
FROM detalle_venta d
INNER JOIN productos p
ON d.id_producto = p.id_producto
GROUP BY p.nombre
ORDER BY total_vendido DESC;


CREATE VIEW vw_total_por_producto AS
SELECT
p.nombre,
SUM(d.subtotal) AS total_ventas
FROM detalle_venta d
INNER JOIN productos p
ON d.id_producto = p.id_producto
GROUP BY p.nombre;





CREATE VIEW vw_reporte_general AS
SELECT
v.id_venta,
v.fecha,
u.nombre AS usuario,
p.nombre AS producto,
d.cantidad,
d.subtotal
FROM ventas v
INNER JOIN usuarios u
ON v.id_usuario = u.id_usuario
INNER JOIN detalle_venta d
ON v.id_venta = d.id_venta
INNER JOIN productos p
ON d.id_producto = p.id_producto;

CREATE OR REPLACE FUNCTION fn_stock_producto(
p_id_producto INT
)
RETURNS INT
AS $$
DECLARE
v_stock INT;
BEGIN
SELECT stock
INTO v_stock
FROM productos
WHERE id_producto = p_id_producto;
RETURN v_stock;
END;
$$ LANGUAGE plpgsql;


DELIMITER //
CREATE FUNCTION fn_stock_producto(
p_id_producto INT
)
RETURNS INT
BEGIN
DECLARE v_stock INT;
SELECT stock
INTO v_stock
FROM productos
WHERE id_producto = p_id_producto;
RETURN v_stock;
END//
DELIMITER ;

CREATE OR REPLACE FUNCTION fn_precio_producto(
p_id_producto INT

)
RETURNS DECIMAL
AS $$
DECLARE
v_precio DECIMAL;
BEGIN
SELECT precio
INTO v_precio
FROM productos
WHERE id_producto = p_id_producto;
RETURN v_precio;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION fn_total_productos()
RETURNS INT
AS $$
DECLARE
v_total INT;
BEGIN

SELECT COUNT(*)
INTO v_total
FROM productos;
RETURN v_total;
END;
$$ LANGUAGE plpgsql;


CREATE OR REPLACE FUNCTION fn_total_usuarios()
RETURNS INT
AS $$
DECLARE
v_total INT;
BEGIN
SELECT COUNT(*)
INTO v_total
FROM usuarios;
RETURN v_total;
END;
$$ LANGUAGE plpgsql;


CREATE OR REPLACE FUNCTION fn_total_venta(
p_id_venta INT
)
RETURNS DECIMAL
AS $$
DECLARE
v_total DECIMAL;
BEGIN
SELECT SUM(subtotal)
INTO v_total
FROM detalle_venta
WHERE id_venta = p_id_venta;
RETURN COALESCE(v_total,0);
END;
$$ LANGUAGE plpgsql;



CREATE OR REPLACE FUNCTION fn_total_vendido_producto(
p_id_producto INT
)
RETURNS INT
AS $$
DECLARE
v_total INT;
BEGIN
SELECT SUM(cantidad)
INTO v_total
FROM detalle_venta
WHERE id_producto = p_id_producto;
RETURN COALESCE(v_total,0);
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION fn_ventas_hoy()
RETURNS DECIMAL

AS $$
DECLARE
v_total DECIMAL;
BEGIN
SELECT SUM(d.subtotal)
INTO v_total
FROM ventas v
INNER JOIN detalle_venta d
ON v.id_venta = d.id_venta
WHERE v.fecha = CURRENT_DATE;
RETURN COALESCE(v_total,0);
END;
$$ LANGUAGE plpgsql;


CREATE OR REPLACE FUNCTION fn_valor_inventario()
RETURNS DECIMAL
AS $$
DECLARE

v_total DECIMAL;
BEGIN
SELECT SUM(
precio * stock
)
INTO v_total
FROM productos;
RETURN COALESCE(v_total,0);
END;
$$ LANGUAGE plpgsql;




CREATE OR REPLACE FUNCTION fn_existe_producto(
p_id_producto INT
)
RETURNS BOOLEAN
AS $$
DECLARE
v_cantidad INT;

BEGIN
SELECT COUNT(*)
INTO v_cantidad
FROM productos
WHERE id_producto = p_id_producto;
RETURN v_cantidad > 0;
END;
$$ LANGUAGE plpgsql;


CREATE OR REPLACE PROCEDURE sp_registrar_producto(
p_nombre VARCHAR,
p_precio DECIMAL,
p_stock INT
)
LANGUAGE plpgsql
AS $$
BEGIN
INSERT INTO productos(
nombre,
precio,
stock
)
VALUES(

p_nombre,
p_precio,
p_stock
);
END;
$$;




CREATE OR REPLACE PROCEDURE sp_actualizar_producto(
p_id INT,
p_nombre VARCHAR,
p_precio DECIMAL,
p_stock INT
)
LANGUAGE plpgsql
AS $$
BEGIN

UPDATE productos
SET
nombre = p_nombre,
precio = p_precio,
stock = p_stock
WHERE id_producto = p_id;
END;
$$;



CREATE OR REPLACE PROCEDURE sp_eliminar_producto(
p_id INT
)
LANGUAGE plpgsql
AS $$

BEGIN
DELETE FROM productos
WHERE id_producto = p_id;
END;
$$;



CREATE OR REPLACE PROCEDURE sp_registrar_usuario(
p_nombre VARCHAR,
p_correo VARCHAR,
p_password VARCHAR
)
LANGUAGE plpgsql
AS $$
BEGIN
INSERT INTO usuarios(
nombre,
correo,
password
)
VALUES(

p_nombre,
p_correo,
p_password
);
END;
$$;

CREATE OR REPLACE PROCEDURE sp_registrar_venta(
p_id_usuario INT
)
LANGUAGE plpgsql
AS $$
BEGIN
INSERT INTO ventas(
fecha,

id_usuario
)
VALUES(
CURRENT_DATE,
p_id_usuario
);
END;
$$;


CREATE OR REPLACE PROCEDURE sp_registrar_detalle(
p_id_venta INT,
p_id_producto INT,
p_cantidad INT,
p_subtotal DECIMAL
)
LANGUAGE plpgsql
AS $$
BEGIN
INSERT INTO detalle_venta(

id_venta,
id_producto,
cantidad,
subtotal
)
VALUES(
p_id_venta,
p_id_producto,
p_cantidad,
p_subtotal
);
END;
$$;



CREATE OR REPLACE PROCEDURE sp_movimiento_inventario(
p_id_producto INT,
p_tipo VARCHAR,
p_cantidad INT
)
LANGUAGE plpgsql
AS $$
BEGIN
INSERT INTO movimientos_inventario(
id_producto,
tipo_movimiento,
cantidad
)
VALUES(
p_id_producto,
p_tipo,
p_cantidad
);
END;
$$;
