import csv
import calendar
import datetime
import sqlite3
from tkcalendar import DateEntry
from tkinter import *
import tkinter.filedialog as fd
import tkinter.messagebox as mb
import tkinter.ttk as ttk

import matplotlib
matplotlib.use('TkAgg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

DB_PATH = "Expense Tracker.db"

# Database setup
connector = sqlite3.connect(DB_PATH)
cursor = connector.cursor()
connector.execute(
    'CREATE TABLE IF NOT EXISTS ExpenseTracker (ID INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL, Date TEXT, Payee TEXT, Description TEXT, Amount REAL, ModeOfPayment TEXT)'
)
connector.commit()

# Global style constants
bg_color = '#f4f7fc'
panel_color = '#ffffff'
accent_color = '#3f72af'
button_color = '#1b4965'
button_fg = '#ffffff'
font_main = ('Segoe UI', 11)
font_bold = ('Segoe UI', 11, 'bold')
font_title = ('Segoe UI', 18, 'bold')

root = Tk()
root.title('Expense Tracker')
root.geometry('1200x620')
root.resizable(True, True)
root.config(bg=bg_color)

style = ttk.Style(root)
style.theme_use('clam')
style.configure('TLabel', background=bg_color, font=font_main)
style.configure('Bold.TLabel', font=font_bold, background=bg_color)
style.configure('Header.TLabel', font=font_title, background=bg_color, foreground=accent_color)
style.configure('TButton', font=font_main, background=button_color, foreground=button_fg, padding=8)
style.map('TButton', background=[('active', '#27496d')])
style.configure('Treeview', rowheight=26, font=('Segoe UI', 10))
style.configure('Treeview.Heading', font=('Segoe UI', 11, 'bold'))

# Variables
desc = StringVar()
amnt = DoubleVar(value=0.0)
payee = StringVar()
MoP = StringVar(value='Cash')
search_var = StringVar(value='')
sort_by_var = StringVar(value='Date')
sort_order_var = StringVar(value='DESC')
report_type_var = StringVar(value='Monthly')
report_year_var = IntVar(value=datetime.datetime.now().year)

# Utility functions

def get_filtered_expenses(query_text='', start_date=None, end_date=None, sort_field='Date', sort_order='DESC'):
    query = 'SELECT * FROM ExpenseTracker'
    clauses = []
    params = []

    if query_text and query_text.strip():
        q = f'%{query_text.strip()}%'
        clauses.append('(Payee LIKE ? OR Description LIKE ? OR ModeOfPayment LIKE ?)')
        params.extend([q, q, q])

    if start_date is not None:
        clauses.append('Date >= ?')
        params.append(start_date.strftime('%Y-%m-%d'))

    if end_date is not None:
        clauses.append('Date <= ?')
        params.append(end_date.strftime('%Y-%m-%d'))

    if clauses:
        query += ' WHERE ' + ' AND '.join(clauses)

    valid_columns = {'ID', 'Date', 'Payee', 'Amount', 'ModeOfPayment'}
    if sort_field not in valid_columns:
        sort_field = 'Date'
    if sort_order not in ('ASC', 'DESC'):
        sort_order = 'DESC'

    query += f' ORDER BY {sort_field} {sort_order}'

    return connector.execute(query, params).fetchall()


def refresh_summary(data):
    total = sum(row[4] for row in data) if data else 0.0
    count = len(data)
    total_label.config(text=f'Total: ₹{total:,.2f}')
    count_label.config(text=f'Expenses: {count}')

    mode_totals = {}
    for row in data:
        mode = row[5] if len(row) >= 6 else 'Unknown'
        mode_totals[mode] = mode_totals.get(mode, 0.0) + (row[4] if len(row) >= 5 else 0.0)

    mode_text = ' | '.join([f'{mode}: ₹{amount:,.2f}' for mode, amount in sorted(mode_totals.items())])
    mode_summary_label.config(text=f'Mode breakdown: {mode_text or "None"}')

    refresh_chart(data)


def get_available_years():
    years = connector.execute("SELECT DISTINCT substr(Date,1,4) FROM ExpenseTracker ORDER BY Date DESC").fetchall()
    parsed = [int(y[0]) for y in years if y[0] and y[0].isdigit()]
    if not parsed:
        parsed = [datetime.datetime.now().year]
    return parsed


def shift_date(entry: DateEntry, months=0, years=0):
    try:
        d = entry.get_date()
        new_year = d.year + years
        new_month = d.month + months

        while new_month > 12:
            new_month -= 12
            new_year += 1
        while new_month < 1:
            new_month += 12
            new_year -= 1

        max_day = calendar.monthrange(new_year, new_month)[1]
        new_day = min(d.day, max_day)
        entry.set_date(datetime.date(new_year, new_month, new_day))
    except Exception:
        pass


def refresh_chart(data):
    chart_mode = report_type_var.get()
    report_year = report_year_var.get()

    for widget in chart_frame.winfo_children():
        widget.destroy()

    # if no data available
    if not data:
        empty = ttk.Label(chart_frame, text='No data for chart yet.', background=panel_color)
        empty.pack(padx=10, pady=10)
        return

    bucket = {}
    if chart_mode == 'Mode':
        for row in data:
            mode = row[5] if len(row) >= 6 else 'Unknown'
            bucket[mode] = bucket.get(mode, 0.0) + (row[4] if len(row) >= 5 else 0.0)
        labels = sorted(bucket.keys())
        values = [bucket[k] for k in labels]
        title = 'Amount by Mode of Payment'
    elif chart_mode == 'Monthly':
        months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
        for row in data:
            try:
                d = datetime.datetime.strptime(row[1], '%Y-%m-%d').date()
            except Exception:
                continue
            if d.year != report_year:
                continue
            m = d.strftime('%b')
            bucket[m] = bucket.get(m, 0.0) + (row[4] if len(row) >= 5 else 0.0)
        labels = months
        values = [bucket.get(m, 0.0) for m in months]
        title = f'Monthly expense report ({report_year})'
    else:  # Yearly
        for row in data:
            try:
                d = datetime.datetime.strptime(row[1], '%Y-%m-%d').date()
            except Exception:
                continue
            y = str(d.year)
            bucket[y] = bucket.get(y, 0.0) + (row[4] if len(row) >= 5 else 0.0)
        labels = sorted(bucket.keys())
        values = [bucket[k] for k in labels]
        title = 'Yearly expense report'

    fig, ax = plt.subplots(figsize=(8, 2.8), dpi=100)
    colors = plt.cm.tab20.colors
    bar_colors = [colors[i % len(colors)] for i in range(len(labels))]
    ax.bar(labels, values, color=bar_colors)
    ax.set_title(title)
    ax.set_ylabel('Amount (₹)')
    ax.tick_params(axis='x', rotation=45)
    ax.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter('₹{x:,.0f}'))
    fig.tight_layout()

    canvas = FigureCanvasTkAgg(fig, master=chart_frame)
    canvas.draw()
    canvas.get_tk_widget().pack(fill=BOTH, expand=True)


