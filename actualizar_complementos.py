import os
import re
import unicodedata
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
from sqlalchemy import create_engine, text, URL
from dotenv import load_dotenv

# Cargar variables de entorno
load_dotenv()

DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASS")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "postgres")


def obtener_conexion_psycopg2():
    """Conexión nativa psycopg2 con keepalives (para TRUNCATE, INSERT y REFRESH)."""
    conn = psycopg2.connect(
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
        host=DB_HOST,
        port=DB_PORT,
        client_encoding='UTF8',
        keepalives=1,
        keepalives_idle=30,
        keepalives_interval=10,
        keepalives_count=5
    )
    return conn


def obtener_engine_sqlalchemy():
    """Motor SQLAlchemy para lecturas con pandas (elimina los UserWarning)."""
    pass_clean = DB_PASS.decode("utf-8", errors="ignore") if isinstance(DB_PASS, bytes) else DB_PASS
    connection_url = URL.create(
        drivername="postgresql+psycopg2",
        username=DB_USER,
        password=pass_clean,
        host=DB_HOST,
        port=int(DB_PORT),
        database=DB_NAME,
    )
    return create_engine(
        connection_url,
        connect_args={"client_encoding": "utf8"},
        pool_pre_ping=True,
        pool_recycle=300,
    )


def normalizar_texto_cruce(texto):
    """Convierte el texto a mayúsculas, elimina tildes y caracteres especiales."""
    if pd.isna(texto) or texto is None:
        return ""
    s = str(texto).upper().strip()
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    s = re.sub(r'[^A-Z0-9\s]', '', s)
    return re.sub(r'\s+', ' ', s).strip()


def aplicar_formulas_excel_estrictas(cadena):
    """Desglosa la cadena concatenada por virgulilla (~) en los 6 niveles de clasificación."""
    if pd.isna(cadena) or not str(cadena).strip():
        return ["", "", "", "", "", ""]
    partes = [p.strip() for p in str(cadena).split("~")]
    codigo = partes[0] if len(partes) > 0 and partes[0] != "" else str(cadena).strip()
    macro = partes[1].upper() if len(partes) > 1 and partes[1] != "" else codigo.upper()
    general = partes[2] if len(partes) > 2 and partes[2] != "" else macro
    especifico = partes[3] if len(partes) > 3 and partes[3] != "" else general
    if len(partes) > 4 and partes[4] != "":
        val_tipo = partes[4]
        tipo = especifico if val_tipo.upper() in ["NA", "N/A", "NONE", "NAN"] else val_tipo
    else:
        tipo = especifico
    if len(partes) > 5 and partes[5] != "":
        val_subtipo = partes[5].rstrip(")").strip()
        subtipo = tipo if val_subtipo.upper() in ["NA", "N/A", "NONE", "NAN"] else val_subtipo
    else:
        subtipo = tipo
    return [codigo, macro, general, especifico, tipo, subtipo]


def normalizar_fecha_creacion(series):
    """
    Convierte 'Fecha de Creación' a texto YYYY-MM-DD de forma robusta:
    - Si PostgreSQL devuelve timestamp/date nativo -> formatea directo (sin .str).
    - Si viene como objeto date/datetime suelto -> formatea elemento a elemento.
    - Si viene como texto dd/mm/yyyy o yyyy-mm-dd -> parsea con reintentos.
    """
    # Caso 1: datetime64 nativo de pandas
    if pd.api.types.is_datetime64_any_dtype(series):
        return series.dt.strftime("%Y-%m-%d").fillna("")
    # Caso 2: objetos date/datetime dentro de una columna object
    if series.map(lambda v: hasattr(v, 'strftime')).any():
        return series.map(
            lambda v: v.strftime("%Y-%m-%d") if hasattr(v, 'strftime') else ""
        ).astype(str)
    # Caso 3: texto en cualquiera de los formatos conocidos
    s = series.astype(str).str.strip()
    fechas = pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
    pend = fechas.isna()
    if pend.any():
        fechas[pend] = pd.to_datetime(s[pend], format="%Y-%m-%d", errors="coerce")
    pend = fechas.isna()
    if pend.any():
        fechas[pend] = pd.to_datetime(s[pend], errors="coerce")
    return fechas.dt.strftime("%Y-%m-%d").fillna("")


