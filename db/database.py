"""
Модуль базы данных SQLite для хранения информации о серверах,
результатах сканирования, службах, дисках и логах.
"""

import sqlite3
import os
import json
from datetime import datetime
from contextlib import contextmanager


DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "network_mapper.db")


def _ensure_db_dir():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)


@contextmanager
def get_connection():
    """Контекстный менеджер для подключения к БД."""
    _ensure_db_dir()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Инициализация таблиц базы данных."""
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS servers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                ip_address TEXT NOT NULL UNIQUE,
                ssh_port INTEGER DEFAULT 22,
                ssh_user TEXT DEFAULT 'root',
                ssh_key_path TEXT DEFAULT '',
                ssh_password TEXT DEFAULT '',
                description TEXT DEFAULT '',
                group_name TEXT DEFAULT 'Без группы',
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                updated_at TEXT DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS scan_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER,
                is_alive INTEGER NOT NULL,
                response_time_ms REAL,
                scanned_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (server_id) REFERENCES servers(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS services (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER NOT NULL,
                service_name TEXT NOT NULL,
                port INTEGER,
                protocol TEXT DEFAULT 'tcp',
                status TEXT DEFAULT 'unknown',
                description TEXT DEFAULT '',
                collected_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (server_id) REFERENCES servers(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS system_info (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER NOT NULL,
                hostname TEXT,
                os_name TEXT,
                os_version TEXT,
                kernel_version TEXT,
                architecture TEXT,
                cpu_model TEXT,
                cpu_cores INTEGER,
                ram_total_mb INTEGER,
                ram_used_mb INTEGER,
                uptime TEXT,
                load_average TEXT,
                collected_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (server_id) REFERENCES servers(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS disk_info (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER NOT NULL,
                device TEXT NOT NULL,
                mount_point TEXT,
                filesystem TEXT,
                total_gb REAL,
                used_gb REAL,
                available_gb REAL,
                use_percent REAL,
                collected_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (server_id) REFERENCES servers(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS server_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER NOT NULL,
                log_source TEXT NOT NULL,
                log_level TEXT DEFAULT 'info',
                message TEXT NOT NULL,
                collected_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (server_id) REFERENCES servers(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS network_scan_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                network_cidr TEXT NOT NULL,
                hosts_total INTEGER DEFAULT 0,
                hosts_alive INTEGER DEFAULT 0,
                hosts_dead INTEGER DEFAULT 0,
                scan_duration_sec REAL,
                scanned_at TEXT DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS action_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER,
                server_name TEXT DEFAULT '',
                server_ip TEXT DEFAULT '',
                action_type TEXT NOT NULL,
                command TEXT NOT NULL,
                result TEXT DEFAULT '',
                status TEXT DEFAULT 'success',
                details TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (server_id) REFERENCES servers(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS smb_shares (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER NOT NULL,
                share_name TEXT NOT NULL,
                path TEXT DEFAULT '',
                read_only INTEGER,
                guest_ok INTEGER,
                active_connections INTEGER DEFAULT 0,
                collected_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (server_id) REFERENCES servers(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS connected_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER NOT NULL,
                username TEXT NOT NULL,
                terminal TEXT DEFAULT '',
                login_time TEXT DEFAULT '',
                remote_host TEXT DEFAULT '',
                session_type TEXT DEFAULT 'ssh',
                idle TEXT DEFAULT '',
                collected_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (server_id) REFERENCES servers(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS docker_containers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER NOT NULL,
                container_id TEXT NOT NULL,
                name TEXT DEFAULT '',
                image TEXT DEFAULT '',
                status TEXT DEFAULT '',
                ports TEXT DEFAULT '',
                size TEXT DEFAULT '',
                is_running INTEGER DEFAULT 0,
                cpu_percent TEXT DEFAULT '',
                mem_usage TEXT DEFAULT '',
                mem_percent TEXT DEFAULT '',
                net_io TEXT DEFAULT '',
                collected_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (server_id) REFERENCES servers(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS docker_images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER NOT NULL,
                repository_tag TEXT DEFAULT '',
                image_id TEXT DEFAULT '',
                size TEXT DEFAULT '',
                created TEXT DEFAULT '',
                collected_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (server_id) REFERENCES servers(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS config_backups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER NOT NULL,
                path TEXT NOT NULL,
                description TEXT DEFAULT '',
                content TEXT DEFAULT '',
                size_bytes INTEGER DEFAULT 0,
                version INTEGER DEFAULT 1,
                collected_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (server_id) REFERENCES servers(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS performance_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER NOT NULL,
                cpu_percent REAL,
                ram_used_mb INTEGER,
                ram_total_mb INTEGER,
                disk_used_percent REAL,
                load_1m REAL,
                load_5m REAL,
                load_15m REAL,
                net_rx_bytes INTEGER,
                net_tx_bytes INTEGER,
                collected_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (server_id) REFERENCES servers(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_docker_containers_server ON docker_containers(server_id);
            CREATE INDEX IF NOT EXISTS idx_docker_images_server ON docker_images(server_id);
            CREATE INDEX IF NOT EXISTS idx_config_backups_server ON config_backups(server_id);
            CREATE INDEX IF NOT EXISTS idx_performance_history_server ON performance_history(server_id);
            CREATE INDEX IF NOT EXISTS idx_performance_history_date ON performance_history(collected_at);
            CREATE INDEX IF NOT EXISTS idx_smb_shares_server ON smb_shares(server_id);
            CREATE INDEX IF NOT EXISTS idx_connected_users_server ON connected_users(server_id);
            CREATE INDEX IF NOT EXISTS idx_scan_results_server ON scan_results(server_id);
            CREATE INDEX IF NOT EXISTS idx_services_server ON services(server_id);
            CREATE INDEX IF NOT EXISTS idx_system_info_server ON system_info(server_id);
            CREATE INDEX IF NOT EXISTS idx_disk_info_server ON disk_info(server_id);
            CREATE INDEX IF NOT EXISTS idx_server_logs_server ON server_logs(server_id);
            CREATE INDEX IF NOT EXISTS idx_action_history_server ON action_history(server_id);
            CREATE INDEX IF NOT EXISTS idx_action_history_date ON action_history(created_at);
            CREATE INDEX IF NOT EXISTS idx_action_history_type ON action_history(action_type);
        """)


