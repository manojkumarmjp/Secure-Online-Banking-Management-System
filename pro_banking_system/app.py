
from flask import Flask, render_template, request, redirect, session
from flask import Response
import mysql.connector
import sqlite3
from datetime import datetime
import os
from werkzeug.exceptions import BadRequest
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "securebank")

DEFAULT_COUNTRY_CODE = os.getenv("DEFAULT_COUNTRY_CODE", "+91")
HARDCODED_OTP = os.getenv("HARDCODED_OTP", "123456")


@app.errorhandler(BadRequest)
def handle_bad_request(error):
    return (
        "Bad request received. Please refresh the page and submit the form again. "
        f"Details: {error.description}",
        400,
    )

class SQLiteCursor:
    def __init__(self, cursor):
        self.cursor = cursor

    def execute(self, query, params=None):
        query = query.replace("%s", "?")
        return self.cursor.execute(query, params or ())

    def fetchone(self):
        row = self.cursor.fetchone()
        return dict(row) if row else None

    def fetchall(self):
        return [dict(row) for row in self.cursor.fetchall()]


def init_sqlite():
    sqlite_conn = sqlite3.connect("pro_banking_system.db", check_same_thread=False)
    sqlite_conn.row_factory = sqlite3.Row
    sqlite_conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT,
            phone TEXT,
            password TEXT,
            balance DECIMAL(12,2)
        );

        CREATE TABLE IF NOT EXISTS transactions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            type TEXT,
            amount DECIMAL(12,2),
            date DATETIME
        );

        CREATE TABLE IF NOT EXISTS loans(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            amount DECIMAL(12,2),
            status TEXT
        );

        CREATE TABLE IF NOT EXISTS otp_verifications(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            phone TEXT,
            otp TEXT,
            expires_at DATETIME,
            verified INTEGER DEFAULT 0,
            created_at DATETIME
        );
        """
    )
    existing_columns = [
        row["name"] for row in sqlite_conn.execute("PRAGMA table_info(users)").fetchall()
    ]
    if "phone" not in existing_columns:
        sqlite_conn.execute("ALTER TABLE users ADD COLUMN phone TEXT")
        sqlite_conn.commit()
    migrate_sqlite(sqlite_conn)
    return sqlite_conn


def migrate_sqlite(sqlite_conn):
    user_columns = [
        row["name"] for row in sqlite_conn.execute("PRAGMA table_info(users)").fetchall()
    ]
    transaction_columns = [
        row["name"] for row in sqlite_conn.execute("PRAGMA table_info(transactions)").fetchall()
    ]

    user_additions = {
        "pin": "TEXT DEFAULT '1234'",
        "daily_withdrawal_limit": "DECIMAL(12,2) DEFAULT 50000",
        "is_frozen": "INTEGER DEFAULT 0",
        "transaction_password": "TEXT DEFAULT 'txn123'",
        "biometric_enabled": "INTEGER DEFAULT 1",
        "face_enabled": "INTEGER DEFAULT 1",
        "auto_savings_percent": "DECIMAL(5,2) DEFAULT 0",
    }
    transaction_additions = {
        "method": "TEXT DEFAULT 'Cash'",
        "status": "TEXT DEFAULT 'Completed'",
        "scheduled_for": "DATETIME",
        "requires_admin": "INTEGER DEFAULT 0",
        "failure_reason": "TEXT",
        "receipt_id": "TEXT",
        "target_account": "TEXT",
        "security_mode": "TEXT",
        "notification": "TEXT",
        "interest": "DECIMAL(12,2) DEFAULT 0",
        "risk_score": "INTEGER DEFAULT 0",
        "notes": "TEXT",
    }

    for column, definition in user_additions.items():
        if column not in user_columns:
            sqlite_conn.execute(f"ALTER TABLE users ADD COLUMN {column} {definition}")

    for column, definition in transaction_additions.items():
        if column not in transaction_columns:
            sqlite_conn.execute(f"ALTER TABLE transactions ADD COLUMN {column} {definition}")

    sqlite_conn.commit()


try:
    conn = mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "pro_banking_system")
    )
    cursor = conn.cursor(dictionary=True)
    DB_ENGINE = "mysql"
except mysql.connector.Error:
    conn = init_sqlite()
    cursor = SQLiteCursor(conn.cursor())
    DB_ENGINE = "sqlite"


def init_mysql_schema():
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS otp_verifications(
            id INT PRIMARY KEY AUTO_INCREMENT,
            user_id INT,
            phone VARCHAR(20),
            otp VARCHAR(10),
            expires_at DATETIME,
            verified TINYINT DEFAULT 0,
            created_at DATETIME
        )
        """
    )
    cursor.execute("SHOW COLUMNS FROM users LIKE 'phone'")
    if not cursor.fetchone():
        cursor.execute("ALTER TABLE users ADD COLUMN phone VARCHAR(20)")
    for column, definition in {
        "pin": "VARCHAR(20) DEFAULT '1234'",
        "daily_withdrawal_limit": "DECIMAL(12,2) DEFAULT 50000",
        "is_frozen": "TINYINT DEFAULT 0",
        "transaction_password": "VARCHAR(50) DEFAULT 'txn123'",
        "biometric_enabled": "TINYINT DEFAULT 1",
        "face_enabled": "TINYINT DEFAULT 1",
        "auto_savings_percent": "DECIMAL(5,2) DEFAULT 0",
    }.items():
        cursor.execute(f"SHOW COLUMNS FROM users LIKE '{column}'")
        if not cursor.fetchone():
            cursor.execute(f"ALTER TABLE users ADD COLUMN {column} {definition}")

    for column, definition in {
        "method": "VARCHAR(80) DEFAULT 'Cash'",
        "status": "VARCHAR(30) DEFAULT 'Completed'",
        "scheduled_for": "DATETIME",
        "requires_admin": "TINYINT DEFAULT 0",
        "failure_reason": "TEXT",
        "receipt_id": "VARCHAR(80)",
        "target_account": "VARCHAR(100)",
        "security_mode": "VARCHAR(80)",
        "notification": "TEXT",
        "interest": "DECIMAL(12,2) DEFAULT 0",
        "risk_score": "INT DEFAULT 0",
        "notes": "TEXT",
    }.items():
        cursor.execute(f"SHOW COLUMNS FROM transactions LIKE '{column}'")
        if not cursor.fetchone():
            cursor.execute(f"ALTER TABLE transactions ADD COLUMN {column} {definition}")
    conn.commit()


