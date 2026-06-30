from flask import Flask, render_template, redirect, url_for, request, flash, session
import os
import secrets
import sqlite3

"""
Aplicación Flask principal para Mercado360.

Este archivo define rutas y lógica básica para:
- Registro y autenticación de usuarios y comerciantes
- Gestión de locales y productos
- Carrito de compras en sesión
- Conexión a base de datos MySQL

Los comentarios y docstrings en cada función describen su propósito, entradas, efectos secundarios y retornos.
"""

from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash, generate_password_hash

Error = sqlite3.Error

app = Flask(__name__)
app.secret_key = os.environ.get("MERCADO360_SECRET_KEY") or secrets.token_hex(32)

# Configuración de carpetas
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Configuración de la base de datos
db_config = {
    'host': 'localhost',
    'user': 'root',      # Actualiza con tu usuario de MySQL
    'password': '',      # Actualiza con tu contraseña de MySQL
    'database': 'mercado360_ph',
    'charset': 'utf8'    # Garantiza la decodificación correcta
}


# Configuración de la base de datos

SQLITE_PATH = os.environ.get(
    "SQLITE_PATH", os.path.join(BASE_DIR, "instance", "mercado360.db")
)


class SQLiteCursor:
    def __init__(self, cursor, dictionary=False):
        self.cursor = cursor
        self.dictionary = dictionary

    def execute(self, sql, params=()):
        self.cursor.execute(sql.replace('%s', '?'), params or ())
        return self

    def fetchone(self):
        row = self.cursor.fetchone()
        if row is None:
            return None
        return dict(row) if self.dictionary else tuple(row)

    def fetchall(self):
        rows = self.cursor.fetchall()
        return [dict(row) for row in rows] if self.dictionary else [tuple(row) for row in rows]

    @property
    def lastrowid(self):
        return self.cursor.lastrowid

    def close(self):
        self.cursor.close()


class SQLiteConnection:
    def __init__(self):
        os.makedirs(os.path.dirname(SQLITE_PATH), exist_ok=True)
        self.connection = sqlite3.connect(SQLITE_PATH, timeout=30)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute('PRAGMA foreign_keys = ON')

    def cursor(self, dictionary=False, buffered=False):
        return SQLiteCursor(self.connection.cursor(), dictionary=dictionary)

    def commit(self):
        self.connection.commit()

    def close(self):
        self.connection.close()


@app.route('/agregar_local', methods=['GET', 'POST'])
def agregar_local():
    """
    Ruta para que un comerciante agregue un local.

    Métodos: GET, POST
    - GET: renderiza el formulario de creación de local.
    - POST: procesa el formulario, guarda la imagen en `static/uploads` y
      crea un registro en la tabla `locales` asociado al comerciante en sesión.

    Requisitos: `comerciante_id` en `session`.
    Efectos secundarios: escribe en la base de datos y guarda archivo en disco.
    Retorna: renderización de `agregar_local.html` o redirección si no autenticado.
    """
    if 'comerciante_id' not in session:
        return redirect(url_for('inicio_de_sesion'))

    if request.method == 'POST':
        nombre = request.form.get('nombre_local')
        desc = request.form.get('descripcion')
        giro = request.form.get('giro_comercial')
        numero = request.form.get('numero_local')
        file = request.files.get('imagen')
        filename = None

        if file and file.filename:
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        conn = get_db_connection()
        if conn:
            cursor = conn.cursor(dictionary=True)
            try:
                # Validar que no exista otro local del mismo comerciante con el mismo número
                cursor.execute(
                    "SELECT local_id FROM locales WHERE comerciante_id = %s AND `numero local` = %s",
                    (session['comerciante_id'], numero)
                )
                if cursor.fetchone():
                    flash("Ya tienes un local con ese número. Cada local debe tener un número único.", "error")
                    cursor.close()
                    conn.close()
                    return redirect(url_for('agregar_local'))
                
                cursor.execute(
                    "INSERT INTO locales (comerciante_id, nombre_local, descripcion, giro_local, `numero local`, imagen_path) VALUES (%s, %s, %s, %s, %s, %s)",
                    (session['comerciante_id'], nombre, desc, giro, numero, filename)
                )
                conn.commit()
                flash("Local agregado con éxito", "success")
                return redirect(url_for('vista_mercado'))
            except Error as e:
                flash(f"Error al registrar el local: {e}", "error")
            finally:
                cursor.close()
                conn.close()
        else:
            flash("Error de conexión a la base de datos.", "error")

    return render_template('agregar_local.html')



