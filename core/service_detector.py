"""
Автоматическое определение типа устройства/сервиса по открытым портам.
Используется при сканировании сети для подстановки иконок на карту.
"""

# Порт → (тип сервиса, описание)
PORT_SERVICE_MAP = {
    21: ("ftp", "FTP-сервер"),
    22: ("ssh", "SSH-сервер"),
    23: ("telnet", "Telnet"),
    25: ("smtp", "Почтовый сервер (SMTP)"),
    53: ("dns", "DNS-сервер"),
    80: ("web", "Веб-сервер (HTTP)"),
    110: ("pop3", "Почтовый сервер (POP3)"),
    143: ("imap", "Почтовый сервер (IMAP)"),
    389: ("ldap", "LDAP / Active Directory"),
    443: ("web", "Веб-сервер (HTTPS)"),
    445: ("smb", "Файловый сервер (SMB)"),
    465: ("smtp", "Почтовый сервер (SMTPS)"),
    587: ("smtp", "Почтовый сервер (SMTP Submission)"),
    993: ("imap", "Почтовый сервер (IMAPS)"),
    995: ("pop3", "Почтовый сервер (POP3S)"),
    1433: ("database", "SQL Server"),
    1521: ("database", "Oracle DB"),
    2375: ("docker", "Docker API"),
    2376: ("docker", "Docker API (TLS)"),
    3306: ("database", "MySQL / MariaDB"),
    3389: ("rdp", "Удалённый рабочий стол (RDP)"),
    5432: ("database", "PostgreSQL"),
    5900: ("vnc", "VNC"),
    5901: ("vnc", "VNC"),
    6379: ("cache", "Redis"),
    6443: ("kubernetes", "Kubernetes API"),
    8080: ("web", "Веб-сервер (HTTP alt)"),
    8443: ("web", "Веб-сервер (HTTPS alt)"),
    8888: ("web", "Jupyter / Веб-приложение"),
    9090: ("monitoring", "Prometheus / мониторинг"),
    9200: ("elasticsearch", "Elasticsearch"),
    9300: ("elasticsearch", "Elasticsearch (transport)"),
    10050: ("monitoring", "Zabbix Agent"),
    10051: ("monitoring", "Zabbix Server"),
    11211: ("cache", "Memcached"),
    27017: ("database", "MongoDB"),
    5672: ("rabbitmq", "RabbitMQ"),
    9092: ("kafka", "Apache Kafka"),
    15672: ("rabbitmq", "RabbitMQ Management"),
    161: ("snmp", "SNMP"),
}

# Набор типов для определения «роли» сервера
DEVICE_ROLES = {
    "web": {"icon": "server", "label": "Веб-сервер"},
    "database": {"icon": "server", "label": "Сервер БД"},
    "smtp": {"icon": "server", "label": "Почтовый сервер"},
    "imap": {"icon": "server", "label": "Почтовый сервер"},
    "pop3": {"icon": "server", "label": "Почтовый сервер"},
    "smb": {"icon": "server", "label": "Файловый сервер"},
    "ftp": {"icon": "server", "label": "FTP-сервер"},
    "dns": {"icon": "center", "label": "DNS-сервер"},
    "ssh": {"icon": "server", "label": "Linux-сервер"},
    "rdp": {"icon": "device", "label": "Windows-сервер"},
    "docker": {"icon": "cloud", "label": "Docker-хост"},
    "kubernetes": {"icon": "cloud", "label": "Kubernetes"},
    "monitoring": {"icon": "device", "label": "Мониторинг"},
    "cache": {"icon": "server", "label": "Кэш-сервер"},
    "ldap": {"icon": "center", "label": "Контроллер домена"},
    "vnc": {"icon": "device", "label": "VNC-хост"},
    "snmp": {"icon": "switch", "label": "Сетевое устройство"},
    "elasticsearch": {"icon": "server", "label": "Elasticsearch"},
    "rabbitmq": {"icon": "server", "label": "RabbitMQ"},
    "kafka": {"icon": "server", "label": "Kafka"},
}


def detect_services_by_ports(open_ports: list) -> list:
    """
    По списку открытых портов определить сервисы.
    open_ports: [{'port': 80, 'service': 'http'}, ...]
    Возвращает: [{'port': 80, 'type': 'web', 'description': 'Веб-сервер (HTTP)'}, ...]
    """
    detected = []
    for p in open_ports:
        port_num = p.get('port') if isinstance(p, dict) else p
        if port_num in PORT_SERVICE_MAP:
            stype, desc = PORT_SERVICE_MAP[port_num]
            detected.append({
                'port': port_num,
                'type': stype,
                'description': desc,
            })
    return detected


def detect_device_role(open_ports: list) -> dict:
    """
    Определить основную роль устройства по открытым портам.
    Возвращает: {'role': 'web', 'icon': 'server', 'label': 'Веб-сервер', 'services': [...]}
    """
    services = detect_services_by_ports(open_ports)
    if not services:
        return {
            'role': 'unknown',
            'icon': 'device',
            'label': 'Устройство',
            'services': [],
        }

    # Приоритет ролей (чем выше, тем приоритетнее)
    priority = [
        'kubernetes', 'docker', 'database', 'web', 'smtp', 'imap',
        'dns', 'ldap', 'monitoring', 'smb', 'ftp', 'rdp',
        'cache', 'elasticsearch', 'rabbitmq', 'kafka', 'ssh', 'snmp', 'vnc',
    ]

    type_counts = {}
    for svc in services:
        t = svc['type']
        type_counts[t] = type_counts.get(t, 0) + 1

    # Выбираем наиболее приоритетную роль
    best_role = 'unknown'
    for role in priority:
        if role in type_counts:
            best_role = role
            break

    role_info = DEVICE_ROLES.get(best_role, {"icon": "device", "label": "Устройство"})
    return {
        'role': best_role,
        'icon': role_info['icon'],
        'label': role_info['label'],
        'services': services,
    }
