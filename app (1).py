import os
import sqlite3
import hmac
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import quote
import pandas as pd
import streamlit as st

st.set_page_config(page_title='Aahar Food Ordering', page_icon='🍴', layout='wide')
DB = os.getenv('AAHAR_DB', 'aahar.db')
WHATSAPP = os.getenv('AAHAR_WHATSAPP', '')  # country code + number, digits only
ADMIN_PASSWORD = os.getenv('AAHAR_ADMIN_PASSWORD', '')
MENU = [ ('Chicken Biryani', 'Biryani', 149), ('Chicken Roll', 'Rolls', 80), ('Egg Roll', 'Rolls', 50), ('Chicken Fried Rice', 'Chinese', 120), ('Chicken Chowmein', 'Chinese', 110), ('Fish Thali', 'Thali', 130), ('Veg Thali', 'Thali', 90), ('Egg Curry Rice', 'Thali', 100)]
PRICES = {name: price for name, category, price in MENU}

def connect():
    return sqlite3.connect(DB, timeout=15)

with connect() as conn:
    conn.execute('''CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL,
        customer TEXT NOT NULL, phone TEXT NOT NULL, address TEXT,
        items TEXT NOT NULL, method TEXT NOT NULL, total INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'Pending')''')

with connect() as conn:
    if 'cancel_reason' not in [r[1] for r in conn.execute('PRAGMA table_info(orders)')]:
        conn.execute("ALTER TABLE orders ADD COLUMN cancel_reason TEXT DEFAULT ''")

st.markdown("""<style>
.stApp {background: #fff7e8; color: #542719;}
[data-testid="stSidebar"] {background: #ffe0ac;}
.stApp h1, .stApp h2, .stApp h3 {color:#a52c20;}
.stButton button, .stFormSubmitButton button {background:#b52c20;color:white;border-radius:12px;border:0;}
[data-testid="stMetric"] {background:#ffe3ad;padding:16px;border-radius:14px;}
</style>""", unsafe_allow_html=True)
if 'my_orders' not in st.session_state:
    st.session_state.my_orders = []

if 'cart' not in st.session_state:
    st.session_state.cart = {}
if 'admin' not in st.session_state:
    st.session_state.admin = False

st.markdown('<div style="background:linear-gradient(110deg,#a52c20,#e76a22);padding:28px;border-radius:20px;text-align:center;color:white"><h1 style="color:#ffe19b;margin:0">🍴 AAHAR</h1>Fresh food, homely taste</div>', unsafe_allow_html=True)
st.caption('Fresh food • Homely taste • Kolkata')
page = st.sidebar.radio('Navigation', ['Food Menu', 'Cart & Checkout', 'My Orders', 'Owner Dashboard'])
cart = st.session_state.cart

def add(name):
    cart[name] = cart.get(name, 0) + 1

def remove(name):
    if cart.get(name, 0) > 1:
        cart[name] -= 1
    else:
        cart.pop(name, None)

if page == 'Food Menu':
    category = st.selectbox('Food category', ['All'] + sorted({x[1] for x in MENU}))
    icons = {'Biryani':'🍗','Rolls':'🌯','Chinese':'🍜','Thali':'🍛'}
    visible = [m for m in MENU if category == 'All' or category == m[1]]
    for i in range(0, len(visible), 2):
        for col, (name, cat, price) in zip(st.columns(2), visible[i:i+2]):
            with col:
                with st.container(border=True):
                    st.markdown(f"### {icons[cat]} {name}")
                    st.caption(cat)
                    st.markdown(f"**₹{price}**")
                    st.button('Add to cart +', key='add_'+name, on_click=add, args=(name,))
    st.info(f'Cart: {sum(cart.values())} items | ₹{sum(PRICES[n]*q for n,q in cart.items())}')

elif page == 'Cart & Checkout':
    st.header('Your cart')
    if 'last_order' in st.session_state:
        oid, message = st.session_state.last_order
        st.info(f'Order #{oid} was placed. Open My Orders for current status or cancellation.')
        with connect() as conn:
            current = conn.execute('SELECT status FROM orders WHERE id=?', (oid,)).fetchone()
        if WHATSAPP.isdigit() and current and current[0] in ('Pending','Confirmed'):
            st.link_button('Share order on WhatsApp', f'https://wa.me/{WHATSAPP}?text={quote(message)}')
    if not cart:
        st.info('Your cart is empty. Choose food from the menu.')
    else:
        for name, qty in list(cart.items()):
            a,b,c = st.columns([4,1,1])
            a.write(f'{name} × {qty} — ₹{PRICES[name]*qty}')
            b.button('+', key='plus_'+name, on_click=add, args=(name,))
            c.button('−', key='minus_'+name, on_click=remove, args=(name,))
        st.button('Clear entire cart', on_click=cart.clear)
        subtotal = sum(PRICES[n]*q for n,q in cart.items())
        method = st.radio('Order type', ['Home delivery', 'Pickup'])
        fee = 30 if method == 'Home delivery' else 0
        total = subtotal + fee
        st.write(f'Food ₹{subtotal} + Delivery ₹{fee}')
        st.subheader(f'Total: ₹{total}')
        with st.form('checkout'):
            customer = st.text_input('Customer name')
            phone = st.text_input('10-digit mobile number')
            address = st.text_area('Delivery address') if method == 'Home delivery' else ''
            st.caption('Payment: Cash on delivery / pickup. Delivery subject to confirmation.')
            submit = st.form_submit_button('Place order')
        if submit:
            if not customer.strip() or len(phone.strip()) != 10 or not phone.strip().isascii() or not phone.strip().isdigit() or (method == 'Home delivery' and not address.strip()):
                st.error('Enter a valid name, mobile number and delivery address if required.')
            else:
                items = ', '.join(f'{n} x {q}' for n,q in cart.items())
                now = datetime.now(ZoneInfo('Asia/Kolkata')).isoformat(timespec='seconds')
                with connect() as conn:
                    cursor = conn.execute('INSERT INTO orders (created_at, customer, phone, address, items, method, total) VALUES (?, ?, ?, ?, ?, ?, ?)', (now, customer.strip(), phone.strip(), address.strip(), items, method, total))
                    oid = cursor.lastrowid
                message = f'Aahar order #{oid}\n{items}\nTotal: Rs {total}\n{method}\nName: {customer}\nPhone: {phone}\nAddress: {address}'
                st.session_state.last_order = (oid, message)
                st.session_state.my_orders.append(oid)
                cart.clear()
                st.rerun()