def list_all_expenses(*_):
    table.delete(*table.get_children())
    start = filter_from.get_date() if filter_from else None
    end = filter_to.get_date() if filter_to else None
    data = get_filtered_expenses(search_var.get(), start_date=start, end_date=end, sort_field=sort_by_var.get(), sort_order=sort_order_var.get())

    for values in data:
        table.insert('', END, values=values)

    refresh_summary(data)


def export_to_csv():
    start = filter_from.get_date() if filter_from else None
    end = filter_to.get_date() if filter_to else None
    rows = get_filtered_expenses(search_var.get(), start_date=start, end_date=end, sort_field=sort_by_var.get(), sort_order=sort_order_var.get())
    if not rows:
        mb.showinfo('Empty', 'No data to export.')
        return

    path = fd.asksaveasfilename(defaultextension='.csv', filetypes=[('CSV files', '*.csv')], title='Export expenses')
    if not path:
        return

    with open(path, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(['ID', 'Date', 'Payee', 'Description', 'Amount', 'ModeOfPayment'])
        writer.writerows(rows)

    mb.showinfo('Exported', f'Expenses exported to {path}')


def setup_shortcuts():
    root.bind('<Control-n>', lambda e: clear_fields())
    root.bind('<Control-s>', lambda e: add_another_expense())
    root.bind('<Control-r>', lambda e: list_all_expenses())
    root.bind('<Delete>', lambda e: remove_expense())
    root.bind('<F5>', lambda e: list_all_expenses())


def clear_fields():
    today_date = datetime.datetime.now().date()
    desc.set('')
    payee.set('')
    amnt.set(0.0)
    MoP.set('Cash')
    date.set_date(today_date)
    table.selection_remove(*table.selection())


def validate_fields():
    if not date.get() or not payee.get().strip() or not desc.get().strip() or not amnt.get() or not MoP.get():
        mb.showerror('Missing values', 'Please complete every field before proceeding.')
        return False
    if amnt.get() <= 0:
        mb.showerror('Invalid amount', 'Amount must be greater than 0.')
        return False
    return True


def add_another_expense():
    if not validate_fields():
        return
    connector.execute(
        'INSERT INTO ExpenseTracker (Date, Payee, Description, Amount, ModeOfPayment) VALUES (?, ?, ?, ?, ?)',
        (date.get_date().strftime('%Y-%m-%d'), payee.get().strip(), desc.get().strip(), amnt.get(), MoP.get())
    )
    connector.commit()
    list_all_expenses()
    clear_fields()
    mb.showinfo('Added', 'Expense added successfully.')


def view_expense_details():
    selected_items = table.selection()
    if not selected_items:
        mb.showwarning('Select a row', 'Please choose an expense from the table.')
        return

    values = table.item(selected_items[0])['values']
    if not values or len(values) < 6:
        mb.showerror('Invalid selection', 'Selected row does not contain expected expense values.')
        return

    try:
        date.set_date(datetime.datetime.strptime(values[1], '%Y-%m-%d').date())
    except Exception:
        date.set_date(datetime.datetime.now().date())
    payee.set(values[2])
    desc.set(values[3])
    amnt.set(values[4])
    MoP.set(values[5])


def remove_expense():
    # Use selected rows or fallback to focus
    selected_items = list(table.selection())
    if not selected_items:
        focus_item = table.focus()
        if focus_item:
            selected_items = [focus_item]
            table.selection_set(focus_item)

    if not selected_items:
        mb.showwarning('Nothing selected', 'Select one or more rows to delete.')
        return

    expense_text = []
    ids = []
    for item in selected_items:
        if not item:
            continue
        values = table.item(item).get('values', [])
        if not values or len(values) < 6:
            continue
        ids.append(values[0])
        expense_text.append(f'{values[2]}: ₹{values[4]:,.2f}')

    if not ids:
        mb.showwarning('No valid row', 'Selected row is invalid.')
        return

    if mb.askyesno('Confirm delete', 'Delete selected expenses:\n' + '\n'.join(expense_text)):
        connector.executemany('DELETE FROM ExpenseTracker WHERE ID=?', [(i,) for i in ids])
        connector.commit()
        list_all_expenses()


def remove_all_expenses():
    if mb.askyesno('Delete everything', 'Delete all expenses from database?'):
        connector.execute('DELETE FROM ExpenseTracker')
        connector.commit()
        list_all_expenses()
        clear_fields()


def edit_expense():
    if not table.selection():
        mb.showwarning('Select row', 'Please choose a row to edit.')
        return
    if not validate_fields():
        return
    values = table.item(table.focus())['values']
    connector.execute(
        'UPDATE ExpenseTracker SET Date=?, Payee=?, Description=?, Amount=?, ModeOfPayment=? WHERE ID=?',
        (date.get_date().strftime('%Y-%m-%d'), payee.get().strip(), desc.get().strip(), amnt.get(), MoP.get(), values[0])
    )
    connector.commit()
    list_all_expenses()
    clear_fields()
    mb.showinfo('Updated', 'Expense updated.')


def selected_expense_to_words():
    if not table.selection():
        mb.showwarning('Select row', 'Please choose a row first.')
        return
    values = table.item(table.focus())['values']
    text = f'You paid ₹{values[4]:,.2f} to {values[2]} for {values[3]} on {values[1]} via {values[5]}.'
    mb.showinfo('Expense sentence', text)


def expense_to_words_before_adding():
    if not validate_fields():
        return
    text = f'You will pay ₹{amnt.get():,.2f} to {payee.get()} for {desc.get()} on {date.get_date().strftime("%Y-%m-%d")} via {MoP.get()}.'
    mb.showinfo('Preview expense', text)


def select_all_expenses():
    all_ids = table.get_children()
    if not all_ids:
        mb.showinfo('No rows', 'No expenses to select.')
        return
    table.selection_set(all_ids)
    mb.showinfo('All Selected', f'{len(all_ids)} expenses selected. You can now operate on them.')


def check_all_expenses():
    search_var.set('')
    filter_from.set_date(datetime.date(1970, 1, 1))
    filter_to.set_date(datetime.datetime.now().date())
    sort_by_var.set('Date')
    sort_order_var.set('DESC')
    list_all_expenses()
    mb.showinfo('Checked all', 'All expenses are now displayed and selected.')

# TOP BAR
header_frame = Frame(root, bg=bg_color)
header_frame.pack(fill=X, padx=12, pady=(10, 0))
ttk.Label(header_frame, text='Expense Tracker', style='Header.TLabel').pack(side=LEFT)

search_entry = ttk.Entry(header_frame, textvariable=search_var, width=30, font=font_main)
search_entry.pack(side=RIGHT, padx=(0, 10))
search_entry.bind('<KeyRelease>', list_all_expenses)
ttk.Label(header_frame, text='Search:', style='Bold.TLabel').pack(side=RIGHT, padx=8)

# Filter and controls row
controls_frame = Frame(root, bg=bg_color)
controls_frame.pack(fill=X, padx=12, pady=4)

ttk.Label(controls_frame, text='From:', style='Bold.TLabel').grid(row=0, column=0, sticky=W, padx=4)
filter_from = DateEntry(controls_frame, date=datetime.date(2026, 1, 1), width=12, font=font_main)
filter_from.grid(row=0, column=1, padx=4)

ttk.Button(controls_frame, text='◀', width=2, command=lambda: shift_date(filter_from, months=-1)).grid(row=0, column=2)
ttk.Button(controls_frame, text='▶', width=2, command=lambda: shift_date(filter_from, months=1)).grid(row=0, column=3)

ttk.Label(controls_frame, text='To:', style='Bold.TLabel').grid(row=0, column=4, sticky=W, padx=4)
filter_to = DateEntry(controls_frame, date=datetime.datetime.now().date(), width=12, font=font_main)
filter_to.grid(row=0, column=5, padx=4)

ttk.Button(controls_frame, text='◀', width=2, command=lambda: shift_date(filter_to, months=-1)).grid(row=0, column=6)
ttk.Button(controls_frame, text='▶', width=2, command=lambda: shift_date(filter_to, months=1)).grid(row=0, column=7)

ttk.Label(controls_frame, text='Sort by:', style='Bold.TLabel').grid(row=0, column=8, sticky=W, padx=4)
sort_by = ttk.Combobox(controls_frame, textvariable=sort_by_var, values=['ID', 'Date', 'Payee', 'Amount', 'ModeOfPayment'], state='readonly', width=12, font=font_main)
sort_by.grid(row=0, column=9, padx=4)

ttk.Label(controls_frame, text='Order:', style='Bold.TLabel').grid(row=0, column=10, sticky=W, padx=4)
sort_order = ttk.Combobox(controls_frame, textvariable=sort_order_var, values=['ASC', 'DESC'], state='readonly', width=8, font=font_main)
sort_order.grid(row=0, column=11, padx=4)

apply_btn = ttk.Button(controls_frame, text='Apply', command=list_all_expenses)
apply_btn.grid(row=0, column=12, padx=8)
export_btn = ttk.Button(controls_frame, text='Export CSV', command=lambda: export_to_csv())
export_btn.grid(row=0, column=13, padx=8)
check_all_btn = ttk.Button(controls_frame, text='Check All Expenses', command=check_all_expenses)
check_all_btn.grid(row=0, column=14, padx=8)
select_all_btn = ttk.Button(controls_frame, text='Select All Rows', command=select_all_expenses)
select_all_btn.grid(row=0, column=15, padx=8)

# Main layout
main_frame = Frame(root, bg=bg_color)
main_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)

