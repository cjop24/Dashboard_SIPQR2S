# DOCUMENTACIÓN TÉCNICA INTEGRAL, MANUAL DE USO Y MANTENIMIENTO
## SISTEMA DASHBOARD SIPQR2S ATEUS

**Dirección de Sanidad de la Policía Nacional (DISAN) — Oficina de Atención al Usuario**  
**Proyecto:** Sistema de Monitoreo y Dashboard Ejecutivo Móvil SIPQR2S  
**Versión de Producción:** 2.1.0 (Mobile-First / Cloud-Native)  
**Autor / Propietario:** Carlos Julio Ochoa Pérez  
**Entorno de Despliegue:** Streamlit Community Cloud + Supabase (PostgreSQL)  

---

## TABLA DE CONTENIDOS

1. [Especificación de Diseño de Software (SDD)](#1-especificación-de-diseño-de-software-sdd)
   - [1.1 Resumen Ejecutivo y Alcance](#11-resumen-ejecutivo-y-alcance)
   - [1.2 Arquitectura del Sistema (3 Capas)](#12-arquitectura-del-sistema-3-capas)
   - [1.3 Pila Tecnológica y Dependencias](#13-pila-tecnológica-y-dependencias)
   - [1.4 Módulos del Sistema y Flujo de Datos](#14-módulos-del-sistema-y-flujo-de-datos)
   - [1.5 Esquema de Base de Datos PostgreSQL (DDL, Índices y Vistas)](#15-esquema-de-base-de-datos-postgresql-ddl-índices-y-vistas)
   - [1.6 Requerimientos Funcionales y No Funcionales](#16-requerimientos-funcionales-y-no-funcionales)
2. [Manual de Usuario](#2-manual-de-usuario)
   - [2.1 Acceso al Sistema y Autenticación](#21-acceso-al-sistema-y-autenticación)
   - [2.2 Navegación e Interfaz Principal](#22-navegación-e-interfaz-principal)
   - [2.3 Control de Filtros Globales (Sidebar)](#23-control-de-filtros-globales-sidebar)
   - [2.4 Interpretación del Dashboard (Análisis Individual y Comparativo)](#24-interpretación-del-dashboard-análisis-individual-y-comparativo)
   - [2.5 Solución de Problemas Frecuentes](#25-solución-de-problemas-frecuentes)
3. [Manual de Mantenimiento y Administración del Software](#3-manual-de-mantenimiento-y-administración-del-software)
   - [3.1 Flujo de Actualización e Ingesta Incremental](#31-flujo-de-actualización-e-ingesta-incremental)
   - [3.2 Administración de Usuarios y Claves (Cifrado bcrypt)](#32-administración-de-usuarios-y-claves-cifrado-bcrypt)
   - [3.3 Mantenimiento y Optimización de PostgreSQL en Supabase](#33-mantenimiento-y-optimización-de-postgresql-en-supabase)
   - [3.4 Bitácora de Solución de Incidentes Técnicos (Troubleshooting Log)](#34-bitácora-de-solución-de-incidentes-técnicos-troubleshooting-log)

---

# 1. ESPECIFICACIÓN DE DISEÑO DE SOFTWARE (SDD)

### 1.1 Resumen Ejecutivo y Alcance
El **Sistema Dashboard SIPQR2S** es una plataforma web y móvil diseñada para la Dirección de Sanidad de la Policía Nacional de Colombia. Su propósito es permitir el seguimiento, evaluación territorial, categorización asistencial y comparación temporal del volumen de Peticiones, Quejas, Reclamos, Reconocimientos y Sugerencias (SIPQR2S) generadas por los usuarios del Subsistema de Salud de la Policía Nacional.

El sistema centraliza información histórica y operativa de más de 200,000 registros con crecimiento anual continuo (+50,000 filas/año), permitiendo la evaluación desagregada por **Regional de Aseguramiento en Salud (RASES)**, **Unidad Prestadora de Servicios de Salud (UPRES)**, **Categorías Médicas de Salud**, **Motivos Específicos** y **Fechas de Creación**.

### 1.2 Arquitectura del Sistema (3 Capas)
El sistema implementa una arquitectura híbrida desacoplada y orientada a la nube (*Cloud-Native*):

```
[ Dispositivos Móviles (iOS/Android) / PC ]
                    │
                    ▼ (HTTPS / SSL Cifrado)
 [ Capa de Presentación: Streamlit Cloud / Python 3.10+ ]
   ├─ Autenticación: streamlit-authenticator (bcrypt)
   ├─ Visualización: Plotly Express / Go (Touch-Safe)
   └─ Variables de Entorno / Secrets: TOML / .env
                    │
                    ▼ (PostgreSQL Wire Protocol / SSL / Puerto 6543)
 [ Capa de Persistencia: Supabase Cloud PostgreSQL (AWS us-east-2) ]
   ├─ Tabla Principal: TICKETS_SIPQR2S
   ├─ Tabla Derivada: COMPLEMENTOS_TICKETS_SIPQR2S
   ├─ Tablas Maestras: UPRES_RASES, CATEGORÍAS_SALUD
   └─ Vista Consolidada: V_SIPQR2S_CONSOLIDADO
```

1. **Capa de Datos (Database Layer):** Base de datos relacional PostgreSQL alojada en **Supabase Cloud** (modo *Transaction Pooler*). Administra el almacenamiento relacional, la integridad referencial y provee la vista consolidada optimizada `V_SIPQR2S_CONSOLIDADO`.
2. **Capa de Negocio y Backend (Application Layer):** Desarrollada en Python utilizando **SQLAlchemy** y **Pandas**. Ejecuta consultas agregadas, transformaciones vectoriales, cruces de metadatos y cálculo de rankings (Top 5 por UPRES).
3. **Capa de Presentación (Frontend Layer):** Desarrollada con **Streamlit** y **Plotly**. Entrega una interfaz adaptable (*responsive / mobile-first*) diseñada específicamente para teléfonos móviles (iOS Safari / Android Chrome) y computadores de escritorio.

---

### 1.3 Pila Tecnológica y Dependencias
- **Lenguaje Principal:** Python 3.10+
- **Base de Datos:** PostgreSQL 15/18 (Hospedado en Supabase)
- **Framework Web:** Streamlit 1.30+
- **Visualización:** Plotly Express & Plotly Graph Objects
- **Procesamiento de Datos:** Pandas, NumPy
- **ORM y Conector SQL:** SQLAlchemy 2.0+, `psycopg2-binary`, `urllib.parse`
- **Seguridad y Cifrado:** `streamlit-authenticator==0.2.3`, PyYAML, Bcrypt
- **Variables de Entorno:** `python-dotenv`

#### Dependencias (`requirements.txt`):
```text
streamlit
pandas
plotly
sqlalchemy
psycopg2-binary
streamlit-authenticator==0.2.3
pyyaml
python-dotenv
```

---

### 1.4 Módulos del Sistema y Flujo de Datos

```
+-----------------------------------------------------------------------+
|                         SIPQR2S ARCHITECTURE                          |
+-----------------------------------------------------------------------+

       [ Archivo Excel Origen: SIPQRS 2024 / 2025 ]
                          │
                          ▼
             [ Script Ingesta: TICKETS_SIPQR2S.py ]
             (Sanitización UTF-8, Virgulilla ~, Deduplicación)
                          │
             ┌────────────┴────────────┐
             ▼                         ▼
   [ TICKETS_SIPQR2S ]    [ COMPLEMENTOS_TICKETS_SIPQR2S ]
             │                         │
             └────────────┬────────────┘
                          ▼
            [ Vista: V_SIPQR2S_CONSOLIDADO ]
                          │
                          ▼
             [ Dashboard Web: app_dashboard.py ]
            ┌─────────────┴─────────────┐
            ▼                           ▼
  [ Análisis Individual ]       [ Comparativo ]
```

#### Descripción de Módulos de Código Fuente:
1. `app_dashboard.py`: Núcleo de la aplicación web Streamlit. Administra la sesión de usuario, procesa los filtros globales del sidebar, consulta la vista acelerada de Supabase y renderiza los componentes visuales e interactivos.
2. `TICKETS_SIPQR2S.py`: Pipeline principal de ingesta. Lee el archivo Excel plano, sanitiza caracteres especiales (ej. `№` por `No.`), desglosa la `Clasificación Completa` mediante la virgulilla (`~`), vacía datos sensibles personales y realiza inserciones incrementales deduplicadas.
3. `CATEGORÍAS_SALUD.py`: Mapea y sincroniza la tabla maestra de especialidades médicas a partir del archivo Excel `CATEGORÍAS_SALUD.xlsx`.
4. `UPRES_RASES.py`: Mapea y sincroniza la georreferenciación de sedes y regionales desde `UPRES_RASES.xlsx`.
5. `config.yaml`: Almacena el directorio de usuarios, correos institucionales y las claves encriptadas en formato `bcrypt`.

---

### 1.5 Esquema de Base de Datos PostgreSQL (DDL)

```sql
-- 1. TABLA PRINCIPAL DE TICKETS
CREATE TABLE IF NOT EXISTS "TICKETS_SIPQR2S" (
    "Consecutivo Ticket" TEXT PRIMARY KEY,
    "Ticket" TEXT,
    "Nombres" TEXT,
    "Apellidos" TEXT,
    "Tipo de Documento" TEXT,
    "Número de Identificación" TEXT,
    "Correo Electrónico" TEXT,
    "Pais Notificación" TEXT,
    "Departamento Notificación" TEXT,
    "Municipio Notificación" TEXT,
    "Dirección Notificación" TEXT,
    "Teléfono Fijo" TEXT,
    "Teléfono Celular" TEXT,
    "Etnia" TEXT,
    "Otra Etnia" TEXT,
    "Pais Hechos" TEXT,
    "Departamento Hechos" TEXT,
    "Municipio Hechos" TEXT,
    "Dirección Hechos" TEXT,
    "Tipo de Solicitud" TEXT,
    "Clasificación Completa" TEXT,
    "Fecha de Recepción" TEXT,
    "Fecha de Creación" TEXT,
    "Aspecto de Interes" TEXT,
    "Unidad de Procedencia" TEXT,
    "Medio de Recepción" TEXT,
    "Sigla Fisica" TEXT,
    "Sigla Comprometida" TEXT,
    "Unidad" TEXT,
    "Lugar Asignación" TEXT,
    "Lugar" TEXT,
    "Estado" TEXT,
    "Descripción Hechos" TEXT
);

-- 2. TABLA DERIVADA Y ATRIBUTOS CALCULADOS
CREATE TABLE IF NOT EXISTS "COMPLEMENTOS_TICKETS_SIPQR2S" (
    "Consecutivo Ticket" TEXT PRIMARY KEY REFERENCES "TICKETS_SIPQR2S"("Consecutivo Ticket") ON DELETE CASCADE,
    "CODIGO CLASIFICACIÓN" TEXT,
    "MACROMOTIVO" TEXT,
    "MOTIVO GENERAL" TEXT,
    "MOTIVO ESPECÍFICO" TEXT,
    "TIPO DE MOTIVO ESPECÍFICO" TEXT,
    "SUBTIPO DE MOTIVO ESPECÍFICO" TEXT,
    "RASES" TEXT,
    "FECHA CREACIÓN" DATE,
    "UNIDAD DE ASIGNACIÓN" TEXT,
    "CATEGORÍA_SALUD" TEXT
);

-- 3. TABLAS MAESTRAS DE REFERENCIA
CREATE TABLE IF NOT EXISTS "UPRES_RASES" (
    "LUGAR" TEXT PRIMARY KEY,
    "RASES" TEXT,
    "UNIDAD" TEXT
);

CREATE TABLE IF NOT EXISTS "CATEGORÍAS_SALUD" (
    "SUBMOTIVO DE TIPO ESPECÍFICO" TEXT PRIMARY KEY,
    "CATEGORÍA_SALUD" TEXT
);

-- 4. ÍNDICES DE RENDIMIENTO
CREATE INDEX IF NOT EXISTS idx_comp_fecha ON "COMPLEMENTOS_TICKETS_SIPQR2S" ("FECHA CREACIÓN");
CREATE INDEX IF NOT EXISTS idx_comp_rases ON "COMPLEMENTOS_TICKETS_SIPQR2S" ("RASES");
CREATE INDEX IF NOT EXISTS idx_comp_unidad ON "COMPLEMENTOS_TICKETS_SIPQR2S" ("UNIDAD DE ASIGNACIÓN");
CREATE INDEX IF NOT EXISTS idx_comp_categoria ON "COMPLEMENTOS_TICKETS_SIPQR2S" ("CATEGORÍA_SALUD");

-- 5. VISTA CONSOLIDADA ANALÍTICA
CREATE OR REPLACE VIEW "V_SIPQR2S_CONSOLIDADO" AS
SELECT 
    t."Consecutivo Ticket",
    t."Ticket",
    c."FECHA CREACIÓN" AS fecha_dt,
    TO_CHAR(c."FECHA CREACIÓN", 'YYYY-MM-DD') AS fecha_corta,
    c."RASES",
    c."UNIDAD DE ASIGNACIÓN",
    c."CATEGORÍA_SALUD" AS "ESPECIALIDAD_CATEGORIA",
    c."MOTIVO ESPECÍFICO",
    c."MOTIVO GENERAL",
    t."Tipo de Solicitud",
    t."Medio de Recepción"
FROM "TICKETS_SIPQR2S" t
INNER JOIN "COMPLEMENTOS_TICKETS_SIPQR2S" c ON t."Consecutivo Ticket" = c."Consecutivo Ticket";
```

---

### 1.6 Requerimientos Funcionales y No Funcionales

#### Requerimientos Funcionales (RF)
- **RF-01 Autenticación Estricta:** Control de acceso mediante inicio de sesión con usuario/contraseña usando `streamlit-authenticator` y almacenamiento cifrado en `bcrypt`.
- **RF-02 Filtros Multicriterio Globales:** Control en la barra lateral (*sidebar*) para filtrar dinámicamente por RASES, UPRES, Categorías Salud, Motivos Específicos, Tipos de Solicitud y Medios de Recepción.
- **RF-03 Módulo de Análisis Individual:** Presentación de tarjetas KPI executivas (Total recepcionados, especialidad más impactada, RASES/UPRES top, día pico), mapa interactivo por UPRES, gráficos de torta (% Tipo y Medio) y barras apiladas Top 5 por UPRES.
- **RF-04 Módulo Comparativo Multi-periodo:** Comparación cruzada directa entre un Período A (Base) y un Período B (Comparado) evaluando la variación neta y el porcentaje de cambio ($\Delta\%$).
- **RF-05 Persistencia de Filtros:** Opción para guardar y cargar las preferencias de filtrado en un archivo local `preferencias_usuario.json`.

#### Requerimientos No Funcionales (RNF)
- **RNF-01 Diseño Mobile-First & Touch-Safe:** Optimización de componentes visuales para eliminar gestos multitáctiles accidentales (*scrollZoom*, *doubleClick*) en pantallas de teléfonos móviles.
- **RNF-02 Anonimización de Datos Sensibles:** Vaciado preventivo durante el proceso de ingesta de nombres, apellidos, cédulas, correos y direcciones de notificación de los usuarios.
- **RNF-03 Alta Disponibilidad y Caché:** Uso de `@st.cache_data` con expiración TTL para optimizar el rendimiento y evitar consultas redundantes a la base de datos PostgreSQL.

---

# 2. MANUAL DE USUARIO

### 2.1 Acceso al Sistema y Autenticación
1. Abra el navegador web en su teléfono celular o computador de escritorio.
2. Ingrese a la URL asignada al proyecto (ejemplo: `https://sipqr2s-dashboard.streamlit.app`).
3. En la pantalla de inicio de sesión (*Login*), ingrese sus credenciales autorizadas:
   - **Usuario**: `carlos_ochoa` (o su usuario asignado)
   - **Contraseña**: Su clave institucional.
4. Presione el botón **Login**. La sesión permanecerá iniciada en su dispositivo durante **120 días** gracias a las *cookies* del sistema.

---

### 2.2 Navegación e Interfaz Principal
- **Barra Lateral (Sidebar):** Muestra el nombre del usuario activo, el botón para **Cerrar Sesión** y los controles de **Filtros Globales de Control**.
- **Panel Central:** Contiene la cabecera del sistema (**SIPQR2S Sanidad**) y el selector horizontal para cambiar de vista:
  - **📊 Análisis Individual**: Revisa el comportamiento de un único periodo de tiempo.
  - **🔄 Comparativo**: Compara analíticamente dos rangos de fechas (Periodo A vs. Periodo B).

---

### 2.3 Control de Filtros Globales (Sidebar)
1. Despliegue el panel lateral mediante el ícono superior (☰) si se encuentra en un dispositivo móvil.
2. Seleccione los elementos deseados en los desplegables de **RASES**, **UPRES**, **Categoría Salud**, **Motivo Específico**, **Tipo de Solicitud** o **Medio de Recepción**.
3. **Botón 💾 Guardar:** Almacena la combinación de filtros seleccionada para que no tenga que volver a elegirla en su siguiente inicio de sesión.
4. **Botón 🔄 Restablecer:** Limpia instantáneamente todos los filtros aplicados.

---

### 2.4 Interpretación del Dashboard

#### A. Vista 📊 Análisis Individual
- **Selectores de Fecha:** Definen el rango de consulta (Fecha Inicio / Fecha Fin).
- **Métricas KPI:** Muestran el número total de tickets, la especialidad médica más afectada, la RASES y UPRES con más registros y el día con mayor saturación.
- **Mapa Geográfico:** Despliega globos interactivos sobre el mapa de Colombia proporcionales al volumen de PQRS de cada UPRES.
- **Distribución Apilada por UPRES:** Visualiza las 10 principales UPRES y desglosa internamente mediante colores los 5 motivos/especialidades médicas con más reclamaciones.

#### B. Vista 🔄 Comparativo
- **Rango A vs. Rango B:** Seleccione la ventana de tiempo inicial y la ventana de tiempo a comparar.
- **Tarjeta de Variación:** Muestra la diferencia neta en cantidad de tickets y la variación porcentual. Si el valor es positivo en rojo, indica un incremento que requiere atención institucional.
- **Gráficos Lado a Lado:** Permiten comparar cuantitativamente la cantidad de peticiones en RASES, UPRES, Categorías Salud y Canales de Recepción.

---

### 2.5 Solución de Problemas Frecuentes
- **Error de Credenciales:** Verifique que las mayúsculas y minúsculas estén escritas correctamente.
- **La gráfica se ve vacía:** Verifique que la *Fecha Inicio* no sea mayor a la *Fecha Fin* o presione el botón **🔄 Restablecer** en la barra lateral para deshacer filtros contradictorios.

---

# 3. MANUAL DE MANTENIMIENTO Y ADMINISTRACIÓN DEL SOFTWARE

### 3.1 Flujo de Actualización e Ingesta Incremental
Para cargar nuevos tickets a la base de datos sin duplicar registros almacenados previamente:

1. Ubique el nuevo archivo Excel descargado del sistema SIPQR2S en la carpeta de su proyecto.
2. Abra PowerShell y ejecute el pipeline de ingesta:
   ```powershell
   python TICKETS_SIPQR2S.py
   ```
3. Seleccione el archivo Excel en la ventana emergente de selección de archivos.
4. El script identificará los consecuentivos existentes en Supabase y **procesará únicamente las filas totalmente nuevas**.
5. Al finalizar, el script ejecutará automáticamente la optimización `VACUUM ANALYZE` en la base de datos.

---

### 3.2 Administración de Usuarios y Claves (Cifrado bcrypt)
Las credenciales de acceso se gestionan mediante el archivo `config.yaml`.

#### Estructura del archivo `config.yaml`:
```yaml
credentials:
  usernames:
    carlos_ochoa:
      email: "carlosj.ochoa@correo.policia.gov.co"
      name: "cjop1"
      password: "$2b$12$XWQ8GMtR4y2kDBrw8Aix0eeb.TyTxeYsiThyYwbRyWEC5Bd9/6qdy"
cookie:
  expiry_days: 120
  key: "dignidad_del_vencido"
  name: "sipqr2s_auth_cookie"
```

#### Para crear un nuevo usuario o cambiar una clave:
1. Generar la clave cifrada en PowerShell:
   ```powershell
   python -c "import streamlit_authenticator as stauth; print(stauth.Hasher(['Clave123']).generate()[0])"
   ```
2. Copie la cadena resultante (`$2b$12$...`) y péguela en el atributo `password` del archivo `config.yaml`.
3. Suba el cambio al repositorio Git:
   ```powershell
   git add config.yaml
   git commit -m "Actualizar usuario en config.yaml"
   git push origin main
   ```

---

### 3.3 Mantenimiento y Optimización de PostgreSQL en Supabase
Ejecute periódicamente estas sentencias desde el **SQL Editor** de Supabase para mantener la velocidad de consulta:

```sql
-- Reindexar tablas para mantener el rendimiento de lectura
REINDEX TABLE "TICKETS_SIPQR2S";
REINDEX TABLE "COMPLEMENTOS_TICKETS_SIPQR2S";

-- Limpieza de tuplas muertas y actualización de estadísticas
VACUUM ANALYZE "TICKETS_SIPQR2S";
VACUUM ANALYZE "COMPLEMENTOS_TICKETS_SIPQR2S";
```

---

### 3.4 Bitácora de Solución de Incidentes Técnicos (Troubleshooting Log)

| Incidente / Error | Causa Raíz | Solución Aplicada |
| :--- | :--- | :--- |
| `ERROR 25001: VACUUM cannot run inside a transaction block` | Intentar ejecutar `VACUUM` dentro de un bloque implícito `BEGIN...COMMIT`. | Activar `conn.autocommit = True` en `psycopg2` antes de llamar la sentencia. |
| `ModuleNotFoundError: No module named 'dotenv'` | Ausencia de la librería `python-dotenv` en el servidor cloud. | Añadir `python-dotenv` al archivo `requirements.txt` y redesplegar. |
| Incompatibilidad en Login (`TypeError / AttributeError`) | Cambio de métodos en versiones recientes de `streamlit-authenticator`. | Fijar estrictamente la versión `streamlit-authenticator==0.2.3` en `requirements.txt`. |
| Bloqueo por codificación de caracteres (`№`, tildes, `–`) | Caracteres no ASCII en archivos creados en Windows. | Función de sanitización en `TICKETS_SIPQR2S.py` con codificación UTF-8 explícita. |
| Reinicio de pestaña activa al filtrar | Re-renderizado por actualización de estado en Streamlit. | Control de navegación persistente mediante `st.session_state["active_tab"]`. |

---
**Fin de la Documentación Oficial.**  
*Dirección de Sanidad de la Policía Nacional — República de Colombia.*