# ===================== CRUD: Серверы =====================

def add_server(name, ip_address, ssh_port=22, ssh_user='root',
               ssh_key_path='', ssh_password='', description='', group_name='Без группы'):
    """Добавить новый сервер."""
    with get_connection() as conn:
        cursor = conn.execute("""
            INSERT INTO servers (name, ip_address, ssh_port, ssh_user,
                                 ssh_key_path, ssh_password, description, group_name)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (name, ip_address, ssh_port, ssh_user, ssh_key_path, ssh_password, description, group_name))
        return cursor.lastrowid


def update_server(server_id, **kwargs):
    """Обновить данные сервера."""
    allowed = {'name', 'ip_address', 'ssh_port', 'ssh_user',
               'ssh_key_path', 'ssh_password', 'description', 'group_name', 'is_active'}
    fields = {k: v for k, v in kwargs.items() if k in allowed}
    if not fields:
        return
    fields['updated_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    set_clause = ", ".join(f"{k} = ?" for k in fields)
    values = list(fields.values()) + [server_id]
    with get_connection() as conn:
        conn.execute(f"UPDATE servers SET {set_clause} WHERE id = ?", values)


def delete_server(server_id):
    """Удалить сервер и все связанные данные."""
    with get_connection() as conn:
        conn.execute("DELETE FROM servers WHERE id = ?", (server_id,))


def get_all_servers():
    """Получить список всех серверов."""
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM servers ORDER BY group_name, name").fetchall()
        return [dict(row) for row in rows]


def get_server(server_id):
    """Получить сервер по ID."""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM servers WHERE id = ?", (server_id,)).fetchone()
        return dict(row) if row else None


def get_servers_by_group():
    """Получить серверы, сгруппированные по группам."""
    servers = get_all_servers()
    groups = {}
    for s in servers:
        g = s['group_name'] or 'Без группы'
        groups.setdefault(g, []).append(s)
    return groups


# ===================== CRUD: Результаты сканирования =====================

def add_scan_result(server_id, is_alive, response_time_ms=None):
    """Добавить результат сканирования."""
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO scan_results (server_id, is_alive, response_time_ms)
            VALUES (?, ?, ?)
        """, (server_id, int(is_alive), response_time_ms))


def get_scan_history(server_id, limit=50):
    """Получить историю сканирований сервера."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM scan_results WHERE server_id = ?
            ORDER BY scanned_at DESC LIMIT ?
        """, (server_id, limit)).fetchall()
        return [dict(row) for row in rows]


