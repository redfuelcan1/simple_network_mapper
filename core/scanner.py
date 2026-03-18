"""
Обновлённый модуль сканирования сети.
Поддерживает: пинг, сканирование портов, интеграция с БД.
"""

import ipaddress
import concurrent.futures
import multiprocessing
import subprocess
import platform
import time
import socket
from typing import Callable, Optional


def ping_host(host_ip: str, timeout_ms: int = 1000) -> tuple:
    """
    Пинг одного хоста. Возвращает (ip, is_alive, response_time_ms).
    """
    os_type = platform.system()
    start = time.time()

    try:
        if os_type == 'Windows':
            cmd = ['ping', '-n', '1', '-w', str(timeout_ms), host_ip]
        else:
            timeout_sec = max(1, timeout_ms // 1000)
            cmd = ['ping', '-c', '1', '-W', str(timeout_sec), host_ip]

        result = subprocess.call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elapsed = round((time.time() - start) * 1000, 2)
        return host_ip, result == 0, elapsed if result == 0 else None
    except Exception:
        return host_ip, False, None


def scan_ports(host_ip: str, ports: list = None, timeout: float = 1.0) -> list:
    """
    Сканирование портов хоста. Возвращает список открытых портов.
    """
    if ports is None:
        ports = [21, 22, 23, 25, 53, 80, 110, 143, 443, 445, 993, 995,
                 3306, 3389, 5432, 5900, 6379, 8080, 8443, 9090, 27017]

    open_ports = []
    for port in ports:
        try:
            with socket.create_connection((host_ip, port), timeout=timeout):
                try:
                    service_name = socket.getservbyport(port)
                except OSError:
                    service_name = ''
                open_ports.append({'port': port, 'service': service_name})
        except (socket.timeout, socket.error, OSError):
            continue

    return open_ports


def scan_network(network_cidr: str,
                 max_workers: int = None,
                 progress_callback: Optional[Callable] = None) -> dict:
    """
    Сканировать сеть. Возвращает словарь с результатами.

    progress_callback(current, total, ip, is_alive) — вызывается после каждого хоста.
    """
    if max_workers is None:
        max_workers = min(multiprocessing.cpu_count() * 10, 200)

    network = ipaddress.ip_network(network_cidr, strict=False)
    all_hosts = [str(host) for host in network.hosts()]
    total = len(all_hosts)

    alive_hosts = []
    dead_hosts = []
    start_time = time.time()
    completed = 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(ping_host, ip): ip for ip in all_hosts}
        for future in concurrent.futures.as_completed(futures):
            ip, is_alive, response_time = future.result()
            completed += 1

            if is_alive:
                alive_hosts.append({'ip': ip, 'response_time_ms': response_time})
            else:
                dead_hosts.append({'ip': ip})

            if progress_callback:
                progress_callback(completed, total, ip, is_alive)

    duration = round(time.time() - start_time, 2)

    return {
        'network': network_cidr,
        'total_hosts': total,
        'alive': alive_hosts,
        'dead': dead_hosts,
        'alive_count': len(alive_hosts),
        'dead_count': len(dead_hosts),
        'duration_sec': duration,
    }