if DB_ENGINE == "mysql":
    init_mysql_schema()


def normalize_phone(phone):
    return "".join(char for char in phone.strip() if char.isdigit() or char == "+")


def to_e164_phone(phone):
    phone = normalize_phone(phone)
    digits = "".join(char for char in phone if char.isdigit())

    if phone.startswith("+") and len(digits) >= 10:
        return phone

    country_digits = "".join(char for char in DEFAULT_COUNTRY_CODE if char.isdigit())
    if digits.startswith(country_digits) and len(digits) > len(country_digits):
        return f"+{digits}"

    if len(digits) == 10:
        return f"{DEFAULT_COUNTRY_CODE}{digits}"

    return phone


def phone_login_candidates(value):
    phone = normalize_phone(value)
    digits = "".join(char for char in phone if char.isdigit())
    candidates = {phone, digits}
    country_digits = "".join(char for char in DEFAULT_COUNTRY_CODE if char.isdigit())

    if country_digits and digits.startswith(country_digits) and len(digits) > len(country_digits):
        candidates.add(digits[len(country_digits):])

    if len(digits) == 10:
        candidates.add(f"{DEFAULT_COUNTRY_CODE}{digits}")

    return [candidate for candidate in candidates if candidate]


def mask_phone(phone):
    if not phone:
        return ""
    return f"{phone[:3]}*****{phone[-2:]}" if len(phone) > 5 else "*****"


def parse_positive_amount(value):
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return None
    return amount if amount > 0 else None


def require_user():
    user_id = session.get('user_id')
    if not user_id:
        return None
    cursor.execute("SELECT * FROM users WHERE id=%s", (user_id,))
    return cursor.fetchone()


