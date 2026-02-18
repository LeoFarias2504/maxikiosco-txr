import streamlit as st
import pandas as pd
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from datetime import datetime, timedelta, date

# --- 1. CONFIGURACIÓN ---
st.set_page_config(page_title="MAXIKIOSCO TXR", layout="wide", page_icon="🍬")

# --- 2. CONEXIÓN A GOOGLE SHEETS ---
SCOPE = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]

def get_connection():
    try:
        if "gcp_service_account" in st.secrets:
            creds_dict = dict(st.secrets["gcp_service_account"])
            if "private_key" in creds_dict:
                creds_dict["private_key"] = creds_dict["private_key"].replace("\\n", "\n")
            creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, SCOPE)
        else:
            creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", SCOPE)
        client = gspread.authorize(creds)
        # IMPORTANTE: Asegúrate de que la hoja se llame "Base_Datos_TXR" o cambia este nombre
        return client.open("Base_Datos_TXR").sheet1 
    except Exception as e:
        st.error(f"Error de conexión: {e}")
        st.stop()

# --- 3. FUNCIONES DE DATOS ---
def load_data():
    sheet = get_connection()
    data = sheet.get_all_records()
    
    if not data:
        return pd.DataFrame(columns=[
            "Fecha", "Venta_Efectivo", "Venta_MP", "Total_Ventas", 
            "Margen_Porc", "Costo_Mercaderia", "Ganancia_Bruta", 
            "Gastos_Fijos", "Horas_Trabajadas", "Valor_Hora", "Total_Sueldos",
            "Ganancia_Neta", "Notas"
        ])
    
    df = pd.DataFrame(data)
    
    if 'Fecha' in df.columns:
        df['Fecha'] = pd.to_datetime(df['Fecha'])
        
    cols_numericas = ['Total_Ventas', 'Ganancia_Neta', 'Total_Sueldos', 
                      'Gastos_Fijos', 'Valor_Hora', 'Margen_Porc', 
                      'Costo_Mercaderia', 'Venta_Efectivo', 'Venta_MP']
    
    for col in cols_numericas:
        if col in df.columns:
            df[col] = df[col].astype(str).str.replace(r'[$,]', '', regex=True)
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
    
    return df.sort_values(by="Fecha", ascending=False).reset_index(drop=True)

def save_new_record(record_dict):
    sheet = get_connection()
    try:
        headers = sheet.row_values(1)
        if not headers:
            headers = list(record_dict.keys())
            sheet.append_row(headers)
    except:
        pass

    orden_cols = [
        "Fecha", "Venta_Efectivo", "Venta_MP", "Total_Ventas", 
        "Margen_Porc", "Costo_Mercaderia", "Ganancia_Bruta", 
        "Gastos_Fijos", "Horas_Trabajadas", "Valor_Hora", "Total_Sueldos",
        "Ganancia_Neta", "Notas"
    ]

    fila_a_subir = []
    for col in orden_cols:
        val = record_dict.get(col, "")
        if isinstance(val, (datetime, date, pd.Timestamp)):
            val = val.strftime('%Y-%m-%d')
        fila_a_subir.append(val)
        
    sheet.append_row(fila_a_subir)

def delete_record_by_date(fecha_a_borrar):
    sheet = get_connection()
    fecha_str = fecha_a_borrar.strftime('%Y-%m-%d')
    try:
        cell = sheet.find(fecha_str)
        sheet.delete_rows(cell.row)
    except gspread.exceptions.CellNotFound:
        st.warning("No se encontró la fila.")

def recalculate_all_history():
    sheet = get_connection()
    data = sheet.get_all_records()
    if not data: return

    df = pd.DataFrame(data)
    updated_rows = []
    
    headers = [
        "Fecha", "Venta_Efectivo", "Venta_MP", "Total_Ventas", 
        "Margen_Porc", "Costo_Mercaderia", "Ganancia_Bruta", 
        "Gastos_Fijos", "Horas_Trabajadas", "Valor_Hora", "Total_Sueldos",
        "Ganancia_Neta", "Notas"
    ]
    updated_rows.append(headers)

    for i, row in df.iterrows():
        def clean_float(val):
            return float(str(val).replace('$','').replace(',','')) if val else 0.0

        total_ventas = clean_float(row.get('Total_Ventas', 0))
        margen_porc = clean_float(row.get('Margen_Porc', 40)) # Default Kiosco suele ser menor que libreria
        gastos_fijos = clean_float(row.get('Gastos_Fijos', 0))
        total_sueldos = clean_float(row.get('Total_Sueldos', 0))
        
        # Cálculo simple sin copias
        costo_mercaderia = total_ventas * (1 - (margen_porc / 100))
        ganancia_bruta = total_ventas - costo_mercaderia
        ganancia_neta = ganancia_bruta - gastos_fijos - total_sueldos
        
        new_row = [
            row.get('Fecha'), row.get('Venta_Efectivo'), row.get('Venta_MP'),
            total_ventas, margen_porc, costo_mercaderia, ganancia_bruta,
            gastos_fijos, row.get('Horas_Trabajadas'), row.get('Valor_Hora'),
            total_sueldos, ganancia_neta, row.get('Notas', '')
        ]
        updated_rows.append(new_row)

    sheet.clear()
    sheet.update(updated_rows)

