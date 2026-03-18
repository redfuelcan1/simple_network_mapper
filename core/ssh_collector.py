"""
Модуль для подключения по SSH и сбора информации с Linux-серверов:
- системная информация (ОС, CPU, RAM, uptime)
- информация о дисках
- запущенные службы и порты
- логи (journalctl, syslog, dmesg и т.д.)
"""

import re
import paramiko
import socket
from typing import Optional, Callable


class SSHCollector:
    """Класс для сбора информации с удалённого Linux-сервера по SSH."""

    def __init__(self, host: str, port: int = 22, username: str = 'root',
                 password: str = '', key_path: str = '', timeout: int = 10):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.key_path = key_path
        self.timeout = timeout
        self._client: Optional[paramiko.SSHClient] = None
        # Список выполненных команд: [{'command': ..., 'result': ..., 'status': ...}]
        self.command_log: list = []
        # Внешний callback для записи каждой команды в реальном времени
        self.on_command: Optional[Callable] = None

    def connect(self) -> bool:
        """Установить SSH-соединение."""
        try:
            self._client = paramiko.SSHClient()
            self._client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            connect_kwargs = {
                'hostname': self.host,
                'port': self.port,
                'username': self.username,
                'timeout': self.timeout,
                'allow_agent': False,
                'look_for_keys': False,
            }

            if self.key_path:
                connect_kwargs['key_filename'] = self.key_path
            elif self.password:
                connect_kwargs['password'] = self.password
            else:
                connect_kwargs['look_for_keys'] = True
                connect_kwargs['allow_agent'] = True

            self._client.connect(**connect_kwargs)
            return True
        except Exception as e:
            self._client = None
            raise ConnectionError(f"Ошибка SSH подключения к {self.host}:{self.port}: {e}")

    def disconnect(self):
        """Закрыть SSH-соединение."""
        if self._client:
            self._client.close()
            self._client = None

    def _exec(self, command: str, timeout: int = 15) -> str:
        """Выполнить команду на удалённом сервере и записать в лог."""
        if not self._client:
            raise ConnectionError("SSH-соединение не установлено")
        try:
            _, stdout, stderr = self._client.exec_command(command, timeout=timeout)
            output = stdout.read().decode('utf-8', errors='replace').strip()
            err = stderr.read().decode('utf-8', errors='replace').strip()

            # Ограничиваем длину результата для лога
            result_preview = output[:500] if output else (err[:200] if err else '(пусто)')
            status = 'success' if not err or output else 'warning'

            entry = {
                'command': command,
                'result': result_preview,
                'status': status,
            }
            self.command_log.append(entry)

            if self.on_command:
                self.on_command(command, result_preview, status)

            return output
        except Exception as e:
            entry = {
                'command': command,
                'result': str(e),
                'status': 'error',
            }
            self.command_log.append(entry)
            if self.on_command:
                self.on_command(command, str(e), 'error')
            return ''

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()

    # ======================== Системная информация ========================

    def collect_system_info(self) -> dict:
        """Собрать основную системную информацию."""
        info = {}

        # Hostname
        info['hostname'] = self._exec("hostname")

        # ОС
        info['os_name'] = self._exec(
            "cat /etc/os-release 2>/dev/null | grep '^PRETTY_NAME' | cut -d'\"' -f2"
        ) or self._exec("uname -o")

        info['os_version'] = self._exec(
            "cat /etc/os-release 2>/dev/null | grep '^VERSION_ID' | cut -d'\"' -f2"
        )

        # Ядро
        info['kernel_version'] = self._exec("uname -r")

        # Архитектура
        info['architecture'] = self._exec("uname -m")

        # CPU
        info['cpu_model'] = self._exec(
            "cat /proc/cpuinfo | grep 'model name' | head -1 | cut -d':' -f2"
        ).strip()
        cores_str = self._exec("nproc")
        info['cpu_cores'] = int(cores_str) if cores_str.isdigit() else None

        # RAM
        mem_output = self._exec("free -m | grep '^Mem:'")
        if mem_output:
            parts = mem_output.split()
            info['ram_total_mb'] = int(parts[1]) if len(parts) > 1 else None
            info['ram_used_mb'] = int(parts[2]) if len(parts) > 2 else None
        else:
            info['ram_total_mb'] = None
            info['ram_used_mb'] = None

        # Uptime
        info['uptime'] = self._exec("uptime -p 2>/dev/null || uptime")

        # Load Average
        info['load_average'] = self._exec("cat /proc/loadavg | cut -d' ' -f1-3")

        return info

    # ======================== Информация о дисках ========================

    def collect_disk_info(self) -> list:
        """Собрать информацию о дисках."""
        output = self._exec("df -BG --output=source,target,fstype,size,used,avail,pcent 2>/dev/null || df -h")
        disks = []

        for line in output.split('\n')[1:]:  # пропускаем заголовок
            parts = line.split()
            if len(parts) < 7:
                continue
            # Фильтруем виртуальные файловые системы
            if parts[0].startswith(('tmpfs', 'devtmpfs', 'none', 'udev', 'overlay')):
                continue

            def parse_gb(val):
                val = val.replace('G', '').replace('%', '').strip()
                try:
                    return float(val)
                except ValueError:
                    return 0.0

            disks.append({
                'device': parts[0],
                'mount_point': parts[1],
                'filesystem': parts[2],
                'total_gb': parse_gb(parts[3]),
                'used_gb': parse_gb(parts[4]),
                'available_gb': parse_gb(parts[5]),
                'use_percent': parse_gb(parts[6]),
            })

        return disks

    # ======================== Службы и порты ========================

    def collect_services(self) -> list:
        """Собрать информацию о запущенных службах и открытых портах."""
        services = []

        # Собираем слушающие порты через ss
        ss_output = self._exec("ss -tlnp 2>/dev/null || netstat -tlnp 2>/dev/null")
        for line in ss_output.split('\n')[1:]:
            parts = line.split()
            if len(parts) < 5:
                continue

            # Извлечение порта
            local_addr = parts[3] if 'ss' in ss_output[:20].lower() or ':' in parts[3] else parts[3]
            port_match = re.search(r':(\d+)$', local_addr)
            port = int(port_match.group(1)) if port_match else None

            # Извлечение имени процесса
            proc_name = ''
            for p in parts:
                name_match = re.search(r'\"([^\"]+)\"', p)
                if name_match:
                    proc_name = name_match.group(1)
                    break

            if port:
                services.append({
                    'name': proc_name or f'port-{port}',
                    'port': port,
                    'protocol': 'tcp',
                    'status': 'listening',
                    'description': '',
                })

        # Собираем systemd-службы (активные)
        systemd_output = self._exec(
            "systemctl list-units --type=service --state=running --no-pager --no-legend 2>/dev/null"
        )
        for line in systemd_output.split('\n'):
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if parts:
                svc_name = parts[0].replace('.service', '')
                # Проверяем, не добавлен ли уже через порты
                already_added = any(s['name'] == svc_name for s in services)
                if not already_added:
                    services.append({
                        'name': svc_name,
                        'port': None,
                        'protocol': '',
                        'status': 'running',
                        'description': ' '.join(parts[4:]) if len(parts) > 4 else '',
                    })

        return services

    # ======================== Логи ========================

    def collect_logs(self, source: str = 'journal', lines: int = 100, priority: str = '') -> list:
        """
        Собрать логи с сервера.
        source: 'journal' (journalctl), 'syslog', 'dmesg', 'auth', 'nginx', 'apache'
        """
        logs = []

        cmd_map = {
            'journal': f"journalctl --no-pager -n {lines} {'--priority=' + priority if priority else ''} 2>/dev/null",
            'syslog': f"tail -n {lines} /var/log/syslog 2>/dev/null || tail -n {lines} /var/log/messages 2>/dev/null",
            'dmesg': f"dmesg --time-format iso 2>/dev/null | tail -n {lines} || dmesg | tail -n {lines}",
            'auth': f"tail -n {lines} /var/log/auth.log 2>/dev/null || tail -n {lines} /var/log/secure 2>/dev/null",
            'nginx': f"tail -n {lines} /var/log/nginx/error.log 2>/dev/null",
            'apache': f"tail -n {lines} /var/log/apache2/error.log 2>/dev/null || tail -n {lines} /var/log/httpd/error_log 2>/dev/null",
        }

        cmd = cmd_map.get(source, cmd_map['journal'])
        output = self._exec(cmd, timeout=20)

        for line in output.split('\n'):
            line = line.strip()
            if not line:
                continue

            # Попытка определить уровень лога
            level = 'info'
            lower = line.lower()
            if 'error' in lower or 'fail' in lower or 'crit' in lower:
                level = 'error'
            elif 'warn' in lower:
                level = 'warning'
            elif 'debug' in lower:
                level = 'debug'

            logs.append({
                'source': source,
                'level': level,
                'message': line,
            })

        return logs

    def get_available_log_sources(self) -> list:
        """Определить, какие источники логов доступны на сервере."""
        sources = []

        checks = {
            'journal': "systemctl --version 2>/dev/null",
            'syslog': "test -f /var/log/syslog -o -f /var/log/messages && echo ok",
            'dmesg': "dmesg --version 2>/dev/null || echo ok",
            'auth': "test -f /var/log/auth.log -o -f /var/log/secure && echo ok",
            'nginx': "test -d /var/log/nginx && echo ok",
            'apache': "test -d /var/log/apache2 -o -d /var/log/httpd && echo ok",
        }

        for source, cmd in checks.items():
            result = self._exec(cmd)
            if result:
                sources.append(source)

        return sources

    # ======================== SMB-шары (Samba) ========================

    def collect_smb_shares(self) -> list:
        """Собрать информацию о SMB-шарах через smbstatus и конфиг Samba."""
        shares = []

        # Сначала пробуем получить список шар из конфига smb.conf
        conf_output = self._exec(
            "grep -E '^\[' /etc/samba/smb.conf 2>/dev/null | grep -v -i 'global' | tr -d '[]'"
        )
        share_names = set()
        if conf_output:
            for line in conf_output.strip().split('\n'):
                name = line.strip()
                if name:
                    share_names.add(name)

        # smbstatus --shares — активные подключения к шарам
        smb_shares_output = self._exec("smbstatus --shares --no-header 2>/dev/null")
        active_shares = {}  # share_name -> list of connections
        if smb_shares_output and 'not found' not in smb_shares_output.lower():
            for line in smb_shares_output.strip().split('\n'):
                parts = line.split()
                if len(parts) >= 4:
                    svc = parts[0]
                    pid = parts[1]
                    machine = parts[2]
                    connected_at = ' '.join(parts[3:])
                    if svc not in active_shares:
                        active_shares[svc] = []
                    active_shares[svc].append({
                        'pid': pid,
                        'machine': machine,
                        'connected_at': connected_at,
                    })
                    share_names.add(svc)

        # Получаем путь каждой шары из конфига
        for name in share_names:
            path = self._exec(
                f"grep -A 10 '\\[{name}\\]' /etc/samba/smb.conf 2>/dev/null "
                f"| grep -i 'path' | head -1 | cut -d'=' -f2"
            ).strip()
            read_only = self._exec(
                f"grep -A 10 '\\[{name}\\]' /etc/samba/smb.conf 2>/dev/null "
                f"| grep -i 'read only' | head -1 | cut -d'=' -f2"
            ).strip().lower()
            guest_ok = self._exec(
                f"grep -A 10 '\\[{name}\\]' /etc/samba/smb.conf 2>/dev/null "
                f"| grep -i 'guest ok' | head -1 | cut -d'=' -f2"
            ).strip().lower()

            connections = active_shares.get(name, [])
            shares.append({
                'share_name': name,
                'path': path or '—',
                'read_only': 'yes' in read_only if read_only else None,
                'guest_ok': 'yes' in guest_ok if guest_ok else None,
                'active_connections': len(connections),
                'connections': connections,
            })

        # Если samba не установлена, проверяем NFS exports
        if not shares:
            nfs_output = self._exec("cat /etc/exports 2>/dev/null")
            if nfs_output:
                for line in nfs_output.strip().split('\n'):
                    line = line.strip()
                    if line and not line.startswith('#'):
                        parts = line.split()
                        shares.append({
                            'share_name': f'NFS: {parts[0]}' if parts else 'NFS',
                            'path': parts[0] if parts else '—',
                            'read_only': None,
                            'guest_ok': None,
                            'active_connections': 0,
                            'connections': [],
                        })

        return shares

    # ======================== Подключённые пользователи ========================

    def collect_connected_users(self) -> list:
        """Собрать информацию о подключённых пользователях (who, w, last)."""
        users = []

        # who — текущие сессии
        who_output = self._exec("who 2>/dev/null")
        if who_output:
            for line in who_output.strip().split('\n'):
                parts = line.split()
                if len(parts) >= 3:
                    username = parts[0]
                    terminal = parts[1]
                    login_time = ' '.join(parts[2:4]) if len(parts) >= 4 else parts[2]
                    # Извлекаем IP из скобок, если есть
                    remote_host = ''
                    if '(' in line and ')' in line:
                        remote_host = line[line.index('(') + 1:line.index(')')]
                    users.append({
                        'username': username,
                        'terminal': terminal,
                        'login_time': login_time,
                        'remote_host': remote_host,
                        'session_type': 'ssh' if 'pts/' in terminal else 'console',
                        'idle': '',
                    })

        # w — дополняем idle-время
        w_output = self._exec("w -h 2>/dev/null")
        if w_output:
            w_users = {}
            for line in w_output.strip().split('\n'):
                parts = line.split()
                if len(parts) >= 4:
                    w_users[parts[0] + parts[1]] = parts[3] if len(parts) > 3 else ''

            for user in users:
                key = user['username'] + user['terminal']
                if key in w_users:
                    user['idle'] = w_users[key]

        # smbstatus --locks для SMB-пользователей
        smb_users_output = self._exec("smbstatus --brief --no-header 2>/dev/null")
        if smb_users_output and 'not found' not in smb_users_output.lower():
            seen_smb = set()
            for line in smb_users_output.strip().split('\n'):
                parts = line.split()
                if len(parts) >= 4:
                    smb_user = parts[0]
                    smb_group = parts[1]
                    smb_machine = parts[2]
                    smb_ip = parts[3] if len(parts) > 3 else ''
                    key = f"{smb_user}@{smb_machine}"
                    if key not in seen_smb:
                        seen_smb.add(key)
                        users.append({
                            'username': smb_user,
                            'terminal': f'SMB ({smb_group})',
                            'login_time': '',
                            'remote_host': smb_ip or smb_machine,
                            'session_type': 'smb',
                            'idle': '',
                        })

        return users

    # ======================== Docker-контейнеры ========================

    def collect_docker_containers(self) -> list:
        """Собрать информацию о Docker-контейнерах."""
        containers = []

        # Проверяем наличие Docker
        docker_check = self._exec("docker --version 2>/dev/null")
        if not docker_check or 'not found' in docker_check.lower():
            return containers

        # docker ps -a — все контейнеры
        ps_output = self._exec(
            "docker ps -a --format '{{.ID}}|{{.Names}}|{{.Image}}|{{.Status}}|{{.Ports}}|{{.Size}}' "
            "2>/dev/null"
        )
        if not ps_output:
            return containers

        for line in ps_output.strip().split('\n'):
            parts = line.split('|')
            if len(parts) >= 4:
                container_id = parts[0].strip()
                name = parts[1].strip()
                image = parts[2].strip()
                status = parts[3].strip()
                ports = parts[4].strip() if len(parts) > 4 else ''
                size = parts[5].strip() if len(parts) > 5 else ''

                is_running = status.lower().startswith('up')

                containers.append({
                    'container_id': container_id,
                    'name': name,
                    'image': image,
                    'status': status,
                    'ports': ports,
                    'size': size,
                    'is_running': is_running,
                    'cpu_percent': '',
                    'mem_usage': '',
                    'mem_percent': '',
                    'net_io': '',
                })

        # docker stats (только для запущенных)
        running_ids = [c['container_id'] for c in containers if c['is_running']]
        if running_ids:
            stats_output = self._exec(
                "docker stats --no-stream --format "
                "'{{.ID}}|{{.CPUPerc}}|{{.MemUsage}}|{{.MemPerc}}|{{.NetIO}}' "
                "2>/dev/null",
                timeout=20
            )
            if stats_output:
                stats_map = {}
                for line in stats_output.strip().split('\n'):
                    sp = line.split('|')
                    if len(sp) >= 5:
                        stats_map[sp[0].strip()] = {
                            'cpu_percent': sp[1].strip(),
                            'mem_usage': sp[2].strip(),
                            'mem_percent': sp[3].strip(),
                            'net_io': sp[4].strip(),
                        }

                for c in containers:
                    cid = c['container_id']
                    if cid in stats_map:
                        c.update(stats_map[cid])

        return containers

    def collect_docker_images(self) -> list:
        """Собрать список Docker-образов."""
        images = []
        output = self._exec(
            "docker images --format '{{.Repository}}:{{.Tag}}|{{.ID}}|{{.Size}}|{{.CreatedSince}}' "
            "2>/dev/null"
        )
        if not output or 'not found' in output.lower():
            return images

        for line in output.strip().split('\n'):
            parts = line.split('|')
            if len(parts) >= 4:
                images.append({
                    'repository_tag': parts[0].strip(),
                    'image_id': parts[1].strip(),
                    'size': parts[2].strip(),
                    'created': parts[3].strip(),
                })
        return images

    # ======================== Бэкап конфигураций ========================

    def collect_config_backups(self) -> list:
        """Собрать содержимое ключевых конфигурационных файлов."""
        configs = []
        config_paths = [
            ("/etc/hostname", "Имя хоста"),
            ("/etc/hosts", "Hosts"),
            ("/etc/fstab", "Файловые системы (fstab)"),
            ("/etc/resolv.conf", "DNS (resolv.conf)"),
            ("/etc/samba/smb.conf", "Samba"),
            ("/etc/ssh/sshd_config", "SSH Server"),
            ("/etc/nginx/nginx.conf", "Nginx"),
            ("/etc/apache2/apache2.conf", "Apache2"),
            ("/etc/httpd/conf/httpd.conf", "Apache (RHEL)"),
            ("/etc/mysql/my.cnf", "MySQL"),
            ("/etc/postgresql/*/main/postgresql.conf", "PostgreSQL"),
            ("/etc/docker/daemon.json", "Docker"),
            ("/etc/crontab", "Crontab"),
            ("/etc/exports", "NFS Exports"),
            ("/etc/firewalld/firewalld.conf", "Firewalld"),
        ]

        for path, description in config_paths:
            # Для wildcard-путей используем glob
            if '*' in path:
                resolved = self._exec(f"ls {path} 2>/dev/null")
                if resolved:
                    path = resolved.strip().split('\n')[0]
                else:
                    continue

            check = self._exec(f"test -f {path} && echo exists 2>/dev/null")
            if 'exists' in check:
                content = self._exec(f"cat {path} 2>/dev/null", timeout=10)
                if content:
                    # Ограничиваем размер
                    if len(content) > 10000:
                        content = content[:10000] + "\n... (усечено)"
                    configs.append({
                        'path': path,
                        'description': description,
                        'content': content,
                        'size_bytes': len(content.encode('utf-8')),
                    })

        # Также собираем iptables
        ipt = self._exec("iptables-save 2>/dev/null")
        if ipt and 'not found' not in ipt.lower():
            configs.append({
                'path': 'iptables-save',
                'description': 'Правила iptables',
                'content': ipt[:10000],
                'size_bytes': len(ipt.encode('utf-8')),
            })

        return configs

    # ======================== Быстрая проверка доступности ========================

    @staticmethod
    def check_port(host: str, port: int = 22, timeout: int = 3) -> bool:
        """Быстрая проверка доступности порта."""
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except (socket.timeout, socket.error, OSError):
            return False