def today_withdrawn(user_id):
    cursor.execute(
        """
        SELECT * FROM transactions
        WHERE user_id=%s AND type=%s AND status=%s
        """,
        (user_id, "Withdraw", "Completed")
    )
    total = 0
    today = datetime.now().date()
    for item in cursor.fetchall():
        tx_date = item.get("date")
        if isinstance(tx_date, str):
            tx_date = datetime.fromisoformat(tx_date)
        if tx_date and tx_date.date() == today:
            total += float(item.get("amount") or 0)
    return total


def risk_score(amount, method):
    score = 10
    if amount >= 25000:
        score += 35
    if amount >= 100000:
        score += 35
    if method in ("Cardless ATM", "Bank Transfer", "UPI Cash Withdrawal"):
        score += 15
    return min(score, 100)


def create_transaction(user_id, tx_type, amount, method, status="Completed", **extra):
    receipt_id = extra.get("receipt_id") or f"RCPT-{datetime.now().strftime('%Y%m%d%H%M%S')}-{user_id}"
    notification = extra.get("notification") or f"{tx_type} request of Rs. {amount:.2f} is {status.lower()}."
    cursor.execute(
        """
        INSERT INTO transactions(
            user_id,type,amount,date,method,status,scheduled_for,requires_admin,
            failure_reason,receipt_id,target_account,security_mode,notification,
            interest,risk_score,notes
        )
        VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """,
        (
            user_id,
            tx_type,
            amount,
            datetime.now(),
            method,
            status,
            extra.get("scheduled_for"),
            extra.get("requires_admin", 0),
            extra.get("failure_reason"),
            receipt_id,
            extra.get("target_account"),
            extra.get("security_mode"),
            notification,
            extra.get("interest", 0),
            extra.get("risk_score", risk_score(amount, method)),
            extra.get("notes"),
        )
    )
    conn.commit()
    return receipt_id


def update_balance(user_id, amount, direction):
    operator = "+" if direction == "credit" else "-"
    cursor.execute(
        f"UPDATE users SET balance = balance {operator} %s WHERE id=%s",
        (amount, user_id)
    )
    conn.commit()


def create_otp(user):
    session["pending_user_id"] = user["id"]
    session["pending_phone"] = user["phone"]
    session["otp"] = HARDCODED_OTP
    return True


def verify_latest_otp(user_id, otp):
    return bool(user_id and otp == session.get("otp"))


@app.route('/')
def home():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        phone = to_e164_phone(request.form.get('phone', ''))
        password = request.form.get('password', '')

        if not all([name, email, phone, password]):
            return render_template(
                'register.html',
                error="Name, email, phone number, and password are required."
            ), 400

        candidates = phone_login_candidates(phone)
        while len(candidates) < 4:
            candidates.append("")

        cursor.execute(
            """
            SELECT * FROM users
            WHERE email=%s OR phone=%s OR phone=%s OR phone=%s OR phone=%s
            ORDER BY id DESC
            """,
            (email, candidates[0], candidates[1], candidates[2], candidates[3])
        )
        existing_user = cursor.fetchone()
        if existing_user:
            return render_template(
                'register.html',
                error="This email or phone number is already registered. Please go to login."
            ), 400

        cursor.execute(
            "INSERT INTO users(name,email,phone,password,balance) VALUES(%s,%s,%s,%s,%s)",
            (name, email, phone, password, 0)
        )
        conn.commit()

        return redirect('/login?registered=1')

    return render_template('register.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login?logged_out=1')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identifier = request.form.get('phone', '').strip()

        if not identifier:
            return "Phone number is required", 400

        candidates = phone_login_candidates(identifier)
        while len(candidates) < 4:
            candidates.append("")

        cursor.execute(
            """
            SELECT * FROM users
            WHERE phone=%s
                OR phone=%s
                OR phone=%s
                OR phone=%s
            ORDER BY id DESC
            """,
            (candidates[0], candidates[1], candidates[2], candidates[3])
        )

        user = cursor.fetchone()

        if user:
            if not user.get("phone"):
                return "This account does not have a phone number. Please register again with a phone number.", 400

            session.clear()
            create_otp(user)

            return redirect('/verify_otp')

        return render_template(
            'login.html',
            error="Invalid phone number. Please register first or use your registered phone number."
        ), 400

    message = ""
    if request.args.get("registered"):
        message = "Registration successful. Enter your phone number to receive OTP."
    elif request.args.get("logged_out"):
        message = "You have been logged out successfully."
    return render_template('login.html', message=message)

