"""
Фоновые потоки для выполнения длительных операций без блокировки GUI.
Все действия записываются в action_history.
"""

from PySide6.QtCore import QThread, Signal
from core.scanner import scan_network, ping_host, scan_ports
from core.ssh_collector import SSHCollector
from db import database as db


class NetworkScanWorker(QThread):
    """Фоновый поток для сканирования сети."""
    progress = Signal(int, int, str, bool)
    finished = Signal(dict)
    error = Signal(str)

    def __init__(self, network_cidr: str, parent=None):
        super().__init__(parent)
        self.network_cidr = network_cidr

    def run(self):
        try:
            result = scan_network(
                self.network_cidr,
                progress_callback=lambda c, t, ip, alive: self.progress.emit(c, t, ip, alive)
            )

            db.add_network_scan(
                result['network'], result['total_hosts'],
                result['alive_count'], result['dead_count'],
                result['duration_sec']
            )

            # Записываем в историю действий
            db.add_action(
                server_id=None,
                server_name='—',
                server_ip=self.network_cidr,
                action_type='network_scan',
                command=f'ping scan {self.network_cidr}',
                result=f"Всего: {result['total_hosts']}, живых: {result['alive_count']}, "
                       f"недоступных: {result['dead_count']}",
                status='success',
                details=f"Время: {result['duration_sec']}с"
            )

            # Обновляем статус серверов из БД
            servers = db.get_all_servers()
            server_ips = {s['ip_address']: s['id'] for s in servers}
            server_names = {s['ip_address']: s['name'] for s in servers}

            for host in result['alive']:
                if host['ip'] in server_ips:
                    sid = server_ips[host['ip']]
                    db.add_scan_result(sid, True, host['response_time_ms'])
                    db.add_action(
                        server_id=sid,
                        server_name=server_names[host['ip']],
                        server_ip=host['ip'],
                        action_type='ping',
                        command=f'ping {host["ip"]}',
                        result=f'Онлайн ({host["response_time_ms"]} мс)',
                        status='success'
                    )
            for host in result['dead']:
                if host['ip'] in server_ips:
                    sid = server_ips[host['ip']]
                    db.add_scan_result(sid, False)
                    db.add_action(
                        server_id=sid,
                        server_name=server_names[host['ip']],
                        server_ip=host['ip'],
                        action_type='ping',
                        command=f'ping {host["ip"]}',
                        result='Оффлайн — нет ответа',
                        status='error'
                    )

            self.finished.emit(result)
        except Exception as e:
            db.add_action(
                server_id=None, server_name='—', server_ip=self.network_cidr,
                action_type='network_scan',
                command=f'ping scan {self.network_cidr}',
                result=str(e), status='error'
            )
            self.error.emit(str(e))