left_panel = Frame(main_frame, bg=panel_color, bd=1, relief=RIDGE)
left_panel.pack(side=LEFT, fill=Y, expand=False, padx=(0, 10), pady=5)
right_panel = Frame(main_frame, bg=panel_color, bd=1, relief=RIDGE)
right_panel.pack(side=RIGHT, fill=BOTH, expand=True, pady=5)

# Data entry fields
q = {'padx': 10, 'pady': 8}
ttk.Label(left_panel, text='Date:', style='Bold.TLabel', background=panel_color).grid(row=0, column=0, sticky=W, **q)
date = DateEntry(left_panel, date=datetime.datetime.now().date(), font=font_main, width=16)
date.grid(row=0, column=1, **q)

ttk.Label(left_panel, text='Payee:', style='Bold.TLabel', background=panel_color).grid(row=1, column=0, sticky=W, **q)
Entry(left_panel, textvariable=payee, font=font_main, width=25).grid(row=1, column=1, **q)

ttk.Label(left_panel, text='Description:', style='Bold.TLabel', background=panel_color).grid(row=2, column=0, sticky=W, **q)
Entry(left_panel, textvariable=desc, font=font_main, width=25).grid(row=2, column=1, **q)

ttk.Label(left_panel, text='Amount (₹):', style='Bold.TLabel', background=panel_color).grid(row=3, column=0, sticky=W, **q)
Entry(left_panel, textvariable=amnt, font=font_main, width=12).grid(row=3, column=1, **q)