@app.route('/verify_otp', methods=['GET','POST'])
def verify_otp():
    if request.method == 'POST':
        otp = request.form.get('otp', '').strip()
        user_id = session.get('pending_user_id')

        if not otp:
            return "OTP is required", 400

        try:
            verified = bool(user_id and verify_latest_otp(user_id, otp))
        except RuntimeError as error:
            return render_template(
                'verify_otp.html',
                phone=mask_phone(session.get('pending_phone')),
                error=str(error)
            ), 503

        if verified:
            session['user_id'] = user_id
            session.pop('pending_user_id', None)
            session.pop('otp', None)
            return redirect('/dashboard')

        return render_template(
            'verify_otp.html',
            phone=mask_phone(session.get('pending_phone')),
            error="Wrong or expired OTP. Request a new OTP and try again."
        ), 400

    return render_template(
        'verify_otp.html',
        phone=mask_phone(session.get('pending_phone')),
        otp=HARDCODED_OTP
    )

@app.route('/dashboard')
def dashboard():
    user = require_user()
    if not user:
        session.clear()
        return redirect('/login')

    cursor.execute(
        "SELECT * FROM transactions WHERE user_id=%s ORDER BY id DESC",
        (user["id"],)
    )
    transactions = cursor.fetchall()
    completed = [t for t in transactions if t.get("status") == "Completed"]
    scheduled_deposits = [
        t for t in transactions
        if t.get("type") == "Deposit" and t.get("status") == "Scheduled"
    ]
    pending_deposits = [
        t for t in transactions
        if t.get("type") == "Deposit" and t.get("status") == "Pending Approval"
    ]
    deposits = sum(float(t.get("amount") or 0) for t in completed if t.get("type") == "Deposit")
    withdrawals = sum(float(t.get("amount") or 0) for t in completed if t.get("type") == "Withdraw")
    insights = {
        "withdrawn_today": today_withdrawn(user["id"]),
        "deposit_total": deposits,
        "withdraw_total": withdrawals,
        "scheduled_deposit_total": sum(float(t.get("amount") or 0) for t in scheduled_deposits),
        "pending_deposit_total": sum(float(t.get("amount") or 0) for t in pending_deposits),
        "summary": f"Deposits Rs. {deposits:.2f}, withdrawals Rs. {withdrawals:.2f}.",
        "ai_tip": "Increase auto-savings after deposits." if deposits > withdrawals else "Review spending before your next withdrawal.",
    }

    return render_template(
        'dashboard.html',
        user=user,
        transactions=transactions[:6],
        insights=insights,
        message=request.args.get("message", ""),
        error=request.args.get("error", "")
    )

@app.route('/deposit', methods=['POST'])
def deposit():
    amount = parse_positive_amount(request.form.get('amount'))
    user = require_user()

    if not user:
        return redirect('/login')

    if amount is None:
        return "Enter a valid deposit amount", 400

    method = request.form.get("method", "Cash Deposit")
    scheduled_for = request.form.get("scheduled_for") or None
    target_account = request.form.get("target_account") or user.get("phone")
    security_mode = request.form.get("security_mode", "OTP")
    deposit_kind = request.form.get("deposit_kind", "Standard Deposit")
    requires_admin = amount >= 100000 or method == "Cheque Deposit"
    status = "Pending Approval" if requires_admin else "Scheduled" if scheduled_for else "Completed"
    interest = round(amount * 0.065 / 12, 2) if deposit_kind in ("Fixed Deposit", "Recurring Deposit") else 0

    # Scheduled deposits are tracked but never added to available balance until processed.
    if status == "Completed":
        update_balance(user["id"], amount, "credit")

    create_transaction(
        user["id"],
        "Deposit",
        amount,
        method,
        status=status,
        scheduled_for=scheduled_for,
        requires_admin=1 if requires_admin else 0,
        target_account=target_account,
        security_mode=security_mode,
        interest=interest,
        notes=f"{deposit_kind}; confirmation notification generated; QR/UPI supported.",
    )

    if float(user.get("auto_savings_percent") or 0) > 0 and status == "Completed":
        savings = round(amount * float(user.get("auto_savings_percent")) / 100, 2)
        create_transaction(
            user["id"],
            "Deposit",
            savings,
            "Auto Savings",
            status="Completed",
            security_mode="System",
            notes="Auto-savings from deposit.",
        )

    if status == "Completed":
        return redirect('/dashboard?message=Deposit successful. Available balance updated.')
    if status == "Scheduled":
        return redirect('/dashboard?message=Deposit scheduled. Balance will update when processed.')
    return redirect('/dashboard?message=Deposit submitted for admin approval.')