# --- 4. LOGIN ---
def check_password():
    clave_real = "txr2024" # CAMBIAR CONTRASEÑA AQUI
    if "password_correct" not in st.session_state:
        st.session_state.password_correct = False

    if not st.session_state.password_correct:
        st.markdown("<h1 style='text-align: center;'>🍬 Maxikiosco TXR</h1>", unsafe_allow_html=True)
        col1, col2, col3 = st.columns([1,2,1])
        with col2:
            pass_input = st.text_input("Contraseña", type="password")
            if st.button("Ingresar", type="primary"):
                if pass_input == clave_real:
                    st.session_state.password_correct = True
                    st.rerun()
                else:
                    st.error("❌ Contraseña incorrecta")
        return False
    return True

# --- EJECUCIÓN PRINCIPAL ---
if check_password():
    
    with st.spinner('Cargando sistema TXR...'):
        df = load_data()

    # --- VALORES POR DEFECTO KIOSCO ---
    def_margen = 40 # Kioscos suelen tener márgenes del 30-40%
    def_valor_hora = 2000.0
    def_gastos = 0.0

    if not df.empty:
        last_row = df.iloc[0]
        def_margen = int(last_row.get('Margen_Porc', 40))
        def_valor_hora = float(last_row.get('Valor_Hora', 2000.0))
        def_gastos = float(last_row.get('Gastos_Fijos', 0.0))

    # --- SIDEBAR ---
    with st.sidebar:
        st.title("🍬 MAXIKIOSCO TXR")
        st.markdown("---")
        
        with st.form("daily_form", clear_on_submit=True):
            st.subheader("📝 Cierre de Caja")
            fecha = st.date_input("Fecha", datetime.today())
            
            st.markdown("##### 1. Ingresos")
            c1, c2 = st.columns(2)
            venta_efvo = c1.number_input("Efectivo ($)", min_value=0.0, format="%.2f")
            venta_mp = c2.number_input("Mercado Pago / Tarjeta ($)", min_value=0.0, format="%.2f")
            
            st.markdown("##### 2. Gastos Operativos")
            c5, c6 = st.columns(2)
            horas_staff = c5.number_input("Horas Empleado", min_value=0.0, step=0.5)
            valor_hora = c6.number_input("Valor Hora ($)", value=def_valor_hora, format="%.2f")
            gastos_fijos = st.number_input("Gastos Fijos (Luz/Alquiler/Varios)", value=def_gastos, format="%.2f")
            
            st.markdown("##### 3. Configuración")
            margen_input = st.slider("Margen de Ganancia Promedio (%)", 10, 90, def_margen, help="Porcentaje de ganancia sobre el precio de venta.")
            notas = st.text_input("Notas")
            
            submitted = st.form_submit_button("💾 Guardar Cierre")

            if submitted:
                # CÁLCULOS SIMPLIFICADOS
                total_ventas = venta_efvo + venta_mp
                costo_mercaderia = total_ventas * (1 - (margen_input / 100))
                ganancia_bruta = total_ventas - costo_mercaderia
                total_sueldos = horas_staff * valor_hora
                ganancia_neta = ganancia_bruta - gastos_fijos - total_sueldos
                
                new_record = {
                    "Fecha": fecha,
                    "Venta_Efectivo": venta_efvo, "Venta_MP": venta_mp, "Total_Ventas": total_ventas, 
                    "Margen_Porc": margen_input,
                    "Costo_Mercaderia": costo_mercaderia, 
                    "Ganancia_Bruta": ganancia_bruta,
                    "Gastos_Fijos": gastos_fijos, "Horas_Trabajadas": horas_staff, "Valor_Hora": valor_hora, "Total_Sueldos": total_sueldos,
                    "Ganancia_Neta": ganancia_neta, "Notas": notas
                }
                
                with st.spinner("Guardando en la nube..."):
                    save_new_record(new_record)
                
                st.success("¡Cierre guardado!")
                st.rerun()

        st.markdown("---")
        if st.button("🔄 RECALCULAR HISTORIAL"):
            with st.spinner("Actualizando datos..."):
                recalculate_all_history()
            st.success("¡Listo!")
            st.rerun()
        
        st.markdown("---")
        if st.button("🔒 Salir"):
            st.session_state.password_correct = False
            st.rerun()

    # --- DASHBOARD ---
    st.title("📊 CONTROL MAXIKIOSCO TXR")

    if not df.empty:
        # --- FILTROS ---
        filtro_col, periodo_col = st.columns([1, 3])
        with filtro_col:
            opcion_filtro = st.radio("Ver:", ["Hoy", "Semana", "Mes", "Personalizado"])

        df_filtrado = df.copy()
        df_filtrado['Fecha_Solo'] = df_filtrado['Fecha'].dt.date 
        hoy = datetime.today().date()
        titulo_periodo = "Todo"

        with periodo_col:
            st.write("")
            if opcion_filtro == "Hoy":
                df_filtrado = df_filtrado[df_filtrado['Fecha_Solo'] == hoy]
                titulo_periodo = f"HOY ({hoy.strftime('%d/%m')})"
            elif opcion_filtro == "Semana":
                inicio = hoy - timedelta(days=7)
                df_filtrado = df_filtrado[(df_filtrado['Fecha_Solo'] >= inicio) & (df_filtrado['Fecha_Solo'] <= hoy)]
                titulo_periodo = "ÚLTIMOS 7 DÍAS"
            elif opcion_filtro == "Mes":
                inicio = hoy.replace(day=1)
                df_filtrado = df_filtrado[(df_filtrado['Fecha_Solo'] >= inicio) & (df_filtrado['Fecha_Solo'] <= hoy)]
                titulo_periodo = "ESTE MES"
            elif opcion_filtro == "Personalizado":
                c1, c2 = st.columns(2)
                f1 = c1.date_input("Desde:", hoy - timedelta(days=30))
                f2 = c2.date_input("Hasta:", hoy)
                if f1 <= f2:
                    df_filtrado = df_filtrado[(df_filtrado['Fecha_Solo'] >= f1) & (df_filtrado['Fecha_Solo'] <= f2)]
                    titulo_periodo = f"DEL {f1.strftime('%d/%m')} AL {f2.strftime('%d/%m')}"

        st.divider()

        if df_filtrado.empty:
            st.info(f"No hay movimientos en: {titulo_periodo}")
        else:
            # === TARJETA DE GANANCIA ===
            pnl_total = df_filtrado['Ganancia_Neta'].sum()
            ventas_total = df_filtrado['Total_Ventas'].sum()
            porc_utilidad = (pnl_total / ventas_total * 100) if ventas_total > 0 else 0

            st.markdown(f"""
            <div style="background-color: #d1e7dd; border: 1px solid #198754; padding: 20px; border-radius: 10px; text-align: center; margin-bottom: 20px;">
                <h3 style="color: #0f5132; margin:0;">GANANCIA NETA ({titulo_periodo})</h3>
                <h1 style="color: #198754; font-size: 50px; margin:0; font-weight: bold;">${pnl_total:,.0f}</h1>
                <p style="color: #0f5132; margin:0; font-size: 18px;">Rentabilidad Real: <strong>{porc_utilidad:.1f}%</strong></p>
            </div>
            """, unsafe_allow_html=True)

            # === MÉTRICAS ===
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("💰 Ventas Totales", f"${ventas_total:,.0f}")
            col2.metric("📦 Costo Reposición", f"${df_filtrado['Costo_Mercaderia'].sum():,.0f}")
            col3.metric("👷 Sueldos", f"${df_filtrado['Total_Sueldos'].sum():,.0f}")
            col4.metric("💡 Gastos Fijos", f"${df_filtrado['Gastos_Fijos'].sum():,.0f}")

            st.divider()
            
            # === TABLA DETALLADA ===
            st.markdown("### 📋 Movimientos")
            
            h1, h2, h3, h4, h5, h6, h7 = st.columns([1.2, 1.2, 1.2, 1.2, 1.2, 1.2, 0.8])
            h1.markdown("**Fecha**")
            h2.markdown("**Ventas**")
            h3.markdown("**Reposición**")
            h4.markdown("**Sueldos**")
            h5.markdown("**Fijos**")
            h6.markdown("**Neta**")
            h7.markdown("**Borrar**")
            
            st.markdown("---")

            for index, row in df_filtrado.iterrows():
                c1, c2, c3, c4, c5, c6, c7 = st.columns([1.2, 1.2, 1.2, 1.2, 1.2, 1.2, 0.8])
                c1.write(row['Fecha'].strftime('%d/%m'))
                c2.write(f"${row['Total_Ventas']:,.0f}")
                c3.write(f"${row['Costo_Mercaderia']:,.0f}")
                c4.write(f"${row['Total_Sueldos']:,.0f}")
                c5.write(f"${row['Gastos_Fijos']:,.0f}")
                
                color = "green" if row['Ganancia_Neta'] > 0 else "red"
                c6.markdown(f":{color}[**${row['Ganancia_Neta']:,.0f}**]")
                
                key_btn = f"del_{row['Fecha'].strftime('%Y%m%d')}_{index}"
                if c7.button("🗑️", key=key_btn):
                    with st.spinner("Eliminando..."):
                        delete_record_by_date(row['Fecha'])
                    st.success("Eliminado.")
                    st.rerun()

    else:
        st.info("👋 Bienvenido al sistema de Maxikiosco TXR. Carga tu primer cierre de caja a la izquierda.")