from app.database.connection import conn


def init_data_storage_tables():
    """
    Initialize Data Storage tables
    """

    # =====================================================
    # File Transfer Agent Configuration
    # =====================================================
    conn.execute("""
    CREATE TABLE IF NOT EXISTS file_transfer_agents (

        machine_name VARCHAR PRIMARY KEY,

        process_name VARCHAR NOT NULL,

        source_folder VARCHAR NOT NULL,

        destination_folder VARCHAR NOT NULL,

        enabled BOOLEAN DEFAULT TRUE,

        scan_interval INTEGER DEFAULT 10,

        last_heartbeat TIMESTAMP,

        last_file_name VARCHAR,

        last_copy_time TIMESTAMP,

        agent_version VARCHAR,

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # =====================================================
    # File Transfer Logs
    # =====================================================
    conn.execute("""
    CREATE TABLE IF NOT EXISTS file_transfer_logs (

        id BIGINT,

        machine_name VARCHAR,

        file_name VARCHAR,

        source_path VARCHAR,

        destination_path VARCHAR,

        status VARCHAR,

        message VARCHAR,

        transfer_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # =====================================================
    # AVI FPY DATA
    # 1 record = 1 Reject Summary section
    # Example:
    # First Pass
    # Rescan 1
    # Rescan 2
    # =====================================================
    conn.execute("""
    CREATE TABLE IF NOT EXISTS avi_lot_data (

        file_name VARCHAR,

        pass_name VARCHAR,

        lot_number VARCHAR,

        machine_id VARCHAR,

        jobspec VARCHAR,

        handler_pkg VARCHAR,

        rescan_cycle INTEGER,

        lot_time DOUBLE,

        run_time DOUBLE,

        start_datetime TIMESTAMP,

        end_datetime TIMESTAMP,

        total_reject_units INTEGER,

        total_good_units INTEGER,

        total_units INTEGER,

        machine_yield DOUBLE,

        pass_reject_units INTEGER,

        pass_total_units INTEGER,

        pass_yield DOUBLE,

        file_path VARCHAR,

        file_modified_time TIMESTAMP,

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

        PRIMARY KEY (file_name, pass_name)
    );
    """)

    # =====================================================
    # Default AVI Machines
    # =====================================================

    conn.execute("""
    INSERT OR IGNORE INTO file_transfer_agents (
        machine_name,
        process_name,
        source_folder,
        destination_folder,
        enabled,
        scan_interval
    )
    VALUES (
        'AVI-S01',
        'AVI',
        'E:/MachineData/LotRec',
        '\\\\10.201.21.10\\v1avilog$\\AVI-S01',
        TRUE,
        10
    );
    """)

    conn.execute("""
    INSERT OR IGNORE INTO file_transfer_agents (
        machine_name,
        process_name,
        source_folder,
        destination_folder,
        enabled,
        scan_interval
    )
    VALUES (
        'AVI-S02',
        'AVI',
        'E:/MachineData/LotRec-1stScan/TELOSE_02_446_SCAN__V1',
        '\\\\10.201.21.10\\v1avilog$\\AVI-S02',
        TRUE,
        10
    );
    """)

    conn.execute("""
    INSERT OR IGNORE INTO file_transfer_agents (
        machine_name,
        process_name,
        source_folder,
        destination_folder,
        enabled,
        scan_interval
    )
    VALUES (
        'AVI-S03',
        'AVI',
        'E:/MachineData/LotRec-1stScan/TELOSE_02_446_SCAN__V1',
        '\\\\10.201.21.10\\v1avilog$\\AVI-S03',
        TRUE,
        10
    );
    """)

    conn.execute("""
    INSERT OR IGNORE INTO file_transfer_agents (
        machine_name,
        process_name,
        source_folder,
        destination_folder,
        enabled,
        scan_interval
    )
    VALUES (
        'AVI-S04',
        'AVI',
        'E:/MachineData/LotRec-1stScan/TELOSE_446_SCAN__V1',
        '\\\\10.201.21.10\\v1avilog$\\AVI-S04',
        TRUE,
        10
    );
    """)

    print("Data Storage tables initialized successfully.")