@app.route('/withdraw', methods=['POST'])
def withdraw():
    amount = parse_positive_amount(request.form.get('amount'))
    user = require_user()

    if not user:
        return redirect('/login')

    if amount is None:
        return "Enter a valid withdrawal amount", 400

    method = request.form.get("method", "Cash Withdrawal")
    scheduled_for = request.form.get("scheduled_for") or None
    target_account = request.form.get("target_account") or ""
    security_mode = request.form.get("security_mode", "PIN + OTP")
    pin = request.form.get("pin", "")
    transaction_password = request.form.get("transaction_password", "")
    amount_available = float(user.get("balance") or 0)
    daily_limit = float(user.get("daily_withdrawal_limit") or 0)
    used_today = today_withdrawn(user["id"])

    failure_reason = None
    if int(user.get("is_frozen") or 0):
        failure_reason = "Account is frozen by admin."
    elif pin != str(user.get("pin") or "1234"):
        failure_reason = "Secure PIN verification failed."
    elif transaction_password and transaction_password != str(user.get("transaction_password") or "txn123"):
        failure_reason = "Transaction password verification failed."
    elif amount > amount_available:
        failure_reason = "Insufficient balance."
    elif used_today + amount > daily_limit:
        failure_reason = "Daily withdrawal limit exceeded."

    if failure_reason:
        create_transaction(
            user["id"],
            "Withdraw",
            amount,
            method,
            status="Failed",
            failure_reason=failure_reason,
            target_account=target_account,
            security_mode=security_mode,
            notes="Failed transaction tracking and fraud alert generated.",
        )
        return redirect(f"/dashboard?error={failure_reason}")

    requires_admin = amount >= 100000 or risk_score(amount, method) >= 70
    status = "Pending Approval" if requires_admin else "Scheduled" if scheduled_for else "Completed"
    if status == "Completed":
        update_balance(user["id"], amount, "debit")

    create_transaction(
        user["id"],
        "Withdraw",
        amount,
        method,
        status=status,
        scheduled_for=scheduled_for,
        requires_admin=1 if requires_admin else 0,
        target_account=target_account,
        security_mode=security_mode,
        notes="Instant notification generated; supports ATM, UPI, bank transfer, and cardless ATM.",
    )

    if status == "Completed":
        return redirect('/dashboard?message=Withdrawal successful. Available balance updated.')
    if status == "Scheduled":
        return redirect('/dashboard?message=Withdrawal scheduled. Balance will update when processed.')
    return redirect('/dashboard?message=Withdrawal submitted for admin approval.')

@app.route('/transactions')
def transactions():
    user_id = session.get('user_id')

    if not user_id:
        return redirect('/login')

    cursor.execute(
        "SELECT * FROM transactions WHERE user_id=%s ORDER BY id DESC",
        (user_id,)
    )

    data = cursor.fetchall()

    return render_template('transactions.html', transactions=data)


@app.route('/receipt/<int:transaction_id>')
def receipt(transaction_id):
    user = require_user()
    if not user:
        return redirect('/login')

    cursor.execute(
        "SELECT * FROM transactions WHERE id=%s AND user_id=%s",
        (transaction_id, user["id"])
    )
    tx = cursor.fetchone()
    if not tx:
        return "Receipt not found", 404

    receipt_text = f"""ProBank Transaction Receipt
Receipt ID: {tx.get('receipt_id')}
Transaction ID: {tx.get('id')}
Type: {tx.get('type')}
Method: {tx.get('method')}
Amount: Rs. {tx.get('amount')}
Status: {tx.get('status')}
Date: {tx.get('date')}
Security: {tx.get('security_mode')}
Notification: {tx.get('notification')}
"""
    return Response(
        receipt_text,
        mimetype="text/plain",
        headers={"Content-Disposition": f"attachment; filename=receipt-{transaction_id}.txt"}
    )