def normalizar_red_externa(valor):
    """Normaliza 'Red Externa' a: 'Red Propia', 'Red Externa' o 'Sin clasificación'."""
    if pd.isna(valor) or valor is None:
        return "Sin clasificación"
    s = str(valor).strip()
    if s == "" or s.upper() in ["NAN", "NONE", "NULL", "N/A", "NA", "-"]:
        return "Sin clasificación"
    s_upper = s.upper()
    if "PROPIA" in s_upper:
        return "Red Propia"
    if "EXTERNA" in s_upper:
        return "Red Externa"
    return "Sin clasificación"


def ejecutar_recalculo_completo():
    print("🚀 Iniciando recálculo completo de COMPLEMENTOS_TICKETS_SIPQR2S (NEON)...")

    engine = obtener_engine_sqlalchemy()
    conn = obtener_conexion_psycopg2()
    cursor = conn.cursor()
    cursor.execute("SET statement_timeout = 0;")

    # --- Detectar si la columna 'Red Externa' ya existe en NEON (opcional por ahora) ---
    with engine.connect() as c:
        df_cols_t = pd.read_sql(text(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'TICKETS_SIPQR2S'"
        ), c)
        df_cols_c = pd.read_sql(text(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'COMPLEMENTOS_TICKETS_SIPQR2S'"
        ), c)
    cols_t = [str(x).strip().lower() for x in df_cols_t['column_name'].tolist()]
    cols_c = [str(x).strip().lower() for x in df_cols_c['column_name'].tolist()]
    red_en_tickets = 'red externa' in cols_t
    red_en_complementos = 'red externa' in cols_c

    sql_tickets = '''
        SELECT
            "Consecutivo Ticket",
            "Clasificación Completa",
            "Fecha de Creación",
            "Lugar",
            "Unidad"{col_red}
        FROM "TICKETS_SIPQR2S";
    '''.format(col_red=',\n            "Red Externa"' if red_en_tickets else '')

    # --- LECTURAS vía SQLAlchemy (sin UserWarning de pandas) ---
    print("  📥 Leyendo registros desde TICKETS_SIPQR2S...")
    with engine.connect() as c:
        df_tickets = pd.read_sql(text(sql_tickets), c)
        df_upres = pd.read_sql(text('SELECT * FROM "UPRES_RASES";'), c)
        df_cat = pd.read_sql(text('SELECT * FROM "CATEGORÍAS_SALUD";'), c)

    if df_tickets.empty:
        print("⚠️ La tabla TICKETS_SIPQR2S está vacía. No hay registros para procesar.")
        cursor.close()
        conn.close()
        return

    print(f"  ✓ Registros leídos correctamente: {len(df_tickets)}")

    # 1. Reconstruir DataFrame de complementos
    df_comp = pd.DataFrame()
    df_comp["Consecutivo Ticket"] = df_tickets["Consecutivo Ticket"].astype(str).str.strip()

    desglose = df_tickets["Clasificación Completa"].apply(aplicar_formulas_excel_estrictas)
    df_desglose = pd.DataFrame(desglose.tolist(), index=df_tickets.index)
    df_comp["CODIGO CLASIFICACIÓN"] = df_desglose[0]
    df_comp["MACROMOTIVO"] = df_desglose[1]
    df_comp["MOTIVO GENERAL"] = df_desglose[2]
    df_comp["MOTIVO ESPECÍFICO"] = df_desglose[3]
    df_comp["TIPO DE MOTIVO ESPECÍFICO"] = df_desglose[4]
    df_comp["SUBTIPO DE MOTIVO ESPECÍFICO"] = df_desglose[5]

    # >>> FECHA ROBUSTA: ya no usa .str.split() y soporta timestamp nativo de PostgreSQL <<<
    df_comp["FECHA CREACIÓN"] = normalizar_fecha_creacion(df_tickets["Fecha de Creación"])

    # Red Externa (solo si ya existe en NEON; si no, se omite sin romper nada)
    if red_en_tickets:
        df_comp["RED EXTERNA"] = df_tickets["Red Externa"].apply(normalizar_red_externa)

    # 2. Cruce con UPRES_RASES
    df_comp["LUGAR_KEY"] = df_tickets["Lugar"].apply(normalizar_texto_cruce)
    df_upres["LUGAR_KEY"] = df_upres["LUGAR"].apply(normalizar_texto_cruce)
    df_comp = pd.merge(
        df_comp,
        df_upres[["LUGAR_KEY", "RASES", "UNIDAD"]].drop_duplicates(subset=["LUGAR_KEY"]),
        on="LUGAR_KEY",
        how="left"
    )
    df_comp["UNIDAD DE ASIGNACIÓN"] = df_comp["UNIDAD"]

    # 3. Cruce con CATEGORÍAS_SALUD
    col_submotivo_cat = next((c for c in df_cat.columns if 'SUBMOTIVO' in str(c).upper() or 'SUBTIPO' in str(c).upper()), 'SUBMOTIVO DE TIPO ESPECÍFICO')
    col_categoria_cat = next((c for c in df_cat.columns if 'CATEGOR' in str(c).upper()), 'CATEGORÍA_SALUD')
    df_cat["KEY_MAESTRA"] = df_cat[col_submotivo_cat].apply(normalizar_texto_cruce)
    df_cat_clean = df_cat.drop_duplicates(subset=["KEY_MAESTRA"])[["KEY_MAESTRA", col_categoria_cat]]
    df_comp["KEY_SUBTIPO"] = df_comp["SUBTIPO DE MOTIVO ESPECÍFICO"].apply(normalizar_texto_cruce)
    df_comp = pd.merge(
        df_comp,
        df_cat_clean,
        left_on="KEY_SUBTIPO",
        right_on="KEY_MAESTRA",
        how="left"
    )
    if col_categoria_cat != 'CATEGORÍA_SALUD':
        df_comp['CATEGORÍA_SALUD'] = df_comp[col_categoria_cat]

    # 4. Columnas de destino (RED EXTERNA solo si la tabla de NEON ya la tiene)
    cols_comp_exactas = [
        "Consecutivo Ticket", "CODIGO CLASIFICACIÓN", "MACROMOTIVO", "MOTIVO GENERAL",
        "MOTIVO ESPECÍFICO", "TIPO DE MOTIVO ESPECÍFICO", "SUBTIPO DE MOTIVO ESPECÍFICO",
        "RASES", "FECHA CREACIÓN", "UNIDAD DE ASIGNACIÓN", "CATEGORÍA_SALUD"
    ]
    if red_en_tickets and red_en_complementos:
        cols_comp_exactas.append("RED EXTERNA")
        print("  ✓ Columna 'RED EXTERNA' detectada en NEON: se incluirá en el recálculo.")
    else:
        df_comp = df_comp.drop(columns=["RED EXTERNA"], errors="ignore")
        print("  ℹ️ NEON aún no tiene 'RED EXTERNA' en ambas tablas: se omite por ahora (sin error).")

    df_comp_final = df_comp[cols_comp_exactas].fillna("")

    # 5. Vaciar e inserción masiva con psycopg2
    print("  🔄 Vaciando la tabla COMPLEMENTOS_TICKETS_SIPQR2S...")
    cursor.execute('TRUNCATE TABLE "COMPLEMENTOS_TICKETS_SIPQR2S";')
    print(f"  📥 Insertando {len(df_comp_final)} registros en COMPLEMENTOS_TICKETS_SIPQR2S...")
    columnas_format = ', '.join([f'"{col}"' for col in df_comp_final.columns])
    tuples = [tuple(x) for x in df_comp_final.to_numpy()]
    query = f'INSERT INTO "COMPLEMENTOS_TICKETS_SIPQR2S" ({columnas_format}) VALUES %s'
    execute_values(cursor, query, tuples, page_size=10000)
    conn.commit()

    # 6. Refrescar la vista materializada de NEON
    print("  🔄 Refrescando vista materializada V_SIPQR2S_CONSOLIDADO...")
    try:
        cursor.execute('REFRESH MATERIALIZED VIEW "V_SIPQR2S_CONSOLIDADO";')
        conn.commit()
        print("✅ ¡Proceso completado exitosamente!")
    except Exception as e:
        conn.rollback()
        print(f"⚠️ Inserción completada, pero no se pudo refrescar la vista: {e}")
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    ejecutar_recalculo_completo()