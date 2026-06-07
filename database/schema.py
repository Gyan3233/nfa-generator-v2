from database.db import get_connection


def create_tables():

    conn = get_connection()
    cursor = conn.cursor()

    # =====================================================
    # NFA DOCUMENTS
    # =====================================================
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS nfa_documents(
        id INTEGER PRIMARY KEY AUTOINCREMENT,

        event_id TEXT NOT NULL,

        template_name TEXT,
        client_name TEXT,

        status TEXT DEFAULT 'DRAFT',

        pdf_path TEXT,
        docx_path TEXT,

        recommended_supplier TEXT,
        total_award_value REAL,

        created_by TEXT DEFAULT 'SYSTEM',

        created_date DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_date DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # =====================================================
    # APPROVAL TASKS
    # =====================================================
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS approval_tasks(
        id INTEGER PRIMARY KEY AUTOINCREMENT,

        document_id INTEGER,

        approver_role TEXT,
        approver_name TEXT,

        approval_level INTEGER,

        status TEXT DEFAULT 'PENDING',

        remarks TEXT,

        action_date DATETIME,

        FOREIGN KEY(document_id)
        REFERENCES nfa_documents(id)
    )
    """)

    # =====================================================
    # AUDIT LOGS
    # =====================================================
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_logs(
        id INTEGER PRIMARY KEY AUTOINCREMENT,

        document_id INTEGER,

        action TEXT,

        performed_by TEXT,

        details TEXT,

        created_date DATETIME DEFAULT CURRENT_TIMESTAMP,

        FOREIGN KEY(document_id)
        REFERENCES nfa_documents(id)
    )
    """)

    # =====================================================
    # CLIENT TEMPLATES
    # =====================================================
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS templates(
        id INTEGER PRIMARY KEY AUTOINCREMENT,

        template_name TEXT UNIQUE,

        client_name TEXT,

        industry TEXT,

        approval_flow TEXT,

        created_date DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # =====================================================
    # APPROVAL MATRIX
    # =====================================================
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS approval_matrix(
        id INTEGER PRIMARY KEY AUTOINCREMENT,

        min_amount REAL,

        max_amount REAL,

        approver_role TEXT,

        approval_level INTEGER
    )
    """)

    # =====================================================
    # SEED APPROVAL MATRIX
    # =====================================================

    cursor.execute("""
    SELECT COUNT(*) FROM approval_matrix
    """)

    count = cursor.fetchone()[0]

    if count == 0:

        seed_data = [

            (0, 500000, "Manager", 1),

            (500001, 1000000, "Manager", 1),
            (500001, 1000000, "Director", 2),

            (1000001, 999999999, "Manager", 1),
            (1000001, 999999999, "Director", 2),
            (1000001, 999999999, "VP", 3)

        ]

        cursor.executemany("""
        INSERT INTO approval_matrix(
            min_amount,
            max_amount,
            approver_role,
            approval_level
        )
        VALUES(?,?,?,?)
        """, seed_data)

    conn.commit()
    conn.close()