@app.route('/loan', methods=['GET','POST'])
def loan():
    if request.method == 'POST':
        user_id = session.get('user_id')
        amount = parse_positive_amount(request.form.get('amount'))

        if not user_id:
            return redirect('/login')

        if amount is None:
            return "Enter a valid loan amount", 400

        cursor.execute(
            "INSERT INTO loans(user_id,amount,status) VALUES(%s,%s,%s)",
            (user_id, amount, 'Pending')
        )

        conn.commit()

        return redirect('/dashboard')

    return render_template('loan.html')

@app.route('/admin')
def admin():
    cursor.execute("SELECT * FROM users")
    users = cursor.fetchall()

    cursor.execute("SELECT * FROM transactions ORDER BY id DESC")
    transactions = cursor.fetchall()

    cursor.execute("SELECT * FROM loans")
    loans = cursor.fetchall()

    pending = [
        item for item in transactions
        if item.get("status") == "Pending Approval"
    ]
    failed = [
        item for item in transactions
        if item.get("status") == "Failed"
    ]

    return render_template(
        'admin.html',
        users=users,
        transactions=transactions,
        loans=loans,
        pending=pending,
        failed=failed
    )


@app.route('/admin/transaction/<int:transaction_id>/<action>', methods=['POST'])
def admin_transaction_action(transaction_id, action):
    cursor.execute("SELECT * FROM transactions WHERE id=%s", (transaction_id,))
    tx = cursor.fetchone()
    if not tx:
        return "Transaction not found", 404

    if action == "approve":
        if tx.get("status") == "Pending Approval":
            direction = "credit" if tx.get("type") == "Deposit" else "debit"
            update_balance(tx["user_id"], float(tx.get("amount") or 0), direction)
            cursor.execute(
                "UPDATE transactions SET status=%s, notification=%s WHERE id=%s",
                ("Completed", "Admin approved transaction; balance updated.", transaction_id)
            )
    elif action == "reject":
        cursor.execute(
            "UPDATE transactions SET status=%s, failure_reason=%s, notification=%s WHERE id=%s",
            ("Rejected", "Rejected by admin.", "Admin rejected suspicious transaction.", transaction_id)
        )
    conn.commit()
    return redirect('/admin')


@app.route('/admin/user/<int:user_id>/freeze', methods=['POST'])
def freeze_user(user_id):
    cursor.execute(
        "UPDATE users SET is_frozen=%s WHERE id=%s",
        (1, user_id)
    )
    conn.commit()
    return redirect('/admin')


@app.route('/admin/user/<int:user_id>/unfreeze', methods=['POST'])
def unfreeze_user(user_id):
    cursor.execute(
        "UPDATE users SET is_frozen=%s WHERE id=%s",
        (0, user_id)
    )
    conn.commit()
    return redirect('/admin')


@app.route('/admin/user/<int:user_id>/limit', methods=['POST'])
def set_user_limit(user_id):
    limit = parse_positive_amount(request.form.get("daily_withdrawal_limit"))
    if limit is None:
        return "Enter a valid limit", 400
    cursor.execute(
        "UPDATE users SET daily_withdrawal_limit=%s WHERE id=%s",
        (limit, user_id)
    )
    conn.commit()
    return redirect('/admin')


@app.route('/report')
def report():
    user = require_user()
    if not user:
        return redirect('/login')
    cursor.execute(
        "SELECT * FROM transactions WHERE user_id=%s ORDER BY id DESC",
        (user["id"],)
    )
    rows = cursor.fetchall()
    text = ["ProBank Smart Report", f"User: {user.get('name')}", ""]
    for row in rows:
        text.append(
            f"{row.get('date')} | {row.get('type')} | {row.get('method')} | "
            f"Rs. {row.get('amount')} | {row.get('status')} | Risk {row.get('risk_score')}"
        )
    return Response(
        "\n".join(text),
        mimetype="text/plain",
        headers={"Content-Disposition": "attachment; filename=transaction-report.txt"}
    )

if __name__ == '__main__':
    app.run(debug=True)
