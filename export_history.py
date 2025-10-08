import sqlite3
import csv
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from datetime import datetime
import os

def export_to_csv():
    """Экспорт в CSV файл"""
    print("📄 Экспорт в CSV...")
    
    conn = sqlite3.connect('chat_history.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT u.user_id, u.first_name, u.username, 
               cs.session_id, cs.topic, cs.started_at,
               m.role, m.content, m.timestamp
        FROM messages m
        JOIN users u ON m.user_id = u.user_id
        JOIN chat_sessions cs ON m.session_id = cs.session_id
        ORDER BY m.timestamp
    ''')
    
    data = cursor.fetchall()
    
    if not data:
        print("❌ Нет данных для экспорта")
        conn.close()
        return None
    
    filename = f"chat_history_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    with open(filename, 'w', newline='', encoding='utf-8-sig') as f:  # utf-8-sig для Excel
        writer = csv.writer(f)
        writer.writerow(['User ID', 'Имя', 'Username', 'Session ID', 'Тема', 
                        'Начало сессии', 'Роль', 'Сообщение', 'Время'])
        writer.writerows(data)
    
    conn.close()
    print(f"✅ CSV файл создан: {filename}")
    print(f"📊 Экспортировано записей: {len(data)}")
    return filename


def export_to_excel():
    """Экспорт в Excel файл с форматированием"""
    print("📊 Экспорт в Excel...")
    
    conn = sqlite3.connect('chat_history.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT u.user_id, u.first_name, u.username, 
               cs.session_id, cs.topic, cs.started_at,
               m.role, m.content, m.timestamp
        FROM messages m
        JOIN users u ON m.user_id = u.user_id
        JOIN chat_sessions cs ON m.session_id = cs.session_id
        ORDER BY m.timestamp
    ''')
    
    data = cursor.fetchall()
    
    if not data:
        print("❌ Нет данных для экспорта")
        conn.close()
        return None
    
    # Создаем Excel файл
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "История чата"
    
    # Заголовки
    headers = ['User ID', 'Имя', 'Username', 'Session ID', 'Тема', 
               'Начало сессии', 'Роль', 'Сообщение', 'Время']
    
    # Стиль заголовков
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=12)
    
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center')
    
    # Данные
    for row_idx, row_data in enumerate(data, 2):
        for col_idx, value in enumerate(row_data, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            
            # Цвет для роли
            if col_idx == 7:  # Колонка "Роль"
                if value == "user":
                    cell.fill = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
                else:
                    cell.fill = PatternFill(start_color="D6EAF8", end_color="D6EAF8", fill_type="solid")
            
            # Перенос текста для длинных сообщений
            if col_idx == 8:  # Колонка "Сообщение"
                cell.alignment = Alignment(wrap_text=True, vertical='top')
    
    # Автоматическая ширина колонок
    column_widths = [12, 20, 15, 12, 30, 20, 12, 60, 20]
    for i, width in enumerate(column_widths, 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = width
    
    # Заморозить первую строку
    ws.freeze_panes = 'A2'
    
    filename = f"chat_history_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    wb.save(filename)
    
    conn.close()
    print(f"✅ Excel файл создан: {filename}")
    print(f"📊 Экспортировано записей: {len(data)}")
    return filename


def export_by_user(user_id):
    """Экспорт истории конкретного пользователя"""
    print(f"👤 Экспорт истории пользователя {user_id}...")
    
    conn = sqlite3.connect('chat_history.db')
    cursor = conn.cursor()
    
    # Проверяем существование пользователя
    cursor.execute('SELECT first_name FROM users WHERE user_id = ?', (user_id,))
    user = cursor.fetchone()
    
    if not user:
        print(f"❌ Пользователь {user_id} не найден")
        conn.close()
        return None
    
    cursor.execute('''
        SELECT cs.session_id, cs.topic, cs.started_at,
               m.role, m.content, m.timestamp
        FROM messages m
        JOIN chat_sessions cs ON m.session_id = cs.session_id
        WHERE m.user_id = ?
        ORDER BY m.timestamp
    ''', (user_id,))
    
    data = cursor.fetchall()
    
    if not data:
        print("❌ Нет данных для этого пользователя")
        conn.close()
        return None
    
    filename = f"user_{user_id}_{user[0]}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"История {user[0]}"
    
    # Заголовки
    headers = ['Session ID', 'Тема', 'Начало сессии', 'Роль', 'Сообщение', 'Время']
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=12)
    
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center')
    
    # Данные
    for row_idx, row_data in enumerate(data, 2):
        for col_idx, value in enumerate(row_data, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            
            if col_idx == 4:  # Роль
                if value == "user":
                    cell.fill = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
                else:
                    cell.fill = PatternFill(start_color="D6EAF8", end_color="D6EAF8", fill_type="solid")
            
            if col_idx == 5:  # Сообщение
                cell.alignment = Alignment(wrap_text=True, vertical='top')
    
    # Ширина колонок
    column_widths = [12, 30, 20, 12, 60, 20]
    for i, width in enumerate(column_widths, 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = width
    
    ws.freeze_panes = 'A2'
    wb.save(filename)
    
    conn.close()
    print(f"✅ Excel файл создан: {filename}")
    print(f"📊 Экспортировано записей: {len(data)}")
    return filename


def export_statistics():
    """Экспорт статистики в Excel"""
    print("📈 Создание статистики...")
    
    conn = sqlite3.connect('chat_history.db')
    cursor = conn.cursor()
    
    wb = openpyxl.Workbook()
    
    # Лист 1: Общая статистика
    ws1 = wb.active
    ws1.title = "Общая статистика"
    
    cursor.execute('SELECT COUNT(*) FROM users')
    users_count = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM chat_sessions')
    sessions_count = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM messages')
    messages_count = cursor.fetchone()[0]
    
    stats_data = [
        ['Метрика', 'Значение'],
        ['Всего пользователей', users_count],
        ['Всего сессий', sessions_count],
        ['Всего сообщений', messages_count],
        ['Среднее сообщений на пользователя', round(messages_count / users_count if users_count > 0 else 0, 2)],
        ['Среднее сообщений на сессию', round(messages_count / sessions_count if sessions_count > 0 else 0, 2)]
    ]
    
    for row_idx, row in enumerate(stats_data, 1):
        for col_idx, value in enumerate(row, 1):
            cell = ws1.cell(row=row_idx, column=col_idx, value=value)
            if row_idx == 1:
                cell.font = Font(bold=True, size=12)
                cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
                cell.font = Font(bold=True, color="FFFFFF", size=12)
    
    ws1.column_dimensions['A'].width = 35
    ws1.column_dimensions['B'].width = 15
    
    # Лист 2: Топ пользователей
    ws2 = wb.create_sheet("Топ пользователей")
    
    cursor.execute('''
        SELECT u.user_id, u.first_name, u.username, 
               COUNT(m.message_id) as msg_count,
               COUNT(DISTINCT cs.session_id) as sessions_count
        FROM users u
        LEFT JOIN messages m ON u.user_id = m.user_id
        LEFT JOIN chat_sessions cs ON u.user_id = cs.user_id
        GROUP BY u.user_id
        ORDER BY msg_count DESC
        LIMIT 20
    ''')
    
    top_users = cursor.fetchall()
    
    headers = ['User ID', 'Имя', 'Username', 'Сообщений', 'Сессий']
    for col, header in enumerate(headers, 1):
        cell = ws2.cell(row=1, column=col, value=header)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    
    for row_idx, row_data in enumerate(top_users, 2):
        for col_idx, value in enumerate(row_data, 1):
            ws2.cell(row=row_idx, column=col_idx, value=value)
    
    ws2.column_dimensions['A'].width = 15
    ws2.column_dimensions['B'].width = 20
    ws2.column_dimensions['C'].width = 20
    ws2.column_dimensions['D'].width = 12
    ws2.column_dimensions['E'].width = 12
    
    # Лист 3: Популярные темы
    ws3 = wb.create_sheet("Популярные темы")
    
    cursor.execute('''
        SELECT topic, COUNT(*) as count
        FROM chat_sessions
        WHERE topic IS NOT NULL
        GROUP BY topic
        ORDER BY count DESC
        LIMIT 20
    ''')
    
    topics = cursor.fetchall()
    
    headers = ['Тема', 'Количество сессий']
    for col, header in enumerate(headers, 1):
        cell = ws3.cell(row=1, column=col, value=header)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    
    for row_idx, row_data in enumerate(topics, 2):
        for col_idx, value in enumerate(row_data, 1):
            ws3.cell(row=row_idx, column=col_idx, value=value)
    
    ws3.column_dimensions['A'].width = 40
    ws3.column_dimensions['B'].width = 20
    
    filename = f"statistics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    wb.save(filename)
    
    conn.close()
    print(f"✅ Статистика создана: {filename}")
    return filename


def main():
    """Главное меню экспорта"""
    print("\n" + "="*60)
    print("📊 ЭКСПОРТ ИСТОРИИ ЧАТА")
    print("="*60)
    
    while True:
        print("\nВыберите действие:")
        print("1. Экспорт всей истории в CSV")
        print("2. Экспорт всей истории в Excel")
        print("3. Экспорт истории конкретного пользователя")
        print("4. Экспорт статистики")
        print("0. Выход")
        
        choice = input("\nВаш выбор: ").strip()
        
        if choice == "1":
            export_to_csv()
        elif choice == "2":
            export_to_excel()
        elif choice == "3":
            user_id = input("Введите User ID: ").strip()
            if user_id.isdigit():
                export_by_user(int(user_id))
            else:
                print("❌ Неверный формат User ID")
        elif choice == "4":
            export_statistics()
        elif choice == "0":
            print("👋 До свидания!")
            break
        else:
            print("❌ Неверный выбор!")


if __name__ == "__main__":
    # Проверка наличия базы данных
    if not os.path.exists('chat_history.db'):
        print("❌ Файл chat_history.db не найден!")
        print("Убедитесь, что бот уже запускался и создал базу данных.")
    else:
        main()
        