@app.route('/')
def pagina_principal():
    """
    Página principal del sitio.

    Retorna: renderización de `index.html`.
    """
    return render_template('index.html')


@app.route('/health')
def health():
    return {'status': 'ok'}, 200


@app.route('/soporte')
def vista_soporte():
    """Muestra la página de soporte (support.html)."""
    return render_template('support.html')


@app.route('/acerca')
def vista_acerca_de():
    """Muestra la página 'acerca de' (acerca_de.html)."""
    return render_template('acerca_de.html')


@app.route('/registro')
def vista_registro():
    """Renderiza la página de selección/registro general (registro.html)."""
    return render_template('registro.html')


@app.route('/inicio_sesion')
def vista_inicio_sec():
    """Renderiza la página de inicio de sesión (inicio_de_sesion.html)."""
    return render_template('inicio_de_sesion.html')


# La ruta /registro_comerciante se maneja en la función POST/GET registro_comerciante.

def get_db_connection():
    """
    Crea y devuelve una conexión a la base de datos MySQL usando `db_config`.

    Retorna: objeto `mysql.connector.connection` o `None` si falla la conexión.
    Efectos secundarios: imprime un mensaje de error en consola si falla.
    """
    try:
        conn = SQLiteConnection()
        return conn
    except Error as e:
        print(f"Error de conexión: {e}")
        return None


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    usuario_id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre_user TEXT NOT NULL,
    correo TEXT NOT NULL UNIQUE,
    numero_telefono TEXT DEFAULT '',
    contrasena TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS comerciantes (
    comerciante_id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre_completo TEXT NOT NULL,
    telefono TEXT DEFAULT '',
    correo TEXT NOT NULL UNIQUE,
    contrasena TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS locales (
    local_id INTEGER PRIMARY KEY AUTOINCREMENT,
    comerciante_id INTEGER NOT NULL,
    nombre_local TEXT NOT NULL,
    descripcion TEXT DEFAULT '',
    giro_local TEXT DEFAULT '',
    "numero local" TEXT NOT NULL,
    imagen_path TEXT DEFAULT '',
    UNIQUE(comerciante_id, "numero local"),
    FOREIGN KEY(comerciante_id) REFERENCES comerciantes(comerciante_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS productos (
    producto_id INTEGER PRIMARY KEY AUTOINCREMENT,
    local_id INTEGER NOT NULL,
    nombre_producto TEXT NOT NULL,
    precio NUMERIC NOT NULL CHECK(precio >= 0),
    imagen_path TEXT DEFAULT '',
    FOREIGN KEY(local_id) REFERENCES locales(local_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS imagenes_negocio (
    id_imagen INTEGER PRIMARY KEY AUTOINCREMENT,
    local_id INTEGER NOT NULL,
    ruta_imagen TEXT NOT NULL,
    FOREIGN KEY(local_id) REFERENCES locales(local_id) ON DELETE CASCADE
);
"""


def inicializar_bd():
    os.makedirs(os.path.dirname(SQLITE_PATH), exist_ok=True)
    db = sqlite3.connect(SQLITE_PATH)
    db.execute('PRAGMA foreign_keys = ON')
    db.executescript(SCHEMA)
    if not db.execute('SELECT 1 FROM comerciantes LIMIT 1').fetchone():
        password = generate_password_hash('demo123')
        db.execute(
            'INSERT INTO users (nombre_user,correo,numero_telefono,contrasena) VALUES (?,?,?,?)',
            ('Cliente Demo', 'cliente@demo.local', '5550000100', password),
        )
        comerciantes = [
            ('Comerciante Demo', '5550000001', 'comerciante@demo.local', password),
            ('Paletería Demo', '5550000002', 'paleteria@demo.local', password),
            ('Antojitos Demo', '5550000003', 'antojitos@demo.local', password),
        ]
        db.executemany(
            'INSERT INTO comerciantes (nombre_completo,telefono,correo,contrasena) VALUES (?,?,?,?)',
            comerciantes,
        )
        locales = [
            (1, 'Mercado La Canasta', 'Abarrotes y productos de uso diario.', 'Abarrotes', 'A-01', 'polleria_pordefinir.jpg'),
            (2, 'Paletería La Poblana', 'Paletas y bebidas frescas.', 'Paletería', 'B-02', 'paleteria_lapoblana.jpg'),
            (3, 'Antojitos Los Taz', 'Comida mexicana preparada al momento.', 'Alimentos', 'C-03', 'tortas_y_antojos_pordefinir.jpg'),
        ]
        db.executemany(
            'INSERT INTO locales (comerciante_id,nombre_local,descripcion,giro_local,"numero local",imagen_path) VALUES (?,?,?,?,?,?)',
            locales,
        )
        productos = [
            (1, 'Pollo fresco', 89.00, 'POSYO.jpg'),
            (1, 'Aguas frescas', 25.00, 'aguas_frescas_mexicanas_limon_horchata_jamaica.jpg'),
            (2, 'Paleta de mango', 22.00, 'paletademango.jpg'),
            (2, 'Paleta de fresas con crema', 28.00, 'paletafresas_con_crema.jpg'),
            (2, 'Paleta con gomitas', 30.00, 'paleta_locagomitas.jpg'),
            (3, 'Torta de chilaquiles', 65.00, 'tortadechilaquiles.jpg'),
            (3, 'Tacos de guisado', 25.00, 'tacosdeguisado_lostaz.jpg'),
            (3, 'Pambazo', 45.00, 'CHILAQUILES.jpg'),
            (3, 'Tostada de tinga', 38.00, 'TOSTADADETINJA.jpg'),
        ]
        db.executemany(
            'INSERT INTO productos (local_id,nombre_producto,precio,imagen_path) VALUES (?,?,?,?)',
            productos,
        )
        db.executemany(
            'INSERT INTO imagenes_negocio (local_id,ruta_imagen) VALUES (?,?)',
            [(2, 'paletadefrasa_lapoblana.jpg'), (2, 'paletamagnum.webp'), (3, 'megatorta.jpg')],
        )
    db.commit()
    db.close()


def password_valido(guardado, enviado):
    try:
        return check_password_hash(guardado, enviado)
    except (ValueError, TypeError):
        return secrets.compare_digest(str(guardado), str(enviado))


inicializar_bd()


@app.route('/registro_usuario', methods=['GET', 'POST'])
def registro_usuario():
    """
    Maneja el registro de un usuario normal.

    Métodos: GET, POST
    - GET: renderiza el formulario de registro de usuario.
    - POST: valida y crea un nuevo registro en la tabla `users`.

    Entradas por formulario: `nombre_user`, `correo`, `numero_telefono`, `contrasena`.
    Efectos secundarios: inserta en BD y muestra mensajes `flash` según resultado.
    Retorna: redirección a la misma vista tras POST exitoso o render_template en GET.
    """
    if request.method == 'POST':
        nombre = request.form.get('nombre_user')
        correo = request.form.get('correo')
        telefono = request.form.get('numero_telefono')
        contrasena = request.form.get('contrasena')

        if not nombre or not correo or not contrasena:
            flash("Nombre, correo y contraseña son obligatorios.", "error")
            return redirect(url_for('registro_usuario'))

        conn = get_db_connection()
        if conn:
            cursor = conn.cursor()
            query = """INSERT INTO users (nombre_user, correo, numero_telefono, contrasena) 
                       VALUES (%s, %s, %s, %s)"""
            valores = (nombre, correo, telefono, generate_password_hash(contrasena))

            try:
                cursor.execute(query, valores)
                conn.commit()
                flash("¡Usuario registrado con éxito!", "success")
            except Error as e:
                flash(f"Error al registrar: {e}", "error")
            finally:
                cursor.close()
                conn.close()

            # Redirige a esta misma vista para limpiar el formulario
            return redirect(url_for('registro_usuario'))
        else:
            flash("Error de conexión a la base de datos.", "error")

    # Aquí indicamos que renderice tu nuevo archivo
    return render_template('registro_usuario.html')


# Nota: usamos `get_db_connection()` con `mysql.connector` para todas las operaciones.


@app.route('/registro_comerciante', methods=['GET', 'POST'])
def registro_comerciante():
    """
    Maneja el registro de comerciantes (dueños de locales).

    Métodos: GET, POST
    - GET: muestra el formulario para registrar un comerciante.
    - POST: inserta los datos en la tabla `comerciantes`.

    Entradas: nombre_completo, telefono, correo, contrasena.
    Retorna: render_template o redirección tras registro.
    """
    if request.method == 'POST':
        nombre = request.form.get('nombre_completo')
        telefono = request.form.get('telefono')
        correo = request.form.get('correo')
        contrasena = request.form.get('contrasena')

        if not nombre or not correo or not contrasena:
            flash("Nombre, correo y contraseña son obligatorios.", "error")
            return redirect(url_for('registro_comerciante'))

        conn = get_db_connection()
        if conn:
            cursor = conn.cursor()
            query = """INSERT INTO comerciantes 
                       (nombre_completo, telefono, correo, contrasena) 
                       VALUES (%s, %s, %s, %s)"""
            valores = (nombre, telefono, correo, generate_password_hash(contrasena))

            try:
                cursor.execute(query, valores)
                conn.commit()
                flash("¡Comerciante registrado con éxito!", "success")
            except Error as e:
                flash(f"Error al registrar: {e}", "error")
            finally:
                cursor.close()
                conn.close()

            return redirect(url_for('registro_comerciante'))
        else:
            flash("Error de conexión a la base de datos.", "error")

    return render_template('registro_comerciante.html')


@app.route('/inicio_de_sesion', methods=['GET', 'POST'])
def inicio_de_sesion():
    """
    Maneja el inicio de sesión para usuarios y comerciantes.

    Métodos: GET, POST
    - POST: intenta autenticar primero como `users`, luego como `comerciantes`.
    - Si la autenticación tiene éxito, guarda datos relevantes en `session`.

    Entradas por formulario: `correo`, `contrasena`.
    Efectos secundarios: modifica `session`, muestra mensajes `flash`.
    Retorna: render_template en GET o redirección tras POST.
    """
    if request.method == 'POST':
        correo = request.form.get('correo')
        contrasena = request.form.get('contrasena')

        conn = get_db_connection()
        if conn:
            cursor = conn.cursor(dictionary=True, buffered=True)  # dictionary=True permite acceder por nombre de columna

            # 1. Buscar en usuarios normales
            cursor.execute("SELECT * FROM users WHERE correo = %s", (correo,))
            usuario = cursor.fetchone()

            if usuario and password_valido(usuario['contrasena'], contrasena):
                # Guardar información mínima del usuario en sesión
                session['user_id'] = usuario['usuario_id']
                session['rol'] = 'usuario'
                session['nombre'] = usuario['nombre_user']
                cursor.close()
                conn.close()
                return redirect(url_for('vista_mercado'))
                flash(f"¡Bienvenido {usuario['nombre_user']}!", "success")
                return redirect(url_for('inicio_de_sesion'))  # Cambiar por la ruta de tu página principal

            # 2. Si no es usuario, buscar en comerciantes
            cursor.execute("SELECT * FROM comerciantes WHERE correo = %s", (correo,))
            comerciante = cursor.fetchone()

            if comerciante and password_valido(comerciante['contrasena'], contrasena):
                # Guardar información mínima del comerciante en sesión
                session['comerciante_id'] = comerciante['comerciante_id']
                session['rol'] = 'comerciante'
                session['nombre'] = comerciante['nombre_completo']
                cursor.close()
                conn.close()
                return redirect(url_for('vista_mercado'))
                flash(f"¡Bienvenido a tu negocio, {comerciante['nombre_completo']}!", "success")
                return redirect(url_for('inicio_de_sesion'))  # Cambiar por la ruta del panel de comerciante

            # 3. Si no encuentra nada
            flash("Correo o contraseña incorrectos.", "error")

            cursor.close()
            conn.close()
        else:
            flash("Error de conexión a la base de datos.", "error")

    return render_template('inicio_de_sesion.html')


# Ruta para cerrar sesión
@app.route('/logout')
def logout():
    """
    Cierra la sesión del usuario/comerciante actual.

    Efectos secundarios: borra `session` completamente y muestra un `flash`.
    Retorna: redirección a la página de inicio de sesión.
    """
    session.clear()  # Borra todos los datos de la sesión
    flash("Has cerrado sesión exitosamente.", "success")
    return redirect(url_for('inicio_de_sesion'))


@app.route('/mercado')
def vista_mercado():
    conn = get_db_connection()
    locales = []
    if conn:
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT * FROM locales")
            locales = cursor.fetchall()

            # Para cada local, buscamos sus fotos extra y armamos el carrusel
            for local in locales:
                cursor.execute("SELECT ruta_imagen FROM imagenes_negocio WHERE local_id = %s", (local['local_id'],))
                galeria = cursor.fetchall()
                
                # Armamos una lista con la imagen principal + imágenes extra
                carrusel = []
                if local['imagen_path']:
                    carrusel.append(local['imagen_path'])
                for img in galeria:
                    carrusel.append(img['ruta_imagen'])
                    
                # Guardamos la lista completa dentro del diccionario del local
                local['carrusel'] = carrusel

        except Error as e:
            print(f"Error al consultar locales: {e}")
        finally:
            cursor.close()
            conn.close()

    return render_template('local.html', locales=locales)
# --- GESTIÓN DE PRODUCTOS ---

@app.route('/agregar_producto', methods=['GET', 'POST'])
def agregar_producto():
    """
    Permite a un comerciante agregar un producto a su catálogo.

    Requisitos: sesión de comerciante activa y existencia previa del local.
    - GET: muestra formulario de creación de producto.
    - POST: procesa datos, guarda imagen (si existe) y crea registro en `productos`.

    Retorna: render_template de `agregar_productos.html` o redirección tras éxito.
    """
    # Seguridad: Validar que sea comerciante
    if 'comerciante_id' not in session or session.get('rol') != 'comerciante':
        flash("Debes iniciar sesión como comerciante para agregar productos.", "error")
        return redirect(url_for('inicio_de_sesion'))

    conn = get_db_connection()
    locales = []
    if conn:
        cursor = conn.cursor(dictionary=True, buffered=True)
        cursor.execute("SELECT local_id, nombre_local, `numero local` AS numero_local FROM locales WHERE comerciante_id = %s ORDER BY nombre_local", (session['comerciante_id'],))
        locales = cursor.fetchall()
        cursor.close()
        conn.close()
    else:
        flash("Error de conexión a la base de datos.", "error")
        return redirect(url_for('inicio_de_sesion'))

    if not locales:
        flash("Primero debes registrar al menos un local antes de poder agregar productos.", "error")
        return redirect(url_for('agregar_local'))

    if request.method == 'POST':
        nombre_producto = request.form.get('nombre_producto')
        precio = request.form.get('precio')
        imagen = request.files.get('imagen')
        local_id = request.form.get('local_id')  # Obtener el local seleccionado del formulario
        
        if not local_id:
            flash("Debes seleccionar un local.", "error")
            return redirect(url_for('agregar_producto'))

        # Validación de seguridad: verificar que el local_id pertenece al comerciante en sesión
        conn_check = get_db_connection()
        if conn_check:
            cursor_check = conn_check.cursor(dictionary=True)
            cursor_check.execute(
                "SELECT local_id FROM locales WHERE local_id = %s AND comerciante_id = %s",
                (local_id, session['comerciante_id'])
            )
            if not cursor_check.fetchone():
                flash("No tienes permiso para agregar productos a ese local.", "error")
                cursor_check.close()
                conn_check.close()
                return redirect(url_for('agregar_producto'))
            cursor_check.close()
            conn_check.close()
        else:
            flash("Error de conexión a la base de datos.", "error")
            return redirect(url_for('agregar_producto'))

        nombre_imagen_seguro = None

        # Procesar la imagen del producto
        if imagen:
            imagen_nombre = imagen.filename or ''
            if imagen_nombre:
                nombre_imagen_seguro = secure_filename(imagen_nombre)
                imagen.save(os.path.join(app.config['UPLOAD_FOLDER'], nombre_imagen_seguro))

        # Insertar el producto en la tabla apuntando a su local correspondiente
        conn = get_db_connection()
        if conn:
            insert_cursor = conn.cursor()
            try:
                query = """INSERT INTO productos (local_id, nombre_producto, precio, imagen_path) 
                           VALUES (%s, %s, %s, %s)"""
                insert_cursor.execute(query, (local_id, nombre_producto, precio, nombre_imagen_seguro))
                conn.commit()
                flash("¡Producto agregado exitosamente a tu catálogo!", "success")
                return redirect(url_for('vista_comprar'))
            except Error as e:
                flash(f"Error al guardar el producto: {e}", "error")
            finally:
                insert_cursor.close()
                conn.close()
        else:
            flash("Error de conexión a la base de datos.", "error")
            return redirect(url_for('agregar_producto'))

    return render_template('agregar_productos.html', locales=locales)


# RUTA PARA EDITAR EL PRECIO DEL PRODUCTO (SEGURA)
@app.route('/producto/editar_precio/<int:id_producto>', methods=['POST'])
def editar_precio(id_producto):
    # 1. Verificar si hay alguien logueado como comerciante
    if 'comerciante_id' not in session:
        flash("No autorizado.", "error")
        return redirect(request.referrer or url_for('vista_mercado'))

    nuevo_precio = request.form.get('precio')
    conn = get_db_connection()
    
    if conn:
        cursor = conn.cursor(dictionary=True)
        # 2. Hacemos un JOIN para saber de qué comerciante es este producto
        cursor.execute("""
            SELECT l.comerciante_id 
            FROM productos p 
            JOIN locales l ON p.local_id = l.local_id 
            WHERE p.producto_id = %s
        """, (id_producto,))
        resultado = cursor.fetchone()

        # 3. Comprobar si el que intenta editar es el dueño real
        if resultado and resultado['comerciante_id'] == session['comerciante_id']:
            cursor.execute("UPDATE productos SET precio = %s WHERE producto_id = %s", (nuevo_precio, id_producto))
            conn.commit()
            flash("Precio actualizado correctamente.", "success")
        else:
            flash("No tienes permiso para editar este producto.", "error")
            
        cursor.close()
        conn.close()
        
    return redirect(request.referrer or url_for('vista_mercado'))


# RUTA PARA ELIMINAR UN PRODUCTO (SEGURA)
@app.route('/producto/eliminar/<int:id_producto>', methods=['POST'])
def eliminar_producto(id_producto):
    # 1. Verificar sesión
    if 'comerciante_id' not in session:
        flash("No autorizado.", "error")
        return redirect(request.referrer or url_for('vista_mercado'))

    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        # 2. Consultar al dueño real del producto
        cursor.execute("""
            SELECT l.comerciante_id 
            FROM productos p 
            JOIN locales l ON p.local_id = l.local_id 
            WHERE p.producto_id = %s
        """, (id_producto,))
        resultado = cursor.fetchone()

        # 3. Comprobar propiedad antes de borrar
        if resultado and resultado['comerciante_id'] == session['comerciante_id']:
            cursor.execute("DELETE FROM productos WHERE producto_id = %s", (id_producto,))
            conn.commit()
            flash("Producto eliminado correctamente.", "success")
        else:
            flash("No tienes permiso para eliminar este producto.", "error")
            
        cursor.close()
        conn.close()
    
    return redirect(request.referrer or url_for('vista_mercado'))

#  RUTA PARA AÑADIR MÁS IMÁGENES AL NEGOCIO
@app.route('/local/<int:local_id>/subir_imagen', methods=['POST'])
def subir_imagen_local(local_id):
    if session.get('rol') != 'comerciante' or not session.get('comerciante_id'):
        flash('Debes iniciar sesión como comerciante.', 'error')
        return redirect(url_for('inicio_de_sesion'))

    verificacion = get_db_connection()
    cursor_verificacion = verificacion.cursor(dictionary=True)
    cursor_verificacion.execute(
        'SELECT local_id FROM locales WHERE local_id=%s AND comerciante_id=%s',
        (local_id, session['comerciante_id']),
    )
    permitido = cursor_verificacion.fetchone()
    cursor_verificacion.close()
    verificacion.close()
    if not permitido:
        flash('No tienes permiso para modificar este local.', 'error')
        return redirect(url_for('vista_mercado'))

    if 'imagen_negocio' in request.files:
        file = request.files['imagen_negocio']
        if file.filename != '':
            filename = secure_filename(file.filename)
            # Guardamos el archivo en tu carpeta de uploads de static
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            
            conn = get_db_connection()
            cursor = conn.cursor()
            # Insertamos la imagen en la tabla secundaria de la galería
            cursor.execute("INSERT INTO imagenes_negocio (local_id, ruta_imagen) VALUES (%s, %s)", (local_id, filename))
            conn.commit()
            cursor.close()
            conn.close()
            
    return redirect(request.referrer)

# --- ACTUALIZAR VISTA DE COMPRA ---

@app.route('/comprar')
def vista_comprar():
    """
    Muestra la vista de compra con todos los productos disponibles.

    Realiza un JOIN entre `productos` y `locales` para incluir el nombre del local.
    Retorna: render_template con la lista `productos`.
    """
    conn = get_db_connection()
    productos = []

    if conn:
        cursor = conn.cursor(dictionary=True)
        try:
            # Hacemos un JOIN para saber también a qué local pertenece cada producto
            query = """
                SELECT p.*, l.nombre_local 
                FROM productos p 
                JOIN locales l ON p.local_id = l.local_id
            """
            cursor.execute(query)
            productos = cursor.fetchall()
        except Error as e:
            print(f"Error al consultar productos: {e}")
        finally:
            cursor.close()
            conn.close()

    return render_template('compra.html', productos=productos)


@app.route('/productos/<int:id_local>')
def ver_productos(id_local):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT * FROM locales WHERE local_id = %s", (id_local,))
    local = cursor.fetchone()
    
    cursor.execute("SELECT * FROM productos WHERE local_id = %s", (id_local,))
    productos = cursor.fetchall()
    
    # NUEVO: Traer las imágenes de la galería del negocio
    cursor.execute("SELECT * FROM imagenes_negocio WHERE local_id = %s", (id_local,))
    imagenes_galeria = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    if not local:
        return "El local seleccionado no existe.", 404
        
    # Pasamos imagenes_galeria a la plantilla HTML
    return render_template('productos_local.html', local=local, productos=productos, imagenes_galeria=imagenes_galeria)

# --- CARRITO DE COMPRAS ---

@app.route('/agregar_al_carrito/<int:producto_id>')
def agregar_al_carrito(producto_id):
    """
    Añade un producto (por `producto_id`) al carrito almacenado en `session`.

    Si el carrito no existe en sesión, lo crea como diccionario. Si el producto
    ya está en el carrito, incrementa su cantidad; si no, lo agrega con cantidad 1.

    Retorna: redirección a la vista de compra.
    """
    # Si el carrito no existe en la sesión, lo creamos como un diccionario vacío
    if 'carrito' not in session:
        session['carrito'] = {}

    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM productos WHERE producto_id = %s", (producto_id,))
        producto = cursor.fetchone()
        cursor.close()
        conn.close()

        if producto:
            prod_id_str = str(producto_id)  # Usamos el ID como texto para guardarlo en la sesión

            # Si el producto ya está en el carrito, le sumamos 1 a la cantidad
            if prod_id_str in session['carrito']:
                session['carrito'][prod_id_str]['cantidad'] += 1
            else:
                # Si no está, lo agregamos con sus datos básicos
                session['carrito'][prod_id_str] = {
                    'nombre': producto['nombre_producto'],
                    'precio': float(producto['precio']),  # Lo pasamos a float (decimal) para hacer sumas después
                    'imagen': producto['imagen_path'],
                    'cantidad': 1
                }

            # ¡IMPORTANTE! Le decimos a Flask que la sesión cambió para que la guarde
            session.modified = True
            flash(f"¡{producto['nombre_producto']} se agregó al carrito!", "success")

    return redirect(url_for('vista_comprar'))


@app.route('/modificar_carrito/<producto_id>/<accion>')
def modificar_carrito(producto_id, accion):
    """
    Modifica la cantidad de un producto en el carrito o lo elimina.

    Parámetros: `producto_id` (str), `accion` en {'sumar','restar','eliminar'}.
    Efectos secundarios: modifica `session['carrito']`.
    Retorna: redirección a la vista del carrito.
    """
    if 'carrito' in session and producto_id in session['carrito']:
        if accion == 'sumar':
            session['carrito'][producto_id]['cantidad'] += 1
        elif accion == 'restar':
            session['carrito'][producto_id]['cantidad'] -= 1
            # Si la cantidad llega a 0, lo eliminamos del carrito
            if session['carrito'][producto_id]['cantidad'] <= 0:
                session['carrito'].pop(producto_id)
        elif accion == 'eliminar':
            session['carrito'].pop(producto_id)

        session.modified = True

    return redirect(url_for('vista_carrito'))


@app.route('/carrito')
def vista_carrito():
    """
    Muestra el contenido del carrito y calcula el total.

    Lee `session['carrito']` (si no existe, un diccionario vacío) y suma precios.
    Retorna: render_template de `carrito.html` con `carrito` y `total`.
    """
    # Obtenemos el carrito de la sesión, si no hay, devolvemos un diccionario vacío
    carrito = session.get('carrito', {})

    # Calculamos el total a pagar
    total = 0
    for item in carrito.values():
        total += item['precio'] * item['cantidad']

    return render_template('carrito.html', carrito=carrito, total=total)


@app.route('/pagar', methods=['POST'])
def pagar():
    carrito = session.get('carrito', {})
    if not carrito:
        flash('Tu carrito está vacío.', 'error')
        return redirect(url_for('vista_carrito'))
    session['carrito'] = {}
    session.modified = True
    flash('Compra registrada correctamente. ¡Gracias por apoyar al comercio local!', 'success')
    return redirect(url_for('vista_carrito'))

# RUTA PARA ELIMINAR UN LOCAL COMPLETO (SEGURA)
@app.route('/local/eliminar/<int:id_local>', methods=['POST'])
def eliminar_local(id_local):
    # 1. Verificar que haya un comerciante en sesión
    if 'comerciante_id' not in session:
        flash("No autorizado. Debes iniciar sesión como comerciante.", "error")
        return redirect(url_for('inicio_de_sesion'))

    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        try:
            # 2. Consultar a quién le pertenece este local
            cursor.execute("SELECT comerciante_id FROM locales WHERE local_id = %s", (id_local,))
            local = cursor.fetchone()

            # 3. Validar: ¿El usuario actual es el dueño del local?
            if local and local['comerciante_id'] == session['comerciante_id']:
                
                # 4. Eliminar dependencias primero (Para evitar errores de llave foránea en MySQL)
                cursor.execute("DELETE FROM productos WHERE local_id = %s", (id_local,))
                cursor.execute("DELETE FROM imagenes_negocio WHERE local_id = %s", (id_local,))
                
                # 5. Finalmente, eliminar el local principal
                cursor.execute("DELETE FROM locales WHERE local_id = %s", (id_local,))
                conn.commit()
                
                flash("El local y todo su inventario han sido eliminados correctamente.", "success")
            else:
                flash("Acceso denegado: No tienes permiso para eliminar este local.", "error")
                
        except Error as e:
            flash(f"Error en la base de datos al eliminar: {e}", "error")
        finally:
            cursor.close()
            conn.close()

    return redirect(url_for('vista_mercado'))

# RUTA PARA ELIMINAR UNA IMAGEN DE LA GALERÍA
@app.route('/local/eliminar_imagen/<int:id_imagen>', methods=['POST'])
def eliminar_imagen_galeria(id_imagen):
    # 1. Verificar sesión
    if 'comerciante_id' not in session:
        flash("No autorizado.", "error")
        return redirect(request.referrer)

    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        try:
            # 2. Verificar que la imagen pertenezca a un local del comerciante actual
            cursor.execute("""
                SELECT i.ruta_imagen, l.comerciante_id
                FROM imagenes_negocio i
                JOIN locales l ON i.local_id = l.local_id
                WHERE i.id_imagen = %s
            """, (id_imagen,))
            resultado = cursor.fetchone()

            # 3. Si el usuario es el dueño legítimo
            if resultado and resultado['comerciante_id'] == session['comerciante_id']:
                
                # A) Eliminar de la base de datos
                cursor.execute("DELETE FROM imagenes_negocio WHERE id_imagen = %s", (id_imagen,))
                conn.commit()

                # B) Eliminar el archivo físico de la carpeta uploads
                try:
                    ruta_archivo = os.path.join(app.config['UPLOAD_FOLDER'], resultado['ruta_imagen'])
                    if os.path.exists(ruta_archivo):
                        os.remove(ruta_archivo)
                except Exception as e:
                    print(f"Error al borrar archivo físico: {e}")

                flash("Imagen eliminada de la galería.", "success")
            else:
                flash("No tienes permiso para eliminar esta imagen.", "error")
                
        except Exception as e:
            flash(f"Error: {e}", "error")
        finally:
            cursor.close()
            conn.close()

    return redirect(request.referrer)    

if __name__ == '__main__':
    app.run(debug=True)