def get_last_scan_result(server_id):
    """Получить последний результат сканирования."""
    with get_connection() as conn:
        row = conn.execute("""
            SELECT * FROM scan_results WHERE server_id = ?
            ORDER BY scanned_at DESC LIMIT 1
        """, (server_id,)).fetchone()
        return dict(row) if row else None


# ===================== CRUD: Службы =====================

def save_services(server_id, services_list):
    """Сохранить список служб сервера (перезаписать)."""
    with get_connection() as conn:
        conn.execute("DELETE FROM services WHERE server_id = ?", (server_id,))
        for svc in services_list:
            conn.execute("""
                INSERT INTO services (server_id, service_name, port, protocol, status, description)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (server_id, svc.get('name', ''), svc.get('port'),
                  svc.get('protocol', 'tcp'), svc.get('status', 'unknown'),
                  svc.get('description', '')))


def get_services(server_id):
    """Получить службы сервера."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM services WHERE server_id = ?
            ORDER BY port ASC NULLS LAST
        """, (server_id,)).fetchall()
        return [dict(row) for row in rows]


# ===================== CRUD: Системная информация =====================

def save_system_info(server_id, info):
    """Сохранить системную информацию."""
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO system_info (server_id, hostname, os_name, os_version,
                                     kernel_version, architecture, cpu_model, cpu_cores,
                                     ram_total_mb, ram_used_mb, uptime, load_average)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (server_id, info.get('hostname'), info.get('os_name'), info.get('os_version'),
              info.get('kernel_version'), info.get('architecture'), info.get('cpu_model'),
              info.get('cpu_cores'), info.get('ram_total_mb'), info.get('ram_used_mb'),
              info.get('uptime'), info.get('load_average')))


def get_latest_system_info(server_id):
    """Получить последнюю системную информацию."""
    with get_connection() as conn:
        row = conn.execute("""
            SELECT * FROM system_info WHERE server_id = ?
            ORDER BY collected_at DESC LIMIT 1
        """, (server_id,)).fetchone()
        return dict(row) if row else None


# ===================== CRUD: Диски =====================

def save_disk_info(server_id, disks_list):
    """Сохранить информацию о дисках (перезаписать)."""
    with get_connection() as conn:
        conn.execute("DELETE FROM disk_info WHERE server_id = ?", (server_id,))
        for disk in disks_list:
            conn.execute("""
                INSERT INTO disk_info (server_id, device, mount_point, filesystem,
                                       total_gb, used_gb, available_gb, use_percent)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (server_id, disk.get('device', ''), disk.get('mount_point', ''),
                  disk.get('filesystem', ''), disk.get('total_gb'), disk.get('used_gb'),
                  disk.get('available_gb'), disk.get('use_percent')))


def get_disk_info(server_id):
    """Получить информацию о дисках."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM disk_info WHERE server_id = ?
            ORDER BY mount_point
        """, (server_id,)).fetchall()
        return [dict(row) for row in rows]


# ===================== CRUD: Логи =====================

def save_logs(server_id, logs_list):
    """Сохранить логи сервера."""
    with get_connection() as conn:
        for log in logs_list:
            conn.execute("""
                INSERT INTO server_logs (server_id, log_source, log_level, message)
                VALUES (?, ?, ?, ?)
            """, (server_id, log.get('source', 'system'), log.get('level', 'info'),
                  log.get('message', '')))


def get_logs(server_id, limit=200, log_source=None):
    """Получить логи сервера."""
    with get_connection() as conn:
        if log_source:
            rows = conn.execute("""
                SELECT * FROM server_logs WHERE server_id = ? AND log_source = ?
                ORDER BY collected_at DESC LIMIT ?
            """, (server_id, log_source, limit)).fetchall()
        else:
            rows = conn.execute("""
                SELECT * FROM server_logs WHERE server_id = ?
                ORDER BY collected_at DESC LIMIT ?
            """, (server_id, limit)).fetchall()
        return [dict(row) for row in rows]


# ===================== CRUD: История сканирования сети =====================