ttk.Label(left_panel, text='Payment mode:', style='Bold.TLabel', background=panel_color).grid(row=4, column=0, sticky=W, **q)
mode_menu = ttk.Combobox(left_panel, textvariable=MoP, values=['Cash', 'Cheque', 'Credit Card', 'Debit Card', 'Paytm', 'Google Pay', 'Razorpay'], state='readonly', width=20, font=font_main)
mode_menu.grid(row=4, column=1, **q)

button_frame = Frame(left_panel, bg=panel_color)
button_frame.grid(row=5, column=0, columnspan=2, pady=10)

for txt, cmd in [
    ('Add', add_another_expense),
    ('Edit', edit_expense),
    ('Clear', clear_fields),
    ('Delete', remove_expense),
    ('Delete All', remove_all_expenses)
]:
    ttk.Button(button_frame, text=txt, command=cmd).pack(fill=X, pady=3)

ttk.Button(left_panel, text='Selected to words', command=selected_expense_to_words).grid(row=6, column=0, columnspan=2, pady=5, padx=10, sticky=EW)
ttk.Button(left_panel, text='Preview sentence', command=expense_to_words_before_adding).grid(row=7, column=0, columnspan=2, pady=5, padx=10, sticky=EW)

# Summary bars
summary_frame = Frame(right_panel, bg=panel_color)
summary_frame.pack(fill=X, padx=10, pady=10)