class ServerInfoWorker(QThread):
    """Фоновый поток для сбора информации с одного сервера.
    Записывает каждую SSH-команду в action_history."""
    progress_msg = Signal(str)
    finished = Signal(dict)
    error = Signal(str)

    def __init__(self, server: dict, collect_logs: bool = True, parent=None):
        super().__init__(parent)
        self.server = server
        self.collect_logs = collect_logs

    def run(self):
        srv = self.server
        srv_id = srv['id']
        srv_name = srv['name']
        srv_ip = srv['ip_address']

        try:
            collector = SSHCollector(
                host=srv_ip,
                port=srv.get('ssh_port', 22),
                username=srv.get('ssh_user', 'root'),
                password=srv.get('ssh_password', ''),
                key_path=srv.get('ssh_key_path', ''),
            )

            # Каждая SSH-команда записывается в историю через callback
            def on_ssh_command(command, result_text, status):
                db.add_action(
                    server_id=srv_id,
                    server_name=srv_name,
                    server_ip=srv_ip,
                    action_type='ssh_command',
                    command=command,
                    result=result_text,
                    status=status
                )

            collector.on_command = on_ssh_command

            self.progress_msg.emit(f"Подключение к {srv_ip}...")
            collector.connect()

            db.add_action(
                server_id=srv_id, server_name=srv_name, server_ip=srv_ip,
                action_type='collect_info',
                command=f'SSH connect {srv_ip}:{srv.get("ssh_port", 22)}',
                result='Подключение установлено',
                status='success'
            )

            result = {}

            self.progress_msg.emit("Сбор системной информации...")
            result['system'] = collector.collect_system_info()
            db.save_system_info(srv_id, result['system'])

            self.progress_msg.emit("Сбор информации о дисках...")
            result['disks'] = collector.collect_disk_info()
            db.save_disk_info(srv_id, result['disks'])

            self.progress_msg.emit("Сбор информации о службах и портах...")
            result['services'] = collector.collect_services()
            db.save_services(srv_id, result['services'])

            self.progress_msg.emit("Сбор SMB-шар...")
            result['smb_shares'] = collector.collect_smb_shares()
            db.save_smb_shares(srv_id, result['smb_shares'])

            self.progress_msg.emit("Сбор подключённых пользователей...")
            result['connected_users'] = collector.collect_connected_users()
            db.save_connected_users(srv_id, result['connected_users'])

            self.progress_msg.emit("Сбор Docker-контейнеров...")
            result['docker_containers'] = collector.collect_docker_containers()
            db.save_docker_containers(srv_id, result['docker_containers'])

            self.progress_msg.emit("Сбор Docker-образов...")
            result['docker_images'] = collector.collect_docker_images()
            db.save_docker_images(srv_id, result['docker_images'])

            self.progress_msg.emit("Бэкап конфигураций...")
            result['config_backups'] = collector.collect_config_backups()
            db.save_config_backups(srv_id, result['config_backups'])

            # Сохраняем snapshot производительности
            self.progress_msg.emit("Снимок производительности...")
            perf_data = {}
            cpu_out = collector._exec(
                "top -bn1 | grep 'Cpu(s)' | awk '{print $2}' 2>/dev/null"
            )
            try:
                perf_data['cpu_percent'] = float(cpu_out) if cpu_out else None
            except ValueError:
                perf_data['cpu_percent'] = None

            if result.get('system'):
                perf_data['ram_used_mb'] = result['system'].get('ram_used_mb')
                perf_data['ram_total_mb'] = result['system'].get('ram_total_mb')
                la = result['system'].get('load_average', '')
                if la:
                    la_parts = la.split()
                    try:
                        perf_data['load_1m'] = float(la_parts[0]) if len(la_parts) > 0 else None
                        perf_data['load_5m'] = float(la_parts[1]) if len(la_parts) > 1 else None
                        perf_data['load_15m'] = float(la_parts[2]) if len(la_parts) > 2 else None
                    except (ValueError, IndexError):
                        pass

            if result.get('disks'):
                max_pct = max((d.get('use_percent', 0) for d in result['disks']), default=0)
                perf_data['disk_used_percent'] = max_pct

            # Сетевой трафик (суммарный RX/TX)
            net_out = collector._exec(
                "cat /proc/net/dev 2>/dev/null | tail -n +3 | "
                "awk '{rx+=$2; tx+=$10} END {print rx, tx}'"
            )
            if net_out:
                net_parts = net_out.split()
                try:
                    perf_data['net_rx_bytes'] = int(net_parts[0]) if len(net_parts) > 0 else None
                    perf_data['net_tx_bytes'] = int(net_parts[1]) if len(net_parts) > 1 else None
                except (ValueError, IndexError):
                    pass

            db.save_performance_snapshot(srv_id, perf_data)

            if self.collect_logs:
                self.progress_msg.emit("Сбор логов...")
                sources = collector.get_available_log_sources()
                result['log_sources'] = sources
                all_logs = []
                for source in sources[:4]:
                    self.progress_msg.emit(f"Сбор логов: {source}...")
                    logs = collector.collect_logs(source=source, lines=50)
                    all_logs.extend(logs)
                result['logs'] = all_logs
                db.save_logs(srv_id, all_logs)
            else:
                result['logs'] = []
                result['log_sources'] = []

            db.add_scan_result(srv_id, True)

            # Итоговая запись о завершении сбора
            cmd_count = len(collector.command_log)
            db.add_action(
                server_id=srv_id, server_name=srv_name, server_ip=srv_ip,
                action_type='collect_info',
                command='Полный сбор информации',
                result=f"Выполнено команд: {cmd_count}, "
                       f"система: OK, дисков: {len(result['disks'])}, "
                       f"служб: {len(result['services'])}, "
                       f"SMB-шар: {len(result.get('smb_shares', []))}, "
                       f"пользователей: {len(result.get('connected_users', []))}, "
                       f"Docker: {len(result.get('docker_containers', []))}, "
                       f"конфигов: {len(result.get('config_backups', []))}, "
                       f"лог-записей: {len(result.get('logs', []))}",
                status='success',
                details=f"Источники логов: {', '.join(result.get('log_sources', []))}"
            )

            collector.disconnect()
            self.progress_msg.emit("Готово!")
            self.finished.emit(result)

        except Exception as e:
            db.add_action(
                server_id=srv_id, server_name=srv_name, server_ip=srv_ip,
                action_type='collect_info',
                command=f'Сбор информации с {srv_ip}',
                result=str(e), status='error'
            )
            self.error.emit(str(e))