def add_network_scan(network_cidr, hosts_total, hosts_alive, hosts_dead, duration_sec):
    """Добавить запись о сканировании сети."""
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO network_scan_history (network_cidr, hosts_total, hosts_alive, hosts_dead, scan_duration_sec)
            VALUES (?, ?, ?, ?, ?)
        """, (network_cidr, hosts_total, hosts_alive, hosts_dead, duration_sec))


def get_network_scan_history(limit=20):
    """Получить историю сканирований сети."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM network_scan_history
            ORDER BY scanned_at DESC LIMIT ?
        """, (limit,)).fetchall()
        return [dict(row) for row in rows]


# ===================== CRUD: История действий =====================

def add_action(server_id, server_name, server_ip, action_type, command,
               result='', status='success', details=''):
    """
    Записать действие в историю.
    action_type: 'ssh_command', 'ping', 'port_scan', 'collect_info',
                 'network_scan', 'server_add', 'server_edit', 'server_delete'
    status: 'success', 'error', 'warning'
    """
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO action_history
                (server_id, server_name, server_ip, action_type, command, result, status, details)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (server_id, server_name or '', server_ip or '',
              action_type, command, result, status, details))


def get_action_history(server_id=None, action_type=None, limit=500):
    """
    Получить историю действий.
    Если server_id=None — все серверы.
    Если action_type=None — все типы.
    """
    with get_connection() as conn:
        query = "SELECT * FROM action_history WHERE 1=1"
        params = []

        if server_id is not None:
            query += " AND server_id = ?"
            params.append(server_id)
        if action_type is not None:
            query += " AND action_type = ?"
            params.append(action_type)

        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)

        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]


def get_action_types():
    """Получить список всех уникальных типов действий."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT action_type FROM action_history ORDER BY action_type"
        ).fetchall()
        return [row['action_type'] for row in rows]


def clear_action_history(server_id=None):
    """Очистить историю действий (все или по серверу)."""
    with get_connection() as conn:
        if server_id:
            conn.execute("DELETE FROM action_history WHERE server_id = ?", (server_id,))
        else:
            conn.execute("DELETE FROM action_history")


# ===================== CRUD: SMB-шары =====================

def save_smb_shares(server_id, shares_list):
    """Сохранить SMB-шары сервера (перезаписать)."""
    with get_connection() as conn:
        conn.execute("DELETE FROM smb_shares WHERE server_id = ?", (server_id,))
        for share in shares_list:
            conn.execute("""
                INSERT INTO smb_shares (server_id, share_name, path,
                                        read_only, guest_ok, active_connections)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (server_id, share.get('share_name', ''),
                  share.get('path', ''),
                  1 if share.get('read_only') else (0 if share.get('read_only') is not None else None),
                  1 if share.get('guest_ok') else (0 if share.get('guest_ok') is not None else None),
                  share.get('active_connections', 0)))


def get_smb_shares(server_id):
    """Получить SMB-шары сервера."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM smb_shares WHERE server_id = ?
            ORDER BY share_name
        """, (server_id,)).fetchall()
        return [dict(row) for row in rows]


# ===================== CRUD: Подключённые пользователи =====================

def save_connected_users(server_id, users_list):
    """Сохранить подключённых пользователей (перезаписать)."""
    with get_connection() as conn:
        conn.execute("DELETE FROM connected_users WHERE server_id = ?", (server_id,))
        for user in users_list:
            conn.execute("""
                INSERT INTO connected_users (server_id, username, terminal,
                                             login_time, remote_host, session_type, idle)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (server_id, user.get('username', ''),
                  user.get('terminal', ''),
                  user.get('login_time', ''),
                  user.get('remote_host', ''),
                  user.get('session_type', 'ssh'),
                  user.get('idle', '')))


def get_connected_users(server_id):
    """Получить подключённых пользователей."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM connected_users WHERE server_id = ?
            ORDER BY session_type, username
        """, (server_id,)).fetchall()
        return [dict(row) for row in rows]


# ===================== CRUD: Docker-контейнеры =====================

