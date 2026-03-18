"""
SNMP-мониторинг для сетевого оборудования.
Опциональный модуль — требует pysnmp.
Используется для свитчей, маршрутизаторов и другого оборудования,
где SSH недоступен.
"""

import socket
from typing import Optional


# Стандартные OID для базовой информации (SNMPv2-MIB)
COMMON_OIDS = {
    'sysDescr': '1.3.6.1.2.1.1.1.0',
    'sysName': '1.3.6.1.2.1.1.5.0',
    'sysUpTime': '1.3.6.1.2.1.1.3.0',
    'sysContact': '1.3.6.1.2.1.1.4.0',
    'sysLocation': '1.3.6.1.2.1.1.6.0',
    'ifNumber': '1.3.6.1.2.1.2.1.0',
}

# Дополнительные OID для интерфейсов
INTERFACE_OIDS = {
    'ifDescr': '1.3.6.1.2.1.2.2.1.2',
    'ifType': '1.3.6.1.2.1.2.2.1.3',
    'ifSpeed': '1.3.6.1.2.1.2.2.1.5',
    'ifOperStatus': '1.3.6.1.2.1.2.2.1.8',
    'ifInOctets': '1.3.6.1.2.1.2.2.1.10',
    'ifOutOctets': '1.3.6.1.2.1.2.2.1.16',
}


def check_snmp_available():
    """Проверить, установлен ли pysnmp."""
    try:
        import pysnmp
        return True
    except ImportError:
        return False


def check_snmp_port(host: str, port: int = 161, timeout: int = 2) -> bool:
    """Проверить доступность SNMP-порта (UDP)."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)
        # Отправляем SNMP GetRequest для sysDescr
        # Это минимальный SNMPv1 GetRequest пакет
        snmp_get = bytes.fromhex(
            '302602010004067075626c6963a019020104020100020100300b300906052b060102010100'
        )
        sock.sendto(snmp_get, (host, port))
        try:
            data, _ = sock.recvfrom(4096)
            sock.close()
            return len(data) > 0
        except socket.timeout:
            sock.close()
            return False
    except Exception:
        return False


class SNMPCollector:
    """Сбор информации по SNMP (v1/v2c)."""

    def __init__(self, host: str, community: str = 'public', port: int = 161,
                 timeout: int = 3, retries: int = 1):
        self.host = host
        self.community = community
        self.port = port
        self.timeout = timeout
        self.retries = retries
        self._pysnmp_available = check_snmp_available()

    def collect_basic_info(self) -> dict:
        """Собрать базовую информацию через SNMP."""
        if not self._pysnmp_available:
            return {'error': 'pysnmp не установлен (pip install pysnmp-lextudio)'}

        try:
            from pysnmp.hlapi import (
                getCmd, SnmpEngine, CommunityData, UdpTransportTarget,
                ContextData, ObjectType, ObjectIdentity
            )

            info = {}
            engine = SnmpEngine()

            for name, oid in COMMON_OIDS.items():
                iterator = getCmd(
                    engine,
                    CommunityData(self.community, mpModel=1),  # v2c
                    UdpTransportTarget((self.host, self.port),
                                       timeout=self.timeout, retries=self.retries),
                    ContextData(),
                    ObjectType(ObjectIdentity(oid))
                )

                errorIndication, errorStatus, errorIndex, varBinds = next(iterator)

                if errorIndication:
                    info[name] = f'Ошибка: {errorIndication}'
                elif errorStatus:
                    info[name] = f'Ошибка: {errorStatus.prettyPrint()}'
                else:
                    for varBind in varBinds:
                        info[name] = str(varBind[1])

            return info

        except Exception as e:
            return {'error': str(e)}

    def collect_interfaces(self) -> list:
        """Собрать информацию об интерфейсах."""
        if not self._pysnmp_available:
            return []

        try:
            from pysnmp.hlapi import (
                nextCmd, SnmpEngine, CommunityData, UdpTransportTarget,
                ContextData, ObjectType, ObjectIdentity
            )

            interfaces = []
            engine = SnmpEngine()

            # SNMP Walk по таблице интерфейсов
            iterator = nextCmd(
                engine,
                CommunityData(self.community, mpModel=1),
                UdpTransportTarget((self.host, self.port),
                                   timeout=self.timeout, retries=self.retries),
                ContextData(),
                ObjectType(ObjectIdentity(INTERFACE_OIDS['ifDescr'])),
                lexicographicMode=False
            )

            for errorIndication, errorStatus, errorIndex, varBinds in iterator:
                if errorIndication or errorStatus:
                    break
                for varBind in varBinds:
                    idx = str(varBind[0]).split('.')[-1]
                    interfaces.append({
                        'index': idx,
                        'description': str(varBind[1]),
                    })

            return interfaces

        except Exception as e:
            return [{'error': str(e)}]

    def to_dict(self) -> dict:
        """Собрать всю доступную информацию."""
        result = {
            'host': self.host,
            'community': self.community,
            'pysnmp_available': self._pysnmp_available,
        }

        if self._pysnmp_available:
            result['basic_info'] = self.collect_basic_info()
            result['interfaces'] = self.collect_interfaces()
        else:
            result['basic_info'] = {'error': 'pysnmp не установлен'}
            result['interfaces'] = []

        return result