class PingWorker(QThread):
    """Быстрый пинг одного хоста — записывает результат в историю."""
    finished = Signal(str, bool, object)

    def __init__(self, host_ip: str, server_id: int = None,
                 server_name: str = '', parent=None):
        super().__init__(parent)
        self.host_ip = host_ip
        self.server_id = server_id
        self.server_name = server_name

    def run(self):
        ip, alive, rtime = ping_host(self.host_ip)

        if alive:
            result_text = f'Онлайн ({rtime} мс)'
            status = 'success'
        else:
            result_text = 'Оффлайн — нет ответа'
            status = 'error'

        db.add_action(
            server_id=self.server_id,
            server_name=self.server_name,
            server_ip=self.host_ip,
            action_type='ping',
            command=f'ping {self.host_ip}',
            result=result_text,
            status=status
        )

        self.finished.emit(ip, alive, rtime)


class PortScanWorker(QThread):
    """Сканирование портов — записывает результат в историю."""
    finished = Signal(str, list)
    error = Signal(str)

    def __init__(self, host_ip: str, ports: list = None,
                 server_id: int = None, server_name: str = '', parent=None):
        super().__init__(parent)
        self.host_ip = host_ip
        self.ports = ports
        self.server_id = server_id
        self.server_name = server_name

    def run(self):
        try:
            result = scan_ports(self.host_ip, self.ports)
            open_list = ', '.join(f"{p['port']}/{p['service']}" for p in result) if result else 'нет открытых'
            db.add_action(
                server_id=self.server_id,
                server_name=self.server_name,
                server_ip=self.host_ip,
                action_type='port_scan',
                command=f'port scan {self.host_ip}',
                result=f'Открытые порты: {open_list}',
                status='success'
            )
            self.finished.emit(self.host_ip, result)
        except Exception as e:
            db.add_action(
                server_id=self.server_id,
                server_name=self.server_name,
                server_ip=self.host_ip,
                action_type='port_scan',
                command=f'port scan {self.host_ip}',
                result=str(e), status='error'
            )
            self.error.emit(str(e))


class AutoMonitorWorker(QThread):
    """Автоматический мониторинг — пингует все серверы по очереди."""
    server_status = Signal(int, str, bool, object)  # server_id, ip, alive, rtime
    all_finished = Signal(list)  # [(server_id, alive, rtime), ...]
    status_changed = Signal(int, str, bool)  # server_id, name, is_now_online

    def __init__(self, parent=None):
        super().__init__(parent)

    def run(self):
        servers = db.get_all_servers()
        results = []

        for srv in servers:
            ip, alive, rtime = ping_host(srv['ip_address'])
            db.add_scan_result(srv['id'], alive, rtime)

            # Проверяем, изменился ли статус
            prev = db.get_scan_history(srv['id'], limit=2)
            if len(prev) >= 2:
                prev_alive = bool(prev[1]['is_alive'])
                if prev_alive != alive:
                    self.status_changed.emit(srv['id'], srv['name'], alive)

            self.server_status.emit(srv['id'], srv['ip_address'], alive, rtime)
            results.append((srv['id'], alive, rtime))

        self.all_finished.emit(results)