def save_docker_containers(server_id, containers_list):
    """Сохранить Docker-контейнеры (перезаписать)."""
    with get_connection() as conn:
        conn.execute("DELETE FROM docker_containers WHERE server_id = ?", (server_id,))
        for c in containers_list:
            conn.execute("""
                INSERT INTO docker_containers (server_id, container_id, name, image,
                    status, ports, size, is_running, cpu_percent, mem_usage, mem_percent, net_io)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (server_id, c.get('container_id', ''), c.get('name', ''),
                  c.get('image', ''), c.get('status', ''), c.get('ports', ''),
                  c.get('size', ''), int(c.get('is_running', False)),
                  c.get('cpu_percent', ''), c.get('mem_usage', ''),
                  c.get('mem_percent', ''), c.get('net_io', '')))


def get_docker_containers(server_id):
    """Получить Docker-контейнеры."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM docker_containers WHERE server_id = ?
            ORDER BY is_running DESC, name
        """, (server_id,)).fetchall()
        return [dict(row) for row in rows]


def save_docker_images(server_id, images_list):
    """Сохранить Docker-образы (перезаписать)."""
    with get_connection() as conn:
        conn.execute("DELETE FROM docker_images WHERE server_id = ?", (server_id,))
        for img in images_list:
            conn.execute("""
                INSERT INTO docker_images (server_id, repository_tag, image_id, size, created)
                VALUES (?, ?, ?, ?, ?)
            """, (server_id, img.get('repository_tag', ''), img.get('image_id', ''),
                  img.get('size', ''), img.get('created', '')))


def get_docker_images(server_id):
    """Получить Docker-образы."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM docker_images WHERE server_id = ?
            ORDER BY repository_tag
        """, (server_id,)).fetchall()
        return [dict(row) for row in rows]


# ===================== CRUD: Бэкап конфигураций =====================

def save_config_backups(server_id, configs_list):
    """Сохранить конфигурации (с версионированием)."""
    with get_connection() as conn:
        for cfg in configs_list:
            path = cfg.get('path', '')
            content = cfg.get('content', '')
            # Проверяем, есть ли уже такой конфиг
            existing = conn.execute("""
                SELECT id, content, version FROM config_backups
                WHERE server_id = ? AND path = ?
                ORDER BY version DESC LIMIT 1
            """, (server_id, path)).fetchone()

            if existing:
                old_content = existing['content']
                if old_content != content:
                    # Новая версия
                    new_version = existing['version'] + 1
                    conn.execute("""
                        INSERT INTO config_backups (server_id, path, description,
                                                     content, size_bytes, version)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (server_id, path, cfg.get('description', ''),
                          content, cfg.get('size_bytes', 0), new_version))
            else:
                conn.execute("""
                    INSERT INTO config_backups (server_id, path, description,
                                                 content, size_bytes, version)
                    VALUES (?, ?, ?, ?, ?, 1)
                """, (server_id, path, cfg.get('description', ''),
                      content, cfg.get('size_bytes', 0)))


def get_config_backups(server_id, latest_only=True):
    """Получить конфигурации сервера."""
    with get_connection() as conn:
        if latest_only:
            rows = conn.execute("""
                SELECT cb.* FROM config_backups cb
                INNER JOIN (
                    SELECT path, MAX(version) as max_ver
                    FROM config_backups WHERE server_id = ?
                    GROUP BY path
                ) latest ON cb.path = latest.path AND cb.version = latest.max_ver
                WHERE cb.server_id = ?
                ORDER BY cb.path
            """, (server_id, server_id)).fetchall()
        else:
            rows = conn.execute("""
                SELECT * FROM config_backups WHERE server_id = ?
                ORDER BY path, version DESC
            """, (server_id,)).fetchall()
        return [dict(row) for row in rows]


def get_config_versions(server_id, path):
    """Получить все версии конкретного конфига."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM config_backups
            WHERE server_id = ? AND path = ?
            ORDER BY version DESC
        """, (server_id, path)).fetchall()
        return [dict(row) for row in rows]


# ===================== CRUD: История производительности =====================

def save_performance_snapshot(server_id, data):
    """Сохранить снимок производительности."""
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO performance_history (server_id, cpu_percent, ram_used_mb,
                ram_total_mb, disk_used_percent, load_1m, load_5m, load_15m,
                net_rx_bytes, net_tx_bytes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (server_id, data.get('cpu_percent'), data.get('ram_used_mb'),
              data.get('ram_total_mb'), data.get('disk_used_percent'),
              data.get('load_1m'), data.get('load_5m'), data.get('load_15m'),
              data.get('net_rx_bytes'), data.get('net_tx_bytes')))


def get_performance_history(server_id, limit=100):
    """Получить историю производительности."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM performance_history WHERE server_id = ?
            ORDER BY collected_at DESC LIMIT ?
        """, (server_id, limit)).fetchall()
        return [dict(row) for row in rows]


def get_all_server_stats():
    """Получить последний snapshot производительности для всех серверов."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT ph.* FROM performance_history ph
            INNER JOIN (
                SELECT server_id, MAX(collected_at) as max_date
                FROM performance_history GROUP BY server_id
            ) latest ON ph.server_id = latest.server_id
                AND ph.collected_at = latest.max_date
        """).fetchall()
        return [dict(row) for row in rows]