elif page == 'My Orders':
    st.header('📦 My Orders')
    st.caption('Orders placed in this browser session. Keep this session open.')
    st.button('Refresh order status')
    for oid in reversed(st.session_state.my_orders):
        with connect() as conn:
            order = conn.execute('SELECT items,total,status,cancel_reason FROM orders WHERE id=?', (oid,)).fetchone()
        if not order:
            continue
        items,total,status,reason = order
        with st.container(border=True):
            st.subheader(f'Order #{oid} — ₹{total}')
            st.write(items)
            if status == 'Cancelled':
                st.error(f'Cancelled: {reason or "Cancelled by restaurant"}')
            elif status == 'Completed':
                st.success(status)
            elif status == 'Pending':
                st.warning(status)
            else:
                st.info(status)
            if status in ('Pending','Confirmed'):
                with st.form(f'cancel_{oid}'):
                    why = st.selectbox('Cancellation reason', ['Ordered by mistake','Changed my mind','Incorrect delivery address','Other reason'])
                    confirm = st.checkbox('I confirm cancellation')
                    cancel = st.form_submit_button('Cancel order')
                if cancel and confirm:
                    with connect() as conn:
                        changed = conn.execute("UPDATE orders SET status='Cancelled', cancel_reason=? WHERE id=? AND status IN ('Pending','Confirmed')", (why,oid)).rowcount
                    if changed:
                        st.rerun()
                    else:
                        st.warning('Order status changed. Refresh before trying again.')
                elif cancel:
                    st.warning('Please confirm cancellation.')
            elif status not in ('Cancelled','Completed'):
                st.caption('Preparation or delivery has started. Contact the restaurant to request cancellation.')
    if not st.session_state.my_orders:
        st.info('No orders placed in this session.')

else:
    st.header('Restaurant owner dashboard')
    if not ADMIN_PASSWORD:
        st.warning('Set AAHAR_ADMIN_PASSWORD before enabling the owner dashboard.')
        st.stop()
    if not st.session_state.admin:
        with st.form('login'):
            password = st.text_input('Owner password', type='password')
            login = st.form_submit_button('Login')
        if login:
            if hmac.compare_digest(password.encode(), ADMIN_PASSWORD.encode()):
                st.session_state.admin = True
                st.rerun()
            else:
                st.error('Incorrect password')
        st.stop()
    if st.button('Logout'):
        st.session_state.admin = False
        st.rerun()
    with connect() as conn:
        df = pd.read_sql_query('SELECT * FROM orders ORDER BY id DESC', conn)
    today = datetime.now(ZoneInfo('Asia/Kolkata')).date().isoformat()
    daily = df[df.created_at.str.startswith(today)] if not df.empty else df
    completed = daily[daily.status == 'Completed']
    a,b,c,d = st.columns(4)
    a.metric('Completed order value today', f'₹{completed.total.sum():,.0f}')
    b.metric('Orders today', len(daily))
    c.metric('Pending orders', int((df.status == 'Pending').sum()))
    d.metric('Cancelled today', int((daily.status == 'Cancelled').sum()))
    st.dataframe(df, hide_index=True)
    if not df.empty:
        oid = st.selectbox('Order ID', df.id.tolist())
        status = st.selectbox('New status', ['Pending', 'Confirmed', 'Preparing', 'Out for delivery', 'Completed', 'Cancelled'])
        if st.button('Update status'):
            with connect() as conn:
                conn.execute("UPDATE orders SET status=?, cancel_reason=CASE WHEN ?='Cancelled' THEN 'Cancelled by restaurant' ELSE cancel_reason END WHERE id=? AND status NOT IN ('Cancelled','Completed')", (status,status,int(oid)))
            st.rerun()
        sales = df[df.status == 'Completed'].copy()
        if not sales.empty:
            sales['date'] = sales.created_at.str[:10]
            st.bar_chart(sales.groupby('date').total.sum())
        export = df.drop(columns=['customer','phone','address'])
        st.download_button('Download sales CSV', export.to_csv(index=False).encode('utf-8'), 'aahar_sales.csv', 'text/csv')
