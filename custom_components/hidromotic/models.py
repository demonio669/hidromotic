"""Typed models for decoded Hidromotic state."""

from __future__ import annotations

from typing import Any, TypedDict


class OutputData(TypedDict, total=False):
    """Decoded physical output."""

    id: int
    slot_id: int
    tipo: str
    tipo_raw: int
    bomba: int
    duracion: int
    estado: int
    label: str
    nivel: int
    modo: int
    tipo_flotante: int
    enabled: int
    use_sensor_lluvia: int
    active_zona: int
    zonas: dict[str, int]
    proximo_ciclon: int
    modo_ante_tareas: int
    modo_fin_de_tareas: int
    modo_tiempo: int


class PumpData(TypedDict, total=False):
    """Decoded pump state."""

    estado: int
    pausa_externa: int
    marcha: int
    t0_offduracion: int
    t1_ondelay: int
    t2_desactivando: int
    t3_pozoseco: int
    t4_pozoseco_auto_recover: int


class InputData(TypedDict, total=False):
    """Decoded physical input."""

    id: int
    tipo: int
    tipo_name: str
    invert: bool
    actual: int
    raw_estado: bool
    estado: bool
    count: int


class HidromoticData(TypedDict, total=False):
    """Normalized state shared by local and Cloud transports."""

    c_msg: int
    config_error: dict[str, Any]
    device_id: str
    is_mini: bool
    pic_name: str
    pic_version: int | str
    pic_fecha: str
    pic_id: str
    pic_rev: int
    fw_version_esp: str
    mg_version: str
    ota: Any
    uptime: int
    active_slot: int
    ram_free: int
    ram_min_free: int
    mac: str
    wifi_ssid: str
    wifi_ip: str
    wifi_dhcp: str
    wifi_gateway: str
    wifi_sntp: str
    wifi_signal: int
    wifi_routertime: int
    wifi_ap_ssid: str
    wifi_ap_ip: str
    mqtt_connected_time: int
    bateria: int
    uart_reset_count: int
    esp_reset_count: int
    button_enabled: bool
    button_functions: list[int]
    button_count: int
    button_fault: int
    auto_riego: bool
    active_horario: int
    lluvia_bloqueado: bool
    zones: dict[int, OutputData]
    tanks: dict[int, OutputData]
    pools: dict[int, OutputData]
    mangueras: dict[int, OutputData]
    ciclon: dict[int, OutputData]
    riegos: dict[int, OutputData]
    inputs: dict[int, InputData]
    outputs: dict[int, OutputData]
    outputs_by_tipo: dict[int, OutputData]
    tareas: dict[int, dict[str, Any]]
    pump: PumpData