count_label = ttk.Label(summary_frame, text='Expenses: 0', style='Bold.TLabel', background=panel_color, foreground=accent_color)
count_label.pack(side=LEFT, padx=6)

total_label = ttk.Label(summary_frame, text='Total: ₹0.00', style='Bold.TLabel', background=panel_color, foreground=accent_color)
total_label.pack(side=LEFT, padx=6)

mode_summary_label = ttk.Label(summary_frame, text='Mode breakdown: None', style='Bold.TLabel', background=panel_color)
mode_summary_label.pack(side=LEFT, padx=18)

# Chart controls
chart_controls = Frame(right_panel, bg=panel_color)
chart_controls.pack(fill=X, padx=10, pady=(0, 8))

ttk.Label(chart_controls, text='Chart type:', style='Bold.TLabel', background=panel_color).pack(side=LEFT, padx=4)
chart_type = ttk.Combobox(chart_controls, textvariable=report_type_var, values=['Mode', 'Monthly', 'Yearly'], state='readonly', width=10, font=font_main)
chart_type.pack(side=LEFT, padx=4)
chart_type.bind('<<ComboboxSelected>>', lambda e: refresh_chart(get_filtered_expenses(search_var.get(), filter_from.get_date() if filter_from else None, filter_to.get_date() if filter_to else None, sort_by_var.get(), sort_order_var.get())))

