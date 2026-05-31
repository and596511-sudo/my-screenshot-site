import sqlite3
import streamlit as st
from datetime import datetime
import os

# Создаем папку для хранения скриншотов, если её нет
os.makedirs("uploads", exist_ok=True)

# Инициализация базы данных
def init_db():
    conn = sqlite3.connect("site_data.db")
    c = conn.cursor()
    # Таблица пользователей
    c.execute('''CREATE TABLE IF NOT EXISTS users 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password TEXT)''')
    # Таблица сессий
    c.execute('''CREATE TABLE IF NOT EXISTS sessions 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, is_active INTEGER)''')
    # Таблица скриншотов
    c.execute('''CREATE TABLE IF NOT EXISTS screenshots 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, session_id INTEGER, file_path TEXT, timestamp TEXT)''')
    conn.commit()
    conn.close()

init_db()

# Вспомогательные функции для работы с БД
def db_query(query, params=(), fetchone=False, fetchall=False, commit=False):
    conn = sqlite3.connect("site_data.db")
    c = conn.cursor()
    c.execute(query, params)
    res = None
    if fetchone: res = c.fetchone()
    elif fetchall: res = c.fetchall()
    if commit: conn.commit()
    conn.close()
    return res

# --- ИНТЕРФЕЙС СТРИМЛИТ ---
st.title("📸 Сбор скриншотов по сессиям")

# Инициализация сессии авторизации в браузере
if "user_id" not in st.session_state:
    st.session_state.user_id = None
    st.session_state.username = None

# БЛОК 1: Авторизация и Регистрация
if not st.session_state.user_id:
    menu = ["Вход", "Регистрация"]
    choice = st.sidebar.selectbox("Меню", menu)
    
    username = st.sidebar.text_input("Логин")
    password = st.sidebar.text_input("Пароль", type="password")
    
    if choice == "Регистрация":
        if st.sidebar.button("Создать аккаунт"):
            try:
                db_query("INSERT INTO users (username, password) VALUES (?, ?)", (username, password), commit=True)
                st.sidebar.success("Аккаунт создан! Теперь войдите.")
            except:
                st.sidebar.error("Этот логин уже занят.")
                
    elif choice == "Вход":
        if st.sidebar.button("Войти"):
            user = db_query("SELECT id, username FROM users WHERE username=? AND password=?", (username, password), fetchone=True)
            if user:
                st.session_state.user_id = user[0]
                st.session_state.username = user[1]
                st.rerun()
            else:
                st.sidebar.error("Неверный логин или пароль.")
else:
    st.sidebar.write(f"Вы вошли как: **{st.session_state.username}**")
    if st.sidebar.button("Выйти"):
        st.session_state.user_id = None
        st.session_state.username = None
        st.rerun()

# БЛОК 2: Управление сессиями (Админка/Управление)
st.subheader("⚙️ Управление сессиями")
active_session = db_query("SELECT id, name FROM sessions WHERE is_active = 1", fetchone=True)

if active_session:
    st.info(f"Текущая активная сессия: **{active_session[1]}** (ID: {active_session[0]})")
    if st.button("🔴 Закрыть текущую сессию"):
        db_query("UPDATE sessions SET is_active = 0 WHERE id = ?", (active_session[0],), commit=True)
        st.success("Сессия закрыта!")
        st.rerun()
else:
    st.warning("Сейчас нет активных сессий. Создайте новую, чтобы принимать скриншоты.")
    new_session_name = st.text_input("Название новой сессии (например, 'Урок 1' или 'Встреча маркетологов')")
    if st.button("🟢 Открыть сессию"):
        if new_session_name:
            db_query("INSERT INTO sessions (name, is_active) VALUES (?, 1)", (new_session_name,), commit=True)
            st.success("Сессия открыта!")
            st.rerun()

# БЛОК 3: Загрузка скриншота пользователем
if st.session_state.user_id and active_session:
    st.subheader("📤 Загрузить свой скриншот")
    uploaded_file = st.file_uploader("Выберите файл изображения", type=["png", "jpg", "jpeg"])
    
    if uploaded_file is not None:
        if st.button("Сохранить скриншот в сессию"):
            # Формируем уникальное имя файла
            file_ext = uploaded_file.name.split(".")[-1]
            file_name = f"sub_{st.session_state.user_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}.{file_ext}"
            file_path = os.path.join("uploads", file_name)
            
            # Сохраняем файл на диск
            with open(file_path, "wb") as f:
                f.write(uploaded_file.getbuffer())
                
            # Записываем в БД связку: Юзер + Активная сессия + Ссылка на файл
            db_query("""INSERT INTO screenshots (user_id, session_id, file_path, timestamp) 
                        VALUES (?, ?, ?, ?)""", 
                     (st.session_state.user_id, active_session[0], file_path, datetime.now().strftime("%H:%M:%S")), 
                     commit=True)
            
            st.success("Скриншот успешно добавлен в общую сессию!")
            st.rerun()
elif not st.session_state.user_id:
    st.info("👉 Пожалуйста, авторизуйтесь через боковое меню, чтобы загружать скриншоты.")

# БЛОК 4: Просмотр результатов текущей сессии (Суммирование)
if active_session:
    st.subheader("📊 Скриншоты участников в этой сессии")
    
    # Собираем скриншоты разных людей для текущей сессии
    images = db_query("""SELECT screenshots.file_path, users.username, screenshots.timestamp 
                         FROM screenshots 
                         JOIN users ON screenshots.user_id = users.id 
                         WHERE screenshots.session_id = ?""", (active_session[0],), fetchall=True)
    
    if images:
        # Выводим сеткой
        cols = st.columns(3)
        for idx, img_data in enumerate(images):
            path, user, time = img_data
            with cols[idx % 3]:
                st.image(path, caption=f"От: {user} в {time}", use_container_width=True)
    else:
        st.text("В этой сессии еще никто не загрузил скриншоты.")