# yearly selector
ttk.Label(chart_controls, text='Year:', style='Bold.TLabel', background=panel_color).pack(side=LEFT, padx=4)
report_year_combo = ttk.Combobox(chart_controls, textvariable=report_year_var, values=get_available_years(), state='readonly', width=8, font=font_main)
report_year_combo.pack(side=LEFT, padx=4)

plot_btn = ttk.Button(chart_controls, text='Plot Report', command=lambda: refresh_chart(get_filtered_expenses(search_var.get(), filter_from.get_date() if filter_from else None, filter_to.get_date() if filter_to else None, sort_by_var.get(), sort_order_var.get())))
plot_btn.pack(side=LEFT, padx=8)

# Chart container
chart_frame = Frame(right_panel, bg=panel_color, height=220)
chart_frame.pack(fill=X, padx=10, pady=(0,10))

# Table
tree_container = Frame(right_panel)
tree_container.pack(fill=BOTH, expand=True, padx=10, pady=(0,10))

columns = ('ID', 'Date', 'Payee', 'Description', 'Amount', 'ModeOfPayment')
table = ttk.Treeview(tree_container, columns=columns, show='headings', selectmode='extended', style='Treeview')
for col in columns:
    table.heading(col, text=col.replace('ModeOfPayment', 'Mode of Payment'))
    table.column(col, anchor=CENTER)

# Ensure focus and selection are consistent, so delete works reliably
table.bind('<ButtonRelease-1>', lambda event: table.focus(table.identify_row(event.y)))
table.bind('<<TreeviewSelect>>', lambda e: table.focus(table.selection()[0] if table.selection() else ''))

table.column('ID', width=55, minwidth=55)
table.column('Date', width=90, minwidth=90)
table.column('Payee', width=140)
table.column('Description', width=270)
table.column('Amount', width=100)
table.column('ModeOfPayment', width=140)

vsb = ttk.Scrollbar(tree_container, orient=VERTICAL, command=table.yview)
hbar = ttk.Scrollbar(tree_container, orient=HORIZONTAL, command=table.xview)

table.configure(yscroll=vsb.set, xscroll=hbar.set)

vsb.pack(side=RIGHT, fill=Y)
hbar.pack(side=BOTTOM, fill=X)
table.pack(fill=BOTH, expand=True)

table.bind('<Double-1>', lambda e: view_expense_details())

list_all_expenses()
setup_shortcuts()

# Status bar
status = Label(root, text='Ready', anchor=W, background=bg_color, font=('Segoe UI', 10))
status.pack(fill=X, side=BOTTOM, padx=8, pady=5)

root.protocol('WM_DELETE_WINDOW', lambda: (connector.close(), root.destroy()))
root.mainloop()
